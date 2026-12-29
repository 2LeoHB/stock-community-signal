"""SK하이닉스 뉴스 민심: GDELT에서 기사 제목을 받아 판독하고 docs/data.json 을 만든다.

실행: python3 -m stock_signal.news      (외부 라이브러리 없이 동작)
"""
import json
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

OUT = Path(__file__).resolve().parent.parent / "docs" / "data.json"
KST = timezone(timedelta(hours=9))
KEEP_DAYS = 8  # 7일 그래프의 첫 점도 직전 24시간 기사가 필요해서 하루 더 보관
API = "https://api.gdeltproject.org/api/v2/doc/doc"

# (화면에 보일 이름, 점수, 찾을 표현). 표현을 추가하려면 여기에 한 줄 넣으면 된다.
WORDS = [
    ("신고가", 3, r"신고가|역대\s?최고가|최고가"),
    ("급등", 3, r"급등|폭등|불기둥|상한가|치솟|껑충|훨훨"),
    ("역대 최대·최고", 3, r"(역대|사상)\s?(최대|최고)|어닝\s?서프라이즈|깜짝\s?실적"),
    ("목표가 상향", 3, r"목표(주?가|가격)[^,.]{0,14}(상향|올려|올렸|↑)|상향\s?조정"),
    ("상승", 1.5, r"상승|오름세|강세|반등|올라|올랐|오른다|↑|우상향|회복"),
    ("호재·수혜", 2, r"호재|수혜|훈풍|청신호|기대감?|호황|슈퍼\s?사이클|낙관"),
    ("수주·공급", 1.5, r"수주|공급\s?계약|공급\s?(확대|시작)|납품|양산|독점|선점|1위"),
    ("실적 개선", 2, r"흑자|호실적|실적\s?개선|이익[^,.]{0,10}(증가|급증|늘)"),
    ("순매수", 1.5, r"순매수|사들|쓸어\s?담|매수세|러브콜"),
    ("투자 확대", 1, r"투자\s?확대|증설|자사주\s?(매입|소각)|배당\s?확대"),
    ("급락", -3, r"급락|폭락|추락|곤두박질|하한가|와르르|직격탄|패닉|쇼크"),
    ("목표가 하향", -3, r"목표(주?가|가격)[^,.]{0,14}(하향|내려|낮춰|낮췄|↓)|하향\s?조정"),
    ("하락", -1.5, r"하락|내림세|약세|떨어|내렸|밀려|↓|뒷걸음|주춤|신저가"),
    ("악재·우려", -2, r"(악재|우려|불안|경고|위기|먹구름|적신호|공포|비관|거품|고점론|피크아웃)(\s?(우려|공포|불안|론))*"),
    ("실적 악화", -2, r"적자|실적\s?(부진|악화)|이익[^,.]{0,10}(감소|급감|줄)|부진"),
    ("순매도", -1.5, r"순매도|팔아치|매도세|투매|차익\s?실현|던졌|던진"),
    ("규제·분쟁", -1.5, r"규제|관세|제재|소송|피소|압수수색|파업|과징금|유출|사고|중단"),
    ("손실", -2, r"손실|반\s?토막|물린|물렸|청산|눈물|비명"),
]
WORDS = [(n, s, re.compile(p)) for n, s, p in WORDS]
MAIN = re.compile(r"하이닉스|닉스|hynix", re.I)
RELATED = re.compile(r"반도체|삼성전자|삼전|HBM|D램|디램|메모리|낸드|코스피|엔비디아|단일종목|레버리지|인버스", re.I)
INVERSE = re.compile(r"인버스|곱버스")
# "우려 해소", "급락 딛고"처럼 바로 뒤에서 뜻을 뒤집는 말
UNDO = re.compile(r"^\s?(에도|딛고|딛은|해소|완화|불식|벗어|탈출|일축|멈추|멈췄|끝|진정|에도\s?불구|없|아니)")


