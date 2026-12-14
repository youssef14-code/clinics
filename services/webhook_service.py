import logging

from models.models import db
from platforms.registry import get_handler
from platforms.facebook.handler import FacebookHandler
from platforms.facebook.parser import parse_facebook_comment
from services.page_service import PageService
from services.redis_queue import enqueue_message, get_redis_client

logger = logging.getLogger(__name__)


def get_platform_id_for_facebook() -> int:
    return FacebookHandler.platform_id


def get_platform_id_for_whatsapp() -> int:
    from platforms.waha.handler import WahaHandler
    return WahaHandler.platform_id


def dispatch_incoming_message(message, handler):
    """
    - immediate: يرد فورًا بالرسالة الثابتة (زي المرفقات غير النصية)
    - agent_text: يبعت typing ويحط الرسالة في Redis queue للـ debounce
    """
    result = handler.prepare(message)
    if not result:
        return

    if result.mode == "immediate":
        handler.send_typing(message.sender_id)
        if result.text:
            handler.send(message.sender_id, result.text)

    elif result.mode == "agent_text":
        handler.send_typing(message.sender_id)
        r = get_redis_client()
        enqueue_message(
            r,
            platform_id=handler.platform_id,
            page_id=handler.page_id,
            sender_id=message.sender_id,
            text=result.text,
            received_at=getattr(message, "received_at", None),
        )


# ── Facebook ─────────────────────────────────────────────────────────────────

def _process_facebook_entry(entry: dict, fb_platform_id: int):
    page_id = str(entry.get("id", "")).strip()
    if not page_id:
        return

    page = PageService(platform_id=fb_platform_id, page_id=page_id).get_page()
    if not page:
        logger.warning("[FB WEBHOOK] Unknown page_id=%s for platform_id=%s", page_id, fb_platform_id)
        return

    handler = get_handler(fb_platform_id, page)

    # 1. رسائل Messenger
    for messaging in entry.get("messaging", []):
        messages = handler.parse_message(messaging, page.page_id)
        for msg in messages:
            dispatch_incoming_message(msg, handler)

    # 2. كومنتات البوستات
    for change in entry.get("changes", []):
        comment_info = parse_facebook_comment(change)
        if comment_info and comment_info.get("comment_id"):
            comment_id = comment_info["comment_id"]
            target_page_id = comment_info.get("page_id") or page.page_id
            logger.debug("[FB WEBHOOK] Processing comment: %s", comment_id)
            handler.handle_comment(comment_id=comment_id, page_id=target_page_id)


def process_facebook_payload(payload: dict, app):
    with app.app_context():
        entries = payload.get("entry", [])
        try:
            fb_platform_id = get_platform_id_for_facebook()
            for entry in entries:
                try:
                    _process_facebook_entry(entry, fb_platform_id)
                except Exception:
                    entry_id = entry.get("id") if isinstance(entry, dict) else None
                    logger.exception("[FB WEBHOOK] Entry processing error page_id=%s", entry_id)
        except Exception:
            logger.exception("[FB WEBHOOK] Worker processing error")
        finally:
            db.session.remove()


# ── WhatsApp (WAHA) ──────────────────────────────────────────────────────────

def process_waha_payload(payload_data: dict, app):
    with app.app_context():
        try:
            event = payload_data.get("event")
            if event and event not in ("message", "message.any"):
                return

            inner_payload = payload_data.get("payload")
            if not inner_payload:
                return

            me_info = payload_data.get("me") or {}
            receiving_lid = me_info.get("lid") or me_info.get("id")
            if not receiving_lid:
                logger.warning("[WAHA WEBHOOK] Missing me.lid / me.id. Dropping message.")
                return

            whatsapp_platform_id = get_platform_id_for_whatsapp()
            receiving_lid_str = str(receiving_lid).strip()
            clean_lid = receiving_lid_str.split("@")[0]

            page = PageService(platform_id=whatsapp_platform_id, page_id=receiving_lid_str).get_page()
            if not page and clean_lid != receiving_lid_str:
                page = PageService(platform_id=whatsapp_platform_id, page_id=clean_lid).get_page()

            if not page:
                logger.warning(
                    "[WAHA WEBHOOK] Unknown receiving_lid=%s for platform=%s",
                    receiving_lid_str, whatsapp_platform_id,
                )
                return

            handler = get_handler(whatsapp_platform_id, page)
            msg = handler.parse_message(inner_payload, page.page_id)
            if msg:
                dispatch_incoming_message(msg, handler)

        except Exception:
            logger.exception("[WAHA WEBHOOK] Worker processing error")
        finally:
            db.session.remove()