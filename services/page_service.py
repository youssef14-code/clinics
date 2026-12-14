import logging
from sqlalchemy.exc import IntegrityError
from models.models import db, Page

logger = logging.getLogger(__name__)


class PageService:
    def __init__(self, platform_id=None, page_id=None, page=None):
        self.platform_id = platform_id
        self.page_id = str(page_id) if page_id is not None else None
        self._page = page

    @property
    def page(self):
        if self._page is None and self.platform_id is not None and self.page_id:
            self._page = self.get_page()
        return self._page

    def get_page(self, platform_id=None, page_id=None):
        platform_id = platform_id if platform_id is not None else self.platform_id
        page_id = str(page_id) if page_id is not None else self.page_id

        if platform_id is None or not page_id:
            return None

        matches_instance = platform_id == self.platform_id and page_id == self.page_id
        if self._page and matches_instance:
            return self._page

        page = Page.query.filter_by(
            platform_id=platform_id,
            page_id=page_id
        ).first()

        if page and matches_instance:
            self._page = page
        return page

    def get_token(self, platform_id=None, page_id=None):
        page = self.get_page(platform_id, page_id)
        return page.token if page else None

    def upsert_page(self, page_id, token, platform_id=None):
        platform_id = platform_id if platform_id is not None else self.platform_id
        page_id = str(page_id) if page_id is not None else self.page_id

        if platform_id is None or not page_id or not token:
            raise ValueError("platform_id, page_id, and token are required")

        page = self.get_page(platform_id, page_id)
        if page:
            page.token = token
        else:
            page = Page(
                page_id=page_id,
                platform_id=platform_id,
                token=token
            )
            db.session.add(page)

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            existing = Page.query.filter_by(
                platform_id=platform_id,
                page_id=page_id
            ).first()
            if existing:
                existing.token = token
                db.session.commit()
                page = existing
            else:
                raise
        except Exception:
            db.session.rollback()
            logger.exception("[PageService.upsert_page] failed")
            raise

        if platform_id == self.platform_id and page_id == self.page_id:
            self._page = page
        return page

    @staticmethod
    def get_pages_by_platform(platform_id):
        if platform_id is None:
            return []
        return Page.query.filter_by(platform_id=platform_id).all()