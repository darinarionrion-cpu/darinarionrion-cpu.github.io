#!/usr/bin/env python3
"""투자 칸 글 4편의 본문을 데이터에서 만들어요.

  python3 tools/gen_invest.py   (그다음 python3 tools/build.py)

- tools/data/chips_series.json, kimjin_series.json : 일봉 시계열(맥 아침 모니터에서 복사)
- tools/data/ipo.json : 공모주 청약 일정
만드는 글(tools/src/posts/):
  hynix-forecast.html   하이닉스·삼성전자 내일 아침 예상판
  econ-calendar.html    경제일정 한 달 + 공모주
  rates-10y.html        금리·환율 10년
  oxford-2027.html      옥스퍼드 이코노믹스 2027 전망 정리
"""
import bisect, collections, html, json, math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
DATA, OUT = ROOT / "data", ROOT / "src" / "posts"
e = html.escape

rows = json.loads((DATA / "chips_series.json").read_text())["rows"] + json.loads((DATA / "kimjin_series.json").read_text())["rows"]
S = collections.defaultdict(dict)
for r in rows:
    if r.get("value") is not None:
        S[r["id"]][r["date"]] = float(r["value"])

AUTHOR = ('<div class="share"><button type="button" id="copy">링크 복사</button></div>\n'
          '<div class="author"><div class="av" data-art="beans"></div><div><b>Plus Ultra 에디터</b><p>더 멀리 가는 노마드의 여행·경제·투자 노트. '
          '리서치와 초안에 AI를 활용했고, 사람이 직접 확인·편집했습니다.</p></div></div>\n')
DISC = '<p class="disc">이 글은 정보 제공 목적이며 특정 종목의 매수·매도를 권유하지 않습니다. 투자 판단과 책임은 투자자 본인에게 있습니다.</p>\n</article>\n'


def top(crumb, title, sub, art, read, upd):
    return (f'<p class="crumb"><a href="/">홈</a> / <a href="/invest/">투자</a> / {crumb}</p>\n<article class="post">\n'
            f'<h1>{title}<span class="sub">{sub}</span></h1>\n'
            f'<div class="by"><span><b>Plus Ultra 에디터</b> · 숫자로 읽는 투자</span><span>읽는 시간 {read}분</span><span>업데이트 {upd}</span></div>\n'
            f'<div class="hero-art" data-art="{art}"></div>\n')


def tail(srcs):
    return ('\n<h2>함께 읽으면 좋은 글</h2>\n<div class="rel" id="rel"></div>\n' + AUTHOR +
            '\n<h3>출처</h3>\n<ul class="src">\n' + "".join(f"<li>{s}</li>\n" for s in srcs) + "</ul>\n" + DISC)


def fmt(v, d=0):
    return f"{v:,.{d}f}"


def kd(d):  # 2026-12-15 → 12/15(화)
    import datetime
    t = datetime.date.fromisoformat(d)
    return f"{t.month}/{t.day}({'월화수목금토일'[t.weekday()]})"


