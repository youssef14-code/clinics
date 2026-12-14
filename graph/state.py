from typing import Optional, TypedDict


class AgentState(TypedDict, total=False):
    user_message: str
    chat_history: list[dict]
    summary: str
    catalog: dict

    phone: Optional[str]
    patient_checked: bool
    patient_found: bool
    first_visit: bool
    patient: Optional[dict]
    patient_bookings: list[dict]
    patient_packages: list[dict]
    phone_error: Optional[str]

    intent: Optional[str]
    response: str

    intent_usage: dict
    direct_usage: dict
    inquiry_usage: dict
    booking_usage: dict