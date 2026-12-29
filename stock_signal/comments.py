"""유튜브 댓글 민심: 종목 영상의 공개 댓글을 공식 API로 읽어 판독하고 docs/comments.json 을 만든다.

실행: YOUTUBE_API_KEY=인증키 python3 -m stock_signal.comments
구글의 파생 지표 승인을 받기 전에는 실행하지 않는다. 그래서 GitHub Actions에도 아직 연결하지 않았다.

댓글 원문, 작성자, 영상 제목은 저장하지 않는다. 판독이 끝나면 버리고 종목별 집계만 남긴다.
뉴스 점수와 합치지 않는다. (유튜브 정책: 다른 출처의 데이터와 섞지 않기)
"""
import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

from stock_signal.news import KST, STOCKS, clean, score

OUT = Path(__file__).resolve().parent.parent / "docs" / "comments.json"
API = "https://www.googleapis.com/youtube/v3/"
DAYS = 7       # 최근 며칠의 영상과 댓글을 볼지
VIDEOS = 8     # 종목마다 댓글을 읽을 영상 수
HISTORY = 30   # 집계를 보관할 날 수
MIN = 10       # 판독할 댓글이 이보다 적으면 점수를 내지 않는다
QUERY = {"lges": "LG에너지솔루션 주가", "alphabet": "구글 주가"}  # 나머지는 "이름 주가"

# 댓글 은어 사전: (화면에 보일 이름, 점수, 찾을 표현). 뉴스와 말투가 달라 따로 둔다.
WORDS = [
    ("떡상·급등", 3, r"떡상|급등|폭등|쩜프|상한가|점상|쩜상|텐배거"),
    ("가즈아", 2, r"가즈아+|가즈+아*|영차"),
    ("간다", 1.5, r"(만|천|원|층|까지|달러|불)\s?(은|는)?\s?간다|날아간다|날라간다|쏜다|달린다"),
    ("호재·실적", 2, r"호재|흑자|호실적|어닝\s?서프|신고가"),
    ("불장", 2, r"불장|불기둥|빨간불|양전"),
    ("저평가", 2, r"저평가|개꿀|꿀통"),
    ("매수", 1.5, r"줍줍|풀매수|몰빵|추매|(?<!공)(?<!순)매수(?!세)|담았|담자|담는다|더\s?산다|샀다|샀어|샀습니다"),
    ("수익", 1.5, r"(?<!마이너스\s)(?<!마이너스)수익(?!률)|익절|벌었"),
    ("오른다", 1, r"오르(?!내리|락)|오른|올라(?!온|왔|와|오)|올랐|상승|반등|우상향"),
    ("로켓", 2, r"🚀+|📈+|달나라"),
    ("존버·믿음", 1, r"존버|버틴다|버티자|믿는다|믿습니다"),
    ("플러스 수익률", 2, r"\+\s?\d+(\.\d+)?\s?(%|퍼|프로)"),
    ("떡락·급락", -3, r"떡락|급락|폭락|나락|곤두박질|하한가|점하|쩜하|신저가"),
    ("반토막", -3, r"반\s?토막|깡통|쪽박|반대\s?매매|청산"),
    ("상폐", -3, r"상폐|상장\s?폐지|거래\s?정지"),
    ("물렸다", -2, r"물렸|물린|물려\s?있|물림"),
    ("구조대", -2, r"구조대|사람\s?있어요|살려\s?(줘|주세|달)"),
    ("손절·탈출", -2, r"손절|탈출|도망|런각|던져|던졌"),
    ("설거지", -2, r"설거지|먹튀|작전주"),
    ("악재", -2, r"악재|적자|유상\s?증자|유증|횡령|어닝\s?쇼크|거품"),
    ("망했다", -2, r"망했|망함|망한|노답|답이?\s?없|지옥|지하실|파란불|음전"),
    ("손실", -2, r"손실|잃었|날렸"),
    ("마이너스 수익률", -2, r"(?<![\d~])[-−]\s?\d+(\.\d+)?\s?(%|퍼|프로)|마이너스"),
    ("내린다", -1, r"내리[네는]|내린다|떨어[지진질졌]|하락|빠진다|빠지[네는]|흘러내|우하향|📉+"),
    ("매도", -1, r"(?<!공)(?<!순)매도(?!세)|팔았|팔아|파세요|팔자"),
    ("사지 마라", -2, r"사지\s?(마|말)"),
    ("고점", -1, r"고점|고평가|상투"),
    ("언제 오르나", -2, r"언제[가-힣\s]{0,6}(오르|올라|가냐|가나|본전)"),
    ("본전만", -1, r"본전"),
    ("눈물·공포", -1, r"ㅠ+|ㅜ+|😭+|한숨|무섭|무서|불안|멘붕|패닉"),
    ("공매도", -1, r"공매도?"),
]
WORDS = [(n, s, re.compile(p)) for n, s, p in WORDS]
SIGN = {n: s for n, s, _ in WORDS}
# "손절 안 한다", "안 오른다", "떡락 끝"처럼 뜻을 뒤집는 말
NOT_BEFORE = re.compile(r"(?<![가-힣])(안|못)\s?$")
NOT_AFTER = re.compile(r"^[가-힣]{0,3}\s?(안\s?(하|한|할|해)|않|못\s?(하|한|할|해)|없|아니|끝|멈)")
# 광고와 도배
SPAM = re.compile(r"https?://|t\.me|텔레그램|카톡|카카오톡|오픈\s?채팅|리딩방|무료\s?추천|프로필\s?(클릭|확인|링크)|010[-\s]?\d{4}", re.I)
INVERSE = re.compile(r"인버스|곱버스")