# ───────────────────────── 1. 하이닉스·삼성 예상판 ─────────────────────────
def forecast():
    def rets(k):
        d = sorted(S[k])
        return {d[i]: math.log(S[k][d[i]] / S[k][d[i - 1]]) for i in range(1, len(d))}
    R = {k: rets(k) for k in ["HYNIX", "SEC", "SOX", "MU"]}
    us, fx = sorted(R["SOX"]), sorted(S["DEXKOUS"])

    def before(lst, k):
        i = bisect.bisect_left(lst, k) - 1
        return lst[i] if i >= 0 else None

    out = {}
    for tgt in ["HYNIX", "SEC"]:
        X, Y, D = [], [], []
        for k in sorted(R[tgt]):
            u, f = before(us, k), before(fx, k)
            if not u or u not in R["MU"] or not f or fx.index(f) < 1:
                continue
            fr = math.log(S["DEXKOUS"][f] / S["DEXKOUS"][fx[fx.index(f) - 1]])
            X.append([1, R["SOX"][u], R["MU"][u], fr]); Y.append(R[tgt][k]); D.append((k, u))
        X, Y, W = np.array(X), np.array(Y), 120
        res = []
        for t in range(W, len(Y)):
            b = np.linalg.lstsq(X[t - W:t], Y[t - W:t], rcond=None)[0]
            res.append((D[t][0], D[t][1], float(X[t] @ b), float(Y[t]), X[t]))
        b = np.linalg.lstsq(X[-W:], Y[-W:], rcond=None)[0]
        dates = sorted(S[tgt])
        hist = []
        for k, u, p, y, x in res[-20:]:
            prev = S[tgt][dates[dates.index(k) - 1]]
            hist.append(dict(d=k, us=u, prev=prev, pred=prev * math.exp(p), act=S[tgt][k], pp=(math.exp(p) - 1) * 100,
                             ap=(math.exp(y) - 1) * 100, sox=(math.exp(x[1]) - 1) * 100, mu=(math.exp(x[2]) - 1) * 100, fx=(math.exp(x[3]) - 1) * 100))
        l60 = res[-60:]
        nxt = None
        u_last = us[-1]
        if u_last in R["MU"] and u_last > hist[-1]["us"] and u_last >= dates[-1]:
            f = fx[-1]
            fr = math.log(S["DEXKOUS"][f] / S["DEXKOUS"][fx[-2]])
            xv = np.array([1, R["SOX"][u_last], R["MU"][u_last], fr])
            pr = float(xv @ b)
            nxt = dict(us=u_last, base=S[tgt][dates[-1]], pp=(math.exp(pr) - 1) * 100, pred=S[tgt][dates[-1]] * math.exp(pr),
                       sox=(math.exp(xv[1]) - 1) * 100, mu=(math.exp(xv[2]) - 1) * 100, fx=(math.exp(fr) - 1) * 100)
        out[tgt] = dict(b=[float(v) for v in b], last=S[tgt][dates[-1]], lastd=dates[-1], hist=hist, nxt=nxt,
                        hit60=np.mean([np.sign(p) == np.sign(y) for _, _, p, y, _ in l60]) * 100,
                        mae60=np.mean([abs(math.exp(p) - math.exp(y)) for _, _, p, y, _ in l60]) * 100,
                        n=len(res))
    H, SE = out["HYNIX"], out["SEC"]
    h0 = H["hist"][-1]
    s0 = SE["hist"][-1]
    nm = {"HYNIX": "SK하이닉스", "SEC": "삼성전자"}

    def table(o, name):
        tr = "".join(
            f'<tr><td class="n">{kd(h["d"])}</td><td>{h["sox"]:+.2f}% · {h["mu"]:+.2f}%</td><td>{fmt(h["pred"])}원 ({h["pp"]:+.2f}%)</td>'
            f'<td>{fmt(h["act"])}원 ({h["ap"]:+.2f}%)</td><td>{"✓" if (h["pp"] >= 0) == (h["ap"] >= 0) else "✕"} {abs(h["ap"] - h["pp"]):.2f}%p</td></tr>'
            for h in reversed(o["hist"][-12:]))
        return (f'<table class="stack"><thead><tr><th>{name} 날짜</th><th>전날 밤 SOX · 마이크론</th><th>예상 종가</th><th>실제 종가</th><th>방향 · 차이</th></tr></thead>'
                f"<tbody>{tr}</tbody></table>")

    cfg = {k: dict(b=v["b"], last=v["last"], name=nm[k]) for k, v in out.items()}
    js = """<script>
(()=>{const C=%s;const $=i=>document.getElementById(i);
function calc(){const s=+$('in-sox').value/100,m=+$('in-mu').value/100,f=+$('in-fx').value/100;let h='';
for(const k of ['HYNIX','SEC']){const b=C[k].b,r=Math.exp(b[0]+b[1]*Math.log(1+s)+b[2]*Math.log(1+m)+b[3]*Math.log(1+f))-1;
h+=`<div class="kc"><b>${(r*100>=0?'+':'')+(r*100).toFixed(2)}%%</b><span>${C[k].name} 예상 ${Math.round(C[k].last*(1+r)).toLocaleString('ko-KR')}원 (기준 ${C[k].last.toLocaleString('ko-KR')}원)</span></div>`}
$('calc-out').innerHTML=h}
['in-sox','in-mu','in-fx'].forEach(i=>$(i).addEventListener('input',calc));calc();
const key='pu-vote-'+%s;const show=()=>{const v=localStorage.getItem(key);$('vote-msg').textContent=v?`내 예상: 내일 하이닉스 ${v}. 내일 오후 실제 값과 맞춰 보세요.`:'아직 고르지 않았어요.'};
document.querySelectorAll('[data-vote]').forEach(b=>b.addEventListener('click',()=>{localStorage.setItem(key,b.dataset.vote);show()}));show();})();
</script>""" % (json.dumps(cfg), json.dumps(H["lastd"]))

    if H["nxt"]:
        hn, sn = H["nxt"], SE["nxt"]
        nextblock = (f'<h2>다음 장 예상 ({kd(hn["us"])} 밤 미국 장 반영)</h2><div class="cards">'
                     f'<div class="kc"><b>{hn["pp"]:+.2f}%</b><span>SK하이닉스 예상 {fmt(hn["pred"])}원 (전날 {fmt(hn["base"])}원)</span></div>'
                     f'<div class="kc"><b>{sn["pp"]:+.2f}%</b><span>삼성전자 예상 {fmt(sn["pred"])}원 (전날 {fmt(sn["base"])}원)</span></div>'
                     f'<div class="kc"><b>{hn["sox"]:+.2f}%</b><span>SOX 반도체지수</span></div><div class="kc"><b>{hn["mu"]:+.2f}%</b><span>마이크론</span></div></div>'
                     '<p class="cap">한국 장이 끝나면(오후 4시쯤) 실제 값과 맞춰 아래 채점표에 들어가요.</p>')
    else:
        nextblock = '<p class="cap">다음 장 예상은 오늘 밤 미국 장이 끝난 뒤(한국 시간 아침 6시 40분쯤) 자동으로 올라와요.</p>'
    body = top("하이닉스 내일 아침 예상판", "SK하이닉스·삼성전자 내일 주가 예상판: 밤사이 미국 반도체로 미리 계산",
               f"{kd(H['lastd'])} 장 마감 기준 · 미국 반도체(SOX), 마이크론, 원달러 환율로 계산", "desk", 6, H["lastd"]) + f"""
<div class="sum">
<h2>핵심 요약</h2>
<ul>
<li>한국 반도체주는 <b>전날 밤 미국 반도체</b>를 따라가는 날이 많아요. 그래서 필라델피아 반도체지수(SOX), 마이크론, 원달러 환율로 내일 값을 미리 계산해 봤어요.</li>
<li>{kd(h0['d'])} 하이닉스 예상은 {fmt(h0['pred'])}원({h0['pp']:+.2f}%), 실제는 {fmt(h0['act'])}원({h0['ap']:+.2f}%)이었어요.</li>
<li>최근 60거래일 동안 <b>오를지 내릴지 방향은 {H['hit60']:.0f}%</b> 맞혔고, 하루 평균 {H['mae60']:.1f}%포인트 빗나갔어요. 큰 흐름은 잡지만 정확한 값은 못 맞혀요.</li>
<li>아래 계산기에 오늘 밤 미국 숫자를 넣으면 내일 예상값이 바로 나와요. 한국 야간선물 보는 법도 같이 정리했어요.</li>
</ul>
</div>

{nextblock}
<h2>지난 장 채점</h2>
<div class="cards">
<div class="kc"><b>{fmt(h0['act'])}원</b><span>하이닉스 {kd(h0['d'])} 종가 ({h0['ap']:+.2f}%), 예상 {h0['pp']:+.2f}%</span></div>
<div class="kc"><b>{fmt(s0['act'])}원</b><span>삼성전자 {kd(s0['d'])} 종가 ({s0['ap']:+.2f}%), 예상 {s0['pp']:+.2f}%</span></div>
<div class="kc"><b>{H['hit60']:.0f}%</b><span>하이닉스 방향 적중률, 최근 60거래일</span></div>
<div class="kc"><b>{SE['hit60']:.0f}%</b><span>삼성전자 방향 적중률, 최근 60거래일</span></div>
</div>

<h2>1. 내일 아침 계산기</h2>
<p>미국 장이 끝나면 네이버 증권이나 인베스팅닷컴에서 SOX와 마이크론 등락률, 원달러 환율 변화를 보고 넣어 보세요. 기본값은 {kd(h0['us'])} 밤 미국 숫자예요.</p>
<div class="calc">
<label>필라델피아 반도체(SOX) 등락률 %<input id="in-sox" type="number" step="0.1" value="{h0['sox']:.2f}"></label>
<label>마이크론 등락률 %<input id="in-mu" type="number" step="0.1" value="{h0['mu']:.2f}"></label>
<label>원달러 환율 변화 %<input id="in-fx" type="number" step="0.1" value="{h0['fx']:.2f}"></label>
</div>
<div class="cards" id="calc-out"></div>
<p class="cap">계산식: 최근 120거래일 동안 하이닉스·삼성전자 하루 등락률을 SOX, 마이크론, 환율 변화로 설명한 회귀식이에요. 하이닉스 기준 마이크론 1% → 약 {H['b'][2]:.2f}%, SOX 1% → 약 {H['b'][1]:.2f}%, 환율 1% 상승 → 약 {H['b'][3]:.2f}% 움직였어요.</p>

<h2>2. 내 예상 찍어 보기</h2>
<p>내일 하이닉스가 오를까요, 내릴까요? 눌러 두면 이 기기에만 저장돼요. 다른 사람 투표를 모아 보여주는 기능은 준비 중이에요.</p>
<div class="vote"><button type="button" data-vote="오른다">📈 오른다</button><button type="button" data-vote="보합">➖ 보합</button><button type="button" data-vote="내린다">📉 내린다</button></div>
<p class="cap" id="vote-msg"></p>

<h2>3. 최근 채점표</h2>
<h3>SK하이닉스</h3>
{table(H, 'SK하이닉스')}
<h3>삼성전자</h3>
{table(SE, '삼성전자')}
<p class="cap">예상 종가 = 전날 종가 × (1 + 계산한 등락률). ✓는 오를지 내릴지 방향이 맞은 날이에요. 종가는 정규장 기준 공개 일봉이고, 시간외 거래 값과 다를 수 있어요.</p>

<h2>4. 한국 야간선물도 같이 보세요</h2>
<p>한국거래소는 2025년 6월 9일부터 코스피200 선물을 밤에도 직접 거래해요. 밤에 움직인 값이 다음 날 아침 분위기를 미리 보여줘서, 위 계산기와 함께 보면 좋아요.</p>
<table class="stack"><thead><tr><th>항목</th><th>내용</th></tr></thead><tbody>
<tr><td class="n">거래 시간</td><td>저녁 6시 ~ 다음 날 아침 6시 (5시 50분부터 10분은 마감 단일가)</td></tr>
<tr><td class="n">어느 날 거래로 치나</td><td>밤 거래는 끝나는 날(다음 날) 거래로 쳐요</td></tr>
<tr><td class="n">기준 가격</td><td>전 거래일 정산가격. 가격 제한은 ±8%</td></tr>
<tr><td class="n">어디서 보나</td><td>증권사 앱(MTS)의 '야간선물'이나 'KOSPI200 선물' 화면</td></tr>
<tr><td class="n">주의할 점</td><td>밤에는 현물(주식) 시장이 닫혀 있어서, 야간선물 값이 그대로 다음 날 시초가가 되지는 않아요</td></tr>
</tbody></table>

<h2>흔한 실패 3가지</h2>
<div class="fail">
<div><h3>예상값을 정답으로 본다</h3><p>방향은 열 번에 여섯 번 정도 맞지만, 값은 하루 평균 {H['mae60']:.1f}%포인트 빗나가요. 참고용 숫자예요.</p></div>
<div><h3>한국 뉴스를 빼먹는다</h3><p>실적 발표, 정부 정책, 외국인 수급 같은 한국 쪽 소식은 미국 숫자에 안 들어 있어요.</p></div>
<div><h3>주말 이틀을 하루로 본다</h3><p>월요일 아침은 금요일 밤 미국 장과 주말 뉴스가 같이 반영돼요. 주말 사이 큰 소식이 있으면 차이가 커져요.</p></div>
</div>

<h2>체크리스트</h2>
<ul class="check">
<li>아침 6시 이후 SOX와 마이크론 등락률을 확인했다</li>
<li>원달러 환율이 밤사이 얼마나 움직였는지 봤다</li>
<li>코스피200 야간선물 마감 값을 봤다</li>
<li>오늘 한국 쪽 실적·정책 일정이 있는지 경제일정에서 확인했다</li>
</ul>

<h2>자주 묻는 질문</h2>
<details><summary>왜 SOX와 마이크론인가요?</summary><p>하이닉스와 삼성전자는 메모리 반도체 회사라, 미국 반도체 전체(SOX)와 같은 메모리 회사인 마이크론의 움직임을 가장 많이 따라가요.</p></details>
<details><summary>실시간으로 바뀌나요?</summary><p>아니요. 평일 아침 6시 40분쯤(미국 장 마감 뒤)과 오후 4시 10분쯤(한국 장 마감 뒤) 하루 두 번 자동으로 새로 계산해요. 실시간 값은 증권사 앱에서 보세요.</p></details>
<details><summary>코스피 예상은 없나요?</summary><p>코스피는 미국에 상장된 한국 ETF(EWY)와 환율로 계산하는 판을 다음에 붙일 예정이에요.</p></details>
""" + tail([
        "공개 일봉 시세: 필라델피아 반도체지수, Micron(MU), SK하이닉스(000660), 삼성전자(005930), 원달러 환율 (" + H["lastd"] + " 기준)",
        '<a href="https://braindetox.kr/posts/night_futures_kospi200_how_to_read.html">야간선물 보는 법: 코스피200 18시~06시 거래, 기준가격과 한계 (2026-11-26)</a>',
        "한국거래소, 코스피200 선물 야간시장 개설 (2025-06-09)",
    ]) + js
    (OUT / "hynix-forecast.html").write_text(body)
    return out


