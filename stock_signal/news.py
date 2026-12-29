"""주요 종목의 뉴스 민심: GDELT 기사 목록에서 제목과 요약을 모아 판독하고 docs/data.json 을 만든다.

실행: python3 -m stock_signal.news      (외부 라이브러리 없이 동작)
"""
import gzip
import html
import json
import re
import subprocess
import sys
import zlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "docs" / "data.json"
KST = timezone(timedelta(hours=9))
KEEP_DAYS = 8  # 7일 그래프의 첫 점도 직전 24시간 기사가 필요해서 하루 더 보관
# 검색 API는 요청 제한(429)이 잦아, 제한 없이 공개되는 전체 기사 목록 파일을 쓴다.
FILES = "https://data.gdeltproject.org/gdeltv3/gal/{}.gal.json.gz"
MINUTES = (1, 2, 16, 17, 31, 32, 46, 47)  # 매시간 목록 파일이 올라오는 분
OVERLAP = timedelta(hours=3)  # 늦게 올라온 파일을 놓치지 않도록 겹쳐서 다시 받는 시간
RULES = 2  # 표현이나 판독 방식을 바꾸면 1 올린다. 다음 수집 때 최근 기사를 다시 받아 새로 판독한다.
SKIP_DOMAINS = {"pann.nate.com"}  # 뉴스가 아닌 게시판

# 2026-12-29 시가총액 기준 한국과 미국 상위 5개씩(보통주, 상장사). (id, 이름, 시장, 제목에서 찾을 표현)
STOCKS = [
    ("samsung", "삼성전자", "한국", r"삼성전자|(?<![가-힣])삼전(?!동|도)"),
    ("hynix", "SK하이닉스", "한국", r"하이닉스|삼전닉스|hynix"),
    ("sksquare", "SK스퀘어", "한국", r"SK\s?스퀘어"),
    ("hyundai", "현대차", "한국", r"현대차(?!증권)|현대자동차"),
    ("lges", "LG에너지솔루션", "한국", r"LG\s?에너지\s?솔루션|LG\s?엔솔|(?<![가-힣])엔솔"),
    ("apple", "애플", "미국", r"(?<!파인)애플(?!리케이션|망고|파이|민트)|아이폰"),
    ("alphabet", "알파벳(구글)", "미국", r"구글|알파벳"),
    ("microsoft", "마이크로소프트", "미국", r"마이크로소프트|(?<![A-Za-z])MS(?![A-Za-z])"),
    ("nvidia", "엔비디아", "미국", r"엔비디아|nvidia|젠슨\s?황"),
    ("amazon", "아마존", "미국", r"아마존(?!\s?(강|우림|열대|정글|밀림))|(?<![A-Za-z])AWS(?![A-Za-z])"),
]
STOCKS = [(i, n, m, re.compile(p, re.I)) for i, n, m, p in STOCKS]

