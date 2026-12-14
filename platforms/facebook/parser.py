import logging
from graph.schemas.incoming_message import IncomingMessage

logger = logging.getLogger(__name__)


def parse_facebook_message(
    messaging,
    page_id,
    platform_id,
    platform_name: str = "Facebook",
) -> list[IncomingMessage]:
    try:
        if "delivery" in messaging or "read" in messaging:
            return []

        if "message" not in messaging:
            return []

        msg = messaging["message"]
        if msg.get("is_echo", False):
            return []

        sender_id = messaging.get("sender", {}).get("id")
        if not sender_id:
            return []

        text = msg.get("text", "")
        msg_sticker_id = msg.get("sticker_id")
        attachments = msg.get("attachments")

        # رسالة نصية صافية
        if text and not attachments and not msg_sticker_id:
            return [IncomingMessage(
                sender_id=sender_id,
                page_id=page_id,
                platform_id=platform_id,
                platform_name=platform_name,
                msg_type="text",
                text=text,
            )]

        # مرفقات أو ستيكر
        if attachments or msg_sticker_id:
            attachments_to_process = attachments or [{"type": "sticker", "payload": {"sticker_id": msg_sticker_id}}]
            for att in attachments_to_process:
                att_type = att.get("type", "media")
                payload = att.get("payload", {})
                is_sticker = (
                    bool(msg_sticker_id)
                    or att_type == "sticker"
                    or (isinstance(payload, dict) and bool(payload.get("sticker_id")))
                )
                if is_sticker:
                    return [IncomingMessage(
                        sender_id=sender_id,
                        page_id=page_id,
                        platform_id=platform_id,
                        platform_name=platform_name,
                        msg_type="text",
                        text=text if text else "👍",
                    )]

            # أي مرفق غير الستيكر (صورة / فويس / فيديو / ملف) -> يترد عليه بالرسالة الثابتة
            first_type = attachments_to_process[0].get("type", "media")
            return [IncomingMessage(
                sender_id=sender_id,
                page_id=page_id,
                platform_id=platform_id,
                platform_name=platform_name,
                msg_type=first_type,
                text=None,
            )]

        return []

    except Exception:
        logger.exception("Fatal error in parse_facebook_message")
        return []


def parse_facebook_comment(change: dict) -> dict | None:
    try:
        if change.get("field") != "feed":
            return None

        value = change.get("value", {})
        if value.get("item") != "comment" or value.get("verb") != "add":
            return None

        if value.get("parent_id") and value.get("parent_id") != value.get("post_id"):
            return None

        comment_id = value.get("comment_id")
        if not comment_id:
            return None

        post_id = value.get("post_id")
        page_id = post_id.split("_")[0] if post_id else None

        return {
            "comment_id": comment_id,
            "page_id": page_id,
        }
    except Exception:
        logger.exception("Fatal error in parse_facebook_comment")
        return None