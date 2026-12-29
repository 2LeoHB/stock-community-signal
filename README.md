# 하이닉스 뉴스 민심판독기

SK하이닉스 뉴스 제목의 분위기를 0~100점으로 보여주는 한 페이지 웹 대시보드입니다.
주식 커뮤니티와 뉴스의 글을 긍정/부정으로 분류해 동향을 살펴보는 사이드 프로젝트의 첫 결과물입니다.

**바로 보기:** <https://2leohb.github.io/stock-community-signal/>

![민심 계기판과 2시간 간격 그래프가 나온 화면](images/screenshot.png)

## 주요 기능

- **민심 계기판:** 최근 1일, 3일, 7일 뉴스를 점수와 "곡소리"부터 "희망회로 과열"까지의 판정으로 보여줍니다.
- **민심 흐름:** 2시간 간격 그래프입니다. 각 점은 직전 24시간 기사로 계산하고, 기사가 2건보다 적으면 비워둡니다.
- **판독 근거:** 긍정/중립/부정 기사 수, 자주 나온 표현, 판독한 기사 링크를 함께 보여줍니다.
- **자동 수집:** Mac에서 2시간마다 뉴스를 모으고, Mac이 꺼져 있으면 GitHub Actions가 대신 수집합니다.

## 기술 스택

| 구분 | 사용 기술 |
|---|---|
| 수집과 분석 | Python 3 표준 라이브러리, curl, 정규식 기반 감성 사전 |
| 화면 | HTML, CSS, JavaScript(프레임워크 없음), SVG |
| 데이터 | [GDELT DOC 2.0 API](https://www.gdeltproject.org/), JSON |
| 자동화와 배포 | macOS launchd, GitHub Actions, Bash, GitHub Pages |
| 커뮤니티 글 저장(준비 중) | MySQL, PyMySQL |

## 동작 방식

```mermaid
flowchart LR
  A[GDELT 뉴스 API] --> B[제목 정리와 중복 제거]
  B --> C[감성 사전으로 판독]
  C --> D[docs/data.json]
  D --> E[GitHub data 브랜치]
  E --> F[GitHub Pages 웹 페이지]
```

1. GDELT에서 최근 8일의 한국어 하이닉스 기사를 최대 250건 받습니다.
2. 하이닉스나 반도체 관련 제목만 남기고 중복을 없앱니다.
3. "급등", "우려" 같은 표현에 점수를 매깁니다. "우려 해소"처럼 뜻이 뒤집히는 말과 인버스 상품은 반대로 계산합니다.
4. 하이닉스를 직접 언급한 기사는 1, 관련 기사는 0.5의 비중으로 합쳐 0~100점을 만듭니다. 50점이 중립입니다.

## 실행하기

뉴스 수집과 화면에는 별도 라이브러리가 필요 없습니다.

```bash
python3 -m stock_signal.news
python3 -m http.server 8000 -d docs
```

브라우저에서 <http://localhost:8000> 을 엽니다.
GDELT가 요청을 제한하면(429) 최대 세 번 다시 시도하므로 몇 분 걸릴 수 있습니다.

`scripts/collect_and_upload.sh` 는 수집한 뒤 웹 페이지와 결과를 `data` 브랜치에 올리고, GitHub Pages가 이 브랜치를 보여줍니다.

### 커뮤니티 글 저장용 DB (준비 중)

글을 저장할 테이블까지 준비되어 있고, 커뮤니티 수집기는 아직 없습니다.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # 복사한 뒤 DB_USER, DB_PASSWORD 입력
python -m stock_signal.init_db
```

`연결 성공. 테이블: post_sentiments, posts` 가 나오면 준비가 끝난 것입니다.
데이터베이스가 없다면 먼저 `db/init.sql` 을 실행하세요.

## 폴더 구조

| 경로 | 내용 |
|---|---|
| `stock_signal/` | 뉴스 수집과 판독, DB 접속과 저장 |
| `docs/` | 웹 페이지와 판독 결과 |
| `scripts/` | 수집과 업로드 자동화 |
| `db/` | MySQL 스키마 |
| `drafts/` | 종토방 글을 붙여넣어 판독하는 화면 초안 |

## 참고

- 단어 사전으로 만든 재미용 지표입니다. 투자 조언이 아니며 주가를 예측하지 않습니다.
- 제목만 읽기 때문에 잘못 판독할 수 있습니다.
- 기사 데이터는 GDELT Project에서 받으며, 기사의 저작권은 각 언론사에 있습니다.
