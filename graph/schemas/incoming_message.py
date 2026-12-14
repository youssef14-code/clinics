# schemas/incoming_message.py
from dataclasses import dataclass
from typing import Optional


@dataclass
class IncomingMessage:
    sender_id: str
    page_id: str
    platform_id: int
    platform_name: str
    msg_type: str = "text"
    text: Optional[str] = None