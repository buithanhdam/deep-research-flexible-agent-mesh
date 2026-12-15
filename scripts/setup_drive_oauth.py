"""One-time Google Drive OAuth setup.

Mở browser → login tài khoản Google chính → consent → cache refresh token
vào GOOGLE_DRIVE_TOKEN_FILE (default: credentials/token.json).
Từ đó mọi tool Drive chạy headless tự refresh, không cần bước này nữa.

Yêu cầu trước khi chạy:
  1. Google Cloud Console → enable "Google Drive API"
  2. OAuth consent screen → External → add email của bạn vào Test users
     (publish sang Production để refresh token không hết hạn 7 ngày/lần)
  3. Credentials → Create OAuth Client ID → type "Desktop app"
  4. Tải file client_secret_*.json → đặt tại
     GOOGLE_DRIVE_OAUTH_CLIENT_JSON (default: credentials/client_secret.json)

Usage:
    python scripts/setup_drive_oauth.py
"""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.config import config
from src.tools.google_drive_auth import get_drive_credentials, get_setup_hint


def main():
    print("=" * 60)
    print("Google Drive OAuth Setup")
    print("=" * 60)
    print(f"OAuth client file : {config.GOOGLE_DRIVE_OAUTH_CLIENT_JSON}")
    print(f"Token cache file  : {config.GOOGLE_DRIVE_TOKEN_FILE}")
    print()

    if not config.GOOGLE_DRIVE_ENABLED:
        print("⚠️  GOOGLE_DRIVE_ENABLED=false trong .env — bật lên để tool Drive hoạt động.")

    try:
        print()
        print("🌐 Đang mở browser để consent...")
        print("   Nếu browser không tự mở (SSH/VS Code remote): copy URL in ra bên")
        print("   dưới và dán vào browser trên MÁY ĐANG CHẠY SCRIPT NÀY.")
        print("   Nếu script chạy trên server mà browser ở máy khác, cần SSH tunnel:")
        print('   ssh -L <port>:localhost:<port> user@server (thay <port> bằng port trong URL)')
        creds = get_drive_credentials(interactive=True)
    except FileNotFoundError as e:
        print(f"❌ {e}")
        return 1
    except Exception as e:
        print(f"❌ OAuth setup failed: {e}")
        return 1

    if creds and creds.valid:
        print()
        print("✅ Xác thực thành công!")
        print(f"   Token file: {config.GOOGLE_DRIVE_TOKEN_FILE}")
        print()
        print("Từ giờ các tool Drive (upload/download) chạy headless bình thường.")
        print("Nếu token bị revoke / hết hạn, chạy lại script này.")
        return 0

    print(f"❌ {get_setup_hint()}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
