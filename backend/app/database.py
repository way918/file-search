"""
数据库连接与会话管理。
使用 SQLAlchemy 2.0 异步方式（当前 SQLite 用同步适配）。
后期切换 PostgreSQL/MySQL 只需修改 config.yaml 中的 database.url 即可。
"""
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import DATABASE_URL, DATABASE_PATH

# SQLite 相对路径转为绝对路径，避免 CWD 变化导致找不到数据库
_db_url = DATABASE_URL
if "sqlite" in _db_url:
    prefix = "sqlite:///"
    path_part = _db_url[len(prefix):]
    p = Path(path_part)
    if not p.is_absolute():
        # Windows 上使用正斜杠，避免反斜杠在 URL 中被误解析
        _db_url = f"{prefix}{DATABASE_PATH.as_posix()}"

# SQLite 需要启用 WAL 模式和外键约束
engine_kwargs = {"echo": False}
if "sqlite" in _db_url:
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_engine(_db_url, **engine_kwargs)

# 为 SQLite 设置 pragma
if "sqlite" in DATABASE_URL:

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA foreign_keys=ON;")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI 依赖注入：获取数据库会话。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """创建所有表，并确保数据库文件目录存在。"""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