# ───────────────────────── 2. 경제일정 + 공모주 ─────────────────────────
CAL = [
    ("2026-12-15", "22:30", "미국", "11월 생산자물가(PPI)·12월 뉴욕주 제조업지수", "물가 압력이 이어지는지. 연준 1월 인상 기대와 연결"),
    ("2026-12-16", "22:30", "미국", "11월 소매판매", "소비가 버티는지"),
    ("2026-12-16", "23:45", "미국", "12월 S&P 글로벌 제조업·서비스 PMI(예비)", "경기 온도"),
    ("2026-12-17", "21:00", "영국", "영란은행 금리 결정", "시장은 0.25%p 인상 예상"),
    ("2026-12-17", "22:15", "유럽", "유럽중앙은행(ECB) 금리 결정 · 22:45 라가르드 기자회견", "시장은 0.25%p 인상 예상"),
    ("2026-12-17", "22:30", "미국", "12월 필라델피아 제조업지수·11월 수입물가", ""),
    ("2026-12-18", "06:00", "미국", "마이크론 1분기(9~11월) 실적", "메모리 업황. 하이닉스·삼성전자 다음 날 흐름"),
    ("2026-12-18", "08:30", "일본", "11월 근원 소비자물가", "일본은행 결정 직전 물가"),
    ("2026-12-18", "낮", "일본", "일본은행 금리 결정 · 15:30 우에다 총재 기자회견", "인상 여부, 엔화·엔캐리"),
    ("2026-12-19", "00:00", "미국", "12월 미시간대 소비자심리·기대인플레(확정)", ""),
    ("2026-12-19", "", "미국", "12월 선물·옵션 동시 만기(셋째 금요일, 18일 장)", "그날 변동성"),
    ("2026-12-23", "22:30", "미국", "3분기 GDP(3차)·11월 개인소득과 PCE 물가", "연준이 가장 보는 물가"),
    ("2026-12-25", "", "한국·미국", "성탄절 휴장", ""),
    ("2026-12-31", "", "한국", "증시 휴장(연말)", ""),
    ("2027-01-01", "", "한국", "새해 휴장 · 12월·연간 수출입동향(산업통상자원부, 보통 1일 발표)", "반도체 수출 증가율"),
    ("2027-01-08", "22:30", "미국", "12월 고용보고서", "실업률, 일자리 수"),
    ("2027-01-13", "22:30", "미국", "12월 소비자물가(CPI)", "1월 연준 회의 전 마지막 물가"),
    ("2027-01-28", "04:00", "미국", "연준(FOMC) 1월 회의 결과(1/26~27)", "추가 인상 여부"),
]


def calendar():
    ipo = json.loads((DATA / "ipo.json").read_text())
    up = [x for x in ipo if x["period"][:10].replace(".", "-") >= "2026-12-14"]
    up.sort(key=lambda x: x["period"])
    rows_ = "".join(f'<tr><td class="n">{kd(d)}{" " + t if t else ""}</td><td>{e(c)}</td><td>{e(w)}</td><td>{e(n)}</td></tr>' for d, t, c, w, n in CAL)
    iporows = "".join(
        f'<tr><td class="n">{e(x["name"])}</td><td>{x["period"][5:].replace(".", "/")}</td><td>{e(x["band"])}원</td>'
        f'<td>{e(x["price"]) + "원" if x["price"] != "-" else "미정"}</td><td>{e(x["broker"]).replace(",", ", ")}</td></tr>' for x in up)
    body = top("경제일정", "12월 셋째 주부터 한 달, 경제일정과 공모주 청약 일정 한눈에 보기",
               "2026년 12월 15일 ~ 2027년 1월 말 · 시각은 한국 시간", "desk", 5, "2026-12-15") + f"""
<div class="sum">
<h2>핵심 요약</h2>
<ul>
<li>이번 주는 <b>중앙은행 주간</b>이에요. 영국·유럽(12/17 밤), 일본(12/18 낮)이 금리를 정하고, 시장은 세 곳 모두 0.25%p 인상을 예상해요.</li>
<li>반도체는 <b>12/18 아침 6시 마이크론 실적</b>이 가장 커요. 하이닉스·삼성전자 그날 흐름을 가를 수 있어요.</li>
<li>연말엔 12/23 미국 PCE 물가, 새해엔 1/8 고용, 1/13 물가, 1/28 새벽 연준 결과 순서로 이어져요.</li>
<li>공모주는 12월 17~18일 피지티 청약 뒤, 1월 중순부터 BNK스팩4호, 태석광학, 이나인페이 등이 줄줄이 있어요.</li>
</ul>
</div>

<h2>핵심 숫자 4개</h2>
<div class="cards">
<div class="kc"><b>4.00~4.25%</b><span>미국 기준금리, 12/10 0.25%p 인상</span></div>
<div class="kc"><b>3.25%</b><span>한국 기준금리, 11/26 0.25%p 인상</span></div>
<div class="kc"><b>12/18</b><span>마이크론 실적·일본은행 결정이 겹치는 날</span></div>
<div class="kc"><b>{len(up)}종목</b><span>12/14 이후 청약하는 공모주</span></div>
</div>

<h2>1. 날짜별 경제일정</h2>
<table class="stack"><thead><tr><th>날짜·시각</th><th>나라</th><th>일정</th><th>볼 것</th></tr></thead><tbody>{rows_}</tbody></table>
<p class="cap">확인일 2026-12-15. 미국 지표 시각은 노동통계국·상무부 일정표, 이번 주 해외 일정은 주간 경제일정 보도 기준이에요. 일본은행 발표 시각은 회의에 따라 달라져요. 한국은행 2027년 금리 결정 날짜는 아직 공지 전이에요.</p>

<h2>2. 공모주 청약 일정</h2>
<table class="stack"><thead><tr><th>종목</th><th>청약일</th><th>희망 가격</th><th>확정 공모가</th><th>주관사</th></tr></thead><tbody>{iporows}</tbody></table>
<p class="cap">확인일 2026-12-15. 청약 일정은 공모주 정보 사이트와 증권사 공지 기준이고, 바뀔 수 있어요. 청약 전에 증권사 공지와 투자설명서를 꼭 확인하세요.</p>

<h2>흔한 실패 3가지</h2>
<div class="fail">
<div><h3>시각을 미국 시간으로 본다</h3><p>미국 물가·고용은 한국 시간 밤 10시 30분에 나와요. 연준 결과는 새벽 4시예요.</p></div>
<div><h3>휴장일을 깜빡한다</h3><p>12/25, 12/31, 1/1엔 한국 증시가 쉬어요. 공모주 환불일도 밀릴 수 있어요.</p></div>
<div><h3>공모주 증거금 날짜를 놓친다</h3><p>같은 날 청약이 겹치면 증거금이 한쪽에 묶여요. 환불일을 먼저 보세요.</p></div>
</div>

<h2>체크리스트</h2>
<ul class="check">
<li>12/17 밤 유럽, 12/18 낮 일본 금리 결정을 달력에 넣었다</li>
<li>12/18 아침 마이크론 실적을 확인할 계획을 세웠다</li>
<li>청약할 공모주의 주관사 계좌가 있는지 봤다</li>
<li>연말 휴장일(12/25, 12/31, 1/1)을 확인했다</li>
</ul>

<h2>자주 묻는 질문</h2>
<details><summary>이 일정은 언제 새로 바뀌나요?</summary><p>매주 일요일 저녁, 다음 주 일정으로 다시 정리해요.</p></details>
<details><summary>공모주 청약은 어디서 하나요?</summary><p>표의 주관사(증권사) 앱에서 해요. 대부분 청약 전날까지 계좌를 만들어 두어야 해요.</p></details>
""" + tail([
        '<a href="https://economybloc.com/article/130586/">이코노미블록, 주간경제일정: 영국·유럽·일본 금리 결정, 미국 PPI·오라클·마이크론 실적 (2026-12)</a>',
        '<a href="https://varianzz.com/insights/us-economic-calendar-2026-12">12월 미국 주요 경제지표 발표 일정(한국 시간)</a>',
        '<a href="https://www.bls.gov/schedule/">미국 노동통계국 발표 일정</a> · <a href="https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm">연준 회의 일정</a>',
        '<a href="https://news.mtn.co.kr/article/2026121004035058669">머니투데이방송, 미 연준 기준금리 0.25%p 인상 (2026-12-10)</a>',
        '<a href="https://news.mtn.co.kr/article/2026112609414523981">머니투데이방송, 한은 기준금리 0.25%p 인상, 연 3.25% (2026-11-26)</a>',
        '<a href="https://ipokorea.kr/ipo-calendar/2026/12">2026년 12월 공모주 일정</a> · 38커뮤니케이션 공모주 청약 일정',
    ])
    (OUT / "econ-calendar.html").write_text(body)


