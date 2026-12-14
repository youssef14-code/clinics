from typing import Literal, Optional
from pydantic import BaseModel, Field


class IntentOutput(BaseModel):
    intent: Literal["direct", "inquiry", "booking"] = Field(
        description=(
            "direct: pure greetings, thanks, farewells when NO booking or inquiry is in progress. "
            "inquiry: asking about doctors, clinics, services, prices, packages, or continuing after giving phone for an inquiry. "
            "booking: wants to book an appointment, or continuing an active booking flow (giving phone, full name, time, confirmation)."
        )
    )
    phone: Optional[str] = Field(
        default=None,
        description=(
            "Patient phone number in E.164 format (convert Egyptian 01012345678 to +201012345678) "
            "extracted from the user's message OR already recorded in the summary. Otherwise null."
        ),
    )


class NodeOutput(BaseModel):
    response: str = Field(description="Natural Egyptian Arabic reply to send to the patient.")
    summary: str = Field(
        description=(
            "Updated concise summary. MUST preserve patient phone (E.164), patient_id (if registered), "
            "patient_found (true/false), full_name, and current booking/inquiry state."
        )
    )