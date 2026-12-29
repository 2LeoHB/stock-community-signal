"""접속을 확인하고 테이블을 만든다. 여러 번 실행해도 안전하다.

실행: python -m stock_signal.init_db
"""
from stock_signal.db import ROOT, connect


def main():
    sql = (ROOT / "db" / "schema.sql").read_text(encoding="utf-8")
    with connect() as conn, conn.cursor() as cur:
        for statement in sql.split(";"):
            if statement.strip():
                cur.execute(statement)
        cur.execute("SHOW TABLES")
        tables = [row[0] for row in cur.fetchall()]
    print("연결 성공. 테이블:", ", ".join(tables))


if __name__ == "__main__":
    main()