# ───────────────────────── 3. 금리·환율 10년 ─────────────────────────
YEARS = list(range(2016, 2027))
FED = [0.75, 1.50, 2.50, 1.75, 0.25, 0.25, 4.50, 5.50, 4.50, 3.75, 4.25]   # 연말 기준금리 상단
BOK = [1.25, 1.50, 1.75, 1.25, 0.50, 1.00, 3.25, 3.50, 3.00, 2.50, 3.25]   # 연말 한국 기준금리
UST10_OLD = {2016: 2.45, 2017: 2.40, 2018: 2.69, 2019: 1.92, 2020: 0.93}
KRW_OLD = {2016: 1207.7, 2017: 1071.4, 2018: 1115.7, 2019: 1157.8, 2020: 1086.3}


def yearend(k):
    ye = {}
    for d in sorted(S[k]):
        ye[int(d[:4])] = S[k][d]
    return ye


def linechart(series, w=640, h=230, unit="%", dec=2, label=""):
    """series: [(이름, 색, [(x0..1, v)])]"""
    vals = [v for _, _, pts in series for _, v in pts]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = (max(lo - pad, 0) if lo >= 0 else lo - pad), hi + pad
    X = lambda x: 44 + x * (w - 60)
    Y = lambda v: 14 + (hi - v) / (hi - lo) * (h - 44)
    g = ""
    for i in range(5):
        v = lo + (hi - lo) * i / 4
        g += f'<line x1="44" x2="{w - 16}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#e5e7eb"/><text x="38" y="{Y(v) + 4:.1f}" text-anchor="end" font-size="11" fill="#6b7280">{v:,.{dec}f}</text>'
    lines = ""
    for name, col, pts in series:
        p = " ".join(f"{X(x):.1f},{Y(v):.1f}" for x, v in pts)
        lines += f'<polyline points="{p}" fill="none" stroke="{col}" stroke-width="2.2" stroke-linejoin="round"/>'
        x, v = pts[-1]
        lines += f'<circle cx="{X(x):.1f}" cy="{Y(v):.1f}" r="3.5" fill="{col}"/>'
    legend = "".join(f'<span><i style="background:{c}"></i>{n}</span>' for n, c, _ in series)
    return (f'<figure class="chart"><svg viewBox="0 0 {w} {h}" role="img" aria-label="{e(label)}">{g}{lines}{{XL}}</svg>'
            f'<figcaption class="lg">{legend}</figcaption></figure>'), X, h


