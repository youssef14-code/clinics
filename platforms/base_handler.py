import logging
from graph.schemas.prepare_result import PrepareResult

logger = logging.getLogger(__name__)


class BaseHandler:
    """المنطق المشترك بين المنصات (فيسبوك، WAHA)."""

    platform_id = None

    def __init__(self, page):
        self.page = page
        self.page_id = page.page_id
        self.token = page.token

    def prepare(self, message) -> PrepareResult:
        """
        بتجهز الرسالة:
        - لو نص -> PrepareResult("agent_text", text)
        - لو أي حاجة تانية (صورة/فويس/ملف/فيديو) -> رد ثابت فوري
        """
        logger.debug(
            "[PREPARE] type=%s sender_id=%s has_text=%s",
            message.msg_type, message.sender_id, bool(message.text),
        )

        if message.msg_type == "text" and message.text and message.text.strip():
            return PrepareResult("agent_text", message.text.strip())

        logger.info("[PREPARE] Unsupported message type=%s -> immediate response", message.msg_type)
        return PrepareResult("immediate", self._unsupported_reply(message.msg_type))

    def _unsupported_reply(self, msg_type: str) -> str:
        if msg_type == "location":
            return "عذرًا، نقبل الرسائل النصية فقط حاليًا 📝\nمن فضلك اكتب استفسارك أو بيانات الحجز في رسالة نصية."
        return "عذرًا، نقبل الرسائل النصية فقط حاليًا 📝\nيرجى كتابة استفسارك أو طلب الحجز في رسالة نصية."

    # ── abstract interface ───────────────────────────────────────────────────

    def send(self, recipient_id: str, text: str):
        raise NotImplementedError

    def send_typing(self, recipient_id: str):
        raise NotImplementedError

    def parse_message(self, payload, page_id):
        raise NotImplementedError

    # ── comment-related interface (Facebook only) ────────────────────────────

    def reply_to_comment(self, comment_id: str, static_message: str):
        raise NotImplementedError

    def react_to_comment(self, comment_id: str):
        raise NotImplementedError

    def send_private_reply(self, page_id, token: str, comment_id: str, text: str):
        raise NotImplementedError

    def handle_comment(self, comment_id: str, page_id: str):
        raise NotImplementedError