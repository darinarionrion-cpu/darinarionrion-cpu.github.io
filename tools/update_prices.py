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
    "SP500": ("%5EGSPC", "kimjin_series.json"),
    "NASDAQCOM": ("%5EIXIC", "kimjin_series.json"),
    "VIXCLS": ("%5EVIX", "kimjin_series.json"),
    "GOLD": ("GC%3DF", "kimjin_series.json"),
    "DCOILWTICO": ("CL%3DF", "kimjin_series.json"),
    "DXY": ("DX-Y.NYB", "kimjin_series.json"),
    "KOSPI": ("%5EKS11", "markets_series.json"),
    "KOSDAQ": ("%5EKQ11", "markets_series.json"),
    "DJI": ("%5EDJI", "markets_series.json"),
    "EWY": ("EWY", "markets_series.json"),
    "US10Y_Y": ("%5ETNX", "markets_series.json"),
}
# FRED(미국 연준 경제자료) 월·분기 지표 → tools/data/macro/<id>.csv 통째로 새로 받기
FRED_IDS = ["CPIAUCSL", "CPILFESL", "PCEPI", "PCEPILFE", "UNRATE", "PAYEMS", "A191RL1Q225SBEA",
            "DGS2", "DGS10", "BAMLH0A0HYM2", "DFEDTARU"]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}


def fetch_fred():
    n = 0
    for fid in FRED_IDS:
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={fid}&cosd=2014-01-01"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                txt = r.read().decode()
            lines = [l for l in txt.strip().splitlines() if l]
            if len(lines) < 10 or "," not in lines[0]:
                raise ValueError("빈 자료")
            lines[0] = f"observation_date,{fid}"
            path = DATA / "macro" / f"{fid}.csv"
            old = path.read_text() if path.exists() else ""
            if fid == "CPIAUCSL" or fid == "CPILFESL":  # 오래된 줄은 남겨 둬요(10년 그래프용)
                keep = [l for l in old.splitlines()[1:] if l[:10] < "2014-01-01"]
                lines = lines[:1] + keep + lines[1:]
            new = "\n".join(lines) + "\n"
            if new != old:
                path.write_text(new)
                n += 1
            print(f"  FRED {fid}: {lines[-1]}")
        except Exception as e:
            print(f"  FRED {fid}: 실패 {e}", file=sys.stderr)
    return n


def fetch(sym):
    last = None
    for host in ("query1", "query2"):
        url = f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym}?range=3mo&interval=1d"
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
    changed = fetch_fred()
    for sid, (sym, fn) in TICKERS.items():
        if fn not in files:
            f = DATA / fn
            files[fn] = json.loads(f.read_text()) if f.exists() else {"rows": []}
        rows = files[fn]["rows"]
        got = fetch(sym)
        if not got:
            continue
        # 장중 값이 섞이지 않도록 오늘 날짜(해당 시장 기준)는 장 마감 뒤에만 반영:
        # 야후는 마감 전엔 오늘 칸을 현재가로 채우므로, 한국 종목은 15:40 KST 전이면 오늘 칸을 뺌.
        if sym.endswith(".KS") or sym in ("%5EKS11", "%5EKQ11"):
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