def rates():
    u10, krw = yearend("DGS10"), yearend("DEXKOUS")
    U10 = [UST10_OLD.get(y, u10.get(y)) for y in YEARS]
    KRW = [KRW_OLD.get(y, krw.get(y)) for y in YEARS]
    n = len(YEARS) - 1
    pos = lambda i: i / n
    c1, X, h = linechart([("미국 기준금리", "#1d2b4f", [(pos(i), v) for i, v in enumerate(FED)]),
                          ("한국 기준금리", "#c49a3c", [(pos(i), v) for i, v in enumerate(BOK)]),
                          ("미국 국채 10년", "#0f766e", [(pos(i), v) for i, v in enumerate(U10)])], label="한미 기준금리와 미국 10년물, 2016~2026 연말")
    xl = "".join(f'<text x="{X(pos(i)):.1f}" y="{h - 8}" text-anchor="middle" font-size="11" fill="#6b7280">{str(y)[2:]}</text>' for i, y in enumerate(YEARS))
    c1 = c1.replace("{XL}", xl)
    c2, X, h = linechart([("원달러 환율", "#b45309", [(pos(i), v) for i, v in enumerate(KRW)])], unit="원", dec=0, label="원달러 환율 연말, 2016~2026")
    c2 = c2.replace("{XL}", "".join(f'<text x="{X(pos(i)):.1f}" y="{h - 8}" text-anchor="middle" font-size="11" fill="#6b7280">{str(y)[2:]}</text>' for i, y in enumerate(YEARS)))

    # 5년 일별(주 1회 표본): 미국 2년·10년
    def weekly(k):
        d = sorted(S[k])
        return [(x, S[k][x]) for i, x in enumerate(d) if i % 5 == 0 or i == len(d) - 1]
    w10, w2 = weekly("DGS10"), weekly("DGS2")
    d0, d1 = w10[0][0], w10[-1][0]
    import datetime
    t0, t1 = datetime.date.fromisoformat(d0), datetime.date.fromisoformat(d1)
    fr = lambda d: (datetime.date.fromisoformat(d) - t0).days / (t1 - t0).days
    c3, X, h = linechart([("미국 국채 10년", "#0f766e", [(fr(d), v) for d, v in w10]), ("미국 국채 2년", "#7c3aed", [(fr(d), v) for d, v in w2])],
                         label="미국 국채 2년·10년 금리, 최근 5년")
    c3 = c3.replace("{XL}", "".join(f'<text x="{X(fr(f"{y}-01-02")):.1f}" y="{h - 8}" text-anchor="middle" font-size="11" fill="#6b7280">{y}</text>'
                                    for y in range(2022, 2027)))
    trs = "".join(f'<tr><td class="n">{y}</td><td>{f:.2f}%</td><td>{b:.2f}%</td><td>{f - b:+.2f}%p</td><td>{u:.2f}%</td><td>{fmt(k, 1)}원</td></tr>'
                  for y, f, b, u, k in zip(YEARS, FED, BOK, U10, KRW))
    last10, last2 = w10[-1][1], w2[-1][1]
    body = top("금리·환율 10년", "한미 기준금리·미국 국채·원달러 환율 10년 그래프로 보기",
               "2016~2026 연말 숫자와 최근 5년 국채 금리 흐름", "desk", 6, "2026-12-15") + f"""
<div class="sum">
<h2>핵심 요약</h2>
<ul>
<li>10년 사이 미국 기준금리는 <b>0.25%에서 5.50%까지</b> 올랐다가 내렸고, 2026년엔 다시 올라 지금 4.00~4.25%예요.</li>
<li>한국 기준금리는 2026년 11월 3.25%로 올랐어요. 미국과 차이는 <b>{FED[-1] - BOK[-1]:.2f}%포인트</b>예요(상단 기준).</li>
<li>미국 국채 10년 금리는 {kd(w10[-1][0])} {last10:.2f}%로 5년 사이 높은 편이에요. 2년물은 {last2:.2f}%예요.</li>
<li>원달러 환율은 2024년 말 1,467원까지 갔다가 지금 1,340원 근처로 내려왔어요.</li>
</ul>
</div>

<h2>핵심 숫자 4개</h2>
<div class="cards">
<div class="kc"><b>4.25%</b><span>미국 기준금리 상단 (2026-12-10 인상)</span></div>
<div class="kc"><b>3.25%</b><span>한국 기준금리 (2026-11-26 인상)</span></div>
<div class="kc"><b>{last10:.2f}%</b><span>미국 국채 10년 ({w10[-1][0]})</span></div>
<div class="kc"><b>{fmt(KRW[-1], 0)}원</b><span>원달러 환율 ({sorted(S['DEXKOUS'])[-1]})</span></div>
</div>

<h2>1. 한미 기준금리와 미국 10년물, 10년</h2>
{c1}
<p class="cap">해마다 연말 값이에요(2026년은 12월 중순 값). 미국 기준금리는 목표 범위의 위쪽 숫자예요.</p>

<h2>2. 원달러 환율, 10년</h2>
{c2}
<p class="cap">2016~2020년은 서울 외환시장 연말 종가, 2021년부터는 공개 일별 환율의 연말 값이에요.</p>

<h2>3. 미국 국채 2년·10년, 최근 5년</h2>
{c3}
<p class="cap">일별 값을 1주에 하나씩 뽑아 그렸어요. 2년물이 10년물보다 높으면(역전) 경기 둔화 신호로 많이 읽어요.</p>

<h2>4. 연도별 표</h2>
<table class="stack"><thead><tr><th>연말</th><th>미국 기준금리</th><th>한국 기준금리</th><th>한미 차이</th><th>미국 10년물</th><th>원달러</th></tr></thead><tbody>{trs}</tbody></table>

<h2>흔한 실패 3가지</h2>
<div class="fail">
<div><h3>기준금리와 시장금리를 헷갈린다</h3><p>대출 금리는 기준금리보다 국채 같은 시장금리를 더 빨리 따라가요.</p></div>
<div><h3>한미 금리 차만 본다</h3><p>환율은 금리 차 말고도 수출, 위험 회피 심리가 같이 움직여요.</p></div>
<div><h3>한 해만 보고 판단한다</h3><p>10년 그래프로 보면 지금 금리가 높은지 낮은지 감이 와요.</p></div>
</div>

<h2>자주 묻는 질문</h2>
<details><summary>숫자는 언제 새로 넣나요?</summary><p>금리 결정이 있을 때와 매달 초에 새로 넣어요.</p></details>
<details><summary>물가도 볼 수 있나요?</summary><p>미국 11월 소비자물가는 전년비 3.7%, 근원 2.9%였어요(2026-12-10 발표). 물가 10년 그래프도 다음에 붙일게요.</p></details>
""" + tail([
        '<a href="https://www.federalreserve.gov/monetarypolicy/openmarket.htm">연준, 기준금리 변경 이력</a>',
        '<a href="https://www.bok.or.kr/portal/singl/baseRate/list.do?dataSeCd=01&menuNo=200643">한국은행, 기준금리 변동 추이</a>',
        "미국 재무부 국채 금리(DGS2·DGS10), 원달러 환율 공개 일별 시세 (2021-12 ~ 2026-12)",
        '<a href="https://news.mtn.co.kr/article/2026121004035058669">미 연준 기준금리 0.25%p 인상 (2026-12-10)</a> · <a href="https://news.mtn.co.kr/article/2026112609414523981">한은 기준금리 연 3.25% (2026-11-26)</a>',
    ])
    (OUT / "rates-10y.html").write_text(body)


