"""Google Drive OAuth2 authentication (tài khoản Google cá nhân).

Thay thế service account: SA có kho riêng và không lưu được vào Drive
cá nhân (Shared Drive cần Google Workspace). OAuth2 Authorization Code
flow xác thực trực tiếp bằng tài khoản Google chính:

  - Lần đầu: chạy `python scripts/setup_drive_oauth.py` (mở browser,
    login + consent 1 lần) → refresh token cache vào GOOGLE_DRIVE_TOKEN_FILE
  - Các lần sau: tool tự refresh access token từ refresh token (headless)
"""

import os
from typing import Optional

from src.config import config
from src.logger import get_logger

logger = get_logger(__name__)

# Full scope: giữ cả tính năng download file có sẵn trên Drive
# (drive.file chỉ thấy file do app tạo, không download được file khác)
SCOPES = ["https://www.googleapis.com/auth/drive"]

_SETUP_HINT = (
    "Google Drive OAuth chưa được xác thực. Chạy một lần: "
    "python scripts/setup_drive_oauth.py "
    "(mở browser → login Google → consent) rồi thử lại."
)


def get_setup_hint() -> str:
    """Hướng dẫn xác thực khi chưa có token."""
    return _SETUP_HINT


def get_drive_credentials(interactive: bool = False):
    """Return google.oauth2.credentials.Credentials, hoặc None nếu chưa xác thực.

    Thứ tự xử lý:
      1. Token file tồn tại + còn valid → dùng luôn
      2. Expired + có refresh_token → refresh silently, cache lại token
      3. Chưa có token → chỉ khi `interactive=True` mới mở browser flow
         (tools gọi với interactive=False để cron/CLI headless không treo)
    """
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request

    token_path = config.GOOGLE_DRIVE_TOKEN_FILE
    creds: Optional[Credentials] = None

    if os.path.exists(token_path):
        try:
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        except Exception as e:
            logger.warning("drive_token_file_invalid", error=str(e))
            creds = None

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _save_token(creds)
            logger.info("drive_token_refreshed")
            return creds
        except Exception as e:
            logger.warning("drive_token_refresh_failed", error=str(e))
            creds = None

    if interactive:
        client_json = config.GOOGLE_DRIVE_OAUTH_CLIENT_JSON
        if not client_json or not os.path.exists(client_json):
            raise FileNotFoundError(
                f"OAuth client file not found: {client_json}. Tạo OAuth Client ID "
                "(type: Desktop app) trong Google Cloud Console, tải "
                "'client_secret_*.json' và đặt đúng đường dẫn này."
            )
        from google_auth_oauthlib.flow import InstalledAppFlow

        flow = InstalledAppFlow.from_client_secrets_file(client_json, SCOPES)
        creds = flow.run_local_server(port=0)
        _save_token(creds)
        logger.info("drive_oauth_token_issued", token_file=token_path)
        return creds

    logger.error("drive_not_authenticated", hint=_SETUP_HINT)
    return None


def get_drive_service():
    """Build Drive service, hoặc None nếu chưa authenticate (non-interactive)."""
    creds = get_drive_credentials(interactive=False)
    if not creds:
        return None
    from googleapiclient.discovery import build

    return build("drive", "v3", credentials=creds)


def _save_token(creds) -> None:
    token_path = config.GOOGLE_DRIVE_TOKEN_FILE
    os.makedirs(os.path.dirname(token_path) or ".", exist_ok=True)
    with open(token_path, "w", encoding="utf-8") as f:
        f.write(creds.to_json())
