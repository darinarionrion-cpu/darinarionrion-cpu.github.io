"""오늘의 지표판 (/invest/markets/) 만들기.

숫자는 tools/data/ 의 시계열(update_prices.py 가 평일 아침·오후 자동으로 받음)에서 읽어요.
- 일별: chips_series.json, kimjin_series.json, markets_series.json
- 월·분기: macro/<FRED id>.csv
결과: tools/src/markets-board.html (build.py 가 /invest/markets/ 로 씀)
"""
import collections, datetime, html, json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
e = html.escape

S = collections.defaultdict(dict)
for fn in ("chips_series.json", "kimjin_series.json", "markets_series.json"):
    p = DATA / fn
    if p.exists():
        for r in json.loads(p.read_text())["rows"]:
            if r.get("value") is not None:
                S[r["id"]][r["date"]] = float(r["value"])


def fred(fid):
    p = DATA / "macro" / f"{fid}.csv"
    d = {}
    if not p.exists():
        return d
    for line in p.read_text().splitlines()[1:]:
        try:
            k, v = line.split(",")
            d[k] = float(v)
        except ValueError:
            pass
    return d


RED, BLUE, GRAY = "#d23c3c", "#2f62d6", "#8a8f98"


def kd(d):
    t = datetime.date.fromisoformat(d)
    return f"{t.month}/{t.day}({'월화수목금토일'[t.weekday()]})"


def spark(vals, color, w=150, h=34):
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    rng = (hi - lo) or 1
    pts = " ".join(f"{i * w / (len(vals) - 1):.1f},{h - 2 - (v - lo) / rng * (h - 4):.1f}" for i, v in enumerate(vals))
    return f'<svg class="sp" viewBox="0 0 {w} {h}" preserveAspectRatio="none"><polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.6"/></svg>'


def card(name, sid, unit="", dec=2, pre="", src="", tag="", pct=True):
    d = S.get(sid)
    if not d or len(d) < 2:
        return f'<div class="mc"><div class="nm">{e(name)}</div><div class="v muted">자동 갱신 뒤 채워져요</div><div class="ft">{e(src)}</div></div>'
    ks = sorted(d)
    last, prev = d[ks[-1]], d[ks[-2]]
    ch = last - prev
    chp = ch / prev * 100 if prev else 0
    col = RED if ch > 0 else BLUE if ch < 0 else GRAY
    arrow = "▲" if ch > 0 else "▼" if ch < 0 else "–"
    chg = f"{arrow} {abs(chp):.2f}%" if pct else f"{arrow} {abs(ch):.2f}%p"
    vals = [d[k] for k in ks[-60:]]
    t = f'<span class="tg">{e(tag)}</span>' if tag else ""
    return (f'<div class="mc"><div class="nm">{e(name)}{t}</div>'
            f'<div class="v">{pre}{last:,.{dec}f}{unit}</div>'
            f'<div class="ch" style="color:{col}">{chg}</div>{spark(vals, col)}'
            f'<div class="ft">기준 {kd(ks[-1])} · {e(src)}</div></div>')


def yoy(d, lag=12):
    ks = sorted(d)
    out = {}
    for i in range(lag, len(ks)):
        if d[ks[i - lag]]:
            out[ks[i]] = (d[ks[i]] / d[ks[i - lag]] - 1) * 100
    return out


def mlabel(k, q=False):
    y, m = int(k[:4]), int(k[5:7])
    return f"{y}년 {(m - 1) // 3 + 1}분기" if q else f"{y}년 {m}월"


def mcard(name, d, unit="%", dec=1, src="", q=False, up_bad=True, fmtv=None, note=""):
    """월·분기 지표 카드: 값 + 직전 대비 화살표 + 두 점 선."""
    if len(d) < 2:
        return ""
    ks = sorted(d)
    last, prev = d[ks[-1]], d[ks[-2]]
    ch = last - prev
    col = RED if ch > 0 else BLUE if ch < 0 else GRAY
    arrow = "▲" if ch > 0 else "▼" if ch < 0 else "–"
    f = fmtv or (lambda v: f"{v:,.{dec}f}{unit}")
    unit_ch = "%p" if unit == "%" else ""
    chs = f"{arrow} {abs(ch):,.{dec}f}{unit_ch}" if not fmtv else f"{arrow} {f(abs(ch)).lstrip('+')}"
    y0, y1 = (14, 4) if ch > 0 else (4, 14) if ch < 0 else (9, 9)
    two = (f'<svg class="two" viewBox="0 0 60 18"><line x1="4" y1="{y0}" x2="54" y2="{y1}" stroke="{col}" stroke-width="2"/>'
           f'<circle cx="4" cy="{y0}" r="2.5" fill="#c7cbd1"/><circle cx="54" cy="{y1}" r="3.5" fill="{col}"/></svg>')
    bar = col if True else ""
    return (f'<div class="mc mm" style="border-top-color:{bar}"><div class="nm">{e(name)}</div><div class="v">{f(last)}</div>'
            f'{f"<div class=nt>{e(note)}</div>" if note else ""}'
            f'<div class="row">{two}<span style="color:{col}">{chs} · 직전 {f(prev)}</span></div>'
            f'<div class="ft">{mlabel(ks[-1], q)} · {e(src)}</div></div>')


