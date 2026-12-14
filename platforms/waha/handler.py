import logging
import os
from platforms.base_handler import BaseHandler
from platforms.http_client import safe_post
from platforms.waha.instance_resolver import resolve_base_url

logger = logging.getLogger(__name__)


class WahaHandler(BaseHandler):
    platform_id = 2

    def __init__(self, page):
        super().__init__(page)
        self.base_url = resolve_base_url(getattr(page, "page_id", None))
        self.session = "default"
        self.headers = {
            "Content-Type": "application/json",
            "X-Api-Key": os.environ.get("WAHA_API_KEY", ""),
        }

    @property
    def platform_name(self) -> str:
        try:
            return self.page.platform.name
        except AttributeError:
            return "WhatsApp"

    def _post(self, endpoint: str, payload: dict, log_error: bool = True):
        return safe_post(
            f"{self.base_url}{endpoint}",
            label="WAHA",
            page_id=self.page_id,
            recipient_id=payload.get("chatId"),
            log_error=log_error,
            json=payload,
            headers=self.headers,
        )

    def send(self, recipient_id: str, text: str):
        if not text or not text.strip():
            return None
        logger.debug("[WAHA SEND] to=%s", recipient_id)
        return self._post("/api/sendText", {
            "session": self.session,
            "chatId": recipient_id,
            "text": str(text),
        })

    def send_typing(self, recipient_id: str):
        logger.debug("[WAHA TYPING] to=%s", recipient_id)
        return self._post(
            "/api/startTyping",
            {"session": self.session, "chatId": recipient_id},
            log_error=False,
        )

    def parse_message(self, payload, page_id):
        from platforms.waha.parser import parse_waha_message
        return parse_waha_message(
            payload,
            page_id,
            platform_id=self.platform_id,
            platform_name=self.platform_name,
        )