# (화면에 보일 이름, 점수, 찾을 표현). 표현을 추가하려면 여기에 한 줄 넣으면 된다.
WORDS = [
    ("신고가", 3, r"신고가|역대\s?최고가|최고가"),
    ("급등", 3, r"급등|폭등|불기둥|상한가|치솟|껑충|훨훨"),
    ("역대 최대·최고", 3, r"(역대|사상)\s?(최대|최고)|어닝\s?서프라이즈|깜짝\s?실적"),
    ("목표가 상향", 3, r"목표(주?가|가격)[^,.]{0,14}(상향|올려|올렸|↑)|상향\s?조정"),
    ("상승", 1.5, r"상승|오름세|강세|반등|올라(?!오|온|올|와|왔)|올랐|오른다|↑|우상향|(?<!사)회복"),
    ("호재·수혜", 2, r"호재|수혜|훈풍|청신호|기대감?|호황|슈퍼\s?사이클|낙관"),
    ("수주·공급", 1.5, r"수주|공급\s?계약|공급\s?(확대|시작)|납품|양산|독점|선점|1위"),
    ("실적 개선", 2, r"흑자|호실적|실적\s?개선|이익[^,.]{0,10}(증가|급증|늘)"),
    ("순매수", 1.5, r"순매수|(외국인|외인|기관|개인|개미|투자자|서학)[^.,]{0,25}사들|쓸어\s?담|매수세|러브콜"),
    ("투자 확대", 1, r"투자\s?확대|증설|자사주\s?(매입|소각)|배당\s?확대"),
    ("급락", -3, r"급락|폭락|추락|곤두박질|하한가|와르르|직격탄|패닉|쇼크"),
    ("목표가 하향", -3, r"목표(주?가|가격)[^,.]{0,14}(하향|내려|낮춰|낮췄|↓)|하향\s?조정"),
    ("하락", -1.5, r"하락|내림세|약세|떨어(?!져\s?있)|(?<!비가 )(?<!눈이 )내렸|밀려(?!드|들)|↓|뒷걸음|주춤|신저가|후퇴"),
    ("등급 강등", -3, r"강등|(신용\s?등급|투자\s?의견)[^,.]{0,14}(하향|내려|낮춰|낮췄)(\s?조정)?"),
    ("감소·역성장", -2, r"급감|역성장|감소세|판매[^,.]{0,14}감소|공급\s?과잉|투자\s?열기[^,.]{0,6}식"),
    ("악재·우려", -2, r"(악재|우려|불안|경고|위기|먹구름|적신호|공포|비관|거품|고점론|피크아웃)(\s?(우려|공포|불안|론))*"),
    ("실적 악화", -2, r"적자|실적\s?(부진|악화)|이익[^,.]{0,10}(감소|급감|줄)|부진"),
    ("순매도", -1.5, r"순매도|팔아치|매도세|투매|차익\s?실현|던졌|던진"),
    ("규제·분쟁", -1.5, r"규제|관세|제재|소송|피소|압수수색|파업|과징금|유출|해킹|리콜|사고|중단"),
    ("손실", -2, r"손실|반\s?토막|물린|물렸|청산|눈물|비명"),
]
WORDS = [(n, s, re.compile(p)) for n, s, p in WORDS]
INVERSE = re.compile(r"인버스|곱버스")
# 목록에 없지만 기사에 자주 함께 나오는 회사. 이 이름이 먼저 나온 문장은 그 회사 이야기로 본다.
OTHERS = re.compile(r"마이크론|앤스로픽|앤트로픽|오픈AI|테슬라|스페이스X|인텔|TSMC|브로드컴|알리바바|나이키")
# "우려 해소", "급락 딛고"처럼 바로 뒤에서 뜻을 뒤집는 말
UNDO = re.compile(r"^\s?(에도|딛고|딛은|해소|완화|불식|벗어|탈출|일축|멈추|멈췄|끝|진정|에도\s?불구|없|아니|접고|접었|꺾|무산|저버|(가|는|도)?\s?(있지만|크지\s?않|낮|덜|줄어|줄었)|(으)?로\s?(이어지진|이어지지)\s?않|\s?가능성[이은도]?\s?낮)")


def clean(title, outlet=""):
    title = re.sub(r"\s+", " ", html.unescape(title or "")).strip()
    if outlet:  # "제목 - 언론사", "제목 | 언론사" 꼬리 떼기
        title = re.sub(r"\s*[-–|<:]\s*" + re.escape(outlet) + r"\s*$", "", title)
    title = re.sub(r"\s+[|<]\s+[^|<]{1,20}$|\s+-\s+\S{1,12}$", "", title)
    title = re.sub(r"\s+([,.!?%)\]’”…·])", r"\1", title)
    title = re.sub(r"([(\[‘“])\s+", r"\1", title)
    return re.sub(r"(\d)\s?([.,])\s(?=\d)", r"\1\2", title)


def read_title(title):
    """제목 하나를 판독해 (점수 -1~1, 찾은 표현들)과 제목 속 위치 [시작, 길이, 부호]를 돌려준다."""
    found = []
    for name, score, pattern in WORDS:
        for m in pattern.finditer(title):
            s = score
            if UNDO.match(title[m.end():]):
                s = -score * 0.7
            found.append((m.end() - m.start(), m.start(), m.end(), name, s))
    found.sort(key=lambda f: -f[0])
    kept = []
    for f in found:
        if all(f[2] <= k[1] or f[1] >= k[2] for k in kept):
            kept.append(f)
    total = sum(k[4] for k in kept)
    flip = -1 if INVERSE.search(title) else 1  # 인버스가 오르면 그 종목에는 나쁜 소식
    total *= flip
    size = lambda text: len(text.encode("utf-16-le")) // 2  # 브라우저가 글자를 세는 방식
    hits = [[size(title[:k[1]]), size(title[k[1]:k[2]]), 1 if k[4] * flip > 0 else -1] for k in sorted(kept, key=lambda k: k[1])]
    return max(-1.0, min(1.0, total / 3)), [k[3] for k in kept if abs(k[4]) == abs(dict((n, s) for n, s, _ in WORDS)[k[3]])], hits


