import logging
import os
from concurrent.futures import ThreadPoolExecutor
from flask import Blueprint, abort, current_app, request

from config import Config
from services.webhook_service import process_facebook_payload, process_waha_payload

logger = logging.getLogger(__name__)

webhook_bp = Blueprint("webhook", __name__, url_prefix="/webhook")

VERIFY_TOKEN = (
    getattr(Config, "FB_VERIFY_TOKEN", None)
    or os.environ.get("VERIFY_TOKEN")
    or os.environ.get("FB_VERIFY_TOKEN", "")
)

webhook_executor = ThreadPoolExecutor(
    max_workers=getattr(Config, "WEBHOOK_THREAD_POOL_SIZE", 10),
    thread_name_prefix="webhook_worker",
)


@webhook_bp.route("/facebook", methods=["GET", "POST"])
def facebook_webhook():
    if request.method == "GET":
        mode = request.args.get("hub.mode")
        token = request.args.get("hub.verify_token")
        challenge = request.args.get("hub.challenge", "")

        if mode == "subscribe" and token == VERIFY_TOKEN:
            logger.info("[FB WEBHOOK] Verification challenge successful")
            return challenge, 200

        logger.warning("[FB WEBHOOK] Verification failed: mode=%s", mode)
        abort(403)

    payload = request.get_json(silent=True) or {}
    if not payload:
        return "EVENT_RECEIVED", 200

    logger.info("[FB WEBHOOK] POST received | entries=%d", len(payload.get("entry", [])))
    app = current_app._get_current_object()
    webhook_executor.submit(process_facebook_payload, payload, app)
    return "EVENT_RECEIVED", 200


@webhook_bp.route("/waha", methods=["POST"])
def waha_webhook():
    payload = request.get_json(silent=True) or {}
    if not payload:
        return "OK", 200

    logger.info("[WAHA WEBHOOK] POST received | event=%s", payload.get("event"))
    app = current_app._get_current_object()
    webhook_executor.submit(process_waha_payload, payload, app)
    return "OK", 200