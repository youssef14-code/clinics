import logging
from langchain_core.messages import HumanMessage, SystemMessage
from llm.llm import get_gemini
from services.hospital_api_client import HospitalAPIClient, HospitalAPIError, InvalidInputError
from graph.prompts.intent_prompt import INTENT_PROMPT
from graph.schemas.outputs import IntentOutput
from graph.nodes.helpers import extract_usage, format_history, normalize_e164

logger = logging.getLogger(__name__)
api_client = HospitalAPIClient()


def intent_node(state: dict) -> dict:
    llm = get_gemini().with_structured_output(IntentOutput, include_raw=True)

    system_msg = INTENT_PROMPT.format(
        summary=state.get("summary") or "None",
        history=format_history(state.get("chat_history") or []),
    )

    result = llm.invoke([
        SystemMessage(content=system_msg),
        HumanMessage(content=state["user_message"]),
    ])

    parsed: IntentOutput = result["parsed"]
    raw_phone = parsed.phone
    phone = normalize_e164(parsed.phone) if parsed.phone else normalize_e164(state.get("user_message"))

    patient_checked = False
    patient_found = False
    first_visit = True
    patient = None
    patient_bookings = []
    patient_packages = []
    phone_error = None

    if phone:
        try:
            lookup = api_client.lookup_patient(phone)
            patient_checked = True
            patient_found = bool(lookup.get("found"))
            patient = lookup.get("patient")

            if patient_found and patient and patient.get("id"):
                patient_bookings = api_client.get_patient_appointments(patient["id"])
                patient_packages = api_client.get_patient_packages(patient["id"])
                has_attended = any(b.get("status") == "ATTENDED" for b in patient_bookings)
                first_visit = not has_attended
            elif patient_found:
                first_visit = bool(lookup.get("firstVisit", True))
        except InvalidInputError as e:
            phone_error = e.message
        except HospitalAPIError:
            logger.exception("[intent_node] lookup_patient failed for phone")
    elif raw_phone:
        phone_error = f"Invalid or non-Egyptian phone: {raw_phone}"

    return {
        "intent": parsed.intent,
        "phone": phone,
        "patient_checked": patient_checked,
        "patient_found": patient_found,
        "first_visit": first_visit,
        "patient": patient,
        "patient_bookings": patient_bookings,
        "patient_packages": patient_packages,
        "phone_error": phone_error,
        "intent_usage": extract_usage(result.get("raw")),
    }