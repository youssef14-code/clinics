import logging
from platforms.http_client import safe_post

logger = logging.getLogger(__name__)

DEFAULT_PUBLIC_REPLY = "منوّرنا يا فندم 💙 ردينا عليك على الخاص، تحت أمرك."
DEFAULT_PRIVATE_REPLY = "أهلاً وسهلاً بحضرتك 💙 تحت أمرك، تحب أساعدك في إيه؟"


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def react_to_comment(comment_id: str, base_url: str, headers: dict):
    """تفاعل (Love) على التعليق."""
    logger.debug("[FB LOVE COMMENT] comment_id=%s", comment_id)
    return safe_post(
        f"{base_url}/{comment_id}/reactions?type=LOVE",
        label="Facebook Love Reaction",
        log_error=False,
        headers=headers,
        timeout=(5, 10),
    )


def reply_to_comment(
    comment_id: str,
    base_url: str,
    headers: dict,
    page_id,
    static_message: str = DEFAULT_PUBLIC_REPLY,
):
    """رد عام على التعليق برسالة ثابتة."""
    logger.debug("[FB COMMENT REPLY] comment_id=%s", comment_id)
    return safe_post(
        f"{base_url}/{comment_id}/comments",
        label="Facebook Comment Reply",
        page_id=page_id,
        json={"message": static_message},
        headers=headers,
    )


def send_private_reply(page_id, page_access_token: str, comment_id: str, text: str, base_url: str) -> dict:
    """رسالة خاصة على التعليق."""
    logger.debug("[FB PRIVATE REPLY] comment_id=%s page_id=%s", comment_id, page_id)

    response = safe_post(
        f"{base_url}/{page_id}/messages",
        label="Facebook Private Reply",
        page_id=page_id,
        json={
            "recipient": {"comment_id": comment_id},
            "message": {"text": text},
            "messaging_type": "RESPONSE",
        },
        headers=_auth_headers(page_access_token),
    )
    if response is None:
        return {"status": 500, "ok": False, "data": "connection error"}

    try:
        data = response.json()
    except ValueError:
        data = {"raw": response.text[:500]}
    return {"status": response.status_code, "ok": response.ok, "data": data}


def handle_comment(comment_id: str, page_id: str, base_url: str, token: str):
    """لايك + رد عام + رسالة خاصة."""
    headers = _auth_headers(token)
    try:
        react_to_comment(comment_id, base_url, headers)
        reply_to_comment(comment_id, base_url, headers, page_id)
        send_private_reply(page_id, token, comment_id, DEFAULT_PRIVATE_REPLY, base_url)
    except Exception:
        logger.exception("[FB HANDLE COMMENT] Unexpected error | comment_id=%s page_id=%s", comment_id, page_id)