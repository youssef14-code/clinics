from dataclasses import dataclass
from typing import Optional


@dataclass
class AgentResponse:
    response: str
    intent: Optional[str]
    summary: Optional[str]
    usage: dict

    @staticmethod
    def from_result(result: dict) -> "AgentResponse":
        usage = {
            "intent": result.get("intent_usage") or {},
            "booking": result.get("booking_usage") or {},
            "direct": result.get("direct_usage") or {},
            "inquiry": result.get("inquiry_usage") or {},
        }

        return AgentResponse(
            response=result.get("response") or "",
            intent=result.get("intent"),
            summary=result.get("summary"),
            usage=usage,
        )

    def to_dict(self) -> dict:
        return {
            "response": self.response,
            "intent": self.intent,
            "summary": self.summary,
            "usage": self.usage,
        }