import logging
import requests

logger = logging.getLogger(__name__)

# Shared session (connection pooling) for Facebook Graph API and WAHA
session = requests.Session()

DEFAULT_TIMEOUT = (5, 15)  # (connect, read) seconds
_MAX_BODY_CHARS = 500


def safe_post(url: str, *, label: str, page_id=None, recipient_id=None, log_error: bool = True, **request_kwargs):
    """
    POST مع معالجة أخطاء موحدة. يرجّع الـ Response، أو None لو الاتصال فشل.
    log_error=False للعمليات الثانوية زي الـ typing indicator.
    """
    request_kwargs.setdefault("timeout", DEFAULT_TIMEOUT)

    try:
        response = session.post(url, **request_kwargs)
    except Exception:
        if log_error:
            logger.exception("[%s] Connection failed | url=%s page_id=%s recipient_id=%s", label, url, page_id, recipient_id)
        else:
            logger.warning("[%s] Connection failed | url=%s", label, url)
        return None

    if not response.ok:
        body = response.text[:_MAX_BODY_CHARS]
        if log_error:
            logger.error("[%s] HTTP %s | url=%s page_id=%s | body=%s", label, response.status_code, url, page_id, body)
        else:
            logger.warning("[%s] HTTP %s | url=%s", label, response.status_code, url)

    return response