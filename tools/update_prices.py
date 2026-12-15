"""매일 예상판 숫자 갱신 (토큰 안 씀, 파이썬만).

야후 차트 API에서 최근 열흘치 종가를 받아 tools/data/ 시계열에 덧붙여요.
- SOX(^SOX), MU, 하이닉스(000660.KS), 삼성전자(005930.KS) → chips_series.json
- 원달러(KRW=X) → kimjin_series.json 의 DEXKOUS
받기에 실패한 종목은 건너뛰고 나머지는 그대로 둬요.
실행 순서: update_prices.py → gen_invest.py → build.py
"""
import http.cookiejar, json, re, sys, time, urllib.request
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
    "KPI200": ("%5EKS200", "markets_series.json"),
    "KTB3Y": ("KR3YT=RR", "markets_series.json"),
    "KTB10Y": ("KR10YT=RR", "markets_series.json"),
    "JPYKRW": ("JPYKRW=X", "markets_series.json"),
    "K_SEMCO": ("009150.KS", "markets_series.json"),
    "K_HANMI": ("042700.KS", "markets_series.json"),
    "K_HYUNDAI": ("005380.KS", "markets_series.json"),
    "K_LGES": ("373220.KS", "markets_series.json"),
    "K_SAMBIO": ("207940.KS", "markets_series.json"),
    "K_HANWHA": ("012450.KS", "markets_series.json"),
    "K_DOOSAN": ("034020.KS", "markets_series.json"),
    "K_NAVER": ("035420.KS", "markets_series.json"),
}
# FRED(미국 연준 경제자료) 월·분기 지표 → tools/data/macro/<id>.csv 통째로 새로 받기
FRED_IDS = ["CPIAUCSL", "CPILFESL", "PCEPI", "PCEPILFE", "UNRATE", "PAYEMS", "A191RL1Q225SBEA",
            "DGS2", "DGS10", "BAMLH0A0HYM2", "DFEDTARU",
            # 부동산 대시보드용
            "MORTGAGE30US", "CSUSHPINSA", "HOUST", "PERMIT", "EXHOSLUSM495S", "ACTLISCOUUS", "MSPUS", "HDTGPDUSQ163N"]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}


def fred_api(fid, key):
    """FRED 공식 API(키 필요, 저장소 Secrets 의 FRED_API_KEY)."""
    url = (f"https://api.stlouisfed.org/fred/series/observations?series_id={fid}&api_key={key}"
           f"&file_type=json&observation_start=2014-01-01")
    obs = json.loads(get(url, timeout=40))["observations"]
    return ["observation_date," + fid] + [f"{o['date']},{o['value']}" for o in obs if o["value"] not in (".", "")]


def fetch_fred():
    import os
    key = os.environ.get("FRED_API_KEY", "").strip()
    n = 0
    for fid in FRED_IDS:
        if key:
            try:
                lines = fred_api(fid, key)
                path = DATA / "macro" / f"{fid}.csv"
                old = path.read_text() if path.exists() else ""
                if fid in ("CPIAUCSL", "CPILFESL"):
                    keep = [l for l in old.splitlines()[1:] if l[:10] < "2014-01-01"]
                    lines = lines[:1] + keep + lines[1:]
                new = "\n".join(lines) + "\n"
                if new != old and len(lines) > 5:
                    path.write_text(new)
                    n += 1
                print(f"  FRED API {fid}: {lines[-1]}")
            except Exception as e:
                print(f"  FRED API {fid}: 실패 {e}", file=sys.stderr)
            continue
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={fid}&cosd=2014-01-01"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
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
            if "timed out" in str(e):
                print("  FRED 응답 없음 → 나머지 건너뜀", file=sys.stderr)
                break
    return n + fetch_bls()


# FRED가 막히면 미국 노동통계국(BLS) 공개 API로 물가·고용만 받아요(키 없이 하루 25번).
BLS = {"CPIAUCSL": "CUSR0000SA0", "CPILFESL": "CUSR0000SA0L1E", "UNRATE": "LNS14000000", "PAYEMS": "CES0000000001"}


def fetch_bls():
    n = 0
    for fid, bid in BLS.items():
        path = DATA / "macro" / f"{fid}.csv"
        try:
            j = json.loads(get(f"https://api.bls.gov/publicAPI/v1/timeseries/data/{bid}", timeout=40))
            data = j["Results"]["series"][0]["data"]
            old = {}
            if path.exists():
                for l in path.read_text().splitlines()[1:]:
                    k, _, v = l.partition(",")
                    old[k] = v
            add = 0
            for r in data:
                if not r["period"].startswith("M") or r["period"] == "M13":
                    continue
                k = f"{r['year']}-{r['period'][1:]}-01"
                v = r["value"].replace(",", "")
                if old.get(k) != v:
                    old[k] = v
                    add += 1
            if add:
                path.write_text(f"observation_date,{fid}\n" + "".join(f"{k},{old[k]}\n" for k in sorted(old)))
                n += 1
            print(f"  BLS {fid}: {max(old)} 새 칸 {add}")
        except Exception as e:
            print(f"  BLS {fid}: 실패 {e}", file=sys.stderr)
    return n


_jar = http.cookiejar.CookieJar()
_op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_jar))
_crumb = None


