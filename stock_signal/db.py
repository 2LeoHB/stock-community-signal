"""MySQL 접속. 접속 정보는 프로젝트 루트의 .env 에서 읽는다."""
import os
from contextlib import contextmanager
from pathlib import Path

import pymysql
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _required(name):
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} 값이 없습니다. .env.example 을 .env 로 복사해 채워주세요.")
    return value


@contextmanager
def connect():
    """정상 종료하면 commit, 예외가 나면 rollback 한다."""
    conn = pymysql.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=_required("DB_USER"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "stock_signal"),
        charset="utf8mb4",
    )
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()
