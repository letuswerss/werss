import asyncio
import inspect
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


# Importing the API constructs global DB singletons. Point every such singleton at
# a disposable database so this test can never touch a developer/runtime database.
_IMPORT_GUARD_DIR = tempfile.TemporaryDirectory(prefix="werss-article-list-test-")
_IMPORT_GUARD_DB = f"sqlite:///{_IMPORT_GUARD_DIR.name}/import-guard.db"
_IMPORT_GUARD_CONFIG = Path(_IMPORT_GUARD_DIR.name) / "config.yaml"
_IMPORT_GUARD_CONFIG.write_text("db: sqlite\n", encoding="utf-8")
_previous_db_env = os.environ.get("DB")
_previous_argv = sys.argv[:]
os.environ["DB"] = _IMPORT_GUARD_DB
sys.argv.extend(["-config", str(_IMPORT_GUARD_CONFIG)])
try:
    import apis.article as article_api
    from apis.article import TagMatchMode
    from core.db import DB
    from core.models.article import Article
    from core.models.article_ai_filter import ArticleAiFilter
    from core.models.base import DATA_STATUS
finally:
    sys.argv[:] = _previous_argv
    if _previous_db_env is None:
        os.environ.pop("DB", None)
    else:
        os.environ["DB"] = _previous_db_env

if DB.connection_str != _IMPORT_GUARD_DB:
    raise RuntimeError(
        "Refusing to run article list tests against a non-disposable DB: "
        f"{DB.connection_str!r}"
    )


_UNSET = object()


class ArticleListHideFilterTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        from core.models.base import Base

        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.cache = {}
        self.cache_patches = [
            patch.object(article_api, "get_cache", side_effect=self.cache.get),
            patch.object(
                article_api,
                "set_cache",
                side_effect=lambda key, value, ttl: self.cache.__setitem__(key, value),
            ),
            patch.object(article_api.DB, "get_session", side_effect=self.session_factory),
        ]
        for cache_patch in self.cache_patches:
            cache_patch.start()

    def tearDown(self):
        for cache_patch in reversed(self.cache_patches):
            cache_patch.stop()
        self.engine.dispose()

    def add_article(self, article_id, publish_time, decision=_UNSET, status=DATA_STATUS.ACTIVE):
        with self.session_factory() as session:
            session.add(
                Article(
                    id=article_id,
                    mp_id="mp-test",
                    title=f"Article {article_id}",
                    status=status,
                    publish_time=publish_time,
                )
            )
            if decision is not _UNSET:
                session.add(ArticleAiFilter(article_id=article_id, decision=decision))
            session.commit()

    def get_list(self, offset=0, limit=20, hide_ai_filtered=_UNSET):
        kwargs = {
            "offset": offset,
            "limit": limit,
            "status": None,
            "search": None,
            "mp_id": None,
            "has_content": False,
            "publish_from": None,
            "publish_to": None,
            "publish_date_from": None,
            "publish_date_to": None,
            "tag_id": None,
            "tag_ids": None,
            "tag_match": TagMatchMode.any,
            "current_user": {},
        }
        if hide_ai_filtered is _UNSET:
            # FastAPI resolves Query(False) before invoking the endpoint. Direct
            # calls must emulate that resolution instead of passing the Query object.
            kwargs["hide_ai_filtered"] = False
        else:
            kwargs["hide_ai_filtered"] = hide_ai_filtered
        return asyncio.run(article_api.get_articles(**kwargs))["data"]

    def test_all_hidden_returns_zero_total_and_empty_page_when_enabled(self):
        for index in range(4):
            self.add_article(f"hidden-{index}", 1000 + index, decision="hide")

        legacy = self.get_list(hide_ai_filtered=False)
        self.assertEqual(legacy["total"], 4)
        self.assertEqual(len(legacy["list"]), 4)

        filtered = self.get_list(hide_ai_filtered=True)
        self.assertEqual(filtered, {"list": [], "total": 0})

    def test_mixed_decisions_keep_unclassified_keep_and_maybe(self):
        self.add_article("unclassified", 400)
        self.add_article("keep", 300, decision="keep")
        self.add_article("maybe", 200, decision="maybe")
        self.add_article("hidden", 500, decision="hide")
        self.add_article("deleted", 600, decision="keep", status=DATA_STATUS.DELETED)

        result = self.get_list(hide_ai_filtered=True)

        self.assertEqual(result["total"], 3)
        self.assertEqual(
            [item["id"] for item in result["list"]],
            ["unclassified", "keep", "maybe"],
        )

    def test_unclassified_articles_are_not_filtered(self):
        self.add_article("plain-a", 100)
        self.add_article("plain-b", 200)

        result = self.get_list(hide_ai_filtered=True)

        self.assertEqual(result["total"], 2)
        self.assertEqual([item["id"] for item in result["list"]], ["plain-b", "plain-a"])

    def test_default_false_preserves_legacy_behavior_and_cache_is_separate(self):
        default = inspect.signature(article_api.get_articles).parameters["hide_ai_filtered"].default
        self.assertIs(default.default, False)
        self.add_article("visible", 100, decision="keep")
        self.add_article("hidden", 200, decision="hide")

        legacy = self.get_list()
        filtered = self.get_list(hide_ai_filtered=True)
        legacy_again = self.get_list(hide_ai_filtered=False)

        self.assertEqual(legacy["total"], 2)
        self.assertEqual(legacy_again["total"], 2)
        self.assertEqual(filtered["total"], 1)
        self.assertEqual([item["id"] for item in filtered["list"]], ["visible"])
        self.assertEqual(len(self.cache), 2)

    def test_same_publish_time_pagination_is_stable(self):
        for index in range(7):
            self.add_article(f"same-time-{index}", 1000)

        pages = [
            self.get_list(offset=offset, limit=3, hide_ai_filtered=True)["list"]
            for offset in (0, 3, 6)
        ]
        ids = [item["id"] for page in pages for item in page]

        self.assertEqual([len(page) for page in pages], [3, 3, 1])
        self.assertEqual(ids, [f"same-time-{index}" for index in range(6, -1, -1)])
        self.assertEqual(len(ids), len(set(ids)))


if __name__ == "__main__":
    unittest.main()
