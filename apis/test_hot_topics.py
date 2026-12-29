import importlib
import importlib.util
import json
import sys
import unittest
from datetime import datetime
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    JSON,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import Session, declarative_base


ROOT = Path(__file__).resolve().parents[1]


def load_api_module(module_name="apis.hot_topics", module_path=None):
    """Load the real models/API while isolating runtime config and DB imports."""
    core = ModuleType("core")
    core.__path__ = []
    models = ModuleType("core.models")
    models.__path__ = [str(ROOT / "core" / "models")]
    model_base = ModuleType("core.models.base")
    model_base.Base = declarative_base()
    model_base.Column = Column
    model_base.String = String
    model_base.Integer = Integer
    model_base.DateTime = DateTime
    model_base.Date = Date
    model_base.Text = Text
    model_base.Boolean = Boolean
    model_base.Enum = Enum
    model_base.Table = Table
    model_base.JSON = JSON
    model_base.ForeignKey = ForeignKey
    model_base.UniqueConstraint = UniqueConstraint
    model_base.DATA_STATUS = SimpleNamespace(DELETED=1000)

    auth = ModuleType("core.auth")
    auth.get_current_user = lambda: None
    database = ModuleType("core.database")
    database.get_db = lambda: None
    stubs = {
        "core": core,
        "core.models": models,
        "core.models.base": model_base,
        "core.auth": auth,
        "core.database": database,
    }
    with patch.dict(sys.modules, stubs):
        article_model = importlib.import_module("core.models.article")
        models.Article = article_model.Article
        feed_model = importlib.import_module("core.models.feed")
        run_model = importlib.import_module("core.models.hot_topic_runs")
        topic_model = importlib.import_module("core.models.hot_topics")
        ref_model = importlib.import_module("core.models.hot_topic_articles")
        spec = importlib.util.spec_from_file_location(
            module_name, module_path or ROOT / "apis" / "hot_topics.py"
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)
    module._test_models = SimpleNamespace(
        Article=article_model.Article,
        Feed=feed_model.Feed,
        HotTopicRun=run_model.HotTopicRun,
        HotTopic=topic_model.HotTopic,
        HotTopicArticle=ref_model.HotTopicArticle,
    )
    return module


class TestGetHotTopicRun(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = load_api_module()

    def setUp(self):
        self.models = self.api._test_models
        self.engine = create_engine("sqlite:///:memory:")
        self.models.Article.metadata.create_all(self.engine)
        self.addCleanup(self.engine.dispose)

    def seed(self, topic_article_ids):
        with Session(self.engine) as db:
            db.add(self.models.HotTopicRun(
                id="run-1",
                window_days=3,
                article_count=3,
                status="success",
                model_name="test-model",
                prompt_version="v1",
                created_at=datetime(2026, 12, 29, 8, 30),
                error_message=None,
            ))
            for topic_id, article_ids in topic_article_ids.items():
                db.add(self.models.HotTopic(
                    id=topic_id,
                    run_id="run-1",
                    topic_name=f"Topic {topic_id}",
                    summary=f"Summary {topic_id}",
                    signals_json=[topic_id, "signal"],
                    article_count=len(article_ids),
                    sort_order=int(topic_id[-1]),
                ))
                for index, article_id in enumerate(article_ids):
                    db.add(self.models.HotTopicArticle(
                        id=f"{topic_id}-{index}",
                        topic_id=topic_id,
                        article_id=article_id,
                    ))
            for article_id in ("a-1", "a-2", "a-3"):
                db.add(self.models.Article(
                    id=article_id,
                    title=f"Title {article_id}",
                    publish_time=100 + int(article_id[-1]),
                    mp_id="mp-1",
                    status=1,
                ))
            db.commit()

    async def call_with_sql_count(self):
        statements = []

        def record_sql(_conn, _cursor, statement, _parameters, _context, _many):
            statements.append(statement)

        event.listen(self.engine, "before_cursor_execute", record_sql)
        try:
            with Session(self.engine) as db:
                response = await self.api.get_hot_topic_run(
                    run_id="run-1", db=db, cur_user={"id": "user-1"}
                )
        finally:
            event.remove(self.engine, "before_cursor_execute", record_sql)
        # Exercise the same serialization used by the HTTP JSON response.
        return json.loads(json.dumps(response, ensure_ascii=False)), statements

    async def test_response_unchanged_and_queries_reduced_by_returned_article_count(self):
        self.seed({"topic-1": ["a-2", "a-1", "missing"], "topic-2": ["a-1", "a-3"]})
        response, statements = await self.call_with_sql_count()

        expected = {
            "code": 0,
            "message": "success",
            "data": {
                "id": "run-1",
                "window_days": 3,
                "article_count": 3,
                "status": "success",
                "model_name": "test-model",
                "prompt_version": "v1",
                "created_at": "2026-12-29T08:30:00",
                "error_message": None,
                "topics": [
                    {
                        "id": "topic-1",
                        "topic_name": "Topic topic-1",
                        "summary": "Summary topic-1",
                        "signals": ["topic-1", "signal"],
                        "article_count": 3,
                        "articles": [
                            {"id": "a-1", "title": "Title a-1", "publish_time": 101, "mp_id": "mp-1"},
                            {"id": "a-2", "title": "Title a-2", "publish_time": 102, "mp_id": "mp-1"},
                        ],
                    },
                    {
                        "id": "topic-2",
                        "topic_name": "Topic topic-2",
                        "summary": "Summary topic-2",
                        "signals": ["topic-2", "signal"],
                        "article_count": 2,
                        "articles": [
                            {"id": "a-1", "title": "Title a-1", "publish_time": 101, "mp_id": "mp-1"},
                            {"id": "a-3", "title": "Title a-3", "publish_time": 103, "mp_id": "mp-1"},
                        ],
                    },
                ],
            },
        }
        for topic in response["data"]["topics"]:
            topic["articles"].sort(key=lambda article: article["id"])
        for topic in expected["data"]["topics"]:
            topic["articles"].sort(key=lambda article: article["id"])
        self.assertEqual(response, expected)
        # 1 run + 1 topics + 2 refs + 2 article SELECTs; the legacy loop added 4 requeries.
        self.assertEqual(len(statements), 6)
        requery_count = sum(
            "hot_topic_articles.article_id =" in sql for sql in statements
        )
        self.assertEqual(requery_count, 0)

    async def test_empty_topic_keeps_response_and_uses_two_queries_per_topic(self):
        self.seed({"topic-1": []})
        response, statements = await self.call_with_sql_count()
        self.assertEqual(response["data"]["topics"][0]["articles"], [])
        self.assertEqual(len(statements), 4)

    async def test_missing_run_preserves_404_and_single_query(self):
        statements = []

        def record_sql(_conn, _cursor, statement, _parameters, _context, _many):
            statements.append(statement)

        event.listen(self.engine, "before_cursor_execute", record_sql)
        try:
            with Session(self.engine) as db:
                response = await self.api.get_hot_topic_run(
                    run_id="missing", db=db, cur_user={"id": "user-1"}
                )
        finally:
            event.remove(self.engine, "before_cursor_execute", record_sql)
        self.assertEqual(response, {"code": 404, "message": "未找到指定的热点发现任务", "data": None})
        self.assertEqual(len(statements), 1)


if __name__ == "__main__":
    unittest.main()