def read_summary(text, stock, alone):
    """기사 요약에서 그 종목 이야기인 문장만 판독해 (점수, 찾은 표현들)을 돌려준다.

    alone: 제목에 이 종목만 나온다는 뜻. 이때는 다른 종목 이름이 없는 문장도 이 종목 이야기로 본다.
    """
    text = re.sub(r"^.{0,60}?(기자|특파원)\s?[=\]]\s?", "", text)
    total, words = 0.0, []
    for part in re.split(r"(?<=[다요음임])\.\s*|(?<=[?!])\s+|\s*[…⋯]\s*", text):
        named = {i for i, _, _, pattern in STOCKS if pattern.search(part)}
        own = next(p for i, _, _, p in STOCKS if i == stock).search(part)
        other = OTHERS.search(part)
        if other and (not own or other.start() < own.start()):
            continue
        if own or (alone and not named):
            v, found, _ = read_title(part)
            total += v
            words += found
    if abs(total) < 0.6:  # "상승", "양산"처럼 약한 표현 하나는 배경 설명인 때가 많아 무시한다.
        return 0.0, []
    return max(-1.0, min(1.0, total)), list(dict.fromkeys(words))


def combine(title, summary):
    """제목을 우선한다. 요약은 제목에 단서가 없을 때 절반만 반영하고, 있을 때는 조금 더하거나 뺀다."""
    if not title:
        return summary * 0.5
    if title * summary < 0:
        return title * 0.5
    return max(-1.0, min(1.0, title + summary * 0.3))


def read_file(stamp):
    """목록 파일 하나에서 종목 기사를 골라 (상태, 기사들)을 돌려준다. 상태: ok, missing, failed"""
    r = subprocess.run(["curl", "-sS", "-f", "-m", "60", "--retry", "2", FILES.format(stamp)], capture_output=True)
    if r.returncode:  # 404는 그 시각에 파일이 없다는 뜻
        return ("missing" if b"error: 404" in r.stderr else "failed"), []
    try:
        lines = gzip.decompress(r.stdout).decode("utf-8", "replace").splitlines()
    except (OSError, EOFError, zlib.error):  # 받다가 끊긴 파일. 다음 수집 때 다시 받는다.
        return "failed", []
    items = []
    for text in lines:
        if '"ko"' not in text:
            continue
        try:
            a = json.loads(text)
            t = datetime.fromisoformat(a["date"].replace("Z", "+00:00"))
        except (ValueError, KeyError, AttributeError):
            continue
        url, domain = a.get("url") or "", a.get("domain") or ""
        title = clean(a.get("title"), a.get("outletName") or "")
        if a.get("lang") != "ko" or domain in SKIP_DOMAINS or not url.startswith(("http://", "https://")):
            continue
        stocks = [i for i, _, _, pattern in STOCKS if pattern.search(title)]
        if stocks:
            items.append({"t": t.isoformat(), "title": title, "url": url, "domain": domain, "stocks": stocks,
                          "summary": clean(a.get("desc"))})
    return "ok", items


def fetch(since, now):
    """since 이후의 목록 파일을 모두 받아 (기사들, 빠짐없이 받은 시각)을 돌려준다. 하나도 못 받으면 None."""
    hour, times = since.replace(minute=0, second=0, microsecond=0), []
    while hour <= now:
        times += [t for t in (hour.replace(minute=m) for m in MINUTES) if since <= t <= now]
        hour += timedelta(hours=1)
    print(f"기사 목록 {len(times)}개를 확인합니다.")
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda t: read_file(t.strftime("%Y%m%d%H%M00")), times))
    count = Counter(status for status, _ in results)
    print(f"  받음 {count['ok']}, 없음 {count['missing']}, 실패 {count['failed']}")
    if not count["ok"]:
        return None
    failed = [t for t, (status, _) in zip(times, results) if status == "failed"]
    until = min(failed) if failed else max(t for t, (status, _) in zip(times, results) if status == "ok")
    return [a for _, items in results for a in items], until


