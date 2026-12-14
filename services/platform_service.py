import logging
from sqlalchemy.exc import IntegrityError
from models.models import db, Platform

logger = logging.getLogger(__name__)


class PlatformService:
    @staticmethod
    def get_platform_by_id(platform_id):
        if platform_id is None:
            return None
        return Platform.query.filter_by(id=platform_id).first()

    @staticmethod
    def get_platform_by_name(name):
        if not name:
            return None
        return Platform.query.filter_by(name=name).first()

    @staticmethod
    def get_or_create_platform(name):
        if not name or not str(name).strip():
            raise ValueError("Platform name is required")

        clean_name = str(name).strip()
        platform = Platform.query.filter_by(name=clean_name).first()
        if platform:
            return platform

        platform = Platform(name=clean_name)
        try:
            db.session.add(platform)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            existing = Platform.query.filter_by(name=clean_name).first()
            if existing:
                return existing
            raise
        except Exception:
            db.session.rollback()
            logger.exception("[PlatformService.get_or_create_platform] failed")
            raise

        return platform

    @staticmethod
    def get_all_platforms():
        return Platform.query.order_by(Platform.id.asc()).all()