# ───────────────────────── 4. 옥스퍼드 2027 ─────────────────────────
def oxford():
    body = top("옥스퍼드 2027 전망", "옥스퍼드 이코노믹스 2027 전망 총정리: AI 거품 아니다, 그런데 꺾이면 반도체가 먼저",
               "최근 발간 보고서 6편 · 2026년 11월 18일 ~ 12월 10일", "desk", 9, "2026-12-15") + """
<div class="sum">
<h2>핵심 요약</h2>
<ul>
<li>옥스퍼드 이코노믹스는 <b>2027년 세계 경제 성장률을 3.0%</b>로 봐요. 2026년 2.8%보다 조금 높아요. AI 인프라 투자가 경기를 받쳐 준다는 판단이에요.</li>
<li>미국은 <b>2027년 2.5% 성장</b>으로, 시장 평균 예상 2.1%보다 높게 봐요. 다만 근원 물가도 예상보다 높게 남는다고 봐요.</li>
<li>같은 그룹 알파인매크로는 "AI는 거품이 아니다"라고 했지만, 건설이 느려지면 <b>반도체가 가장 약하다</b>고 짚었어요.</li>
<li>AI 붐이 꺼지는 시나리오에선 <b>전자부품 → 자동차·기계 → 철강·화학</b> 순서로 맞아요. 한국 수출의 두 기둥(반도체·자동차)이 모두 들어 있어요.</li>
</ul>
</div>

<h2>핵심 숫자 4개</h2>
<div class="cards">
<div class="kc"><b>3.0%</b><span>2027 세계 성장률 전망 (2026년 2.8%)</span></div>
<div class="kc"><b>2.5%</b><span>2027 미국 성장률 전망, 시장 평균 2.1%</span></div>
<div class="kc"><b>4.6%</b><span>2027 중국 성장률 전망, 시장 평균보다 높음</span></div>
<div class="kc"><b>6,000만 명</b><span>2030년 미국 비만약(GLP-1) 사용자 전망</span></div>
</div>

<h2>1. 세계: 2027년 3.0%, AI 투자가 받친다</h2>
<p>12월 8일 나온 세계 경제 전망 미리보기에서 옥스퍼드는 2027년 세계 성장률을 3.0%로 봤어요. 2026년은 2.8%로 추정해요. 200개 넘는 나라를 한 모델로 묶어 매달 다시 계산한 숫자예요.</p>
<p>가장 큰 버팀목은 AI 인프라 투자예요. 다만 올해 주식시장이 AI 관련 뉴스에 크게 흔들렸고, AI 주식이 오래 빠지는 경우를 걱정하는 목소리도 함께 적었어요.</p>

<h2>2. 미국: 좋은 해, 그런데 엔진이 하나</h2>
<p>11월 21일 「미국 2027 핵심 주제」에서 옥스퍼드는 2027년 미국 성장률을 <b>2.5%</b>로 봤어요(2026년 2.4%). 시장 평균 2.1%보다 높고, 이 보고서에서 가장 자신 있는 판단이라고 했어요.</p>
<table class="stack"><thead><tr><th>주제</th><th>옥스퍼드가 본 것</th></tr></thead><tbody>
<tr><td class="n">AI 건설</td><td>AI 밖 경제도 살아나지만 성장은 여전히 AI에 기대요. AI 주식을 가진 가계의 소비가 경기를 받쳐요.</td></tr>
<tr><td class="n">끈적한 물가</td><td>에너지 충격, 공급 병목, 탄탄한 경기 때문에 근원 물가가 예상보다 높게 남아요.</td></tr>
<tr><td class="n">재정</td><td>의회가 나뉘어 셧다운·부채한도 싸움이 이어지고, 2028년 선거 전 국방·의료 지출이 늘 수 있어요.</td></tr>
<tr><td class="n">다음 침체의 씨앗</td><td>빚으로 한 투자, 약한 소기업 고용, 아직 시작 안 한 AI 구조조정 때문에 다음 침체는 더 아플 수 있어요.</td></tr>
</tbody></table>
<p>미국 수석 이코노미스트 마이클 피어스는 11월 메모에 「이카로스가 태양을 향해 날고 있다」는 제목을 붙였어요. 2027년은 좋지만 경기가 후반부에 와 있고, 기업들이 주로 불황 때 구조조정을 하는 만큼 AI발 고용 조정은 "거의 시작도 안 했다"고 했어요.</p>

<h2>3. AI: 거품은 아니지만 반도체는 조심</h2>
<p>12월 10일 그룹사 알파인매크로의 「2027 AI 전망: 판돈을 건 게임」은 AI 건설이 거품이 아니고, 과잉 건설 걱정은 이르다고 봤어요. 근거는 이래요.</p>
<ul>
<li>토큰(AI 사용 단위) 값이 내려가고 모델 회사끼리 경쟁할수록 사용량이 늘어 <b>AI 총지출은 오히려 커져요</b>.</li>
<li>학습용 계산과 분산 추론 수요가 같이 늘고, 토큰 판매 밖의 새 수익원이 생겨요.</li>
<li>큰 클러스터가 유리해져 <b>네트워크와 전력</b>의 값어치가 올라가요. 구형 장비는 생각보다 오래 쓰여요.</li>
<li>2027년 유리한 쪽: 하이퍼스케일러(빅테크 클라우드), AI 인프라, 전력망, 사이버보안.</li>
<li>약한 쪽: 건설이 "더 느리게, 더 오래" 가면 <b>반도체 쪽이 가장 취약</b>해요.</li>
</ul>

<h2>4. AI 붐이 꺼지면 누가 먼저 맞나</h2>
<p>11월 20일 시나리오 보고서는 AI 데이터센터 붐이 최근 세계 성장의 큰 기둥이었다고 하면서, 위로도 아래로도 불확실성이 커졌다고 봤어요. 아래쪽 위험은 자금 조달 부담, 높은 주가, 전력망 병목, 데이터센터 건설 반대 여론이에요.</p>
<div class="bars" aria-label="AI 하방 시나리오에서 먼저 맞는 순서">
<div class="bar"><span>① 전자부품·기판</span><div class="tr"><i class="hi" style="width:68%"><em>미국·아시아에 집중</em></i></div></div>
<div class="bar"><span>② 자동차</span><div class="tr"><i style="width:58%"><em>자산이 줄면 큰 소비부터</em></i></div></div>
<div class="bar"><span>③ 기계</span><div class="tr"><i style="width:48%"><em>투자 감소</em></i></div></div>
<div class="bar"><span>④ 철강·화학</span><div class="tr"><i style="width:38%"><em>앞 산업 수요 감소</em></i></div></div>
</div>
<p class="cap">막대 길이는 순서를 보여주는 그림이에요. 보고서 공개 요약에는 피해 크기(%)가 없어요.</p>
<p>한국에 대입하면 반도체와 자동차, 수출의 두 기둥이 모두 목록 위쪽에 있어요. 그래서 한국 투자자에겐 "AI가 계속 간다"는 기본 전망만큼 "꺾이면 어디가 먼저 맞나"를 같이 보는 게 중요해요.</p>

<h2>5. 중국과 비만약, 옆에서 볼 숫자</h2>
<table class="stack"><thead><tr><th>보고서</th><th>숫자</th><th>뜻</th></tr></thead><tbody>
<tr><td class="n">중국 2027 핵심 주제 (11/30)</td><td>성장률 4.6%, 무역흑자 세계 GDP의 1% 근처, 민간투자 3년째 감소</td><td>첨단 산업과 전통 산업이 갈리는 K자 경제가 깊어지고, 위안화는 천천히 오를 압력</td></tr>
<tr><td class="n">미국 비만약의 경제 효과 (12/1)</td><td>사용자 2030년 6,000만 명, 식비 연 약 500달러↓, 옷값 200달러↑, 매달 최대 8,000명 노동시장 복귀</td><td>식품 소비가 가장 위험하고, 재정에는 2034년 180억 달러 부담(적자 +0.9%)</td></tr>
</tbody></table>

<h2>6. 어느 쪽으로 가는지 가르는 신호</h2>
<table class="stack"><thead><tr><th>확인할 것</th><th>기본 경로</th><th>위험 경로</th><th>언제</th></tr></thead><tbody>
<tr><td class="n">빅테크 설비투자 계획</td><td>2027년에도 증가</td><td>삭감·연기</td><td>1월 말~2월 실적</td></tr>
<tr><td class="n">데이터센터 자금 조달</td><td>회사채·사모 조달 원활</td><td>중단 사례 늘어남</td><td>수시</td></tr>
<tr><td class="n">한국 반도체 수출</td><td>증가율 유지</td><td>두 달 연속 둔화</td><td>매월 1일 수출입동향</td></tr>
<tr><td class="n">마이크론 다음 분기 전망</td><td>가격·마진 유지</td><td>공급과잉 경고</td><td>12/18 실적</td></tr>
</tbody></table>

<h2>흔한 실패 3가지</h2>
<div class="fail">
<div><h3>"거품 아니다"만 읽는다</h3><p>같은 보고서가 반도체는 가장 취약하다고 적었어요. 두 문장을 같이 읽어야 해요.</p></div>
<div><h3>미국 숫자를 한국에 그대로 옮긴다</h3><p>한국은 수출 구조가 전자·자동차에 몰려 있어서 하방 시나리오에 더 민감해요.</p></div>
<div><h3>공개 요약을 본문으로 착각한다</h3><p>옥스퍼드 본문은 신청서를 내야 받을 수 있어요. 이 글은 공개 요약을 정리한 거예요.</p></div>
</div>

<h2>자주 묻는 질문</h2>
<details><summary>옥스퍼드 이코노믹스는 어떤 곳인가요?</summary><p>영국의 경제 분석·전망 회사예요. 200개 넘는 나라를 하나로 엮은 세계 경제 모델로 매달 전망을 내요. 옥스퍼드 대학 산하 기관은 아니에요.</p></details>
<details><summary>원문은 어디서 보나요?</summary><p>아래 출처 링크의 공개 페이지에서 요약을 볼 수 있고, 전체 보고서는 이름·회사를 적는 신청서를 내면 받을 수 있어요.</p></details>
""" + tail([
        '<a href="https://www.oxfordeconomics.com/resource/world-economic-prospects-preview/">Oxford Economics, World Economic Prospects preview (2026-12-08)</a>',
        '<a href="https://www.oxfordeconomics.com/resource/us-key-themes-2027/">Oxford Economics, US Key Themes 2027 (2026-11-21)</a>',
        '<a href="https://fortune.com/2026/11/18/recession-vulnerabilities-oxford-economics-ai-debt-hiring/">Fortune, Oxford Economics의 마이클 피어스 침체 경고 (2026-11-18)</a>',
        '<a href="https://www.oxfordeconomics.com/resource/2027-ai-outlook-playing-for-keeps/">Oxford Economics(Alpine Macro), 2027 AI Outlook: Playing For Keeps (2026-12-10)</a>',
        '<a href="https://www.oxfordeconomics.com/resource/auto-and-machinery-among-the-hardest-hit-in-ai-downside-scenario/">Oxford Economics, Auto and machinery among the hardest hit in AI downside scenario (2026-11-20)</a>',
        '<a href="https://www.oxfordeconomics.com/resource/china-key-themes-2027/">Oxford Economics, China Key Themes 2027 (2026-11-30)</a>',
        '<a href="https://www.oxfordeconomics.com/resource/us-tipping-the-scales-the-economic-impact-of-glp-1s/">Oxford Economics, US Tipping the scales: the economic impact of GLP-1s (2026-12-01)</a>',
    ])
    (OUT / "oxford-2027.html").write_text(body)




# ───────────────────────── 5. 이은택식 지표 그래프 ─────────────────────────
def fred(name):
    d = {}
    for line in (DATA / "macro" / f"{name}.csv").read_text().splitlines()[1:]:
        try:
            k, v = line.split(",")
            d[k] = float(v)
        except ValueError:
            pass
    return d


def monthly(d):
    m = collections.defaultdict(list)
    for k, v in d.items():
        m[k[:7]].append(v)
    return {k: sum(v) / len(v) for k, v in sorted(m.items())}


