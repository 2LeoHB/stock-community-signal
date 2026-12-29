"""한국 종목의 하루 종가를 공공데이터포털(금융위원회_주식시세정보)에서 받아 docs/prices.json 을 만든다.

실행: DATA_GO_KR_KEY=인증키 python3 -m stock_signal.prices
실시간이 아니며, 기준일 다음 영업일 오후 1시 이후에 새 종가가 올라온다.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlencode

OUT = Path(__file__).resolve().parent.parent / "docs" / "prices.json"
API = "https://apis.data.go.kr/1160100/GetStockSecuritiesInfoService_V3/getStockPriceInfo_V3"
DAYS = 45  # 약 한 달 치 거래일
CODES = {"samsung": "005930", "hynix": "000660", "sksquare": "402340", "hyundai": "005380", "lges": "373220"}


def request(code, key, since):
    """종목 하나의 [날짜, 종가, 등락률] 목록. 실패하면 이유를 담아 ValueError. 인증키는 출력하지 않는다."""
    query = urlencode({"resultType": "json", "numOfRows": 60, "pageNo": 1, "likeSrtnCd": code, "beginBasDt": since})
    key = key if "%" in key else quote(key, safe="")  # 포털은 인코딩된 키와 아닌 키를 둘 다 준다
    # 주소에 키가 들어가므로 명령줄 대신 표준 입력으로 넘긴다.
    r = subprocess.run(["curl", "-sS", "-m", "20", "--retry", "1", "-K", "-"],
                       input=f'url = "{API}?serviceKey={key}&{query}"\n'.encode(), capture_output=True)
    if r.returncode:
        raise ConnectionError(f"접속 실패(curl {r.returncode})")
    try:
        data = json.loads(r.stdout)
    except ValueError:
        raise ValueError("응답을 읽을 수 없습니다") from None
    if "response" not in data:
        head = data.get("OpenAPI_ServiceResponse", {}).get("cmmMsgHeader", {})
        raise ValueError(head.get("returnAuthMsg") or "알 수 없는 응답")
    items = (data["response"].get("body") or {}).get("items") or {}
    items = items.get("item", []) if isinstance(items, dict) else items
    items = [items] if isinstance(items, dict) else items
    rows = []
    for i in items:
        if str(i.get("srtnCd", "")).lstrip("A") == code:
            d = str(i["basDt"])
            rows.append([f"{d[:4]}-{d[4:6]}-{d[6:]}", int(i["clpr"]), float(i["fltRt"])])
    if not rows:
        raise ValueError(data["response"].get("header", {}).get("resultMsg") or "종가가 없습니다")
    return sorted(rows)


def main():
    key = os.getenv("DATA_GO_KR_KEY", "").strip()
    if not key:
        print("DATA_GO_KR_KEY 가 없어 종가를 건너뜁니다.")
        return 0
    now = datetime.now(timezone(timedelta(hours=9)))
    old = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    prices, failed = dict(old.get("prices", {})), 0
    for stock, code in CODES.items():
        try:
            prices[stock] = request(code, key, (now - timedelta(days=DAYS)).strftime("%Y%m%d"))
            print(f"  {stock}: {len(prices[stock])}일, 마지막 {prices[stock][-1][0]}")
        except ConnectionError as e:  # 서버가 응답하지 않으면 나머지도 기다리지 않고 다음 회차에 받는다.
            print(f"  {stock}: 실패 - {e}. 이전 종가를 그대로 둡니다.")
            return 1
        except (ValueError, KeyError, TypeError) as e:
            failed += 1
            print(f"  {stock}: 실패 - {e if isinstance(e, ValueError) else '형식이 다릅니다'}")
    if prices and prices != old.get("prices"):
        OUT.write_text(json.dumps({"prices": prices}, ensure_ascii=False), encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
