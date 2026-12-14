import json
import re
from typing import Optional


def normalize_e164(raw: Optional[str]) -> Optional[str]:
    """Normalize Egyptian mobile numbers (010/011/012/015) to +201XXXXXXXXX."""
    if not raw:
        return None
    cleaned = re.sub(r"[\s\-()]", "", str(raw).strip())
    arabic_digits = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
    cleaned = cleaned.translate(arabic_digits)

    if re.fullmatch(r"01[0125]\d{8}", cleaned):
        return "+20" + cleaned[1:]
    if re.fullmatch(r"00201[0125]\d{8}", cleaned):
        return "+" + cleaned[2:]
    if re.fullmatch(r"\+201[0125]\d{8}", cleaned):
        return cleaned
    return None


def format_history(chat_history: list[dict]) -> str:
    if not chat_history:
        return "No previous messages."
    lines = []
    for item in chat_history:
        if item.get("user"):
            lines.append(f"Patient: {item['user']}")
        if item.get("bot"):
            lines.append(f"Bot: {item['bot']}")
    return "\n".join(lines)


def format_catalog(catalog: dict) -> str:
    if not catalog:
        return "Catalog unavailable."
    return json.dumps(
        {
            "doctors": catalog.get("doctors", []),
            "services": catalog.get("services", []),
            "packages": catalog.get("packages", []),
        },
        ensure_ascii=False,
        indent=2,
    )


def format_patient_context(state: dict) -> str:
    if state.get("phone_error"):
        return (
            f"Patient Status: INVALID PHONE PROVIDED ({state['phone_error']}). "
            "Note: Only Egyptian mobile numbers (010, 011, 012, 015) are accepted. "
            "Politely ask the patient to enter a valid Egyptian mobile number."
        )

    if not state.get("patient_checked"):
        return (
            "Patient Status: NOT IDENTIFIED YET (no phone number checked yet).\n"
            "CRITICAL RULE: Ask for the patient's Egyptian mobile number first before showing follow-ups or booking. "
            "Remember what they asked for in the summary."
        )

    if state.get("patient_found"):
        patient = state.get("patient") or {}
        bookings = state.get("patient_bookings") or []
        packages = state.get("patient_packages") or []
        first_visit = state.get("first_visit", False)
        followup_note = (
            "FIRST VISIT (never attended before): Can ONLY book services with `isExamination: true`. "
            "Follow-up (متابعة) and non-examination services are NOT allowed."
            if first_visit
            else "RETURNING PATIENT (has attended before): Can book Examination, Follow-up (متابعة), Sessions, or Packages."
        )
        return (
            f"Patient Status: REGISTERED PATIENT. {followup_note}\n"
            f"Patient Info: {json.dumps(patient, ensure_ascii=False)}\n"
            f"Patient Appointments: {json.dumps(bookings, ensure_ascii=False)}\n"
            f"Patient Packages: {json.dumps(packages, ensure_ascii=False)}"
        )

    return (
        f"Patient Status: NEW UNREGISTERED PATIENT / FIRST VISIT (phone: {state.get('phone')}).\n"
        "CRITICAL RULE: Never attended before. Can ONLY inquire about or book services where `isExamination: true`. "
        "NEVER mention, offer, or allow follow-up (متابعة). "
        "Before calling create_appointment, collect their full `name` (2-120 chars)."
    )


def extract_usage(raw_msg) -> dict:
    if not raw_msg:
        return {}
    meta = getattr(raw_msg, "usage_metadata", None) or {}
    if not meta:
        return {}
    return {
        "input_tokens": meta.get("input_tokens", 0),
        "output_tokens": meta.get("output_tokens", 0),
        "total_tokens": meta.get("total_tokens", 0),
    }


def add_usage(total: dict, step: dict) -> dict:
    if not step:
        return total
    return {
        "input_tokens": total.get("input_tokens", 0) + step.get("input_tokens", 0),
        "output_tokens": total.get("output_tokens", 0) + step.get("output_tokens", 0),
        "total_tokens": total.get("total_tokens", 0) + step.get("total_tokens", 0),
    }


def extract_text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for block in content:
            if isinstance(block, dict) and block.get("text"):
                parts.append(block["text"])
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(parts)
    return str(content or "")