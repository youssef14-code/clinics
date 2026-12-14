"""
Mock of the Hospital System API (contract v0.2).
In-memory only: all data resets when the server restarts.

Run:   python mock_hospital_api.py          (port 5001)
Auth:  Authorization: Bearer dev-key        (override with MOCK_API_KEY)
"""
import os
import re
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, request

app = Flask(__name__)

API_KEY = os.getenv("MOCK_API_KEY", "dev-key")
PREFIX = "/api/v1"
PHONE_RE = re.compile(r"^\+[1-9]\d{7,14}$")  # E.164
SLOT_MINUTES = 30
WORK_START_H, WORK_END_H = 8, 14  # working hours in UTC
MAX_RANGE_DAYS = 7

# ----------------------------------------------------------------- seed data
CLINICS = [
    {"id": "C-1", "name": "Cardiology"},
    {"id": "C-2", "name": "Physiotherapy"},
]
DOCTORS = [
    {"id": "D-12", "name": "Dr. Sara Ali", "clinic_id": "C-1", "title": "Consultant", "languages": ["ar", "en"]},
    {"id": "D-13", "name": "Dr. Omar Hassan", "clinic_id": "C-1", "title": "Specialist", "languages": ["ar"]},
    {"id": "D-20", "name": "Dr. Mona Adel", "clinic_id": "C-2", "title": "Specialist", "languages": ["ar", "en"]},
]
SERVICES = [
    {"id": "S-1", "name": "Cardiology consultation", "type": "consultation", "price": 500, "currency": "EGP",
     "doctor_ids": ["D-12", "D-13"]},
    {"id": "S-2", "name": "Cardiology follow-up", "type": "followup", "price": 250, "currency": "EGP",
     "doctor_ids": ["D-12", "D-13"]},
    {"id": "S-3", "name": "Physiotherapy session", "type": "session", "price": 400, "currency": "EGP",
     "doctor_ids": ["D-20"]},
]
PACKAGES = [
    {"id": "PK-1", "name": "Physiotherapy 6 sessions", "sessions_count": 6, "price": 2400, "currency": "EGP",
     "valid_days": 90},
]
DOCTORS_BY_ID = {d["id"]: d for d in DOCTORS}
SERVICES_BY_ID = {s["id"]: s for s in SERVICES}

PATIENTS = {}  # id -> patient
BOOKINGS = {}  # id -> booking
IDEMPOTENCY = {}  # key -> response body
_counters = {"patient": 1000, "booking": 5000}


# ------------------------------------------------------------------- helpers
def err(code, message, http, details=None):
    return jsonify({"error": {"code": code, "message": message, "details": details or {}}}), http


def now_utc():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_dt(value):
    """Parse ISO 8601 and require an explicit offset (Z or +hh:mm)."""
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt.astimezone(timezone.utc) if dt.tzinfo else None


def normalize_phone(raw):
    if not raw:
        return None
    if raw.startswith(" "):  # a raw '+' in a query string is decoded as a space
        raw = "+" + raw
    phone = re.sub(r"[\s\-()]", "", raw)
    return phone if PHONE_RE.match(phone) else None


def new_id(kind):
    _counters[kind] += 1
    return f"{'P' if kind == 'patient' else 'B'}-{_counters[kind]}"


def slot_on_grid(dt):
    return WORK_START_H <= dt.hour < WORK_END_H and dt.minute % SLOT_MINUTES == 0 and dt.second == 0


def is_free(doctor_id, start):
    if start <= now_utc() or not slot_on_grid(start):
        return False
    key = iso(start)
    return not any(
        b["doctor_id"] == doctor_id and b["status"] != "cancelled" and b["start"] == key
        for b in BOOKINGS.values()
    )


def candidate_doctors(service, doctor_id=None):
    ids = service["doctor_ids"]
    return [d for d in ids if d == doctor_id] if doctor_id else list(ids)


