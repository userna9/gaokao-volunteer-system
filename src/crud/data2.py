"""Read-only connection to the gaokao_data2 database."""
import os
from contextlib import contextmanager
import pymysql
from fastapi import HTTPException
from sqlalchemy.engine import make_url

@contextmanager
def read_only_connection():
    value = os.environ.get("GAOKAO_DATA2_DB_URL", "").strip()
    using_fallback = not value
    value = value or os.environ.get("GAOKAO_DB_URL", "").strip()
    if not value:
        raise HTTPException(503, "未配置新库连接；请在项目 .env 中设置 GAOKAO_DATA2_DB_URL。")
    try:
        url = make_url(value)
        if url.get_backend_name() != "mysql":
            raise ValueError("not mysql")
        database = "gaokao_data2" if using_fallback else url.database
        if database != "gaokao_data2":
            raise ValueError("unexpected database")
        conn = pymysql.connect(host=url.host or "127.0.0.1", port=url.port or 3306,
                               user=url.username, password=url.password, database=database,
                               charset="utf8mb4", connect_timeout=5, read_timeout=30,
                               cursorclass=pymysql.cursors.DictCursor, autocommit=False)
    except Exception:
        raise HTTPException(503, "无法连接新库，请确认 MySQL 已启动、连接配置和数据库访问权限。") from None
    try:
        with conn.cursor() as cur:
            cur.execute("START TRANSACTION READ ONLY")
            yield cur
    except pymysql.MySQLError:
        raise HTTPException(503, "新库查询失败，请检查表结构、访问权限和数据库状态。") from None
    finally:
        conn.rollback()
        conn.close()


