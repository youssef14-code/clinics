"""
Smoke tests for the mock Hospital API (contract v0.2).
Run the server first:  python mock_hospital_api.py
Then:                  python test_mock_api.py
Point it at the real system later with: BASE_URL=https://staging.../api/v1 API_KEY=... python test_mock_api.py
"""
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import requests

BASE = os.getenv("BASE_URL", "http://127.0.0.1:5001/api/v1")
H = {"Authorization": f"Bearer {os.getenv('API_KEY', 'dev-key')}"}

passed, failed = 0, 0


def check(name, condition, info=""):
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS  {name}")
    else:
        failed += 1
        print(f"FAIL  {name}  {info}")


def get(path, **params):
    return requests.get(BASE + path, headers=H, params=params, timeout=10)


def post(path, body, headers=None):
    return requests.post(BASE + path, headers={**H, **(headers or {})}, json=body, timeout=10)


def at(days, hour, minute=0):
    d = datetime.now(timezone.utc) + timedelta(days=days)
    return d.replace(hour=hour, minute=minute, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- auth
r = requests.get(BASE + "/catalog", timeout=10)
check("auth: missing key -> 401", r.status_code == 401, r.text)

# ------------------------------------------------------------ patients
r = get("/patients", phone="+201012345678")
check("lookup: existing patient found", r.status_code == 200 and r.json()["found"] is True, r.text)

r = requests.get(BASE + "/patients?phone=+201012345678", headers=H, timeout=10)  # '+' not URL-encoded
check("lookup: unencoded '+' still works", r.status_code == 200 and r.json()["found"] is True, r.text)

r = get("/patients", phone="+971501111111")
check("lookup: unknown phone -> found:false", r.status_code == 200 and r.json() == {"found": False}, r.text)

r = get("/patients", phone="0101234")
check("lookup: invalid phone -> 400", r.status_code == 400, r.text)

r = post("/patients", {"full_name": "Khaled Saeed", "phone": "+966501234567"})
check("register: non-Egyptian number -> 201", r.status_code == 201 and r.json()["patient"]["id"], r.text)
new_patient = r.json().get("patient", {})

r = post("/patients", {"full_name": "Someone Else", "phone": "+966501234567"})
check("register: duplicate phone -> 409 with existing patient",
      r.status_code == 409 and r.json()["error"]["details"]["patient"]["id"] == new_patient.get("id"), r.text)

r = post("/patients", {"phone": "+966509999999"})
check("register: missing name -> 400", r.status_code == 400, r.text)

r = get("/patients", phone="+966501234567")
check("lookup: newly registered patient found", r.json().get("found") is True, r.text)

# ------------------------------------------------------------- catalog
r = get("/catalog")
c = r.json()
check("catalog: has clinics/doctors/services/packages",
      r.status_code == 200 and all(c.get(k) for k in ("clinics", "doctors", "services", "packages")), r.text)

# -------------------------------------------------------- availability
t1 = at(1, 10)
r = get("/availability/check", service_id="S-1", start=t1)
j = r.json()
check("check: free slot, no doctor given -> available + doctor_id",
      r.status_code == 200 and j.get("available") is True and j.get("doctor_id"), r.text)

r = get("/availability/check", service_id="S-1", start=at(1, 20))
check("check: outside working hours -> available:false", r.json() == {"available": False}, r.text)

r = get("/availability/check", service_id="S-1", start=at(-1, 10))
check("check: past time -> available:false", r.json() == {"available": False}, r.text)

r = get("/availability/check", service_id="S-1", doctor_id="D-20", start=t1)
check("check: doctor does not offer service -> 422", r.status_code == 422, r.text)

r = get("/availability/check", service_id="S-999", start=t1)
check("check: unknown service -> 404", r.status_code == 404, r.text)

r = get("/availability/check", service_id="S-1", start="tomorrow at 10")
check("check: bad datetime -> 400", r.status_code == 400, r.text)

r = get("/services/S-1/slots", date_from=at(1, 0)[:10], date_to=at(2, 0)[:10])
s = r.json().get("slots", [])
check("slots: returns sorted, non-empty list", r.status_code == 200 and len(s) > 0 and s == sorted(s, key=lambda x: (x["start"], x["doctor_id"])), r.text)

r = get("/services/S-1/slots", date_from=at(1, 0)[:10], date_to=at(10, 0)[:10])
check("slots: range > 7 days -> 400", r.status_code == 400, r.text)

# ------------------------------------------------------------- booking
pid = new_patient["id"]
b1 = post("/bookings", {"patient_id": pid, "service_id": "S-1", "start": t1, "source": "messenger"},
          {"Idempotency-Key": str(uuid.uuid4())})
check("book: no doctor_id -> 201 with assigned doctor",
      b1.status_code == 201 and b1.json()["booking"]["doctor_id"], b1.text)

b2 = post("/bookings", {"patient_id": pid, "service_id": "S-1", "start": t1})
check("book: same time again -> goes to the other doctor",
      b2.status_code == 201 and b2.json()["booking"]["doctor_id"] != b1.json()["booking"]["doctor_id"], b2.text)

b3 = post("/bookings", {"patient_id": pid, "service_id": "S-1", "start": t1})
check("book: all doctors busy -> 409 SLOT_TAKEN",
      b3.status_code == 409 and b3.json()["error"]["code"] == "SLOT_TAKEN", b3.text)

r = get("/availability/check", service_id="S-1", start=t1)
check("check: now unavailable -> available:false", r.json() == {"available": False}, r.text)

r = get("/services/S-1/slots", date_from=t1[:10])
check("slots: taken time no longer offered", all(x["start"] != t1 for x in r.json()["slots"]), r.text)

key = str(uuid.uuid4())
t2 = at(1, 11)
i1 = post("/bookings", {"patient_id": pid, "service_id": "S-3", "start": t2}, {"Idempotency-Key": key})
i2 = post("/bookings", {"patient_id": pid, "service_id": "S-3", "start": t2}, {"Idempotency-Key": key})
check("idempotency: same key -> same booking, no duplicate",
      i1.status_code == 201 and i2.status_code == 201 and i1.json()["booking"]["id"] == i2.json()["booking"]["id"], i2.text)

r = post("/bookings", {"patient_id": "P-0000", "service_id": "S-1", "start": at(1, 12)})
check("book: unknown patient -> 404", r.status_code == 404, r.text)

r = post("/bookings", {"patient_id": pid, "service_id": "S-1", "doctor_id": "D-13", "start": at(1, 12)})
check("book: explicit doctor honored",
      r.status_code == 201 and r.json()["booking"]["doctor_id"] == "D-13", r.text)

r = get(f"/patients/{pid}/bookings", status="upcoming")
check("history: upcoming includes new bookings", r.status_code == 200 and len(r.json()["bookings"]) >= 4, r.text)

r = get("/patients/P-1001/bookings", status="past")
check("history: seeded patient has a past booking", r.status_code == 200 and len(r.json()["bookings"]) >= 1, r.text)

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)