def validate_service_and_doctor(service_id, doctor_id):
    """Returns (service, error_response). error_response is None when valid."""
    service = SERVICES_BY_ID.get(service_id)
    if not service:
        return None, err("SERVICE_NOT_FOUND", f"Unknown service_id {service_id}", 404)
    if doctor_id:
        if doctor_id not in DOCTORS_BY_ID:
            return None, err("DOCTOR_NOT_FOUND", f"Unknown doctor_id {doctor_id}", 404)
        if doctor_id not in service["doctor_ids"]:
            return None, err("DOCTOR_DOES_NOT_OFFER_SERVICE", "This doctor does not offer this service", 422)
    return service, None


def end_of(start):
    return start + timedelta(minutes=SLOT_MINUTES)


def public_booking(b):
    return {k: v for k, v in b.items()}


# ---------------------------------------------------------------------- auth
@app.before_request
def check_auth():
    if request.path == "/health":
        return None
    if request.headers.get("Authorization") != f"Bearer {API_KEY}":
        return err("UNAUTHORIZED", "Missing or invalid API key", 401)
    return None


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


# ------------------------------------------------------------------ patients
@app.get(f"{PREFIX}/patients")
def lookup_patient():
    phone = normalize_phone(request.args.get("phone", ""))
    if not phone:
        return err("INVALID_PHONE", "phone must be in E.164 format, e.g. +201012345678", 400)
    for p in PATIENTS.values():
        if p["phone"] == phone:
            return jsonify({"found": True, "patient": p})
    return jsonify({"found": False})


@app.post(f"{PREFIX}/patients")
def register_patient():
    data = request.get_json(silent=True) or {}
    name = (data.get("full_name") or "").strip()
    phone = normalize_phone(data.get("phone", ""))
    if not name:
        return err("INVALID_INPUT", "full_name is required", 400)
    if not phone:
        return err("INVALID_PHONE", "phone must be in E.164 format, e.g. +201012345678", 400)
    for p in PATIENTS.values():
        if p["phone"] == phone:
            return err("PATIENT_EXISTS", "A patient with this phone already exists", 409, {"patient": p})
    patient = {"id": new_id("patient"), "full_name": name, "phone": phone}
    PATIENTS[patient["id"]] = patient
    return jsonify({"patient": patient}), 201


@app.get(f"{PREFIX}/patients/<patient_id>/bookings")
def patient_bookings(patient_id):
    if patient_id not in PATIENTS:
        return err("PATIENT_NOT_FOUND", "Unknown patient", 404)
    status = request.args.get("status", "all")
    if status not in ("upcoming", "past", "all"):
        return err("INVALID_INPUT", "status must be upcoming, past or all", 400)
    now = now_utc()
    out = []
    for b in BOOKINGS.values():
        if b["patient_id"] != patient_id:
            continue
        start = parse_dt(b["start"])
        if status == "upcoming" and not (start > now and b["status"] in ("pending", "confirmed")):
            continue
        if status == "past" and start > now:
            continue
        out.append({
            "id": b["id"],
            "type": SERVICES_BY_ID[b["service_id"]]["type"],
            "doctor": {"id": b["doctor_id"], "name": DOCTORS_BY_ID[b["doctor_id"]]["name"]},
            "service": {"id": b["service_id"], "name": SERVICES_BY_ID[b["service_id"]]["name"]},
            "start": b["start"],
            "status": b["status"],
        })
    out.sort(key=lambda x: x["start"])
    return jsonify({"bookings": out})


# ------------------------------------------------------------------- catalog
@app.get(f"{PREFIX}/catalog")
def catalog():
    return jsonify({
        "updated_at": iso(now_utc()),
        "clinics": CLINICS,
        "doctors": DOCTORS,
        "services": SERVICES,
        "packages": PACKAGES,
    })


# -------------------------------------------------------------- availability
@app.get(f"{PREFIX}/availability/check")
def availability_check():
    service_id = request.args.get("service_id")
    doctor_id = request.args.get("doctor_id")
    start = parse_dt(request.args.get("start", ""))
    if not service_id or not start:
        return err("INVALID_INPUT", "service_id and start (ISO 8601 with offset) are required", 400)
    service, error = validate_service_and_doctor(service_id, doctor_id)
    if error:
        return error
    for d_id in candidate_doctors(service, doctor_id):
        if is_free(d_id, start):
            return jsonify({"available": True, "doctor_id": d_id, "start": iso(start), "end": iso(end_of(start))})
    return jsonify({"available": False})


