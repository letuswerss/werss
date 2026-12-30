from core.models.user import User
from core.models.article import Article
# 导入所有模型以确保它们被注册到 Base.metadata
from core.models import ApiKey, ApiKeyLog
from core.db import Db,DB
from core.config import cfg
from core.auth import pwd_context
import time
import os
from core.print import print_info, print_error
def init_user(_db: Db):
    username = os.getenv("WERSS_USERNAME")
    password = os.getenv("WERSS_PASSWORD")
    if not username or not password:
        raise RuntimeError("首次初始化必须设置 WERSS_USERNAME 与 WERSS_PASSWORD，拒绝使用默认密码")

    session = _db.get_session()
    try:
        existing_user = session.query(User).filter(User.username == username).first()
        if existing_user:
            # 已存在用户不重置密码，避免每次启动覆盖管理员凭据。
            print_info(f"用户 {username} 已存在，保留原密码")
            return

        session.add(User(
            id=0,
            username=username,
            password_hash=pwd_context.hash(password),
        ))
        session.commit()
        print_info(f"初始化用户成功: {username}")
    except Exception as e:
        session.rollback()
        print_error(f"Init user error: {str(e)}")
        raise
    finally:
        session.close()
def sync_models():
     # 同步模型到表结构
         DB.create_tables()
         time.sleep(1)
         DB.migrate_tables()
         print_info("模型同步完成")

     

 
def init():
    sync_models()
    init_user(DB)

if __name__ == '__main__':
    init()