def clean(title):
    title = re.sub(r"\s+", " ", title or "").strip()
    title = re.sub(r"\s+([,.!?%)\]’”…·])", r"\1", title)  # GDELT는 문장부호 앞을 띄운다
    title = re.sub(r"([(\[‘“])\s+", r"\1", title)
    return re.sub(r"(\d)\s?([.,])\s(?=\d)", r"\1\2", title)


def read_title(title):
    """제목 하나를 판독해 (점수 -1~1, 찾은 표현들)을 돌려준다."""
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
    if INVERSE.search(title):  # 인버스가 오르면 하이닉스에는 나쁜 소식
        total = -total
    return max(-1.0, min(1.0, total / 3)), [k[3] for k in kept if abs(k[4]) == abs(dict((n, s) for n, s, _ in WORDS)[k[3]])]


def weight(title):
    return 1.0 if MAIN.search(title) else 0.5 if RELATED.search(title) else 0.0


def fetch():
    query = urlencode({
        "query": "hynix sourcelang:korean", "mode": "artlist", "maxrecords": 250,
        "timespan": f"{KEEP_DAYS}d", "sort": "datedesc", "format": "json",
    })
    for attempt in range(4):
        if attempt:
            wait = 15 * attempt
            print(f"{wait}초 뒤 다시 시도합니다 ({attempt}/3)")
            time.sleep(wait)
        r = subprocess.run(["curl", "-sS", "-f", "-m", "150", f"{API}?{query}"], capture_output=True)
        text = r.stdout.decode("utf-8", "replace")
        if r.returncode:
            print("접속 실패:", r.stderr.decode("utf-8", "replace").strip())
            continue
        try:
            articles = json.loads(text, strict=False).get("articles", [])
        except ValueError:
            print("GDELT 응답:", text[:150].strip())
            continue
        if articles:
            return articles
        print("기사가 0건입니다.")
    return None


def to_items(raw):
    items = []
    for a in raw:
        title, url = clean(a.get("title")), a.get("url", "")
        w = weight(title)
        if not w or not url.startswith(("http://", "https://")):
            continue
        try:
            t = datetime.strptime(a["seendate"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            continue
        items.append({"t": t.isoformat(), "title": title, "url": url, "domain": a.get("domain", "")})
    return items


def merge(old, new, now):
    """주소나 제목이 같은 기사는 하나만 남기고(먼저 나온 것), 오래된 기사는 버린다."""
    limit, urls, titles, out = now - timedelta(days=KEEP_DAYS), set(), set(), []
    for a in sorted(old + new, key=lambda a: a["t"]):
        key = re.sub(r"\W", "", a["title"])
        if datetime.fromisoformat(a["t"]) < limit or a["url"] in urls or key in titles:
            continue
        urls.add(a["url"]); titles.add(key)
        v, words = read_title(a["title"])
        out.append({**{k: a[k] for k in ("t", "title", "url", "domain")},
                    "v": round(v, 2), "w": weight(a["title"]), "words": words})
    return out


def score(articles):
    pos = sum(a["v"] * a["w"] for a in articles if a["v"] > 0)
    neg = -sum(a["v"] * a["w"] for a in articles if a["v"] < 0)
    neutral = sum(a["w"] for a in articles if a["v"] == 0)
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
    shown = [{k: a[k] for k in ("t", "title", "url", "domain", "v")} for a in reversed(articles)]
    return {"updated": now.isoformat(), "periods": periods, "line": line, "articles": shown}


def main():
    now = datetime.now(timezone.utc)
    old = json.loads(OUT.read_text(encoding="utf-8"))["articles"] if OUT.exists() else []
    raw = fetch()
    if raw is None:
        print("새 기사를 받지 못했습니다. 기존 결과를 그대로 둡니다.")
        return 1
    articles = merge(old, to_items(raw), now)
    data = build(articles, now)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"받은 기사 {len(raw)}건, 판독에 쓴 기사 {len(articles)}건")
    for d in (1, 3, 7):
        p = data["periods"][d]
        print(f"  최근 {d}일: {p['score']}점 (부정 {p['neg']} / 중립 {p['mid']} / 긍정 {p['pos']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
