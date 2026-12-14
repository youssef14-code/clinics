import logging
import os
import re
import threading
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------ Exceptions
class HospitalAPIError(Exception):
    def __init__(self, code, message, status_code=None, details=None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details


class HospitalConnectionError(HospitalAPIError):
    pass


class UnauthorizedError(HospitalAPIError):
    pass


class ForbiddenError(HospitalAPIError):
    pass


class InvalidInputError(HospitalAPIError):
    pass


class NotFoundError(HospitalAPIError):
    pass


class RateLimitError(HospitalAPIError):
    pass


class PatientPhoneTakenError(HospitalAPIError):
    @property
    def patient_id(self):
        if isinstance(self.details, dict):
            return self.details.get("patientId")
        return None


class SlotUnavailableError(HospitalAPIError):
    pass


class PatientOverlapError(HospitalAPIError):
    pass


class ServiceNotOfferedError(HospitalAPIError):
    pass


class DateOutOfRangeError(HospitalAPIError):
    pass


class OutsideScheduleError(HospitalAPIError):
    pass


class FirstVisitExaminationOnlyError(HospitalAPIError):
    pass


class BookingLimitReachedError(HospitalAPIError):
    pass


class PackageNotOfferedError(HospitalAPIError):
    pass


ERROR_CODE_MAP = {
    "PATIENT_PHONE_TAKEN": PatientPhoneTakenError,
    "SLOT_UNAVAILABLE": SlotUnavailableError,
    "PATIENT_OVERLAP": PatientOverlapError,
    "SERVICE_NOT_OFFERED": ServiceNotOfferedError,
    "DATE_OUT_OF_RANGE": DateOutOfRangeError,
    "OUTSIDE_SCHEDULE": OutsideScheduleError,
    "FIRST_VISIT_EXAMINATION_ONLY": FirstVisitExaminationOnlyError,
    "BOOKING_LIMIT_REACHED": BookingLimitReachedError,
    "PACKAGE_NOT_OFFERED": PackageNotOfferedError,
}


# ---------------------------------------------------------------------- Client
class HospitalAPIClient:
    def __init__(
        self,
        base_url=None,
        email=None,
        password=None,
        timeout=15,
        catalog_ttl=300,
    ):
        self.base_url = (
            base_url or os.getenv("HOSPITAL_API_URL", "https://rehabeg.clinic/api/v1")
        ).rstrip("/")
        self.email = (email if email is not None else os.getenv("HOSPITAL_EMAIL", "")).strip()
        self.password = (password if password is not None else os.getenv("HOSPITAL_PASSWORD", "")).strip()
        self.timeout = timeout
        self.catalog_ttl = catalog_ttl

        self._catalog_cache = None
        self._catalog_cached_at = 0.0
        self._logged_in = False
        self._auth_lock = threading.Lock()

        self.session = requests.Session()
        self.session.headers.update({"Accept": "application/json"})

        retry = Retry(
            total=2,
            backoff_factor=0.3,
            status_forcelist=[502, 503, 504],
            allowed_methods=["GET"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

    @property
    def has_staff_credentials(self) -> bool:
        return bool(self.email and self.password)

    def _apply_token(self, resp: requests.Response):
        token = resp.cookies.get("access_token") or self.session.cookies.get("access_token")
        if not token:
            set_cookie = resp.headers.get("Set-Cookie", "")
            match = re.search(r"access_token=([^;\s]+)", set_cookie)
            if match:
                token = match.group(1)

        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"
        else:
            logger.warning(
                "[HospitalAPIClient] No access_token in cookies=%s",
                list(resp.cookies.keys()),
            )

    def _login(self):
        if not self.has_staff_credentials:
            raise UnauthorizedError("NO_CREDENTIALS", "HOSPITAL_EMAIL and HOSPITAL_PASSWORD are not set", 401)
        self.session.headers.pop("Authorization", None)
        resp = self.session.post(
            f"{self.base_url}/auth/login",
            json={"email": self.email, "password": self.password},
            timeout=self.timeout,
        )
        if not resp.ok:
            raise self._build_error(resp)
        self._apply_token(resp)
        self._logged_in = True
        logger.info("[HospitalAPIClient] Staff login succeeded")

    def _ensure_auth(self):
        if self._logged_in:
            return
        with self._auth_lock:
            if not self._logged_in:
                self._login()

    def _refresh_or_login(self):
        with self._auth_lock:
            try:
                self.session.headers.pop("Authorization", None)
                resp = self.session.post(f"{self.base_url}/auth/refresh", timeout=self.timeout)
                if resp.ok:
                    self._apply_token(resp)
                    self._logged_in = True
                    return
            except requests.RequestException:
                pass
            self._login()

    def _build_error(self, response: requests.Response) -> HospitalAPIError:
        try:
            payload = response.json()
        except ValueError:
            payload = {}

        code = payload.get("code")
        message = payload.get("message") or response.text or f"HTTP {response.status_code}"
        details = payload.get("details")

        if code and code in ERROR_CODE_MAP:
            return ERROR_CODE_MAP[code](code=code, message=message, status_code=response.status_code, details=details)

        if response.status_code == 400:
            return InvalidInputError(code or "BAD_REQUEST", message, 400, details)
        if response.status_code == 401:
            return UnauthorizedError(code or "UNAUTHORIZED", message, 401, details)
        if response.status_code == 403:
            return ForbiddenError(code or "FORBIDDEN", message, 403, details)
        if response.status_code == 404:
            return NotFoundError(code or "NOT_FOUND", message, 404, details)
        if response.status_code == 429:
            return RateLimitError(code or "RATE_LIMITED", message, 429, details)

        return HospitalAPIError(code or "API_ERROR", message, response.status_code, details)

    def _request(self, method, path, params=None, json=None, auth_required=True):
        if auth_required:
            self._ensure_auth()

        url = f"{self.base_url}{path}"
        try:
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                json=json,
                timeout=self.timeout,
            )
            if response.status_code == 401 and auth_required:
                self._refresh_or_login()
                response = self.session.request(
                    method=method,
                    url=url,
                    params=params,
                    json=json,
                    timeout=self.timeout,
                )
        except requests.RequestException as exc:
            logger.exception("[HospitalAPIClient] %s %s connection error", method, path)
            raise HospitalConnectionError("CONNECTION_ERROR", str(exc)) from exc

        if response.ok:
            try:
                return response.json()
            except ValueError:
                return {}

        raise self._build_error(response)

    # ---------------------------------------------------------------- Patients
    def lookup_patient(self, phone: str) -> dict:
        """
        Staff: GET /patients/lookup?phone=... -> {'found': bool, 'patient': dict | None}.
        Fallback without staff credentials: POST /public/appointments/first-visit.
        """
        if self.has_staff_credentials:
            data = self._request("GET", "/patients/lookup", params={"phone": phone}, auth_required=True)
            patient = data.get("patient")
            return {"found": patient is not None, "patient": patient}

        # Public fallback before staff credentials are provided (10 req / 15 min)
        fv = self._request("POST", "/public/appointments/first-visit", json={"phone": phone}, auth_required=False)
        registered = bool(fv.get("registered"))
        return {
            "found": registered,
            "firstVisit": bool(fv.get("firstVisit", True)),
            "patient": {"name": fv.get("firstName"), "phone": phone} if registered else None,
        }

    def register_patient(self, name: str, phone: str) -> dict:
        """Staff: POST /patients -> returns created patient object directly."""
        return self._request(
            "POST",
            "/patients",
            json={"name": name, "phone": phone},
            auth_required=True,
        )

    def get_patient_appointments(self, patient_id: str, page: int = 1, limit: int = 20) -> list[dict]:
        """Staff: GET /patients/{patientId}/appointments -> returns items list."""
        data = self._request(
            "GET",
            f"/patients/{patient_id}/appointments",
            params={"page": page, "limit": limit},
            auth_required=True,
        )
        return data.get("items", [])

    def get_patient_packages(self, patient_id: str) -> list[dict]:
        """Staff (OWNER/RECEPTIONIST): GET /patients/{patientId}/packages."""
        data = self._request("GET", f"/patients/{patient_id}/packages", auth_required=True)
        return data if isinstance(data, list) else []

    # ----------------------------------------------------------------- Catalog
    def get_catalog(self, force_refresh: bool = False) -> dict:
        """
        Assembles live catalog from /public/doctors, /public/services, /public/packages.
        Cached for catalog_ttl seconds (30 req/min limit on public reads).
        """
        now = time.time()
        if (
            not force_refresh
            and self._catalog_cache is not None
            and (now - self._catalog_cached_at) < self.catalog_ttl
        ):
            return self._catalog_cache

        try:
            doctors = self._request("GET", "/public/doctors", auth_required=False)
            services = self._request("GET", "/public/services", auth_required=False)
            packages = self._request("GET", "/public/packages", auth_required=False)
            catalog = {
                "doctors": doctors if isinstance(doctors, list) else [],
                "services": services if isinstance(services, list) else [],
                "packages": packages if isinstance(packages, list) else [],
            }
            self._catalog_cache = catalog
            self._catalog_cached_at = now
            return catalog
        except HospitalAPIError:
            if self._catalog_cache is not None:
                logger.warning("[HospitalAPIClient] Using stale catalog cache after API error")
                return self._catalog_cache
            raise

    # ------------------------------------------------------------ Availability
    def get_available_slots(self, doctor_id: str, service_id: str, date: str) -> list[dict]:
        """
        date: local Cairo date 'YYYY-MM-DD' (today .. today+30).
        Uses staff /appointments/availability when logged in, otherwise /public/doctors/{id}/slots.
        Returns [{'startAt': '2026-12-01T10:00:00+02:00', 'endAt': '...'}, ...].
        """
        if self.has_staff_credentials:
            data = self._request(
                "GET",
                "/appointments/availability",
                params={"doctorId": doctor_id, "serviceId": service_id, "date": date},
                auth_required=True,
            )
        else:
            data = self._request(
                "GET",
                f"/public/doctors/{doctor_id}/slots",
                params={"serviceId": service_id, "date": date},
                auth_required=False,
            )
        return data if isinstance(data, list) else []

    # ------------------------------------------------------------ Appointments
    def create_appointment(
        self,
        name: str,
        phone: str,
        doctor_id: str,
        service_id: str,
        start_at: str,
        package_id: str = None,
        utm_source: str = "messenger",
    ) -> dict:
        """
        Public: POST /public/appointments (no auth, creates PENDING booking with source ONLINE).
        Strict camelCase body.
        """
        body = {
            "name": name,
            "phone": phone,
            "doctorId": doctor_id,
            "serviceId": service_id,
            "startAt": start_at,
        }
        if package_id:
            body["packageId"] = package_id
        if utm_source:
            body["utm"] = {"source": utm_source}

        return self._request("POST", "/public/appointments", json=body, auth_required=False)