@app.get(f"{PREFIX}/services/<service_id>/slots")
def service_slots(service_id):
    doctor_id = request.args.get("doctor_id")
    service, error = validate_service_and_doctor(service_id, doctor_id)
    if error:
        return error
    try:
        today = now_utc().date()
        date_from = datetime.strptime(request.args.get("date_from", today.isoformat()), "%Y-%m-%d").date()
        date_to = datetime.strptime(request.args.get("date_to", date_from.isoformat()), "%Y-%m-%d").date()
    except ValueError:
        return err("INVALID_INPUT", "dates must be YYYY-MM-DD", 400)
    if date_to < date_from:
        return err("INVALID_INPUT", "date_to must be on or after date_from", 400)
    if (date_to - date_from).days + 1 > MAX_RANGE_DAYS:
        return err("INVALID_INPUT", f"range cannot exceed {MAX_RANGE_DAYS} days", 400)

    slots = []
    day = date_from
    while day <= date_to:
        for hour in range(WORK_START_H, WORK_END_H):
            for minute in range(0, 60, SLOT_MINUTES):
                start = datetime(day.year, day.month, day.day, hour, minute, tzinfo=timezone.utc)
                for d_id in candidate_doctors(service, doctor_id):
                    if is_free(d_id, start):
                        slots.append({"doctor_id": d_id, "start": iso(start), "end": iso(end_of(start))})
        day += timedelta(days=1)
    slots.sort(key=lambda s: (s["start"], s["doctor_id"]))
    return jsonify({"service_id": service_id, "slots": slots})


# ------------------------------------------------------------------ bookings
@app.post(f"{PREFIX}/bookings")
def create_booking():
    idem_key = request.headers.get("Idempotency-Key")
    if idem_key and idem_key in IDEMPOTENCY:
        return jsonify(IDEMPOTENCY[idem_key]), 201

    data = request.get_json(silent=True) or {}
    patient_id, service_id = data.get("patient_id"), data.get("service_id")
    doctor_id = data.get("doctor_id")  # optional: system picks a doctor when null
    start = parse_dt(data.get("start", ""))
    if not patient_id or not service_id or not start:
        return err("INVALID_INPUT", "patient_id, service_id and start are required", 400)
    if patient_id not in PATIENTS:
        return err("PATIENT_NOT_FOUND", "Unknown patient", 404)
    service, error = validate_service_and_doctor(service_id, doctor_id)
    if error:
        return error

    chosen = next((d for d in candidate_doctors(service, doctor_id) if is_free(d, start)), None)
    if not chosen:
        return err("SLOT_TAKEN", "The selected slot is no longer available", 409)

    booking = {
        "id": new_id("booking"),
        "status": "confirmed",
        "patient_id": patient_id,
        "doctor_id": chosen,
        "doctor_name": DOCTORS_BY_ID[chosen]["name"],
        "service_id": service_id,
        "start": iso(start),
        "end": iso(end_of(start)),
        "price": service["price"],
        "currency": service["currency"],
    }
    BOOKINGS[booking["id"]] = booking
    body = {"booking": public_booking(booking)}
    if idem_key:
        IDEMPOTENCY[idem_key] = body
    return jsonify(body), 201


# ---------------------------------------------------------------------- seed
def seed():
    p = {"id": new_id("patient"), "full_name": "Ahmed Mohamed", "phone": "+201012345678"}
    PATIENTS[p["id"]] = p
    now = now_utc()
    for days, doctor_id, service_id, status in ((-7, "D-12", "S-1", "completed"), (3, "D-12", "S-2", "confirmed")):
        start = (now + timedelta(days=days)).replace(hour=9, minute=0, second=0, microsecond=0)
        b = {
            "id": new_id("booking"), "status": status, "patient_id": p["id"], "doctor_id": doctor_id,
            "doctor_name": DOCTORS_BY_ID[doctor_id]["name"], "service_id": service_id,
            "start": iso(start), "end": iso(end_of(start)),
            "price": SERVICES_BY_ID[service_id]["price"], "currency": "EGP",
        }
        BOOKINGS[b["id"]] = b


seed()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5001")), debug=False)