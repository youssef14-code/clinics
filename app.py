import logging
import os
from flask import Flask, jsonify
from sqlalchemy.exc import IntegrityError

from config import Config
from models.models import db, Platform
from routes.webhook_routes import webhook_bp
from services.page_service import PageService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


def _sync_platforms_and_pages():
    # 1) Platforms (id=1 Facebook, id=2 WhatsApp)
    for pid, name in ((1, "Facebook"), (2, "WhatsApp")):
        if not Platform.query.filter_by(id=pid).first():
            try:
                db.session.add(Platform(id=pid, name=name))
                db.session.commit()
            except IntegrityError:
                db.session.rollback()

    # 2) Facebook Page from .env
    fb_page_id = os.getenv("FB_PAGE_ID", "").strip()
    fb_token = os.getenv("FB_PAGE_ACCESS_TOKEN", "").strip()
    if fb_page_id and fb_token:
        PageService(platform_id=1, page_id=fb_page_id).upsert_page(
            page_id=fb_page_id,
            token=fb_token,
            platform_id=1,
        )

    # 3) WhatsApp (WAHA) Page from .env (اختياري)
    waha_page_id = os.getenv("WAHA_PAGE_ID", "").strip()
    waha_token = os.getenv("WAHA_PAGE_TOKEN", "waha").strip()
    if waha_page_id:
        PageService(platform_id=2, page_id=waha_page_id).upsert_page(
            page_id=waha_page_id,
            token=waha_token,
            platform_id=2,
        )


def create_app():
    app = Flask(__name__)
    app.config["SQLALCHEMY_DATABASE_URI"] = Config.SQLALCHEMY_DATABASE_URI
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    db.init_app(app)
    app.register_blueprint(webhook_bp)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    with app.app_context():
        db.create_all()
        _sync_platforms_and_pages()

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=False)