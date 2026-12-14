import json
from typing import Optional
from langchain_core.tools import tool
from services.hospital_api_client import HospitalAPIClient, HospitalAPIError

api_client = HospitalAPIClient()


@tool
def lookup_patient(phone: str) -> str:
    """Look up a patient by Egyptian mobile number (+201XXXXXXXXX or 01XXXXXXXXX) and return appointments & packages if registered."""
    try:
        res = api_client.lookup_patient(phone)
        if res.get("found") and res.get("patient") and res["patient"].get("id"):
            pid = res["patient"]["id"]
            res["appointments"] = api_client.get_patient_appointments(pid)
            res["packages"] = api_client.get_patient_packages(pid)
        return json.dumps(res, ensure_ascii=False)
    except HospitalAPIError as e:
        return json.dumps({"error": e.code, "message": e.message}, ensure_ascii=False)


@tool
def get_available_slots(doctor_id: str, service_id: str, date: str) -> str:
    """
    Get all free slots for ONE doctor and ONE service on ONE local Cairo date (YYYY-MM-DD, today to today+30).
    doctor_id is REQUIRED. Returns list of {startAt, endAt} in Cairo time (+02:00).
    """
    try:
        slots = api_client.get_available_slots(doctor_id=doctor_id, service_id=service_id, date=date)
        return json.dumps({"doctorId": doctor_id, "serviceId": service_id, "date": date, "slots": slots}, ensure_ascii=False)
    except HospitalAPIError as e:
        return json.dumps({"error": e.code, "message": e.message}, ensure_ascii=False)


@tool
def create_appointment(
    name: str,
    phone: str,
    doctor_id: str,
    service_id: str,
    start_at: str,
    package_id: Optional[str] = None,
) -> str:
    """
    Create a PENDING public booking (clinic staff will contact the patient to confirm).
    Requires name, phone (Egyptian mobile), doctor_id, service_id, start_at (ISO 8601 from slots).
    package_id is optional.
    """
    try:
        booking = api_client.create_appointment(
            name=name,
            phone=phone,
            doctor_id=doctor_id,
            service_id=service_id,
            start_at=start_at,
            package_id=package_id,
        )
        return json.dumps({"appointment": booking}, ensure_ascii=False)
    except HospitalAPIError as e:
        return json.dumps({"error": e.code, "message": e.message, "details": e.details}, ensure_ascii=False)


BOOKING_TOOLS = [
    lookup_patient,
    get_available_slots,
    create_appointment,
]
TOOLS_BY_NAME = {t.name: t for t in BOOKING_TOOLS}