def merge(stock, old, new, now):
    """주소나 제목이 같은 기사는 하나만 남기고(먼저 나온 것), 오래된 기사는 버린다."""
    limit, urls, titles, out = now - timedelta(days=KEEP_DAYS), set(), set(), []
    for a in sorted(old + new, key=lambda a: a["t"]):
        key = re.sub(r"\W", "", a["title"])
        if not limit <= datetime.fromisoformat(a["t"]) <= now or a["url"] in urls or key in titles:
            continue
        urls.add(a["url"]); titles.add(key)
        v, words, hits = read_title(a["title"])
        if "summary" in a:  # 새 기사. 요약문은 저장하지 않고 판독 결과(s: 점수, w: 표현)만 남긴다.
            s, w = read_summary(a["summary"], stock, a["stocks"] == [stock])
        else:
            s, w = a.get("s", 0), a.get("w", [])
        s = round(s, 2)  # 다음 수집 때 저장된 값으로 다시 계산해도 같은 점수가 나오게 먼저 반올림한다.
        out.append({**{k: a[k] for k in ("t", "title", "url", "domain")}, "v": round(combine(v, s), 2),
                    "words": list(dict.fromkeys(words + w)), "h": hits, "s": s, "w": w})
    return out


def score(articles):
    pos = sum(a["v"] for a in articles if a["v"] > 0)
    neg = -sum(a["v"] for a in articles if a["v"] < 0)
    neutral = sum(a["v"] == 0 for a in articles)
    return round(50 + 50 * (pos - neg) / (pos + neg + 1 + 0.12 * neutral))


def within(articles, end, hours):
    start = end - timedelta(hours=hours)
    return [a for a in articles if start < datetime.fromisoformat(a["t"]) <= end]


def build(articles, now):
    periods = {}
    for days in (1, 3, 7):
        part = within(articles, now, days * 24)
        count = Counter(w for a in part for w in a["words"])
        sign = {n: s for n, s, _ in WORDS}
        periods[days] = {
            "score": score(part), "n": len(part),
            "neg": sum(a["v"] < 0 for a in part), "mid": sum(a["v"] == 0 for a in part),
            "pos": sum(a["v"] > 0 for a in part),
            "words": [[w, c, 1 if sign[w] > 0 else -1] for w, c in count.most_common(8)],
        }
    # 2시간 간격의 점. 기사 수가 적어 튀지 않도록 각 점은 직전 24시간 기사로 계산한다.
    last = now.astimezone(KST).replace(minute=0, second=0, microsecond=0)
    last -= timedelta(hours=last.hour % 2)
    line = []
    for i in range(84, -1, -1):
        t = last - timedelta(hours=2 * i)
        part = within(articles, t, 24)
        line.append([t.isoformat(), score(part) if len(part) >= 2 else None, len(part)])
    shown = [{k: a[k] for k in ("t", "title", "url", "domain", "v", "h", "s", "w")} for a in reversed(articles)]
    return {"periods": periods, "line": line, "articles": shown}


def main():
    now = datetime.now(timezone.utc)
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    kept = {s["id"]: s["articles"] for s in old.get("stocks", [])}
    since = now - timedelta(days=KEEP_DAYS)
    if old.get("rules") == RULES and all(i in kept for i, *_ in STOCKS):  # 새 종목이 생기거나 규칙이 바뀌면 처음부터 다시 받는다
        since = max(since, datetime.fromisoformat(old["until"]) - OVERLAP)
    else:
        kept = {}
    got = fetch(since, now)
    if got is None:
        print("새 기사를 받지 못했습니다. 기존 결과를 그대로 둡니다.")
        return 1
    raw, until = got
    stocks = []
    for i, name, market, _ in STOCKS:
        articles = merge(i, kept.get(i, []), [a for a in raw if i in a["stocks"]], now)
        stocks.append({"id": i, "name": name, "market": market, **build(articles, now)})
        p = stocks[-1]["periods"][7]
        print(f"  {name}: 최근 7일 {p['n']}건, {p['score']}점 (부정 {p['neg']} / 중립 {p['mid']} / 긍정 {p['pos']})")
    data = {"rules": RULES, "updated": now.isoformat(), "until": until.isoformat(), "stocks": stocks}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