def read_comment(text):
    """댓글 하나를 판독해 (점수 -1~1, 찾은 표현들)을 돌려준다. 겹치는 표현은 긴 쪽만 센다."""
    found = []
    for name, value, pattern in WORDS:
        for m in pattern.finditer(text):
            if NOT_BEFORE.search(text[:m.start()]) or NOT_AFTER.match(text[m.end():]):
                value_here = -value * 0.5
            else:
                value_here = value
            found.append((m.end() - m.start(), m.start(), m.end(), name, value_here))
    kept, names = [], set()
    for f in sorted(found, key=lambda f: -f[0]):
        if f[3] not in names and all(f[2] <= k[1] or f[1] >= k[2] for k in kept):  # 같은 표현 반복은 한 번만
            kept.append(f)
            names.add(f[3])
    total = sum(k[4] for k in kept) * (-1 if INVERSE.search(text) else 1)
    return max(-1.0, min(1.0, total / 3)), [k[3] for k in kept if k[4] == SIGN[k[3]]]


def belongs(text, stock, titled):
    """댓글이 그 종목 이야기인지. titled: 영상 제목에 나온 종목들"""
    named = {i for i, _, _, pattern in STOCKS if pattern.search(text)}
    if named:
        return named == {stock}  # 여러 종목을 비교하는 댓글은 누구 이야기인지 알 수 없어 뺀다
    return titled == {stock}


class Stop(Exception):
    """키 오류나 하루 한도 초과처럼 더 요청해도 소용없는 경우"""


def call(path, key, **params):
    """유튜브 API를 한 번 부른다. 키는 주소 대신 헤더로 보내고 출력하지 않는다."""
    config = f'url = "{API}{path}?{urlencode(params)}"\nheader = "X-Goog-Api-Key: {key}"\n'
    r = subprocess.run(["curl", "-sS", "-m", "20", "--retry", "1", "-K", "-"], input=config.encode(), capture_output=True)
    if r.returncode:
        raise Stop(f"접속 실패(curl {r.returncode})")
    try:
        data = json.loads(r.stdout)
    except ValueError:
        raise Stop("응답을 읽을 수 없습니다") from None
    if "error" in data:
        reason = (data["error"].get("errors") or [{}])[0].get("reason", "unknown")
        if reason in ("commentsDisabled", "videoNotFound"):
            return {}
        raise Stop(f"유튜브 API 오류: {reason}")
    return data