def last(d):
    ks = sorted(d)
    return (ks[-1], d[ks[-1]]) if ks else (None, None)


def ago(d, days):
    ks = sorted(d)
    if not ks:
        return None
    lim = (datetime.date.fromisoformat(ks[-1]) - datetime.timedelta(days=days)).isoformat()
    old = [k for k in ks if k <= lim]
    return d[old[-1]] if old else None


def build():
    cpi, core = fred("CPIAUCSL"), fred("CPILFESL")
    pce, cpce = fred("PCEPI"), fred("PCEPILFE")
    cpi_y, core_y, pce_y, cpce_y = yoy(cpi), yoy(core), yoy(pce), yoy(cpce)
    unrate, payems, gdp = fred("UNRATE"), fred("PAYEMS"), fred("A191RL1Q225SBEA")
    nfp = {k: (payems[k] - payems[p]) for p, k in zip(sorted(payems), sorted(payems)[1:])}
    fedt = fred("DFEDTARU")

    # ── 1. 시장 카드
    kr = "".join([card("코스피", "KOSPI", dec=2, src="시세"), card("코스닥", "KOSDAQ", dec=2, src="시세"),
                  card("SK하이닉스", "HYNIX", unit="원", dec=0, src="KRX 종가"), card("삼성전자", "SEC", unit="원", dec=0, src="KRX 종가"),
                  card("원/달러", "DEXKOUS", unit="원", dec=2, src="시세"),
                  card("한국 ETF (EWY)", "EWY", pre="$", dec=2, src="뉴욕 상장", tag="밤사이 한국"),
                  card("코스피200", "KPI200", src="네이버 금융"),
                  card("국고채 3년", "KTB3Y", unit="%", dec=3, src="CNBC", pct=False),
                  card("국고채 10년", "KTB10Y", unit="%", dec=3, src="CNBC", pct=False),
                  card("원/엔 (100엔)", "JPYKRW", unit="원", dec=2, src="CNBC")])
    big = "".join(card(n, k, unit="원", dec=0, src="KRX 종가") for n, k in [
        ("삼성전기", "K_SEMCO"), ("한미반도체", "K_HANMI"), ("현대차", "K_HYUNDAI"), ("LG에너지솔루션", "K_LGES"),
        ("삼성바이오로직스", "K_SAMBIO"), ("한화에어로스페이스", "K_HANWHA"), ("두산에너빌리티", "K_DOOSAN"), ("NAVER", "K_NAVER")])
    us = "".join([card("S&P 500", "SP500", src="시세"), card("나스닥", "NASDAQCOM", src="시세"),
                  card("다우", "DJI", src="시세"), card("필라델피아 반도체", "SOX", src="시세"),
                  card("마이크론", "MU", pre="$", src="시세"), card("VIX 공포지수", "VIXCLS", src="시세")])
    cm = "".join([card("WTI 원유", "DCOILWTICO", pre="$", src="시세"), card("금", "GOLD", pre="$", src="시세"),
                  card("달러인덱스", "DXY", src="시세"), card("미국채 10년", "DGS10", unit="%", src="FRED", pct=False),
                  card("미국채 2년", "DGS2", unit="%", src="FRED", pct=False),
                  card("하이일드 스프레드", "BAMLH0A0HYM2", unit="%", src="FRED · 높을수록 불안", pct=False)])

    # ── 2. 미국 경제 지표 카드
    infl = "".join([mcard("미국 CPI (전년비)", cpi_y, src="BLS"), mcard("미국 근원 CPI (전년비)", core_y, src="BLS"),
                    mcard("미국 PCE 물가 (전년비)", pce_y, src="BEA"), mcard("미국 근원 PCE (전년비)", cpce_y, src="BEA")])
    grow = "".join([mcard("미국 실질 GDP (연율)", gdp, src="BEA", q=True),
                    mcard("미국 실업률", unrate, src="BLS"),
                    mcard("비농업 고용 (월간 증감)", nfp, src="BLS", fmtv=lambda v: f"{v:+,.0f}천 명" if v < 0 or True else "")])

    # ── 3. 판 세 개
    # (1) 4계절: 성장(실질 GDP 직전 대비, 실업률 3개월 변화) × 물가(CPI 전년비 3개월 변화)
    def chg(d, n):
        ks = sorted(d)
        return d[ks[-1]] - d[ks[-1 - n]] if len(ks) > n else 0
    nfp3 = sum(nfp[k] for k in sorted(nfp)[-3:]) / 3 if len(nfp) >= 3 else 0
    g = (1 if chg(gdp, 1) > 0 else -1 if gdp else (1 if nfp3 > 100 else -1)) + (1 if chg(unrate, 3) < 0 else -1 if chg(unrate, 3) > 0 else 0)
    p = 1 if chg(cpi_y, 3) > 0 else -1
    quad = {(1, 1): "과열", (1, -1): "좋은 성장", (-1, 1): "스태그플레이션", (-1, -1): "디플레 둔화"}
    gq = 1 if g >= 0 else -1
    now = quad[(gq, p)]
    cell = lambda nm: f'<div class="q{" on" if nm == now else ""}">{nm}{"<i>지금</i>" if nm == now else ""}</div>'
    four = (f'<div class="pn"><h3>지금 4칸 중 <b>{now}</b> 쪽</h3><p class="s">성장 × 물가 4계절 판</p>'
            f'<div class="qa">↑ 물가 오름</div><div class="qg">{cell("스태그플레이션")}{cell("과열")}{cell("디플레 둔화")}{cell("좋은 성장")}</div>'
            f'<div class="qa">← 성장 식음 · 성장 붙음 →</div>'
            f'<p class="s">성장 신호: {("GDP " + ("+" if chg(gdp, 1) > 0 else "−")) if gdp else ("고용 3개월 평균 " + ("+" if nfp3 > 100 else "−"))} · 실업률 {"−" if chg(unrate, 3) < 0 else "+"} (3개월) / '
            f'물가 신호: CPI 전년비 {"+" if p > 0 else "−"} (3개월). 실업률은 오르면 성장 −로 셉니다.</p></div>')

    if len(unrate) < 4:
        four = '<div class="pn"><h3>4계절 판</h3><p class="s">GDP·실업률이 자동 갱신으로 들어오면 채워져요</p></div>'

    # (2) 돈줄
    rows, tight = [], 0
    def line(nm, d, days, unit, dec, tighten_up=True):
        nonlocal tight
        k, v = last(d)
        o = ago(d, days)
        if v is None or o is None:
            return f'<tr><td>{nm}</td><td class="r muted">—</td><td></td></tr>'
        c = v - o
        up = c > 0.0001 if unit != "원" else c > 0.5
        dn = c < -0.0001 if unit != "원" else c < -0.5
        tag = ("조임", "t") if (up and tighten_up) or (dn and not tighten_up) else ("풀림", "l") if (up or dn) else ("그대로", "z")
        tight += 1 if tag[1] == "t" else -1 if tag[1] == "l" else 0
        col = RED if c > 0 else BLUE if c < 0 else GRAY
        ar = "▲" if c > 0 else "▼" if c < 0 else "–"
        return (f'<tr><td>{nm}</td><td class="r" style="color:{col}">{ar} {abs(c):,.{dec}f}{unit if unit == "원" else "%p"}</td>'
                f'<td><span class="b {tag[1]}">{tag[0]}</span></td></tr>')
    rows.append(line("미국 기준금리 (석 달 전 대비)", fedt, 92, "%", 2))
    rows.append(line("미국채 10년 (1주 전 대비)", S["DGS10"], 7, "%", 2))
    rows.append(line("미국채 2년 (1주 전 대비)", S["DGS2"], 7, "%", 2))
    rows.append(line("원/달러 (오르면 달러 강세)", S["DEXKOUS"], 7, "원", 1))
    rows.append(line("하이일드 스프레드 (1주 전 대비)", S["BAMLH0A0HYM2"], 7, "%", 2))
    k10, v10 = last(S["DGS10"])
    kc, vc = last(cpi_y)
    real = v10 - vc if v10 is not None and vc is not None else None
    lvl = "빡빡" if real is not None and real > 1 else "보통" if real is not None and real > 0 else "느슨"
    rows.append(f'<tr class="bold"><td>실질금리 (10년물 − CPI)</td><td class="r">{real:.2f}%</td><td><span class="b {"t" if lvl == "빡빡" else "l"}">{lvl}</span></td></tr>' if real is not None else "")
    way = "조이는 쪽" if tight > 0 else "푸는 쪽" if tight < 0 else "제자리"
    money = (f'<div class="pn"><h3>돈줄: 요즘 <b>{way}</b> · 수준은 {lvl}</h3><p class="s">중앙은행 + 국채 + 달러 + 신용</p>'
             f'<table class="mt">{"".join(rows)}</table>'
             f'<p class="s">방향은 표에 적힌 기간 대비예요. 수준은 실질금리가 1%를 넘으면 빡빡으로 봐요.</p></div>')

    # (3) 금리 vs 명목 성장
    kg, vg = last(gdp)
    nom = (vg + vc) if vg is not None and vc is not None else None
    if v10 is not None and nom is not None:
        mx = max(v10, nom, 0.1)
        heavy = v10 > nom
        rg = (f'<div class="pn"><h3>금리 {v10:.2f}% {">" if heavy else "<"} 성장 {nom:.1f}% · {"빚이 무거워지는 쪽" if heavy else "빚이 가벼워지는 쪽"}</h3>'
              f'<p class="s">빚 사이클 체크</p>'
              f'<div class="bar"><span>미국채 10년 금리</span><div><i style="width:{v10 / mx * 100:.0f}%;background:#5b45d6"></i><b>{v10:.2f}%</b></div></div>'
              f'<div class="bar"><span>명목 성장 (실질 GDP + CPI)</span><div><i style="width:{nom / mx * 100:.0f}%;background:#5cc9a7"></i><b>{nom:.1f}%</b></div></div>'
              f'<p class="s">금리가 명목 성장보다 높으면 빚 부담이 커져요. 여기선 명목 성장을 실질 GDP(분기)와 CPI(월)로 어림했어요.</p></div>')
    else:
        rg = ""

    stamp = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
    css = """<style>
.mb{--r:#d23c3c;--b:#2f62d6}
.mb .tabs{display:flex;gap:8px;flex-wrap:wrap;margin:4px 0 14px}.mb .tabs a{padding:8px 14px;border-radius:99px;border:1px solid var(--line);font-size:14px;font-weight:700;text-decoration:none;color:var(--ink)}.mb .tabs a.on{background:#0b0b0c;color:#fff;border-color:#0b0b0c}
.mb .hd{display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap;margin:8px 0 6px}
.mb h1{font-size:clamp(26px,4vw,36px);font-weight:800;letter-spacing:-.04em;margin:0}
.mb .lead{color:var(--sub);margin:6px 0 0}
.mb .live{font-size:13px;color:#2f62d6;border:1px solid #dbe3f7;border-radius:99px;padding:6px 12px;background:#f5f8ff;white-space:nowrap}
.mb h2{display:flex;align-items:center;gap:10px;font-size:20px;font-weight:800;margin:40px 0 14px}
.mb h2 .no{display:inline-grid;place-items:center;width:28px;height:28px;border-radius:50%;background:#5cc9a7;color:#fff;font-size:14px}
.mb h2 small{font-size:14px;color:var(--sub);font-weight:500}
.mb .g{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:14px}
.mb .mc{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 18px;display:flex;flex-direction:column;gap:4px;min-width:0}
.mb .mc .nm{font-size:14px;color:var(--sub);font-weight:600;display:flex;justify-content:space-between;gap:6px;align-items:center}
.mb .mc .tg{font-size:11px;background:#fff3e0;color:#9a5b00;border-radius:99px;padding:2px 8px;font-weight:700}
.mb .mc .v{font-size:26px;font-weight:800;letter-spacing:-.02em;font-variant-numeric:tabular-nums}
.mb .mc .v.muted{font-size:15px;color:var(--sub);font-weight:500}
.mb .mc .ch{font-weight:700;font-variant-numeric:tabular-nums}
.mb .mc .sp{width:100%;height:34px;margin:4px 0}
.mb .mc .ft{font-size:12px;color:var(--sub);margin-top:auto}
.mb .mm{border-top:4px solid #ccc}
.mb .mm .nt{font-size:13px;color:var(--sub)}
.mb .mm .row{display:flex;align-items:center;gap:8px;font-weight:700;font-size:14px;margin:6px 0}
.mb .mm .two{width:60px;height:18px;flex:none}
.mb .pns{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:14px}
.mb .pn{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px 20px}
.mb .pn h3{font-size:18px;margin:0 0 2px}.mb .pn .s{font-size:13px;color:var(--sub);margin:4px 0 10px}
.mb .qa{text-align:center;color:var(--sub);font-size:14px;margin:6px 0}
.mb .qg{display:grid;grid-template-columns:1fr 1fr;gap:8px;max-width:340px;margin:0 auto}
.mb .q{border:1px solid var(--line);border-radius:10px;min-height:74px;padding:8px;text-align:center;color:var(--sub);font-size:14px;position:relative}
.mb .q.on{background:#e6f7f1;border-color:#5cc9a7;color:var(--ink);font-weight:700}
.mb .q i{display:block;font-style:normal;margin-top:10px;font-size:13px}
.mb .q i:before{content:"";display:block;width:22px;height:22px;border-radius:50%;background:#5cc9a7;border:2px solid #1d2b4f;margin:0 auto 4px}
.mb table.mt{width:100%;border-collapse:collapse;font-size:14px}
.mb .mt td{padding:8px 4px;border-bottom:1px dashed var(--line)}.mb .mt .r{text-align:right;font-weight:700;white-space:nowrap}
.mb .mt tr.bold td{font-weight:800}
.mb .b{font-size:12px;border-radius:6px;padding:2px 8px;font-weight:700;white-space:nowrap}
.mb .b.t{background:#fde8e8;color:#b42323}.mb .b.l{background:#e3f5ee;color:#13795b}.mb .b.z{background:#f1f2f4;color:#6b7280}
.mb .bar{margin:12px 0}.mb .bar span{font-size:14px;color:var(--sub)}.mb .bar div{display:flex;align-items:center;gap:10px;margin-top:4px}
.mb .bar i{display:block;height:30px;border-radius:6px}.mb .bar b{font-size:20px}
.mb .note{font-size:13px;color:var(--sub);margin-top:28px;line-height:1.7}
</style>"""
    out = f"""{css}
<div class="mb">
<nav class="tabs"><a class="on" href="/invest/markets/">오늘의 지표판</a><a href="/invest/desk-2026-12-15/">투자 데스크 · 차트·채점판·글감 타임라인</a><a href="/invest/hynix-forecast/">하이닉스 내일 예상판</a><a href="/invest/econ-calendar/">경제일정·공모주</a></nav>
<div class="hd"><div><h1>오늘의 지표판</h1><p class="lead">시장 숫자와 미국 경제 지표를 한 장에. 빨강은 오름, 파랑은 내림이에요.</p></div>
<span class="live">● 평일 아침 6:40 · 오후 4:10 자동 갱신 · 마지막 {stamp} KST</span></div>
<h2><span class="no">1</span>한국 시장 <small>코스피 · 반도체 · 환율</small></h2><div class="g">{kr}</div>
<h2><span class="no">1-2</span>한국 대형주 <small>반도체 · 자동차 · 2차전지 · 바이오 · 방산 · 원전 · 인터넷</small></h2><div class="g">{big}</div>
<h2><span class="no">2</span>미국 시장 <small>밤사이 뉴욕</small></h2><div class="g">{us}</div>
<h2><span class="no">3</span>원자재 · 금리 · 신용 <small>돈의 값</small></h2><div class="g">{cm}</div>
<h2><span class="no">4</span>물가 <small>4계절 판의 세로축</small></h2><div class="g">{infl}</div>
<h2><span class="no">5</span>성장 · 고용 <small>4계절 판의 가로축</small></h2><div class="g">{grow}</div>
<h2><span class="no">6</span>세 장의 판 <small>지금 경제는 어디쯤</small></h2><div class="pns">{four}{money}{rg}</div>
<p class="note">작은 그래프는 최근 60거래일이에요. 기준 날짜가 지표마다 달라요(한국 장은 오후, 미국 장은 다음 날 아침에 갱신). 숫자 출처: 시세, FRED(미국 세인트루이스 연준), BLS, BEA.
<br><a href="/invest/hynix-forecast/">하이닉스·삼성 내일 예상판 →</a> · <a href="/invest/rates-10y/">금리 10년 →</a> · <a href="/invest/macro-chain/">지표 6개 10년 그래프 →</a></p>
</div>"""
    (ROOT / "src" / "markets-board.html").write_text(out)
    print("markets board ok")


if __name__ == "__main__":
    build()
