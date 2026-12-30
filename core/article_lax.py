from core.models import Article, Feed, DATA_STATUS
from core.db import DB


class ArticleInfo:
    """文章统计快照。"""

    def __init__(self):
        self.no_content_count = 0
        self.has_content_count = 0
        self.all_count = 0
        self.wrong_count = 0
        self.mp_all_count = 0


def laxArticle():
    """按需查询文章统计，避免模块导入时访问数据库。"""
    info = ArticleInfo()
    session = DB.get_session()
    try:
        info.no_content_count = session.query(Article).filter(Article.content == None).count()
        info.all_count = session.query(Article).count()
        info.has_content_count = info.all_count - info.no_content_count
        info.wrong_count = session.query(Article).filter(Article.status != DATA_STATUS.ACTIVE).count()
        info.mp_all_count = session.query(Feed).distinct(Feed.id).count()
        return info.__dict__
    finally:
        session.close()
