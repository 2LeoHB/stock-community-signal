# 주식 뉴스 민심판독기

한국과 미국 대표 종목 10개의 뉴스 분위기를 0~100점으로 보여주는 한 페이지 웹 대시보드입니다.
주식 커뮤니티와 뉴스의 글을 긍정/부정으로 분류해 동향을 살펴보는 사이드 프로젝트의 첫 결과물입니다.

**바로 보기:** <https://2leohb.github.io/stock-community-signal/>

![종목 선택 버튼, 민심 계기판과 2시간 간격 그래프가 나온 화면](images/screenshot.png)

## 주요 기능

- **종목 선택:** 삼성전자, SK하이닉스, SK스퀘어, 현대차, LG에너지솔루션, 애플, 알파벳, 마이크로소프트, 엔비디아, 아마존을 골라 볼 수 있습니다. 주소 끝에 `#nvidia` 처럼 붙이면 그 종목이 바로 열립니다.
- **민심 계기판:** 최근 1일, 3일, 7일 뉴스를 점수와 "곡소리"부터 "희망회로 과열"까지의 판정으로 보여줍니다.
- **민심 흐름:** 2시간 간격 그래프입니다. 각 점은 직전 24시간 기사로 계산하고, 기사가 2건보다 적으면 비워둡니다. 마우스를 올리거나 누르면 점수, 기사 수, 대표 기사가 나옵니다.
- **민심 지도:** 종목 10개의 7일 치 점수를 색으로 비교합니다.
- **주가:** 미국 종목은 TradingView 위젯으로 보여주고, 한국 종목은 하루 종가를 민심 그래프에 겹쳐 보여주고 네이버 증권으로 연결합니다.
- **판독 근거:** 긍정/중립/부정 기사 수, 자주 나온 표현, 판독한 기사 링크를 함께 보여줍니다. 제목에서 점수에 쓰인 표현에 밑줄을 긋고, 긍정/중립/부정만 골라 볼 수 있습니다.
- **자동 수집:** Mac에서 2시간마다 뉴스를 모으고, Mac이 꺼져 있으면 GitHub Actions가 대신 수집합니다.

## 기술 스택

| 구분 | 사용 기술 |
|---|---|
| 수집과 분석 | Python 3 표준 라이브러리, curl, 정규식 기반 감성 사전 |
| 화면 | HTML, CSS, JavaScript(프레임워크 없음), SVG, TradingView 위젯 |
| 데이터 | [GDELT Global Article List](https://www.gdeltproject.org/), [금융위원회 주식시세정보](https://www.data.go.kr/data/15094808/openapi.do), JSON |
| 자동화와 배포 | macOS launchd, GitHub Actions, Bash, GitHub Pages |
| 커뮤니티 글 저장(준비 중) | MySQL, PyMySQL |

## 동작 방식

```mermaid
flowchart LR
  A[GDELT 기사 목록] --> B[종목별 분류와 중복 제거]
  B --> C[감성 사전으로 판독]
  C --> D[docs/data.json]
  D --> E[GitHub data 브랜치]
  E --> F[GitHub Pages 웹 페이지]
```

1. GDELT가 공개하는 전 세계 기사 목록에서 최근 8일의 한국어 기사를 읽습니다. 다음부터는 새로 나온 목록만 받습니다.
2. 제목에 종목 이름이 나온 기사를 종목별로 나누고 중복을 없앱니다. 여러 종목이 나오면 각 종목에 모두 넣습니다.
3. "급등", "우려" 같은 표현에 점수를 매깁니다. "우려 해소"처럼 뜻이 뒤집히는 말과 인버스 상품은 반대로 계산합니다.
4. 기사 점수를 합쳐 0~100점을 만듭니다. 50점이 중립이고, 기사가 3건보다 적으면 판독을 보류합니다.

종목은 2026년 12월 29일 시가총액 기준 한국과 미국 상위 5개씩입니다(보통주, 상장사). `stock_signal/news.py` 의 `STOCKS` 에서 바꿀 수 있습니다.

## 실행하기

뉴스 수집과 화면에는 별도 라이브러리가 필요 없습니다.

```bash
python3 -m stock_signal.news
python3 -m http.server 8000 -d docs
```

브라우저에서 <http://localhost:8000> 을 엽니다.
처음에는 8일 치 목록(약 800MB)을 받느라 1~2분 걸리고, 그다음부터는 몇 초면 끝납니다.

`scripts/collect_and_upload.sh` 는 수집한 뒤 웹 페이지와 결과를 `data` 브랜치에 올리고, GitHub Pages가 이 브랜치를 보여줍니다.

### 한국 종목 종가

공공데이터포털에서 **금융위원회_주식시세정보** 활용신청을 하고, 받은 인증키를 저장소의 Settings → Secrets and variables → Actions에 `DATA_GO_KR_KEY` 로 넣으면 GitHub Actions가 종가를 받습니다. 키가 없으면 종가 없이 동작합니다.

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
- 제목만 읽기 때문에 잘못 판독할 수 있습니다. 미국 종목도 한국어 기사만 봅니다.
- 기사 데이터는 GDELT Project에서 받으며, 기사의 저작권은 각 언론사에 있습니다.
