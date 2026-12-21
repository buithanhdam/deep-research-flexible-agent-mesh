"""Chainlit chat UI for the Agent System.

Replaces streamlit_main.py with an LLM-native interface that supports:
  • Tier-based routing (chat / quick_research / deep_research / multi_domain)
  • Human-in-the-loop delivery gate (proposed actions as clickable buttons)
  • Image rendering for charts / mindmaps / diagrams
  • Step-by-step agent execution visibility

Run:
    chainlit run chainlit_app.py

NOTE: This file lives at the project root so that `agent_flow`
and `src.*` imports resolve correctly.
"""

from __future__ import annotations

import os
import sys
import uuid
import json

# Ensure project root is on sys.path (this file IS at project root)
_PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import chainlit as cl

from agent_flow import process_message, execute_confirmed_action
from src.logger import get_logger
from ui.components import (
    render_chat_response,
    render_research_findings,
    render_documents,
    render_error,
    render_escalated,
    build_action_buttons,
    render_delivery_result,
    render_image_if_exists,
)

logger = get_logger("chainlit_app")


# ─────────────────────────────────────────────
# Session lifecycle
# ─────────────────────────────────────────────

@cl.on_chat_start
async def on_chat_start():
    """Initialize a new chat session."""
    session_id = str(uuid.uuid4())
    cl.user_session.set("session_id", session_id)

    await cl.Message(
        content=(
            "🤖 **Multi-Agent Chat** đã sẵn sàng!\n\n"
            "Hệ thống sẽ tự phân loại yêu cầu của bạn:\n"
            "- **Chat**: hỏi đáp nhanh → trả lời trực tiếp\n"
            "- **Quick research**: tra cứu → trả findings + đề xuất options\n"
            "- **Deep research**: nghiên cứu sâu → đề xuất deliverables để bạn chọn\n\n"
            "Gõ yêu cầu của bạn bên dưới 👇\n\n"
            "💡 *Lệnh đặc biệt:* `/daily-research` — chạy pipeline nghiên cứu hằng ngày "
            "(news/webnews/platforms n8n-langflow-dify/arxiv/github/HF → sinh báo cáo → upload Google Drive)"
        ),
        author="assistant",
    ).send()


# ─────────────────────────────────────────────
# Human-in-the-loop: proposed action callback
# ─────────────────────────────────────────────

async def on_proposed_action(action: cl.Action):
    """Handle a proposed-action button click — resume the paused workflow.

    action.payload encodes: {"data": "resume::<workflow_id>::<action_id>"}
    """
    # payload can be a dict or a string depending on Chainlit version
    payload = action.payload or ""
    if isinstance(payload, dict):
        value = payload.get("data", "")
    else:
        value = str(payload)
    parts = value.split("::")

    if len(parts) != 3 or parts[0] != "resume":
        await cl.Message(content="⚠️ Không thể xử lý lựa chọn này.", author="assistant").send()
        return

    workflow_id = parts[1]
    action_id = parts[2]
    session_id = cl.user_session.get("session_id")

    async with cl.Step(name=f"Executing: {action_id}", type="run") as step:
        step.input = f"workflow={workflow_id}, action={action_id}"
        try:
            result = execute_confirmed_action(
                workflow_id=workflow_id,
                action_id=action_id,
                session_id=session_id,
            )
        except Exception as e:
            result = {"status": "error", "error": str(e)}
        step.output = result.get("status", "unknown")

    # Render the delivery result (message + optional images)
    elements = render_delivery_result(result)
    for elem in elements:
        if hasattr(elem, "send"):
            await elem.send()
        else:
            # Image elements need to be attached to a message
            await cl.Message(content="", elements=[elem]).send()


# ─────────────────────────────────────────────
# Main message handler
# ─────────────────────────────────────────────