def get(url, timeout=25):
    with _op.open(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def yahoo_crumb():
    global _crumb
    if _crumb is None:
        try:
            try:
                get("https://fc.yahoo.com/")
            except Exception:
                pass  # 404여도 쿠키는 받아요
            _crumb = get("https://query2.finance.yahoo.com/v1/test/getcrumb").decode().strip()
        except Exception as e:
            print(f"  야후 crumb 실패 {e}", file=sys.stderr)
            _crumb = ""
    return _crumb


def yahoo(sym):
    c = yahoo_crumb()
    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{sym}?range=3mo&interval=1d" + (f"&crumb={c}" if c else "")
    res = json.loads(get(url))["chart"]["result"][0]
    off = res["meta"].get("gmtoffset", 0)
    out = {}
    for t, v in zip(res.get("timestamp", []), res["indicators"]["quote"][0]["close"]):
        if v is not None:
            out[datetime.fromtimestamp(t + off, tz=timezone.utc).date().isoformat()] = round(float(v), 4)
    return out


def naver(code):
    """네이버 금융 일봉 (한국 종목·지수)."""
    x = get(f"https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=day&count=70&requestType=0").decode("euc-kr", "ignore")
    out = {}
    for d in re.findall(r'data="([^"]+)"', x):
        f = d.split("|")
        out[f"{f[0][:4]}-{f[0][4:6]}-{f[0][6:8]}"] = float(f[4])
    return out


def stooq(sym):
    x = get(f"https://stooq.com/q/d/l/?s={sym}&i=d").decode()
    out = {}
    for line in x.strip().splitlines()[1:][-70:]:
        f = line.split(",")
        if len(f) >= 5:
            out[f[0]] = float(f[4])
    return out


CNBC = {"SOX": ".SOX", "MU": "MU", "DEXKOUS": "KRW=", "SP500": ".SPX", "NASDAQCOM": ".IXIC", "DJI": ".DJI",
        "VIXCLS": ".VIX", "GOLD": "@GC.1", "DCOILWTICO": "@CL.1", "DXY": ".DXY", "EWY": "EWY", "KTB3Y": "KR3YT=RR", "KTB10Y": "KR10YT=RR", "JPYKRW": "JPYKRW="}
_cnbc = None


def cnbc(sid):
    """CNBC 시세(마지막 값 하나). 예전 값은 이미 쌓여 있어서 하루씩 덧붙여요."""
    global _cnbc
    if _cnbc is None:
        syms = "|".join(CNBC.values())
        j = json.loads(get("https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol?symbols="
                           + urllib.request.quote(syms) + "&requestMethod=itv&noform=1&partnerId=2&fund=1&exthrs=1&output=json&events=1"))
        _cnbc = {q["symbol"]: q for q in j["FormattedQuoteResult"]["FormattedQuote"]}
    q = _cnbc.get(CNBC[sid])
    if not q:
        return {}
    v = float(str(q["last"]).replace(",", "").replace("%", ""))
    d = str(q.get("last_time", ""))[:10]
    return {d: v} if len(d) == 10 else {}


NAVER = {"HYNIX": "000660", "SEC": "005930", "KOSPI": "KOSPI", "KOSDAQ": "KOSDAQ", "KPI200": "KPI200",
         "K_SEMCO": "009150", "K_HANMI": "042700", "K_HYUNDAI": "005380", "K_LGES": "373220", "K_SAMBIO": "207940",
         "K_HANWHA": "012450", "K_DOOSAN": "034020", "K_NAVER": "035420"}
STOOQ = {"SOX": "^sox", "MU": "mu.us", "DEXKOUS": "usdkrw", "SP500": "^spx", "NASDAQCOM": "^ndq", "DJI": "^dji",
         "EWY": "ewy.us", "GOLD": "gc.f", "DCOILWTICO": "cl.f", "DXY": "dx.f", "VIXCLS": "^vix"}


def fetch(sid, sym):
    tries = []
    if sid in NAVER:
        tries.append(("네이버", lambda: naver(NAVER[sid])))
    if sid in CNBC:
        tries.append(("CNBC", lambda: cnbc(sid)))
    tries.append(("야후", lambda: yahoo(sym)))
    if sid in STOOQ:
        tries.append(("stooq", lambda: stooq(STOOQ[sid])))
    for name, fn in tries:
        try:
            got = fn()
            if got:
                return got
        except Exception as e:
            print(f"  {sid} {name}: 실패 {e}", file=sys.stderr)
        time.sleep(1)
    return {}


def main():
    files = {}
    changed = fetch_fred()
    for sid, (sym, fn) in TICKERS.items():
        if fn not in files:
            f = DATA / fn
            files[fn] = json.loads(f.read_text()) if f.exists() else {"rows": []}
        rows = files[fn]["rows"]
        got = fetch(sid, sym)
        if not got:
            continue
        # 장중 값이 섞이지 않도록 오늘 날짜(해당 시장 기준)는 장 마감 뒤에만 반영:
        # 야후는 마감 전엔 오늘 칸을 현재가로 채우므로, 한국 종목은 15:40 KST 전이면 오늘 칸을 뺌.
        if sym.endswith(".KS") or sym in ("%5EKS11", "%5EKQ11", "%5EKS200"):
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
