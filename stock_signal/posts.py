"""수집한 글의 형식과 저장."""
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Iterable, Optional


@dataclass(frozen=True)
class Post:
    source: str
    external_id: str
    title: str
    posted_at: datetime
    stock_code: Optional[str] = None
    body: Optional[str] = None
    url: Optional[str] = None


_UPSERT = """
INSERT INTO posts (source, external_id, stock_code, title, body, url, posted_at)
VALUES (%(source)s, %(external_id)s, %(stock_code)s, %(title)s, %(body)s, %(url)s, %(posted_at)s)
ON DUPLICATE KEY UPDATE
  stock_code = VALUES(stock_code), title = VALUES(title), body = VALUES(body), url = VALUES(url)
"""


def save_posts(conn, posts: Iterable[Post]) -> int:
    """글을 저장하고 처리한 글 수를 돌려준다. 이미 있는 글은 새 내용으로 갱신한다."""
    rows = [asdict(post) for post in posts]
    if rows:
        with conn.cursor() as cur:
            cur.executemany(_UPSERT, rows)
    return len(rows)