@cl.on_message
async def on_message(message: cl.Message):
    """Handle an incoming user message through the agent pipeline."""
    session_id = cl.user_session.get("session_id", "default")
    user_text = message.content

    # ── Chat command: /daily-research ─────────────
    if user_text.strip() == "/daily-research":
        async with cl.Step(name="Daily Research Pipeline", type="run") as step:
            step.input = "sources: news, webnews, platforms, arxiv, github, huggingface, youtube"
            try:
                from src.agents.daily_research_agent import DailyResearchAgent

                agent = DailyResearchAgent()
                result = agent.run(upload=True)
            except Exception as e:
                result = {"success": False, "error": str(e)}
            step.output = "success" if result.get("success") else "error"

        if result.get("success"):
            report_md = result.get("report", "")

            # Lưu bản .md cục bộ (output/) — luôn có file kể cả khi UI/Drive lỗi
            local_path = None
            try:
                os.makedirs("output", exist_ok=True)
                local_path = os.path.join("output", f"daily-research-report-{result.get('date', 'today')}.md")
                with open(local_path, "w", encoding="utf-8") as f:
                    f.write(report_md)
                logger.info("ui_report_local_saved", path=local_path)
            except Exception as save_err:
                logger.warning("ui_report_local_save_failed", error=str(save_err))

            content = "✅ **Daily research report generated.**\n\n"
            if result.get("report_url"):
                content += f"📄 [View on Google Drive]({result['report_url']})\n\n"
            content += "---\n\n" + report_md

            # Đính kèm file .md để user đọc trực tiếp trong chat
            elements = []
            if local_path:
                try:
                    elements.append(cl.File(
                        name=os.path.basename(local_path),
                        path=local_path,
                        mime="text/markdown",
                    ))
                except Exception as file_err:
                    logger.warning("ui_file_element_failed", error=str(file_err))

            try:
                await cl.Message(content=content, author="assistant", elements=elements).send()
                logger.info("ui_report_message_sent", has_file=bool(elements), report_len=len(report_md))
            except Exception as send_err:
                logger.error("ui_report_message_send_failed", error=str(send_err))
                preview = report_md[:4000] if report_md else "(empty report)"
                await cl.Message(
                    content=(
                        f"⚠️ Report rendered with error ({send_err}). Plain preview:\n\n"
                        f"```markdown\n{preview}\n```"
                    ),
                    author="assistant",
                ).send()
        else:
            logger.error("ui_pipeline_failed", error=result.get("error"))
            await cl.Message(
                content=f"⚠️ Daily research pipeline failed: {result.get('error', 'unknown error')}",
                author="assistant",
            ).send()
        return

    # Run the pipeline (sync call — wrapped in step for visibility)
    async with cl.Step(name="Agent Pipeline", type="run") as step:
        step.input = user_text[:200]
        try:
            result = process_message(
                message=user_text,
                session_id=session_id,
            )
        except Exception as e:
            result = {"status": "error", "error": str(e)}
        step.output = result.get("status", "unknown")

    status = result.get("status")
    result_type = result.get("type")

    # ── Tier 0: Chat ──────────────────────────────
    if status == "completed" and result_type == "chat":
        msg = render_chat_response(result)
        if msg:
            await msg.send()
        return

    # ── Human-in-the-loop: awaiting confirmation ──
    if status == "awaiting_confirmation" and result_type == "research_with_options":
        findings_msg = render_research_findings(result)
        await findings_msg.send()

        # Build action buttons
        proposed = result.get("proposed_actions", [])
        workflow_id = result.get("workflow_id", "")
        actions = build_action_buttons(proposed, workflow_id, callback=on_proposed_action)

        if actions:
            await cl.Message(
                content="**Bạn muốn làm gì tiếp theo?** Chọn một option 👇",
                author="assistant",
                actions=actions,
            ).send()
        return

    # ── Completed research (auto-delivered) ───────
    if status == "completed" and result_type == "research":
        findings_msg = render_research_findings(result)
        await findings_msg.send()

        docs = result.get("documents", {}) or {}
        if docs.get("documents_created") or docs.get("uploaded_files"):
            doc_msg = render_documents(result)
            await doc_msg.send()

            # Render any generated images
            for doc in docs.get("documents_created", []):
                fp = doc.get("file_path", "")
                if fp.lower().endswith((".png", ".jpg", ".jpeg", ".svg")):
                    img = render_image_if_exists(fp)
                    if img:
                        await cl.Message(content="", elements=[img]).send()
        return

    # ── Escalated ─────────────────────────────────
    if status == "escalated":
        await render_escalated(result).send()
        return

    # ── Error / failed ────────────────────────────
    if status in ("error", "failed"):
        await render_error(result).send()
        return

    # ── Fallback: raw JSON ────────────────────────
    await cl.Message(
        content=f"```json\n{json.dumps(result, indent=2, ensure_ascii=False)}\n```",
        author="assistant",
    ).send()
