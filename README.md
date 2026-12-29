# 주식 커뮤니티의 신호 파악

주식 커뮤니티의 글을 모아 긍정/부정으로 분류하고, 이를 통해 주식 동향을 파악하는 사이드 프로젝트.

## 시작하기

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # 복사한 뒤 DB_USER, DB_PASSWORD 입력
python -m stock_signal.init_db
```

`연결 성공. 테이블: post_sentiments, posts` 가 나오면 준비가 끝난 것이다.