def chart(left, right=None, start="2016-10", end="2026-12", label="", ldec=1, rdec=1, w=640, h=240, zero=False):
    """left/right: [(이름, 색, {YYYY-MM: 값})]  왼쪽·오른쪽 축이 따로예요."""
    import datetime
    t0 = datetime.date.fromisoformat(start + "-01"); t1 = datetime.date.fromisoformat(end + "-01")
    fx = lambda k: (datetime.date.fromisoformat(k[:7] + "-01") - t0).days / (t1 - t0).days
    X = lambda x: 48 + x * (w - 100)

    def scale(series):
        vals = [v for _, _, s in series for k, v in s.items() if start <= k[:7] <= end]
        lo, hi = min(vals), max(vals)
        if zero:
            lo = min(lo, 0)
        p = (hi - lo) * 0.08 or 1
        lo, hi = lo - p, hi + p
        return lo, hi, (lambda v: 14 + (hi - v) / (hi - lo) * (h - 44))
    g, lines = "", ""
    lo, hi, Y = scale(left)
    for i in range(5):
        v = lo + (hi - lo) * i / 4
        g += f'<line x1="48" x2="{w - 52}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#e5e7eb"/><text x="42" y="{Y(v) + 4:.1f}" text-anchor="end" font-size="11" fill="#6b7280">{v:,.{ldec}f}</text>'
    if lo < 0 < hi:
        g += f'<line x1="48" x2="{w - 52}" y1="{Y(0):.1f}" y2="{Y(0):.1f}" stroke="#9ca3af" stroke-dasharray="3 3"/>'
    for n, c, s in left:
        pts = " ".join(f"{X(fx(k)):.1f},{Y(v):.1f}" for k, v in s.items() if start <= k[:7] <= end)
        lines += f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="2" stroke-linejoin="round"/>'
    if right:
        lo2, hi2, Y2 = scale(right)
        for i in range(5):
            v = lo2 + (hi2 - lo2) * i / 4
            g += f'<text x="{w - 46}" y="{Y2(v) + 4:.1f}" font-size="11" fill="#6b7280">{v:,.{rdec}f}</text>'
        for n, c, s in right:
            pts = " ".join(f"{X(fx(k)):.1f},{Y2(v):.1f}" for k, v in s.items() if start <= k[:7] <= end)
            lines += f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="2" stroke-dasharray="5 3" stroke-linejoin="round"/>'
    y0, y1 = int(start[:4]), int(end[:4])
    step = 2 if y1 - y0 > 6 else 1
    xl = "".join(f'<text x="{X(fx(f"{y}-01")):.1f}" y="{h - 8}" text-anchor="middle" font-size="11" fill="#6b7280">{y}</text>'
                 for y in range(y0 + 1, y1 + 1, step) if f"{y}-01" >= start)
    lg = "".join(f'<span><i style="background:{c}"></i>{n} (왼쪽)</span>' if right else f'<span><i style="background:{c}"></i>{n}</span>' for n, c, _ in left)
    lg += "".join(f'<span><i style="background:{c}"></i>{n} (오른쪽, 점선)</span>' for n, c, _ in (right or []))
    return (f'<figure class="chart"><svg viewBox="0 0 {w} {h}" role="img" aria-label="{e(label)}">{g}{lines}{xl}</svg>'
            f'<figcaption class="lg">{lg}</figcaption></figure>')


def yoy(m):
    ks = sorted(m)
    return {k: (m[k] / m[p] - 1) * 100 for k in ks for p in [f"{int(k[:4]) - 1}{k[4:]}"] if p in m}


def mom(m):
    ks = sorted(m)
    return {ks[i]: (m[ks[i]] / m[ks[i - 1]] - 1) * 100 for i in range(1, len(ks))}


def macro():
    cpi, core = monthly(fred("CPIAUCSL")), monthly(fred("CPILFESL"))
    sticky, sticky_xs = monthly(fred("CORESTICKM159SFRBATL")), monthly(fred("CRESTKCPIXSLTRM159SFRBATL"))
    d10, d2 = fred("DGS10"), fred("DGS2")
    spread = monthly({k: d10[k] - d2[k] for k in d10 if k in d2})
    baa = monthly(fred("BAA10Y"))
    orders = yoy(monthly(fred("AMTMNO")))
    sox = monthly({k: v for k, v in S["SOX"].items()})
    soxy = yoy(sox)
    hy = monthly({k: v for k, v in S["BAMLH0A0HYM2"].items()})
    last = lambda m: (sorted(m)[-1], m[sorted(m)[-1]])
    cm, ck = mom(cpi), mom(core)
    c1 = chart([("CPI 전월비", "#1d2b4f", cm), ("근원 CPI 전월비", "#c49a3c", ck)], start="2016-10", end="2026-11", label="미국 CPI 전월비 10년", ldec=1, zero=True)
    c2 = chart([("끈적한 근원물가", "#1d2b4f", sticky), ("끈적한 물가(주거비 제외)", "#0f766e", sticky_xs)], start="2016-10", end="2026-11", label="애틀랜타 연준 끈적한 물가 10년", ldec=1)
    c3 = chart([("10년물 − 2년물", "#7c3aed", spread)], start="2016-10", end="2026-12", label="미국 장단기 금리차 10년", ldec=1, zero=True)
    c4 = chart([("필라델피아 반도체(SOX) 전년비 %", "#0f766e", soxy)], [("하이일드 스프레드 %p", "#b91c1c", hy)], start="2023-01", end="2026-12", label="반도체와 하이일드 스프레드", ldec=0, rdec=1)
    c5 = chart([("제조업 신규주문 전년비 %", "#1d2b4f", orders)], [("SOX 전년비 %", "#0f766e", soxy)], start="2022-12", end="2026-12", label="신규주문과 반도체", ldec=0, rdec=0)
    c6 = chart([("Baa 회사채 − 10년물 %p", "#b91c1c", baa)], start="2016-10", end="2026-12", label="회사채 스프레드 10년", ldec=1)
    lc, lk, ls, lsx, lsp, lb, lo, lhy = last(cm), last(ck), last(sticky), last(sticky_xs), last(spread), last(baa), last(orders), last(hy)
    body = top("물가·금리·반도체 지표 그래프", "물가·금리·반도체를 한 줄로 잇는 지표 6개, 10년 그래프로 보기",
               "KB증권 이은택 연구원 리포트에 자주 나오는 지표를 FRED 숫자로 다시 그렸어요", "desk", 7, "2026-12-15") + f"""
<div class="sum">
<h2>핵심 요약</h2>
<ul>
<li>KB증권 이은택 연구원은 "자금조달 ← 자본공급자 ← 금리 ← 인플레이션" 순서로 시장을 읽어요. 물가가 금리를 움직이고, 금리가 돈 빌려주는 쪽의 태도를 바꾸고, 그게 AI·반도체 투자 자금에 닿는다는 거예요.</li>
<li>그 순서에 나오는 지표 6개를 미국 연준 데이터(FRED)로 10년치 다시 그렸어요.</li>
<li>최근 숫자: CPI 전월비 {lc[1]:.2f}%({lc[0]}), 끈적한 물가(주거비 제외) {lsx[1]:.1f}%, 장단기 금리차 {lsp[1]:+.2f}%p, 하이일드 스프레드 {lhy[1]:.2f}%p.</li>
<li>반도체지수 전년비가 꺾일 때 하이일드 스프레드가 같이 벌어지는지가 핵심 확인 포인트예요.</li>
</ul>
</div>

<h2>핵심 숫자 4개</h2>
<div class="cards">
<div class="kc"><b>{lc[1]:.2f}%</b><span>미국 CPI 전월비 ({lc[0]})</span></div>
<div class="kc"><b>{lsx[1]:.1f}%</b><span>끈적한 물가, 주거비 제외 ({lsx[0]})</span></div>
<div class="kc"><b>{lsp[1]:+.2f}%p</b><span>미국 10년물 − 2년물 ({lsp[0]})</span></div>
<div class="kc"><b>{lhy[1]:.2f}%p</b><span>하이일드 스프레드 ({lhy[0]})</span></div>
</div>

<h2>1. 물가: CPI 전월비</h2>
{c1}
<p>전년비보다 빨리 방향을 보여주는 게 전월비예요. 2022년 여름 이후 내려왔다가 2026년 에너지 충격 때 다시 높아졌어요. 0.2% 근처면 1년에 2%대, 0.3%를 넘으면 3%대 물가 속도예요.</p>

<h2>2. 물가가 넓게 퍼졌나: 끈적한 물가</h2>
{c2}
<p>애틀랜타 연준의 '끈적한 물가'는 가격을 자주 안 바꾸는 품목만 모은 물가예요. 한 번 오르면 잘 안 내려와서, 물가가 넓게 퍼졌는지 볼 때 써요. 주거비를 뺀 선(초록)이 오르면 집값 말고 다른 곳까지 물가가 번졌다는 뜻이에요.</p>

<h2>3. 금리: 장단기 금리차</h2>
{c3}
<p>10년물에서 2년물을 뺀 값이에요. 2022~2024년 마이너스(역전)였다가 지금은 플러스로 돌아왔어요. 단기금리가 크게 오르면서 차이가 줄어드는지(평탄화), 장기금리가 같이 오르는지를 함께 봐요.</p>

<h2>4. 자본공급자의 태도: 회사채 스프레드</h2>
{c6}
<p>신용이 낮은 회사가 국채보다 이자를 얼마나 더 내야 하는지예요. 벌어지면 돈 빌려주는 쪽이 겁을 먹었다는 신호예요. 2020년 코로나 때 크게 튀었어요.</p>

<h2>5. 반도체와 하이일드 스프레드</h2>
{c4}
<p>하이일드 스프레드가 벌어질 때 반도체지수도 같이 꺾이는 경우가 많았어요. AI 데이터센터는 빚으로 짓는 몫이 커서, 돈을 빌리기 어려워지면 반도체 주문이 먼저 흔들려요.</p>

<h2>6. 주문은 버티나: 제조업 신규주문과 반도체</h2>
{c5}
<p>반도체 사이클을 먼저 알려 주는 건 주문이에요. 주가의 속도(반도체지수 전년비)는 크게 줄었는데 주문이 버티면 두 선이 엇갈려요. 다음 달 주문이 다시 오르는지가 엇갈림을 푸는 열쇠예요.</p>

<h2>흔한 실패 3가지</h2>
<div class="fail">
<div><h3>한 지표만 본다</h3><p>물가 → 금리 → 스프레드 → 반도체 순서로 이어서 봐야 신호가 겹치는지 보여요.</p></div>
<div><h3>전년비만 본다</h3><p>방향은 전월비가 먼저 보여줘요. 특히 기저효과가 클 땐 전월비를 같이 보세요.</p></div>
<div><h3>그래프 날짜를 안 본다</h3><p>물가와 주문은 한 달 늦게 나와요. 이 글의 숫자는 2026년 10~11월까지예요.</p></div>
</div>

<h2>자주 묻는 질문</h2>
<details><summary>이은택 연구원 리포트 원문은 어디서 보나요?</summary><p>KB증권 리서치(KB Think)에서 볼 수 있어요. 이 글은 리포트를 옮긴 게 아니라, 리포트에 자주 나오는 공개 지표를 다시 그린 거예요.</p></details>
<details><summary>숫자는 언제 새로 넣나요?</summary><p>미국 물가 발표(매달 중순) 뒤에 새로 넣어요.</p></details>
""" + tail([
        '<a href="https://fred.stlouisfed.org/series/CPIAUCSL">FRED, CPIAUCSL·CPILFESL (미국 노동통계국)</a>',
        '<a href="https://www.atlantafed.org/research/inflationproject/stickyprice">애틀랜타 연준, Sticky Price CPI</a>',
        '<a href="https://fred.stlouisfed.org/series/DGS10">FRED, DGS10·DGS2</a> · <a href="https://fred.stlouisfed.org/series/BAA10Y">BAA10Y</a> · <a href="https://fred.stlouisfed.org/series/BAMLH0A0HYM2">ICE BofA 하이일드 스프레드</a>',
        '<a href="https://fred.stlouisfed.org/series/AMTMNO">FRED, 제조업 신규주문 AMTMNO (미국 인구조사국)</a>',
        "필라델피아 반도체지수(SOX) 일별 종가",
        '<a href="https://kbthink.com/">KB증권 리서치</a>',
    ])
    (OUT / "macro-chain.html").write_text(body)


