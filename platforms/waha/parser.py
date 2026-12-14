import logging
from graph.schemas.incoming_message import IncomingMessage

logger = logging.getLogger(__name__)

IGNORED_MSG_TYPES = {"e2e_notification", "notification_template", "revoked", "reaction"}


def _is_ignored_chat(chat_id: str) -> bool:
    if not chat_id:
        return True
    return (
        "@g.us" in chat_id
        or "@newsletter" in chat_id
        or "@broadcast" in chat_id
    )


def _is_ad_referral(payload: dict) -> bool:
    raw = payload.get("_data", {}) or {}
    return bool(
        raw.get("ctwaContext")
        or raw.get("isAd")
        or (payload.get("referral") or {}).get("source_type") == "ad"
    )


def parse_waha_message(
    payload: dict,
    page_id,
    platform_id,
    platform_name: str = "WhatsApp",
) -> IncomingMessage | None:
    try:
        if not isinstance(payload, dict) or payload.get("fromMe"):
            return None

        sender_id = payload.get("from")
        if not sender_id or _is_ignored_chat(sender_id):
            return None

        raw_type = (payload.get("_data", {}) or {}).get("type", "")
        if raw_type in IGNORED_MSG_TYPES or _is_ad_referral(payload):
            return None

        has_media = payload.get("hasMedia", False)
        media = payload.get("media")
        msg_body = payload.get("body")

        if has_media or media:
            mimetype = (media or {}).get("mimetype", "")
            if "image/webp" in mimetype:
                msg_type = "sticker"
            elif "image/" in mimetype:
                msg_type = "image"
            elif "video/" in mimetype:
                msg_type = "video"
            elif "audio/" in mimetype or "ptt" in raw_type:
                msg_type = "voice"
            elif "application/pdf" in mimetype:
                msg_type = "document"
            else:
                msg_type = "file"

            return IncomingMessage(
                sender_id=sender_id,
                page_id=page_id,
                platform_id=platform_id,
                platform_name=platform_name,
                msg_type=msg_type,
                text=None,
            )

        if msg_body and str(msg_body).strip():
            return IncomingMessage(
                sender_id=sender_id,
                page_id=page_id,
                platform_id=platform_id,
                platform_name=platform_name,
                msg_type="text",
                text=str(msg_body),
            )

        return None

    except Exception:
        logger.exception(
            "Fatal error in parse_waha_message (payload keys: %s)",
            list(payload.keys()) if isinstance(payload, dict) else type(payload).__name__,
        )
        return None