def videos(stock, name, key, since):
    """최근 영상 중 제목에 그 종목이 나오는 것의 (영상 번호, 제목 속 종목들)"""
    data = call("search", key, part="snippet", type="video", order="relevance", maxResults=25, regionCode="KR",
                relevanceLanguage="ko", publishedAfter=since.strftime("%Y-%m-%dT%H:%M:%SZ"),
                q=QUERY.get(stock, f"{name} 주가"), fields="items(id/videoId,snippet/title)")
    out = []
    for item in data.get("items", []):
        title = clean(item["snippet"]["title"])
        titled = {i for i, _, _, pattern in STOCKS if pattern.search(title)}
        if stock in titled:
            out.append((item["id"]["videoId"], titled))
    return out[:VIDEOS]


def comments(video, key):
    """영상의 최신 댓글 (작성 시각, 내용). 작성자 정보는 아예 요청하지 않는다."""
    data = call("commentThreads", key, part="snippet", videoId=video, order="time", maxResults=100,
                textFormat="plainText", fields="items/snippet/topLevelComment/snippet(textDisplay,publishedAt)")
    for item in data.get("items", []):
        c = item["snippet"]["topLevelComment"]["snippet"]
        yield datetime.fromisoformat(c["publishedAt"].replace("Z", "+00:00")), c["textDisplay"]


def collect(stock, name, key, now):
    """종목 하나의 집계. 댓글은 이 함수 안에서만 쓰고 버린다."""
    since, seen, read = now - timedelta(days=DAYS), set(), []
    found = videos(stock, name, key, since)
    for video, titled in found:
        for t, text in comments(video, key):
            same = re.sub(r"\W", "", text) or text.strip()
            if t < since or same in seen or SPAM.search(text) or not belongs(text, stock, titled):
                continue
            seen.add(same)
            v, words = read_comment(text)
            read.append({"v": v, "words": words})
    count = Counter(w for r in read for w in r["words"])
    return {
        "score": score(read) if len(read) >= MIN else None, "n": len(read), "videos": len(found),
        "neg": sum(r["v"] < 0 for r in read), "mid": sum(r["v"] == 0 for r in read), "pos": sum(r["v"] > 0 for r in read),
        "words": [[w, c, 1 if SIGN[w] > 0 else -1] for w, c in count.most_common(8)],
    }


def main():
    key = os.getenv("YOUTUBE_API_KEY", "").strip()
    if not key:
        print("YOUTUBE_API_KEY 가 없어 댓글을 건너뜁니다.")
        return 0
    now = datetime.now(timezone.utc)
    today, limit = now.astimezone(KST).date(), (now.astimezone(KST) - timedelta(days=HISTORY)).date()
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    stocks = {}
    try:
        for stock, name, _, _ in STOCKS:
            now_part = collect(stock, name, key, now)
            days = [d for d in old.get("stocks", {}).get(stock, {}).get("days", [])
                    if str(limit) <= d[0] < str(today)]
            stocks[stock] = {**now_part, "days": days + [[str(today), now_part["score"], now_part["n"]]]}
            print(f"  {name}: 영상 {now_part['videos']}개, 댓글 {now_part['n']}건, {now_part['score']}점")
    except Stop as e:  # 일부만 새것이면 종목끼리 비교가 어긋나므로 통째로 이전 결과를 둔다.
        print(f"{e}. 이전 결과를 그대로 둡니다.")
        return 1
    OUT.write_text(json.dumps({"updated": now.isoformat(), "stocks": stocks}, ensure_ascii=False), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
