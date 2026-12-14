import logging
from datetime import datetime, timezone
from sqlalchemy.exc import IntegrityError
from models.models import db, Client

logger = logging.getLogger(__name__)


class ClientService:
    def __init__(self, platform_id=None, page_id=None, sender_id=None, client=None):
        self.platform_id = platform_id
        self.page_id = str(page_id) if page_id is not None else None
        self.sender_id = str(sender_id) if sender_id is not None else None
        self._client = client

    @property
    def client(self):
        if self._client is None and self.platform_id is not None and self.page_id and self.sender_id:
            self._client = self.get_client()
        return self._client

    def get_client(self, platform_id=None, page_id=None, sender_id=None):
        platform_id = platform_id if platform_id is not None else self.platform_id
        page_id = str(page_id) if page_id is not None else self.page_id
        sender_id = str(sender_id) if sender_id is not None else self.sender_id

        if platform_id is None or not page_id or not sender_id:
            return None

        matches_instance = (
            platform_id == self.platform_id
            and page_id == self.page_id
            and sender_id == self.sender_id
        )

        if self._client and matches_instance:
            return self._client

        client = Client.query.filter_by(
            platform_id=platform_id,
            page_id=page_id,
            sender_id=sender_id
        ).first()

        if client and matches_instance:
            self._client = client
        return client

    def get_or_create_client(self, platform_id=None, page_id=None, sender_id=None):
        platform_id = platform_id if platform_id is not None else self.platform_id
        page_id = str(page_id) if page_id is not None else self.page_id
        sender_id = str(sender_id) if sender_id is not None else self.sender_id

        if platform_id is None or not page_id or not sender_id:
            raise ValueError("platform_id, page_id, and sender_id are required")

        client = self.get_client(platform_id, page_id, sender_id)
        if client:
            return client

        client = Client(
            sender_id=sender_id,
            page_id=page_id,
            platform_id=platform_id,
            summary="",
            last_bot_reply="",
            chat_history=[]
        )

        try:
            db.session.add(client)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            existing_client = self.get_client(platform_id, page_id, sender_id)
            if existing_client:
                return existing_client
            raise
        except Exception:
            db.session.rollback()
            logger.exception("[ClientService.get_or_create_client] failed")
            raise

        if platform_id == self.platform_id and page_id == self.page_id and sender_id == self.sender_id:
            self._client = client
        return client

    def save_chat_exchange(
        self,
        user_message,
        bot_reply,
        summary=None,
        max_history=6,
        platform_id=None,
        page_id=None,
        sender_id=None,
    ):
        platform_id = platform_id if platform_id is not None else self.platform_id
        page_id = str(page_id) if page_id is not None else self.page_id
        sender_id = str(sender_id) if sender_id is not None else self.sender_id

        client = self.get_or_create_client(platform_id, page_id, sender_id)

        history = list(client.chat_history or [])
        history.append({
            "user": user_message,
            "bot": bot_reply,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        client.chat_history = history[-max_history:]
        client.last_bot_reply = bot_reply

        if summary is not None:
            client.summary = summary

        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            logger.exception("[ClientService.save_chat_exchange] failed")
            raise

        return client

    def get_chat_history(
        self,
        limit=6,
        platform_id=None,
        page_id=None,
        sender_id=None
    ):
        platform_id = platform_id if platform_id is not None else self.platform_id
        page_id = str(page_id) if page_id is not None else self.page_id
        sender_id = str(sender_id) if sender_id is not None else self.sender_id

        client = self.get_client(platform_id, page_id, sender_id)
        if not client:
            return []

        history = list(client.chat_history or [])
        history = sorted(
            history,
            key=lambda item: item.get("timestamp", "")
        )
        return history[-limit:]

    @staticmethod
    def get_total_clients_count() -> int:
        try:
            return Client.query.count()
        except Exception:
            logger.exception("[ClientService.get_total_clients_count] failed")
            return 0