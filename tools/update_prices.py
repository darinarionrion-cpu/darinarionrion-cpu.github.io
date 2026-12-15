"""매일 예상판 숫자 갱신 (토큰 안 씀, 파이썬만).

야후 차트 API에서 최근 열흘치 종가를 받아 tools/data/ 시계열에 덧붙여요.
- SOX(^SOX), MU, 하이닉스(000660.KS), 삼성전자(005930.KS) → chips_series.json
- 원달러(KRW=X) → kimjin_series.json 의 DEXKOUS
받기에 실패한 종목은 건너뛰고 나머지는 그대로 둬요.
실행 순서: update_prices.py → gen_invest.py → build.py
"""
import json, sys, time, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
TICKERS = {  # 우리 id: (야후 기호, 파일)
    "SOX": ("%5ESOX", "chips_series.json"),
    "MU": ("MU", "chips_series.json"),
    "HYNIX": ("000660.KS", "chips_series.json"),
    "SEC": ("005930.KS", "chips_series.json"),
    "DEXKOUS": ("KRW=X", "kimjin_series.json"),
}
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}


def fetch(sym):
    last = None
    for host in ("query1", "query2"):
        url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?range=10d&interval=1d"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                res = json.load(r)["chart"]["result"][0]
            off = res["meta"].get("gmtoffset", 0)
            closes = res["indicators"]["quote"][0]["close"]
            out = {}
            for t, c in zip(res.get("timestamp", []), closes):
                if c is None:
                    continue
                d = datetime.fromtimestamp(t + off, tz=timezone.utc).date().isoformat()
                out[d] = round(float(c), 4)
            return out
        except Exception as e:  # 다음 호스트로
            last = e
            time.sleep(2)
    print(f"  {sym}: 실패 {last}", file=sys.stderr)
    return {}


def main():
    files = {}
    changed = 0
    for sid, (sym, fn) in TICKERS.items():
        if fn not in files:
            files[fn] = json.loads((DATA / fn).read_text())
        rows = files[fn]["rows"]
        got = fetch(sym)
        if not got:
            continue
        # 장중 값이 섞이지 않도록 오늘 날짜(해당 시장 기준)는 장 마감 뒤에만 반영:
        # 야후는 마감 전엔 오늘 칸을 현재가로 채우므로, 한국 종목은 15:40 KST 전이면 오늘 칸을 뺌.
        if sym.endswith(".KS"):
            now_kst = datetime.now(timezone(timedelta(hours=9)))
            if now_kst.hour * 60 + now_kst.minute < 15 * 60 + 40:
                got.pop(now_kst.date().isoformat(), None)
        idx = {(r["id"], r["date"]): r for r in rows}
        for d, v in got.items():
            r = idx.get((sid, d))
            if r is None:
                rows.append({"id": sid, "date": d, "value": v})
                changed += 1
            elif abs(r["value"] - v) > 1e-6:
                r["value"] = v
                changed += 1
        print(f"  {sid}: {len(got)}일, 마지막 {max(got)} = {got[max(got)]}")
    if not changed:
        print("바뀐 칸 없음")
        return
    for fn, obj in files.items():
        (DATA / fn).write_text(json.dumps(obj, ensure_ascii=False))
    print(f"바뀐 칸 {changed}개")


if __name__ == "__main__":
    main()