# ───────────────────────── 6. 국책연구원 보고서: 대만 ─────────────────────────
def taiwan():
    body = top("국책연구원 보고서", "대만 경제 8.68% 성장, 한국에 주는 숙제: 국책연구원 보고서 쉽게 읽기",
               "대외경제정책연구원(KIEP) · KDI 경제정보센터 게재 · 2026-07-02", "desk", 4, "2026-12-15").replace("숫자로 읽는 투자", "보고서 쉽게 읽기") + """
<div class="sum">
<h2>핵심 요약</h2>
<ul>
<li>대만은 2025년 <b>8.68%</b> 성장했어요. 2010년 이후 15년 만에 가장 높아요.</li>
<li>TSMC를 중심으로 파운드리, 첨단 패키징, 장비·소재, 전자부품이 AI 투자 흐름에 올라탄 덕분이에요.</li>
<li>대신 AI·반도체 한쪽으로 몰린 성장, 미국 의존, 에너지 취약성이 같이 커졌어요.</li>
<li>보고서는 한국에 HBM-파운드리 연계, 첨단 패키징, 재생에너지 협력을 숙제로 줬어요.</li>
</ul>
</div>

<h2>핵심 숫자</h2>
<div class="cards">
<div class="kc"><b>8.68%</b><span>대만 2025년 경제성장률</span></div>
<div class="kc"><b>15년</b><span>2010년 이후 최고</span></div>
</div>

<h2>1. 왜 이렇게 컸나</h2>
<p>보고서는 대만이 AI 투자 사이클에 '편입'됐다고 봐요. 칩을 만드는 파운드리만이 아니라 칩을 쌓는 첨단 패키징, 장비와 소재, 서버에 들어가는 전자부품까지 한 줄로 엮여 있어서, 미국 빅테크가 데이터센터에 돈을 쓰면 대만 전체가 같이 커지는 구조예요.</p>

<h2>2. 커지는 그림자 세 가지</h2>
<table class="stack"><thead><tr><th>위험</th><th>뜻</th></tr></thead><tbody>
<tr><td class="n">한쪽 쏠림</td><td>ICT 제조업 비중이 매우 크고, 기술 밖 제조업은 정체하거나 매출이 줄어 양극화가 심해져요.</td></tr>
<tr><td class="n">미국 의존</td><td>성장률과 수출 증가율이 거의 같이 움직이고, 미국 빅테크 설비투자에 따라 흔들려요.</td></tr>
<tr><td class="n">에너지</td><td>미국-이란 전쟁으로 생긴 에너지 위기가 대만의 약점을 드러냈어요. 재생에너지 확보가 핵심 과제가 됐어요.</td></tr>
</tbody></table>

<h2>3. 한국에 주는 숙제</h2>
<ul>
<li>메모리(한국)와 파운드리·패키징(대만)을 묶는 공급망에서 HBM-파운드리 연계, 첨단 패키징, 장비·소재, AI 서버 부품 협력 넓히기</li>
<li>에너지 구조가 비슷한 만큼 재생에너지 분야에서 양자 협력 키우기</li>
<li>대만을 AI 시대 제조업 재편의 사례로 보고, 경쟁력은 배우되 쏠림의 위험은 미리 대비하기</li>
</ul>
<p>한국도 11월 수출의 51.8%가 반도체였어요. 대만이 겪는 '한쪽 쏠림'은 남의 이야기가 아니에요.</p>
""" + tail([
        '<a href="https://eiec.kdi.re.kr/policy/domesticView.do?ac=0000206027">KDI 경제정보센터, 최근 대만경제 고성장 특징과 한국에 대한 시사점 (KIEP, 2026-07-02)</a>',
        '<a href="https://eiec.kdi.re.kr/">KDI 경제교육·정보센터</a>',
    ])
    (OUT / "taiwan-kiep.html").write_text(body)


if __name__ == "__main__":
    o = forecast()
    calendar()
    rates()
    oxford()
    macro()
    taiwan()
    print("hynix", o["HYNIX"]["hit60"], o["HYNIX"]["mae60"], "sec", o["SEC"]["hit60"])
