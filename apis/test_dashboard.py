import asyncio
import importlib.util
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from sqlalchemy import column


class _Router:
    def __init__(self, *args, **kwargs):
        pass

    def get(self, *args, **kwargs):
        return lambda handler: handler


class _Query:
    def __init__(self, session, entities, kind):
        self.session = session
        self.entities = entities
        self.kind = kind

    def join(self, *args, **kwargs):
        return self

    def outerjoin(self, *args, **kwargs):
        return self

    def filter(self, *args, **kwargs):
        self.filter_expression = args[0] if args else None
        return self

    def group_by(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def limit(self, *args, **kwargs):
        return self

    def all(self):
        if self.kind == "tag_rows":
            return self.session.tag_rows
        return []

    def count(self):
        return 0

    def first(self):
        if self.kind != "article":
            return None
        self.session.full_article_fetches += 1
        article_id = self.filter_expression.right.value
        return self.session.articles.get(article_id)


class _Session:
    def __init__(self, article_model, tag_rows, articles):
        self.article_model = article_model
        self.tag_rows = tag_rows
        self.articles = articles
        self.full_article_fetches = 0
        self.tag_projection = None

    def query(self, *entities):
        if len(entities) == 1 and entities[0] is self.article_model:
            return _Query(self, entities, "article")
        if entities and entities[0] is self.article_model.id:
            self.tag_projection = entities
            return _Query(self, entities, "tag_rows")
        return _Query(self, entities, "generic")

    def rollback(self):
        pass

    def close(self):
        pass


class TestDashboardPublishTimeFallback(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(__file__).resolve().parents[1]

        fastapi_module = ModuleType("fastapi")
        fastapi_module.APIRouter = _Router
        fastapi_module.Depends = lambda dependency: None
        fastapi_module.HTTPException = type("HTTPException", (Exception,), {})
        fastapi_module.status = SimpleNamespace(HTTP_500_INTERNAL_SERVER_ERROR=500)

        core_module = ModuleType("core")
        core_module.__path__ = []
        auth_module = ModuleType("core.auth")
        auth_module.get_current_user = lambda: None
        db_module = ModuleType("core.db")

        models_module = ModuleType("core.models")
        models_module.__path__ = []
        base_module = ModuleType("core.models.base")
        base_module.DATA_STATUS = SimpleNamespace(DELETED=1000)

        article_base = type(
            "ArticleBase",
            (),
            {
                "id": column("id"),
                "status": column("status"),
                "created_at": column("created_at"),
            },
        )
        article_model = type(
            "Article",
            (article_base,),
            {
                "publish_time": column("publish_time"),
                "mp_id": column("mp_id"),
            },
        )
        feed_model = type(
            "Feed",
            (),
            {
                "id": column("id"),
                "mp_name": column("mp_name"),
            },
        )
        article_tag_model = type(
            "ArticleTag",
            (),
            {
                "article_id": column("article_id"),
                "tag_id": column("tag_id"),
                "article_publish_date": column("article_publish_date"),
            },
        )
        tags_model = type(
            "Tags",
            (),
            {
                "id": column("id"),
                "name": column("name"),
                "status": column("status"),
            },
        )

        article_module = ModuleType("core.models.article")
        article_module.ArticleBase = article_base
        article_module.Article = article_model
        feed_module = ModuleType("core.models.feed")
        feed_module.Feed = feed_model
        article_tags_module = ModuleType("core.models.article_tags")
        article_tags_module.ArticleTag = article_tag_model
        tags_module = ModuleType("core.models.tags")
        tags_module.Tags = tags_model

        print_module = ModuleType("core.print")
        print_module.print_info = lambda *args, **kwargs: None
        print_module.print_warning = lambda *args, **kwargs: None
        print_module.print_error = lambda *args, **kwargs: None

        apis_module = ModuleType("apis")
        apis_module.__path__ = [str(self.repo_root / "apis")]
        apis_base_module = ModuleType("apis.base")
        apis_base_module.success_response = lambda data=None, message="success": {
            "code": 0,
            "message": message,
            "data": data,
        }
        apis_base_module.error_response = lambda code, message, data=None: {
            "code": code,
            "message": message,
            "data": data,
        }

        now = datetime.now()
        recent_seconds = int((now - timedelta(minutes=1)).timestamp())
        tag_rows = [
            SimpleNamespace(
                id="with-publish-time",
                tag_date=None,
                publish_time=recent_seconds,
                tag_name="AI",
            ),
            SimpleNamespace(
                id="without-publish-time",
                tag_date=None,
                publish_time=None,
                tag_name="AI",
            ),
            SimpleNamespace(
                id="with-tag-date",
                tag_date=now - timedelta(days=1),
                publish_time=None,
                tag_name="AI",
            ),
        ]
        articles = {
            "with-publish-time": SimpleNamespace(publish_time=recent_seconds),
            "without-publish-time": SimpleNamespace(publish_time=None),
            "with-tag-date": SimpleNamespace(publish_time=None),
        }
        self.session = _Session(article_model, tag_rows, articles)
        db_module.DB = SimpleNamespace(get_session=lambda: self.session)

        self.module_patch = patch.dict(
            sys.modules,
            {
                "fastapi": fastapi_module,
                "core": core_module,
                "core.auth": auth_module,
                "core.db": db_module,
                "core.models": models_module,
                "core.models.base": base_module,
                "core.models.article": article_module,
                "core.models.feed": feed_module,
                "core.models.article_tags": article_tags_module,
                "core.models.tags": tags_module,
                "core.print": print_module,
                "apis": apis_module,
                "apis.base": apis_base_module,
            },
        )
        self.module_patch.start()

        module_path = self.repo_root / "apis" / "dashboard.py"
        spec = importlib.util.spec_from_file_location("apis.dashboard", module_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        self.dashboard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.dashboard)

    def tearDown(self):
        self.module_patch.stop()

    def test_missing_tag_dates_use_projected_publish_time_without_article_requery(self):
        response = asyncio.run(self.dashboard.get_dashboard_stats(current_user={}))

        self.assertEqual(response["code"], 0)
        self.assertIsNotNone(self.session.tag_projection)
        self.assertTrue(
            any(
                getattr(entity, "name", None) == "publish_time"
                for entity in self.session.tag_projection
            )
        )
        self.assertEqual(self.session.full_article_fetches, 0)
        self.assertEqual(
            response["data"]["keywordStats"],
            [{"keyword": "AI", "count": 1}],
        )


if __name__ == "__main__":
    unittest.main()
