#!/usr/bin/env python3
"""Plus Ultra 사이트 생성기.

원본(tools/src/)을 읽어 저장소 맨 위에 정적 페이지를 만들어요.
  python3 tools/build.py
- crema-ko.html : 크레마노트 한글판(Claude 아티팩트). 글마다 /notes/<id>/ 페이지가 생겨요.
- tasting-en.html : 영문판 → /en/
- kumamoto.html : 구마모토 웹 잡지 → /travel/kumamoto/ (사진은 travel/kumamoto/img/)
새 글·칸은 아래 SECTIONS, EXTRA 목록에 넣으면 홈·목록·사이트맵에 같이 붙어요.
"""
import html, json, re, subprocess, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "tools" / "src"
SITE = {
    "name": "Plus Ultra",
    "ko": "플루스 울트라",
    "url": "https://darinarionrion-cpu.github.io",
    "line": "더 멀리 가는 노마드의 여행·경제·투자 노트",
}
TODAY = datetime.date.today().isoformat()

# 회원가입·유료 구독(메일리). 대리나가 메일리 가입 후 받은 주소를 url에 넣으면 버튼이 켜져요.
#   url   : 메일리 구독 페이지 (예 https://maily.so/plusultra)
#   trial : 무료 체험 일수 (메일리 구독 설정의 '무료 체험 기간'과 같게)
#   price : 화면에 보일 값 (예 "월 4,900원"). 비우면 안 보여요.
SUB = {"url": "", "trial": 7, "price": "", "name": "주간 인텔리전스 리포트"}
e = html.escape

# 칸(카테고리). key → (이름, 한 줄 설명)
SECTIONS = {
    "travel": ("여행", "직접 다녀온 곳을 잡지처럼 엮어요. 숙소·교통은 확인한 날짜와 함께."),
    "notes": ("경제 노트", "커피 한 잔에서 시작하는 경제 이야기, 크레마노트 연재."),
    "econ": ("경제 이슈", "수출·환율·금리와 2027년 전망을 숫자로 깊게 읽어요."),
    "invest": ("투자", "책과 지표로 정리하는 투자 서재. 투자 권유가 아니에요."),
    "realestate": ("부동산", "집값·금리·공급을 숫자로 따라가요."),
    "en": ("English", "Tasting Notes from Seoul, the English edition."),
}

# 글 목록이 아닌 한 장짜리 탭. 본문은 tools/src/books.html
BOOKS = ("교과서", "AI 직원과 일하는 1인 PD가 직접 해 본 것만 묶는 책. 다 쓴 책부터 한 권씩 열어요.")

# 투자 하위 칸. key → (이름, 설명, 글 id 목록 — 경제 이슈 글도 같이 묶어요)
INVEST_SUBS = {
    "board": ("오늘의 지표판", "시장 숫자와 경제 지표를 카드 한 장씩.", ["markets"]),
    "kr-stocks": ("국내주식", "하이닉스·삼성전자 예상판과 국내 종목 데스크.", ["hynix-forecast", "desk-2026-12-15"]),
    "us-stocks": ("해외주식", "미국 증시와 거래 제도, 투자자 이야기.", ["us-stocks-23h", "buffett-96", "us-2027-slowdown"]),
    "kr-indicators": ("국내지표", "금리·환율·수출을 10년 숫자로.", ["rates-10y", "export-2026-11", "won-dollar-1320", "krw-2027"]),
    "global-indicators": ("해외지표", "미국 물가·금리차·스프레드·반도체 사이클.", ["macro-chain", "ust10y-2027"]),
    "calendar": ("일정·공모주", "한 달 경제일정과 공모주 청약.", ["econ-calendar"]),
    "outlook": ("전망·보고서", "옥스퍼드·국책연구원 보고서와 2027년 전망.", ["oxford-2027", "korea-outlook-2027", "us-outlook-2027", "taiwan-kiep"]),
}

# 여행 지역 나무. 경로 → (이름, 설명, 이 지역 글 주소 앞부분). 아래 단계 글은 위 단계에 다 모여요.
REGIONS = {
    "asia": ("아시아", "가까운 아시아 여행.", []),
    "asia/japan": ("일본", "렌터카로 다닌 일본 소도시.", []),
    "asia/japan/kumamoto": ("구마모토", "아소 칼데라, 다카치호, 구마모토성까지 닷새.", ["/travel/kumamoto"]),
    "asia/japan/ryokan": ("료칸·온천", "일본 료칸과 온천 숙소, 직접 묵은 곳부터.", ["/travel/ryokan-", "/travel/kumamoto-11/", "/travel/kumamoto-12/", "/travel/kumamoto-18/"]),
    "asia/japan/kyoto": ("교토", "교토 여행기는 준비 중이에요.", []),
}

# 제휴 링크 (맥 제휴링크_목록.md 에서). 글 id → 상자에 넣을 링크. 상자가 붙은 글엔 공정위 문구가 자동으로 맨 위에 붙어요.
AFF_LINKS = {
    "matsuya": ("마쓰야 벳칸 (구마모토 스이젠지) · 직접 묵음", "https://yeogi.onelink.me/SECZ/z0xpqbrw", "여기어때"),
    "dormy": ("도미 인 구마모토 내추럴 핫 스프링 · 직접 묵음", "https://yeogi.onelink.me/SECZ/4vujp8rk", "여기어때"),
    "coupon": ("여기어때 이번 달 쿠폰팩 (매월 1일 새로)", "https://yeogi.onelink.me/SECZ/tsultx3h", "여기어때"),
    "esim": ("일본 eSIM (유심사)", "https://3ha.in/r/811850", "세시간전"),
}
AFF = {"kumamoto-11": ["matsuya", "coupon"], "kumamoto-18": ["dormy", "coupon"], "ryokan-kumamoto-sauna": ["matsuya", "coupon"],
       "kumamoto-04": ["esim", "coupon"], "kumamoto-29": ["esim", "coupon"], "kumamoto-30": ["esim"], "deal-sources": ["coupon", "esim"]}
COUPANG = []  # 쿠팡 파트너스 링크가 생기면 (이름, 주소) 로 넣어요
DISCLOSE = '<p class="aff-d">이 포스팅은 여기어때·세시간전 제휴 활동의 일환으로, 링크를 통해 예약·구매 시 일정액의 수수료를 받을 수 있습니다.</p>'
DISCLOSE_CP = '<p class="aff-d">이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.</p>'


def aff_box(pid):
    keys = AFF.get(pid)
    if not keys:
        return ""
    rows = "".join(f'<a class="aff-i" href="{AFF_LINKS[k][1]}" rel="sponsored noopener" target="_blank"><b>{e(AFF_LINKS[k][0])}</b><span>{AFF_LINKS[k][2]}에서 값 보기 →</span></a>' for k in keys)
    return f'<div class="aff"><h3>예약·준비물 바로가기</h3>{rows}</div>'


# 크레마노트 밖의 글·페이지. 홈 카드와 목록에 쓰여요.
EXTRA = [
    {"sec": "travel", "url": "/travel/kumamoto/", "title": "불의 산, 물의 정원 구마모토",
     "sub": "렌터카 한 대로 닷새, 웹 매거진 33장",
     "ex": "아소 칼데라 아래 마을에서 성곽 도시까지. 다이칸보 전망대, 다카치호 협곡, 스이젠지 단풍, 숙소와 길까지 한 권으로 엮었어요.",
     "img": "/travel/kumamoto/img/daikanbo_wide.jpg", "date": "2026-12-15", "feat": True},
    {"sec": "travel", "url": "/travel/coupons/", "title": "여행쿠폰함: 직접 묵고 타 본 숙소·교통권 쿠폰 모음",  # 제목에 '여기어때'를 쓰면 파트너 약관상 커미션이 빠져요
     "sub": "매월 1일 쿠폰팩 · 카드 혜택 · 교통권 · 구마모토 4박 5일 후기",
     "ex": "매월 1일 새로 나오는 숙소 쿠폰팩과 카드·포인트 혜택, 직접 묵고 타 본 숙소·교통권·투어를 후기와 함께 한 장에 모았어요.",
     "img": "/travel/kumamoto/img/takachiho.jpg", "date": "2027-01-02"},
]


# 직접 쓴 글. 본문은 tools/src/posts/<id>.html (크레마노트 글과 같은 틀)
POSTS = [
    {"sec": "travel", "id": "ryokan-kumamoto-sauna", "art": "beans", "date": "2026-12-15", "img": "/travel/kumamoto/img/n0675.jpg",
     "title": "구마모토 사우나 도장 깨기, 「御サ印帳」 18곳 지도",
     "sub": "료칸 로비에서 발견한 무료 도장책",
     "ex": "마쓰야 벳칸 로비에서 발견한 구마모토 사우나 도장책. 18곳 목록과 묵을 수 있는 호텔 세 곳, 도장 모으는 법을 정리했어요."},
    {"sec": "travel", "id": "deal-sources", "art": "beans", "date": "2026-12-15", "img": "/travel/kumamoto/img/takachiho.jpg",
     "title": "여행 할인, 어디서 찾을까: 혜택 레터·호텔 뉴스·여행 노트 세 곳 뜯어보기",
     "sub": "체리픽 리마인더 · LoyaltyLobby · enjoytip",
     "ex": "주간 혜택 레터, 호텔 회원 뉴스, 도시별 여행 노트는 읽는 법이 달라요. 세 곳을 뜯어보고 일본 소도시 여행에 실제로 쓴 할인을 정리했어요."},
    {"sec": "invest", "id": "markets", "art": "desk", "date": "2026-12-15", "raw": "markets-board.html", "crumb": "오늘의 지표판", "nofont": True,
     "title": "오늘의 지표판: 코스피·환율·미국 증시·금리·물가를 한 장에",
     "sub": "평일 아침·오후 자동 갱신 · 4계절 판 · 돈줄 · 금리 vs 성장",
     "ex": "코스피·하이닉스·환율부터 미국 증시, 유가·금·국채, 미국 물가·고용까지 카드 한 장씩. 지금 경제가 4계절 중 어디쯤인지도 같이 봐요."},
    {"sec": "invest", "id": "macro-chain", "art": "desk", "date": "2026-12-15",
     "title": "물가·금리·반도체를 한 줄로 잇는 지표 6개, 10년 그래프로 보기",
     "sub": "CPI 전월비 · 끈적한 물가 · 장단기 금리차 · 스프레드 · 신규주문",
     "ex": "전문가들이 즐겨 보는 지표 6개를 미국 연준 숫자(FRED)로 10년치 그렸어요. 물가에서 금리, 자본공급자, 반도체까지 한 줄로 읽어요."},
    {"sec": "econ", "id": "taiwan-kiep", "art": "desk", "date": "2026-12-15",
     "title": "대만 경제 8.68% 성장, 한국에 주는 숙제: 국책연구원 보고서 쉽게 읽기",
     "sub": "KIEP · KDI 경제정보센터",
     "ex": "AI·반도체로 15년 만의 고성장을 한 대만. 쏠림, 미국 의존, 에너지 취약성과 한국에 주는 숙제를 쉽게 정리했어요."},
    {"sec": "invest", "id": "hynix-forecast", "art": "desk", "date": "2026-12-15",
     "title": "SK하이닉스·삼성전자 내일 주가 예상판: 밤사이 미국 반도체로 미리 계산",
     "sub": "SOX·마이크론·환율 계산기 · 채점표 · 야간선물",
     "ex": "전날 밤 미국 반도체지수와 마이크론, 원달러 환율로 하이닉스·삼성전자 다음 날 값을 계산하고 매일 채점해요. 계산기와 코스피200 야간선물 보는 법도 있어요."},
    {"sec": "invest", "id": "econ-calendar", "art": "desk", "date": "2026-12-15",
     "title": "12월 셋째 주부터 한 달, 경제일정과 공모주 청약 일정 한눈에 보기",
     "sub": "중앙은행 주간 · 마이크론 실적 · 연말 휴장 · 공모주",
     "ex": "영국·유럽·일본 금리 결정, 마이크론 실적, 미국 PCE·고용·물가, 1월 연준까지 날짜별로, 공모주 청약 일정과 주관사까지 정리했어요."},
    {"sec": "invest", "id": "rates-10y", "art": "desk", "date": "2026-12-15",
     "title": "한미 기준금리·미국 국채·원달러 환율 10년 그래프로 보기",
     "sub": "2016~2026 연말 숫자 · 최근 5년 국채 금리",
     "ex": "미국 기준금리 0.25%에서 5.50%까지, 한국 기준금리와 금리 차, 미국 10년물, 원달러 환율을 10년 그래프와 표로 봐요."},
    {"sec": "invest", "id": "oxford-2027", "art": "desk", "date": "2026-12-15",
     "title": "옥스퍼드 이코노믹스 2027 전망 총정리: AI 거품 아니다, 그런데 꺾이면 반도체가 먼저",
     "sub": "세계 3.0% · 미국 2.5% · 중국 4.6% · AI 하방 시나리오",
     "ex": "옥스퍼드 이코노믹스 최근 보고서 6편을 정리했어요. 2027 성장률, AI 전망, AI가 꺾일 때 먼저 맞는 산업, 한국에 주는 뜻까지."},
    {"sec": "invest", "id": "desk-2026-12-15", "art": "desk", "date": "2026-12-15", "raw": "invest-desk-2026-12-15.html",
     "title": "12월 15일 투자 데스크: 코스피 −3.46%, 미국 금리 2년, 2027 섹터 글감 6개",
     "sub": "시장 숫자 5개 · 금리 차트 · 전망 채점 · KDI 10줄",
     "ex": "코스피·코스닥·나스닥·금·은 숫자, 미국 기준금리와 국채 2년·10년 2년 차트, 반도체부터 로봇까지 2027 섹터 글감 6개와 채점일, KDI 경제동향 12월호 10줄 요약을 한 판에 모았어요."},
    {"sec": "realestate", "id": "us-housing-macro", "art": "house", "date": "2026-12-15",
     "title": "미국 집값은 금리로 읽는다: 거시경제로 보는 부동산 사이트 15곳",
     "sub": "모기지 7.23%, 거래 349만 건, 16년 만의 최저 (2026-12)",
     "ex": "매물 가격 말고 금리, 모기지, 거래량, 가격, 금융기관 순서로 미국 부동산을 읽는 법. FRED, 하버드 JCHS, 뉴욕 연준까지 사이트 15곳을 정리했어요."},
]

POSTS += json.loads((SRC / "essays" / "index.json").read_text())
POSTS += json.loads((SRC / "kumamoto-index.json").read_text())

HOUSE = ('<svg viewBox="0 0 320 200" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><rect width="320" height="200" fill="#e7ebf4"/>'
         '<circle cx="262" cy="44" r="78" fill="#d6ddee"/><path d="M70 110l60-48 60 48v62H70z" fill="#fff" stroke="#1d2b4f" stroke-width="5" stroke-linejoin="round"/>'
         '<path d="M58 116l72-60 72 60" fill="none" stroke="#1d2b4f" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
         '<rect x="114" y="128" width="32" height="44" rx="3" fill="#c49a3c"/><rect x="88" y="112" width="18" height="18" rx="2" fill="#9fb4e6"/>'
         '<rect x="154" y="112" width="18" height="18" rx="2" fill="#9fb4e6"/><rect x="214" y="96" width="70" height="76" rx="10" fill="#1d2b4f"/>'
         '<path d="M226 152l14-14 12 8 20-26" stroke="#c49a3c" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
         '<text x="226" y="122" font-family="Pretendard,sans-serif" font-weight="800" font-size="17" fill="#fff">%</text>'
         '<path d="M40 172h250" stroke="#1d2b4f" stroke-width="4" stroke-linecap="round"/></svg>')


DESK = ('<svg viewBox="0 0 320 200" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><rect width="320" height="200" fill="#e6f0ec"/>'
        '<circle cx="60" cy="170" r="80" fill="#d3e6df"/><rect x="56" y="42" width="208" height="122" rx="12" fill="#fff" stroke="#1d2b4f" stroke-width="4"/>'
        '<path d="M56 70h208" stroke="#e2e5df" stroke-width="3"/><circle cx="72" cy="56" r="4" fill="#c49a3c"/><circle cx="86" cy="56" r="4" fill="#0f766e"/>'
        '<path d="M74 140l28-22 22 10 26-34 26 14 28-30 26 8" stroke="#0f766e" stroke-width="5" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path d="M74 148h172" stroke="#1d2b4f" stroke-width="3"/><rect x="226" y="22" width="60" height="34" rx="8" fill="#1d2b4f"/>'
        '<text x="238" y="45" font-family="Pretendard,sans-serif" font-weight="800" font-size="15" fill="#c49a3c">4.25</text></svg>')


def node_extract():
    out = ROOT / "tools" / ".ko.json"
    subprocess.run(["node", str(ROOT / "tools" / "extract.js"), str(SRC / "crema-ko.html"), str(out)], check=True)
    d = json.loads(out.read_text())
    out.unlink()
    return d


LOGO = ('<svg class="mark" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="var(--brand)"/>'
        '<g fill="var(--gold)"><rect x="8" y="9" width="4" height="15" rx="1"/><rect x="20" y="9" width="4" height="15" rx="1"/>'
        '<rect x="6.5" y="7" width="7" height="2.4" rx="1"/><rect x="18.5" y="7" width="7" height="2.4" rx="1"/>'
        '<rect x="6.5" y="23.6" width="7" height="2.4" rx="1"/><rect x="18.5" y="23.6" width="7" height="2.4" rx="1"/></g>'
        '<path d="M11 17.5c3-3.2 7-3.2 10 0" stroke="#fff" stroke-width="1.8" fill="none" stroke-linecap="round"/></svg>')

EXTRA_CSS = """
/* ── 블랙 에디션 (12/15): 검정 바탕 + 주제별 색 ── */
:root{color-scheme:dark;--bg:#0b0b0c;--ink:#f1f1f3;--sub:#a9a9b0;--faint:#7c7c84;--line:#26262b;--soft:#141417;--leafbg:#141417;--acc:#c49a3c;--gold:var(--acc);--brand:#f1f1f3;--red:#ff4d3d}
body[data-sec=travel]{--acc:#19c39a}body[data-sec=econ]{--acc:#e0457b}body[data-sec=invest]{--acc:#ff7a1a}body[data-sec=re]{--acc:#c6f432}body[data-sec=shop]{--acc:#ff7a1a;--on:#0b0b0c;--panel:#121215;--tint:#24190f}
body{background:var(--bg);color:var(--ink)}
h1,h2,h3,h4,.logo b,.feat h2,.card h3,.secT h2,.pagehead h1,.post h1,.mb h1,.mb h2,.pn h3{font-family:Paperlogy,Pretendard,sans-serif;font-weight:800;letter-spacing:-.02em}
.kc b,.mb .mc .v,.mb .mc .ch,.nums b,.n,td.r,.calc input{font-family:"IBM Plex Mono",Pretendard,monospace;letter-spacing:-.02em}
.kc b{color:var(--acc)}
blockquote,.q,.post blockquote{font-family:"Noto Serif KR",serif;font-weight:500;border-left:3px solid var(--acc);padding-left:16px;color:#e6e6ea}
.eyebrow,.badge,.meta .c,.k,.sub .c{font-family:Paperlogy,sans-serif;letter-spacing:.18em;color:var(--acc)}
header{background:#0b0b0c;border-bottom:1px solid var(--line)}
.logo b{color:#fff}.navs a.t{color:#bdbdc4}.navs a.t[aria-current]{color:#fff;box-shadow:inset 0 -2px 0 var(--acc)}
nav a.t.cp{color:var(--acc)}.subbtn{background:var(--acc)!important;color:#0b0b0c!important}
a{color:inherit}.post a,.prose a{color:var(--acc)}
.hero{background:radial-gradient(1200px 400px at 80% -10%,color-mix(in srgb,var(--acc) 22%,transparent),transparent),#0b0b0c!important}
.hero em,.hero h1 em{background:none!important;color:var(--acc)!important;font-style:normal}
.sub,.post h1 .sub{color:var(--acc)!important}
.hero-art svg{width:100%;height:auto;display:block;border-radius:12px}
.card,.feat,.rel a{background:transparent}.card .img,.feat .img,.rel .img{border-radius:8px;background:#141417}
.chips a{background:#141417;border-color:var(--line);color:#ddd}.chips a[aria-current]{background:var(--acc)!important;color:#0b0b0c!important;border-color:var(--acc)}
.sum,.disc,.empty,.bars,.aff-d{background:#141417!important;color:var(--sub)}
.mb .mc,.mb .pn,.chart,.aff,.calc input{background:#121215!important;border-color:var(--line)!important;color:var(--ink)}
.mb .tabs a.on{background:var(--acc)!important;color:#0b0b0c!important;border-color:var(--acc)!important}
.mb .q{background:#141417;border-color:var(--line);color:#888}.mb .q.on{background:color-mix(in srgb,var(--acc) 18%,#141417);color:#fff}
.mb .live{background:#141417;border-color:var(--line);color:var(--acc)}
table th{background:#141417;color:#ddd}table td{border-color:var(--line)}
footer{background:#08080a!important;border-top:1px solid var(--line)}
.chart svg text{fill:#a9a9b0}.chart::after{color:#fff}
.thm{background:none;border:1px solid var(--line);color:var(--ink);border-radius:99px;padding:6px 12px;cursor:pointer;font:700 13px Pretendard,sans-serif;white-space:nowrap}.thm .tb{display:none}html.white .thm .tw{display:none}html.white .thm .tb{display:inline}
/* 화이트 판: 같은 글꼴·주제색, 바탕만 흰색 (◐ 버튼이나 ?theme=white) */
html.white{color-scheme:light;--bg:#ffffff;--ink:#0d0d10;--sub:#55555e;--faint:#86868f;--line:#e6e6ea;--soft:#f4f4f6;--leafbg:#f4f4f6;--brand:#0d0d10}
html.white body[data-sec=travel]{--acc:#0f9a78}html.white body[data-sec=econ]{--acc:#c2185b}html.white body[data-sec=invest]{--acc:#e8590c}html.white body[data-sec=re]{--acc:#5c7f00}html.white body[data-sec=shop]{--acc:#c9531d;--on:#fff;--panel:#fff;--tint:#fbf3ec}html.white body[data-sec=home]{--acc:#b08525}
html.white header{background:#fff;border-bottom:2px solid #0d0d10}html.white .logo b{color:#0d0d10}html.white .navs a.t{color:#44444c}html.white .navs a.t[aria-current]{color:#0d0d10}
html.white .hero{background:#fff!important;border-bottom:1px solid var(--line)}
html.white .sum,html.white .disc,html.white .empty,html.white .bars,html.white .aff-d{background:#f4f4f6!important}
html.white .mb .mc,html.white .mb .pn,html.white .chart,html.white .aff,html.white .calc input{background:#fff!important}
html.white .mb .q{background:#f4f4f6}html.white .mb .q.on{background:color-mix(in srgb,var(--acc) 14%,#fff);color:#0d0d10}
html.white .mb .live{background:#f4f4f6}
html.white .chips a{background:#fff;color:#33333a}html.white table th{background:#f4f4f6;color:#33333a}
html.white footer{background:#f4f4f6!important}html.white .chart svg text{fill:#55555e}html.white .chart::after{color:#0d0d10}
html.white blockquote,html.white .q{color:#2a2a30}
html.white .card .img svg rect:first-child,html.white .hero-art svg rect:first-child{fill:#0d0d10}

.navs a.subbtn{background:var(--gold);color:#fff;border-radius:999px;font-weight:700;margin-left:6px}
.navs a.subbtn:hover{filter:brightness(1.05)}
@media(max-width:640px){nav{position:relative}.navs a.t.subbtn{position:absolute;right:0;top:12px;font-size:13px;padding:7px 12px;margin:0}}
.subband{background:linear-gradient(135deg,#1d2b4f,#2c3e6b);color:#fff;border-radius:18px;padding:26px 28px;margin:40px auto;display:flex;gap:22px;align-items:center;justify-content:space-between;flex-wrap:wrap}
.subband h3{margin:0 0 6px;font-size:21px;color:#fff}.subband p{margin:0;color:#d6ddee;font-size:15px;line-height:1.6}
.subband .go,.subhero .go{background:#c49a3c;color:#fff;text-decoration:none;font-weight:800;padding:13px 22px;border-radius:12px;white-space:nowrap;display:inline-block}
.subband .go.off,.subhero .go.off{background:#8a8f99;pointer-events:none}
.subhero{text-align:center;padding:48px 0 18px}.subhero h1{font-size:clamp(28px,5vw,40px);margin:10px 0}.subhero p{color:var(--sub);font-size:17px}
.subhero .note{font-size:13px;color:var(--faint);margin-top:10px}
.plans{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin:26px 0}
.plans>div{border:1px solid var(--line);border-radius:16px;padding:20px;background:var(--soft)}
.plans>div.pick{border:2px solid var(--gold)}.plans h3{margin:0 0 4px}.plans .pr{font-size:22px;font-weight:800;margin:6px 0 10px}
.plans ul{margin:0;padding-left:18px;color:var(--sub);line-height:1.8}
.steps3{counter-reset:s;display:grid;gap:10px;margin:18px 0;padding:0;list-style:none}
.steps3 li{counter-increment:s;padding:14px 16px 14px 52px;border:1px solid var(--line);border-radius:14px;position:relative}
.steps3 li:before{content:counter(s);position:absolute;left:16px;top:13px;width:26px;height:26px;border-radius:50%;background:#1d2b4f;color:#fff;font-weight:800;text-align:center;line-height:26px}
.ph{margin:18px 0}.ph img{width:100%;border-radius:14px;display:block}.ph figcaption{font-size:13px;color:var(--faint);margin-top:6px}
.ph.hero img{aspect-ratio:16/10;object-fit:cover}
.phgrid{display:grid;grid-template-columns:1fr 1fr;gap:10px}.phgrid .ph{margin:0}
.series{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:28px 0}
.series a{display:block;padding:14px 16px;border:1px solid var(--line);border-radius:14px;color:var(--sub);text-decoration:none;font-size:13px}
.series a b{display:block;color:var(--ink);font-size:15px;margin-top:4px}.series a.nx{text-align:right}
.series a:hover{border-color:var(--gold)}
.calc{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:14px 0}
.calc label{display:flex;flex-direction:column;gap:6px;font-size:14px;color:var(--sub);font-weight:600}
.calc input{font:inherit;font-size:18px;padding:10px 12px;border:1px solid var(--line);border-radius:10px;background:var(--bg);color:var(--ink)}
.vote{display:flex;gap:10px;flex-wrap:wrap;margin:12px 0}
.vote button{font:inherit;font-weight:700;padding:12px 18px;border-radius:999px;border:1px solid var(--line);background:var(--soft);color:var(--ink);cursor:pointer}
.vote button:hover{border-color:var(--gold)}
.chart{margin:16px 0 6px;padding:12px;border:1px solid var(--line);border-radius:14px;background:var(--bg)}
.chart svg{width:100%;height:auto;display:block}
.chart .lg{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--sub);margin-top:6px}
.chart .lg i{display:inline-block;width:12px;height:3px;border-radius:2px;margin-right:6px;vertical-align:middle}
@media(max-width:640px){.calc{grid-template-columns:1fr}}
:root{--brand:light-dark(#1d2b4f,#9fb4e6);--gold:#c49a3c;--leaf:light-dark(#2f6b4a,#8fc7a3);
--soft:light-dark(#f6f4ef,#1b1d24);--line:light-dark(#e8e4da,#2c2f38);--ink:light-dark(#151823,#eef0f5);
--sub:light-dark(#545a66,#b8bdc9);--faint:light-dark(#8a8f99,#8a8f99);--bg:light-dark(#ffffff,#111318)}
body{background:var(--bg)}
.logo .mark{width:32px;height:32px;flex:none}
.logo{gap:10px}
.logo b{font-weight:800;letter-spacing:-.02em}
nav{gap:2px}
nav a.t{white-space:nowrap;flex:none}

.chart{position:relative}.chart::after{content:'Plus Ultra';position:absolute;right:14px;top:10px;font-size:12px;font-weight:800;letter-spacing:.02em;color:#1d2b4f;opacity:.35;pointer-events:none}
.aff-d{font-size:13px;color:var(--sub);background:#f6f4ee;border-radius:10px;padding:10px 14px;margin:10px 0 18px}
.aff{border:1px solid var(--line);border-radius:16px;padding:16px 18px;margin:36px 0}.aff h3{margin:0 0 10px!important}
.aff-i{display:flex;justify-content:space-between;gap:12px;padding:12px 0;border-top:1px dashed var(--line);text-decoration:none;color:var(--ink)}.aff-i span{color:#c49a3c;font-weight:700;white-space:nowrap}
.chips.subc{margin-top:10px}.chips.subc a[aria-current]{background:#1d2b4f;color:#fff}
nav a.t.cp{color:#c49a3c;font-weight:700}
.navs{display:flex;gap:2px;overflow-x:auto;scrollbar-width:none}
.hero{position:relative;overflow:hidden;border-bottom:1px solid var(--line);
background:radial-gradient(900px 380px at 85% -10%,color-mix(in srgb,var(--gold) 22%,transparent),transparent 70%),
radial-gradient(700px 360px at -10% 110%,color-mix(in srgb,var(--brand) 14%,transparent),transparent 70%),
linear-gradient(180deg,light-dark(#fbfaf6,#14161c),var(--bg))}
.hero::after{content:"";position:absolute;inset:0;pointer-events:none;opacity:.5;
background-image:radial-gradient(color-mix(in srgb,var(--brand) 18%,transparent) 1px,transparent 1px);background-size:22px 22px;
-webkit-mask-image:linear-gradient(90deg,transparent 40%,#000);mask-image:linear-gradient(90deg,transparent 40%,#000)}
.hero .wrap{position:relative;z-index:1;padding-top:56px;padding-bottom:40px}
.eyebrow{display:inline-flex;align-items:center;gap:8px;font-size:13px;font-weight:700;letter-spacing:.12em;color:var(--gold);text-transform:uppercase}
.eyebrow::before{content:"";width:22px;height:2px;background:var(--gold)}
.hero h1{font-size:clamp(30px,5vw,52px);font-weight:800;letter-spacing:-.045em;margin:14px 0 12px;max-width:16em}
.hero h1 em{font-style:normal;color:var(--brand);background:linear-gradient(transparent 62%,color-mix(in srgb,var(--gold) 30%,transparent) 0)}
.hero p{color:var(--sub);margin:0;font-size:17.5px;max-width:36em}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:26px}
.chips a{font-size:15px;font-weight:600;background:var(--bg);border:1px solid var(--line);color:var(--sub);padding:9px 16px;border-radius:999px;min-height:42px;display:inline-flex;align-items:center;gap:6px}
.chips a:hover,.chips a[aria-current]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.chips a span{font-size:12px;color:var(--faint)}
.chips a:hover span,.chips a[aria-current] span{color:inherit;opacity:.7}
.feat .img img,.card .img img,.rel .img img{width:100%;height:100%;object-fit:cover;display:block}
.badge{color:var(--brand);background:color-mix(in srgb,var(--gold) 18%,transparent)}
.sec{padding-top:8px}
.secT a{font-size:14px;color:var(--sub);font-weight:600}
.secT a:hover{color:var(--ink)}
.empty{border:1px dashed var(--line);border-radius:18px;padding:28px;color:var(--sub);background:var(--soft);margin-bottom:56px}
.empty b{color:var(--ink);display:block;font-size:17px;margin-bottom:4px}
.pagehead{padding:44px 0 6px}
.pagehead h1{font-size:clamp(28px,4.2vw,40px);font-weight:800;letter-spacing:-.04em}
.pagehead p{color:var(--sub);margin:8px 0 0}
.prose h2{font-size:20px;margin:32px 0 10px}
.prose p,.prose li{color:var(--sub)}
.logo b{white-space:nowrap}
@media(max-width:640px){nav{flex-wrap:wrap;height:auto;padding:10px 0 4px;row-gap:4px}.navs{width:100%;margin:0 -12px}.navs a.t{font-size:14.5px;padding:8px 12px}}
.desk{font-family:"Noto Sans KR",Pretendard,sans-serif;color:#1F2A24;background:#F4F5F2;border-radius:20px;padding:28px 28px 40px;display:flex;flex-direction:column;gap:20px;margin-bottom:8px}
.desk h2{letter-spacing:-.01em}
@media(max-width:900px){.desk>section{grid-template-columns:minmax(0,1fr)!important}.desk>section[aria-label]{grid-template-columns:repeat(2,minmax(0,1fr))!important}}
@media(max-width:640px){.desk{padding:18px 14px;border-radius:14px}.desk section[aria-label]>div>div:first-child{flex-direction:column;gap:2px}}
footer .mark{width:26px;height:26px;vertical-align:-7px;margin-right:6px}
"""


import hashlib
CSSV = hashlib.md5(EXTRA_CSS.encode()).hexdigest()[:8]


def head(path, title, desc, img=None, extra=""):
    url = SITE["url"] + path
    og = f'<meta property="og:image" content="{SITE["url"]}{img}">\n<meta name="twitter:card" content="summary_large_image">\n' if img else ""
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{SITE['name']}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{url}">
{og}<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/pretendard@1.3.9/dist/web/static/pretendard.min.css">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/fonts-archive/Paperlogy/Paperlogy.css">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@500;700&family=Noto+Serif+KR:wght@500;700&display=swap">
<link rel="stylesheet" href="/assets/site.css?v={CSSV}">
<script>(function(){{var q=new URLSearchParams(location.search).get('theme');if(q)localStorage.setItem('pu-theme',q);if((q||localStorage.getItem('pu-theme'))==='white')document.documentElement.classList.add('white')}})()</script>
{extra}</head>
<body>
"""


def header(cur=""):
    links = "".join(
        f'<a class="t" href="/{k}/"{" aria-current=page" if k == cur else ""}>{v[0]}</a>' for k, v in SECTIONS.items())
    # 여행 바로 뒤에 '여행쿠폰함' 메뉴
    links = links.replace('>여행</a>', '>여행</a><a class="t cp" href="/travel/coupons/"' + (" aria-current=page" if cur == "coupons" else "") + '>🎟 여행쿠폰함</a>', 1)
    links = links.replace('<a class="t" href="/en/"', f'<a class="t" href="/books/"{" aria-current=page" if cur == "books" else ""}>{BOOKS[0]}</a><a class="t" href="/en/"', 1)
    links = f'<a class="t cp" href="/invest/markets/"{" aria-current=page" if cur == "dash" else ""}>📊 대시보드</a>' + links
    return f"""<header><div class="wrap"><nav>
<a class="logo" href="/">{LOGO}<b>{SITE['name']}</b><small>{SITE['ko']}</small></a>
<div class="navs">{links}<button class="t thm" type="button" onclick="var w=document.documentElement.classList.toggle('white');localStorage.setItem('pu-theme',w?'white':'black')" aria-label="흰 화면·검은 화면 바꾸기"><span class="tw">☀ 흰 화면</span><span class="tb">● 검은 화면</span></button><a class="t subbtn" href="/subscribe/"{" aria-current=page" if cur == "subscribe" else ""}>{SUB['trial']}일 무료 체험</a></div>
</nav></div></header>
<script>(function(){{var n=document.querySelector('.navs'),c=n.querySelector('a.t[aria-current]:not(.subbtn)');if(c)n.scrollLeft=c.offsetLeft-n.offsetLeft-40}})()</script>
"""


def sub_go(label=None):
    label = label or f"{SUB['trial']}일 무료로 시작하기"
    if SUB["url"]:
        return f'<a class="go" href="{e(SUB["url"])}" target="_blank" rel="noopener">{e(label)}</a>'
    return '<a class="go off" aria-disabled="true">곧 열려요</a>'


def sub_band():
    return (f'<div class="wrap"><aside class="subband"><div><h3>다음 주 시장을 일요일 저녁 메일 한 통으로</h3>'
            f'<p>주간 하이닉스·삼성전자 예상판, 다음 주 경제일정과 공모주를 정리해 보내요. 매일 예상판은 사이트에서 무료로 볼 수 있어요. 처음 {SUB["trial"]}일은 무료예요.</p></div>'
            f'<a class="go" href="/subscribe/">구독 알아보기</a></aside></div>\n')


def footer(band=True):
    cats = "".join(f'<a href="/{k}/">{v[0]}</a>' for k, v in SECTIONS.items())
    cats = cats.replace('>여행</a>', '>여행</a><a href="/travel/coupons/">여행쿠폰함</a>', 1)
    cats = cats.replace('<a href="/en/">', f'<a href="/books/">{BOOKS[0]}</a><a href="/en/">', 1)
    return (sub_band() if band else "") + f"""<footer><div class="wrap">
<div class="g">
<div><h4>{LOGO.replace('class="mark"', 'class="mark"')}{SITE['name']}</h4>{e(SITE['line'])}.<br>리서치와 초안에 AI를 활용했고, 사람이 직접 확인·편집했습니다.</div>
<div><h4>카테고리</h4>{cats}</div>
<div><h4>정보</h4><a href="/subscribe/">회원가입·구독</a><a href="/about/">소개</a><a href="/privacy/">개인정보처리방침</a><a href="/sitemap.xml">사이트맵</a></div>
</div>
<div class="cp">© 2026 {SITE['name']} · 정보 제공 목적이며 투자 권유가 아닙니다. 일부 링크는 제휴 링크로, 구매·예약 시 수수료를 받을 수 있어요.</div>
</div></footer>
<script>document.addEventListener('copy',function(ev){{var t=String(window.getSelection());if(t.length<40||!ev.clipboardData)return;
var u=location.href.split('#')[0];ev.clipboardData.setData('text/plain',t+'\\n\\n출처: Plus Ultra '+u);
ev.clipboardData.setData('text/html',t.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/\\n/g,'<br>')+'<br><br>출처: <a href="'+u+'">Plus Ultra</a> '+u);ev.preventDefault();}});</script>
</body>
</html>
"""


SEC_OF = [("/travel/coupons/", "shop"), ("/books/", "shop"), ("/travel/", "travel"), ("/notes/", "econ"), ("/econ/", "econ"), ("/invest/", "invest"), ("/realestate/", "re")]


def write(path, text):
    sec = next((v for k, v in SEC_OF if path.startswith(k)), "home")
    text = text.replace("<body>", f'<body data-sec="{sec}">', 1)
    p = ROOT / path.lstrip("/")
    if path.endswith("/"):
        p = p / "index.html"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def build():
    d = node_extract()
    CATS, NOTES, ART = d["CATS"], d["NOTES"], d["ART"]
    ART["house"] = HOUSE
    ART["desk"] = DESK
    src = (SRC / "crema-ko.html").read_text()
    css = src[src.find("<style>") + 7:src.find("</style>")]
    (ROOT / "assets").mkdir(exist_ok=True)
    (ROOT / "assets" / "site.css").write_text(css + EXTRA_CSS)
    (ROOT / "favicon.svg").write_text(LOGO.replace('class="mark" ', 'xmlns="http://www.w3.org/2000/svg" ')
                                      .replace("var(--brand)", "#1d2b4f").replace("var(--gold)", "#c49a3c"))
    tpls = dict(re.findall(r'<template id="(tpl-[a-z]+)">(.*?)</template>', src, re.S))

    def art(k):
        return ART.get(k) or ART["beans"]

    # 모든 글을 한 줄 목록으로
    items = []
    for x in EXTRA:
        items.append(dict(x, cat=SECTIONS[x["sec"]][0]))
    for n in POSTS:
        items.append(dict(n, url=f"/{n['sec']}/{n['id']}/", cat=SECTIONS[n["sec"]][0], own=True))
    for n in NOTES:
        items.append({"sec": "notes", "url": f"/notes/{n['id']}/", "title": n["title"], "sub": n.get("sub", ""),
                      "ex": n.get("ex", ""), "art": n["art"], "date": n.get("date", ""), "cat": CATS[n["cat"]], "note": n})

    SECACC = {"travel": "#19c39a", "notes": "#e0457b", "econ": "#e0457b", "invest": "#ff7a1a", "realestate": "#c6f432"}

    def keynum(x):
        if x.get("own") and not x.get("raw"):
            f = SRC / "posts" / f"{x['id']}.html"
            if f.exists():
                m = re.search(r'<div class="kc"><b>(.*?)</b>', f.read_text())
                if m:
                    return re.sub("<[^>]+>", "", m.group(1))
        m = re.search(r"[-+]?[0-9][0-9,.]*\s?(?:%p|%|원|억 달러|조 원|조|만 원|억|개|편|년|세|배|잔|알|분기|일)?", x["title"])
        return m.group(0).strip() if m else ""

    def typo(x):
        bg, ac, ink = "#141417", SECACC.get(x["sec"], "#c49a3c"), "#f1f1f3"
        num = keynum(x)[:12]
        lab = (x.get("sub") or x.get("cat") or "").split("·")[0].strip()[:18]
        words, lines, cur = x["title"].replace(":", " ").split(), [], ""
        for w in words:
            if len(cur) + len(w) > 15:
                lines.append(cur); cur = w
            else:
                cur = (cur + " " + w).strip()
            if len(lines) == 2:
                break
        if len(lines) < 2 and cur:
            lines.append(cur)
        fs = 64 if len(num) <= 6 else 50 if len(num) <= 9 else 40
        t = "".join(f'<text x="28" y="{168 + i * 26}" font-size="19" font-weight="700" fill="{ink}" opacity=".85">{e(l)}</text>' for i, l in enumerate(lines[:2]))
        return (f'<svg viewBox="0 0 400 250" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{e(x["title"])}">'
                f'<rect width="400" height="250" fill="{bg}"/><circle cx="350" cy="40" r="90" fill="{ac}" opacity=".12"/>'
                f'<rect x="28" y="28" width="{min(300, 16 + len(lab) * 14)}" height="28" rx="14" fill="{ac}" opacity=".16"/>'
                f'<text x="42" y="47" font-size="14" font-weight="700" fill="{ac}">{e(lab)}</text>'
                f'<text x="26" y="{128 if num else 0}" font-size="{fs}" font-weight="700" fill="{ac}" letter-spacing="-2" font-family="IBM Plex Mono,monospace">{e(num)}</text>{t}</svg>')

    def thumb(x):
        if x.get("img"):
            return f'<img src="{x["img"]}" alt="" loading="lazy">'
        if x.get("note"):
            return art(x["art"])
        return typo(x)

    def meta(x):
        return f'<div class="meta"><span class="c">{e(x["cat"])}</span>{"<span>· " + x["date"] + "</span>" if x.get("date") else ""}</div>'

    def card(x):
        return f'<a class="card" href="{x["url"]}"><div class="img">{thumb(x)}</div>{meta(x)}<h3>{e(x["title"])}</h3>{f"<p>{e(x[chr(101)+chr(120)])}</p>" if x.get("ex") else ""}</a>'

    def feat(x):
        return (f'<a class="feat" href="{x["url"]}"><div class="img">{thumb(x)}</div><div><span class="badge">대표 글</span>'
                f'<h2>{e(x["title"])}{f"<span class=sub>{e(x[chr(115)+chr(117)+chr(98)])}</span>" if x.get("sub") else ""}</h2><p>{e(x["ex"])}</p>{meta(x)}</div></a>')

    def chips(cur=""):
        cnt = lambda k: sum(1 for x in items if x["sec"] == k) + (1 if k == "en" else 0)
        return '<div class="chips">' + "".join(
            f'<a href="/{k}/"{" aria-current=page" if k == cur else ""}>{v[0]}<span>{cnt(k) or "준비 중"}</span></a>' for k, v in SECTIONS.items()) + "</div>"

    pages = []

    # 홈
    f = next(x for x in items if x.get("feat"))
    body = [header(), f"""<section class="hero"><div class="wrap">
<span class="eyebrow">Plus Ultra · 더 멀리</span>
<h1>더 멀리 가고, <em>더 잘 사는</em> 투자자의 기록</h1>
<p>'플루스 울트라(더 멀리)'처럼, 여행지의 풍경과 그 뒤의 경제·투자·부동산을 숫자로 따라가요.</p>
{chips()}
</div></section>
<main class="wrap sec">
{feat(f)}"""]
    for k, (name, line) in SECTIONS.items():
        lst = [x for x in items if x["sec"] == k and x is not f]
        if k == "en" or (not lst and f["sec"] == k):
            continue
        body.append(f'<div class="secT"><h2>{name}</h2><a href="/{k}/">{len(lst)}편 전체 보기 →</a></div>')
        if lst:
            body.append('<div class="grid">' + "".join(card(x) for x in lst[:9]) + "</div>")
        else:
            body.append(f'<div class="empty"><b>{name} 칸을 채우는 중이에요</b>{e(line)}</div>')
    body.append('<div class="secT"><h2>English</h2><a href="/en/">Read in English →</a></div>'
                '<div class="empty"><b>Tasting Notes from Seoul</b>An economics column that starts with a cup of coffee in Seoul.</div></main>')
    write("/", head("/", f"{SITE['name']} · {SITE['line']}", SITE["line"] + ". 여행 매거진, 경제 노트, 투자와 부동산 이야기.", f["img"])
          + "".join(body) + footer())
    pages.append(("/", TODAY))

    # 칸 목록 페이지
    for k, (name, line) in SECTIONS.items():
        if k == "en":
            continue
        lst = [x for x in items if x["sec"] == k]
        grid = ('<div class="grid">' + "".join(card(x) for x in lst) + "</div>") if lst else \
            f'<div class="empty"><b>첫 글을 준비하고 있어요</b>{e(line)}</div>'
        write(f"/{k}/", head(f"/{k}/", f"{name} · {SITE['name']}", line) + header(k) +
              f'<main class="wrap"><div class="pagehead"><h1>{name}</h1><p>{e(line)}</p></div>{chips(k)}'
              f'<div class="secT"><h2>{len(lst)}편</h2><span></span></div>{grid}</main>' + footer())
        pages.append((f"/{k}/", TODAY))

    # 투자 하위 칸 페이지
    byurl = {x["url"]: x for x in items}

    def subchips(cur=""):
        return '<div class="chips subc"><a href="/invest/"' + (" aria-current=page" if not cur else "") + '>전체</a>' + "".join(
            f'<a href="/invest/{k}/"{" aria-current=page" if k == cur else ""}>{v[0]}<span>{len(v[2])}</span></a>' for k, v in INVEST_SUBS.items()) + "</div>"

    def find(pid):
        return next((x for x in items if x.get("id") == pid), None)

    for k, (name, line, ids) in INVEST_SUBS.items():
        lst = [x for x in (find(i) for i in ids) if x]
        grid = '<div class="grid">' + "".join(card(x) for x in lst) + "</div>"
        write(f"/invest/{k}/", head(f"/invest/{k}/", f"{name} · 투자 · {SITE['name']}", line) + header("invest") +
              f'<main class="wrap"><p class="crumb"><a href="/">홈</a> / <a href="/invest/">투자</a> / {name}</p>'
              f'<div class="pagehead"><h1>{name}</h1><p>{e(line)}</p></div>{subchips(k)}'
              f'<div class="secT"><h2>{len(lst)}편</h2><span></span></div>{grid}</main>' + footer())
        pages.append((f"/invest/{k}/", TODAY))
    # 여행 지역 페이지
    def region_items(path):
        pre = [q for r, v in REGIONS.items() if r == path or r.startswith(path + "/") for q in v[2]]
        return [x for x in items if x["sec"] == "travel" and any(x["url"].startswith(q) for q in pre)]

    def regionbar(cur=""):
        out = ['<div class="chips subc"><a href="/travel/"' + (" aria-current=page" if not cur else "") + '>전체</a>']
        for r, v in REGIONS.items():
            n = len(region_items(r))
            ind = ""
            out.append(f'<a href="/travel/{r}/"{" aria-current=page" if r == cur else ""}>{ind}{v[0]}<span>{n or "준비 중"}</span></a>')
        return "".join(out) + "</div>"

    for r, (name, line, _) in REGIONS.items():
        lst = sorted(region_items(r), key=lambda x: (x["url"] != "/travel/kumamoto/", x["url"]))
        parts = r.split("/")
        crumb = ' / '.join(f'<a href="/travel/{"/".join(parts[:i + 1])}/">{REGIONS["/".join(parts[:i + 1])][0]}</a>' for i in range(len(parts) - 1))
        grid = ('<div class="grid">' + "".join(card(x) for x in lst) + "</div>") if lst else \
            f'<div class="empty"><b>{name} 여행기를 준비하고 있어요</b>{e(line)}</div>'
        write(f"/travel/{r}/", head(f"/travel/{r}/", f"{name} 여행 · {SITE['name']}", line) + header("travel") +
              f'<main class="wrap"><p class="crumb"><a href="/">홈</a> / <a href="/travel/">여행</a>{" / " + crumb if crumb else ""} / {name}</p>'
              f'<div class="pagehead"><h1>{name}</h1><p>{e(line)}</p></div>{regionbar(r)}'
              f'<div class="secT"><h2>{len(lst)}편</h2><span></span></div>{grid}</main>' + footer())
        pages.append((f"/travel/{r}/", TODAY))
    tp = ROOT / "travel" / "index.html"
    t = tp.read_text()
    t = t.replace('<div class="secT">', regionbar() + '<div class="secT">', 1)
    tp.write_text(t)

    # 투자 첫 화면에 하위 칸 줄 끼우기
    ip = ROOT / "invest" / "index.html"
    t = ip.read_text()
    t = t.replace('<div class="secT">', subchips() + '<div class="secT">', 1)
    ip.write_text(t)

    # 크레마노트 글 페이지
    copy_js = ("<script>document.getElementById('copy')?.addEventListener('click',async e=>{try{await navigator.clipboard.writeText(location.href);"
               "e.target.textContent='복사했어요'}catch{e.target.textContent='복사할 수 없어요'}})</script>\n")
    for x in [i for i in items if i.get("note")]:
        n = x["note"]
        t = tpls[n["post"]]
        t = re.sub(r'(<div [^>]*data-art="([a-z]+)"[^>]*>)</div>', lambda m: m.group(1) + art(m.group(2)) + "</div>", t)
        t = re.sub(r'\s*(AI 회사 몸값 분석을 포함한 )?전체 원고와 그래프는 <a href="https://claude\.ai/artifact/[^"]+">원본 원고</a>에 있어요\.', "", t)
        t = t.replace('<a href="#home">홈</a>', '<a href="/">홈</a>')
        t = re.sub(r'<a href="#home" data-cat="[a-z]+">', '<a href="/notes/">', t)
        t = t.replace('href="#home"', 'href="/notes/"').replace('href="#about"', 'href="/about/"')
        rel = [i for i in items if i.get("note") and i["note"]["cat"] == n["cat"] and i is not x][:3]
        t = t.replace('<div class="rel" id="rel"></div>', '<div class="rel" id="rel">' + "".join(
            f'<a href="{r["url"]}"><div class="img">{thumb(r)}</div><span class="meta"><span class="c">{e(r["cat"])}</span></span><b>{e(r["title"])}</b></a>' for r in rel) + "</div>")
        ld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": n["title"], "description": n.get("ex", ""),
              "datePublished": n.get("date"), "dateModified": n.get("date"), "inLanguage": "ko",
              "author": {"@type": "Person", "name": "크레마노트 에디터"}, "publisher": {"@type": "Organization", "name": SITE["name"]},
              "mainEntityOfPage": SITE["url"] + x["url"]}
        ldtag = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>\n'
        write(x["url"], head(x["url"], f"{n['title']} · 크레마노트", n.get("ex", n["title"]), extra=ldtag) + header("notes") +
              f'<main class="wrap narrow" id="post">{t}</main>\n' + copy_js + footer())
        pages.append((x["url"], n.get("date") or TODAY))

    for x in [i for i in items if i.get("raw")]:
        d = (SRC / x["raw"]).read_text()
        body = (f'<main class="wrap"><p class="crumb"><a href="/">홈</a> / <a href="/{x["sec"]}/">{SECTIONS[x["sec"]][0]}</a> / {e(x.get("crumb") or x["date"] + " 투자 데스크")}</p>'
                f'{d}<p class="disc" style="max-width:none">{"" if x.get("nofont") else "이 페이지는 " + e(x["date"]) + " 기준 스냅숏이에요. "}정보 제공 목적이며 특정 종목의 매수·매도를 권유하지 않습니다. 투자 판단과 책임은 투자자 본인에게 있습니다.</p></main>')
        fonts = '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@400;500;700;900&family=Noto+Serif+KR:wght@700&display=swap">\n'
        write(x["url"], head(x["url"], f"{x['title']} · {SITE['name']}", x["ex"], extra="" if x.get("nofont") else fonts) + header(x["sec"]) + body + footer())
        pages.append((x["url"], x["date"]))

    for x in [i for i in items if i.get("own") and not i.get("raw")]:
        t = (SRC / "posts" / f"{x['id']}.html").read_text()
        box = aff_box(x["id"])
        if box:
            t = t.replace('<h2>함께 읽으면 좋은 글</h2>', box + '\n<h2>함께 읽으면 좋은 글</h2>', 1)
            t = re.sub(r'(<div class="by">.*?</div>)', lambda m: m.group(1) + DISCLOSE, t, count=1, flags=re.S)
        t = re.sub(r'(<div [^>]*data-art="([a-z]+)"[^>]*>)</div>', lambda m: m.group(1) + (typo(x) if "hero-art" in m.group(1) else art(m.group(2))) + "</div>", t)
        rel = [i for i in items if i is not x and (i["sec"] == x["sec"] or i["sec"] == "notes" and i["note"]["cat"] == "mkt")][:3]
        t = t.replace('<div class="rel" id="rel"></div>', '<div class="rel" id="rel">' + "".join(
            f'<a href="{r["url"]}"><div class="img">{thumb(r)}</div><span class="meta"><span class="c">{e(r["cat"])}</span></span><b>{e(r["title"])}</b></a>' for r in rel) + "</div>")
        ld = {"@context": "https://schema.org", "@type": "BlogPosting", "headline": x["title"], "description": x["ex"],
              "datePublished": x["date"], "dateModified": x["date"], "inLanguage": "ko",
              "author": {"@type": "Person", "name": "Plus Ultra 에디터"}, "publisher": {"@type": "Organization", "name": SITE["name"]},
              "mainEntityOfPage": SITE["url"] + x["url"]}
        ldtag = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>\n'
        write(x["url"], head(x["url"], f"{x['title']} · {SITE['name']}", x["ex"], extra=ldtag) + header(x["sec"]) +
              f'<main class="wrap narrow" id="post">{t}</main>\n' + copy_js + footer())
        pages.append((x["url"], x["date"]))

    # 소개·개인정보
    write("/about/", head("/about/", f"소개 · {SITE['name']}", SITE["line"]) + header() + f"""<main class="wrap narrow prose about">
<h1>{SITE['name']} 소개</h1>
<p><strong>{SITE['name']}({SITE['ko']})</strong>는 '더 멀리'라는 뜻이에요. 펠리페 2세 시절 스페인의 표어로, 세상 끝이라 믿던 헤라클레스의 기둥 너머로 나아가자는 말이었어요. 로고의 두 기둥이 그 기둥이에요.</p>
<p>이곳은 일과 삶을 들고 더 멀리 다니는 노마드의 노트예요. 직접 다녀온 여행지를 잡지처럼 엮고, 그 뒤에 있는 경제와 투자, 부동산을 숫자로 따라가요.</p>
<h2>쓰는 원칙</h2>
<ul><li>모든 숫자에는 출처와 확인한 날짜를 붙여요.</li><li>값과 영업시간은 바뀔 수 있어요. 가기 전에 공식 안내를 한 번 더 확인해 주세요.</li>
<li>투자·부동산 글은 정보 제공 목적이며 매수·매도 권유가 아니에요.</li><li>리서치와 초안에 AI를 활용하고, 사람이 직접 확인·편집해요.</li></ul>
<h2>제휴 링크 안내</h2>
<p>일부 글에는 숙소 예약, 쿠팡 파트너스 같은 제휴 링크가 있어요. 링크로 예약하거나 구매하면 이 사이트가 일정액의 수수료를 받을 수 있지만, 여러분이 내는 값은 같아요. 쿠팡 파트너스 링크가 있는 글에는 "이 포스팅은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."라는 문구를 함께 적어요.</p>
</main>""" + footer())
    write("/privacy/", head("/privacy/", f"개인정보처리방침 · {SITE['name']}", "개인정보처리방침") + header() + f"""<main class="wrap narrow prose about">
<h1>개인정보처리방침</h1>
<p>{SITE['name']} 사이트는 방문자의 이름·연락처 같은 개인정보를 직접 받거나 저장하지 않아요. (시행일 {TODAY})</p>
<h2>회원가입·메일 구독</h2>
<p>회원가입과 유료 메일 구독은 뉴스레터 서비스 <a href="https://maily.so">메일리(maily.so)</a>에서 처리해요. 가입할 때 적는 이메일·이름과 결제 정보는 메일리와 결제대행사가 받아 보관하며, {SITE['name']}는 구독자 이메일과 구독 상태만 메일을 보내는 데 써요. 결제 카드 번호는 볼 수 없어요. 구독 해지와 정보 삭제는 메일 아래 '구독 해지' 링크나 메일리 계정에서 언제든 할 수 있어요. 자세한 내용은 메일리 개인정보처리방침을 따라요.</p>
<h2>쿠키와 광고</h2>
<p>앞으로 Google 애널리틱스와 Google 애드센스 같은 제3자 서비스를 쓸 수 있어요. 이 서비스들은 쿠키를 사용해 방문 통계를 내거나, 이전 방문 기록을 바탕으로 광고를 보여줄 수 있어요. Google의 광고 쿠키 사용은 <a href="https://policies.google.com/technologies/ads">Google 광고 정책</a>에서 볼 수 있고, <a href="https://www.google.com/settings/ads">광고 설정</a>에서 맞춤 광고를 끌 수 있어요.</p>
<h2>제휴 링크</h2>
<p>제휴 링크를 누르면 해당 쇼핑·예약 사이트의 방침에 따라 쿠키가 저장될 수 있어요.</p>
<h2>문의</h2>
<p>이 방침이 바뀌면 이 페이지에 날짜와 함께 알려 드려요.</p>
</main>""" + footer())
    pages += [("/about/", TODAY), ("/privacy/", TODAY)]

    # 영문판: 원본 그대로 + 홈으로 가는 링크
    en = (SRC / "tasting-en.html").read_text()
    en = en.replace("<head>", f'<head>\n<link rel="canonical" href="{SITE["url"]}/en/"><link rel="icon" href="/favicon.svg" type="image/svg+xml">', 1)
    write("/en/", en)
    pages.append(("/en/", TODAY))

    # 구마모토 잡지: 작업용 머리말을 사이트 머리말로
    km = (SRC / "kumamoto.html").read_text()
    km = km.replace("<title>구마모토 웹 잡지 33장, 모닝캄판</title>",
                    f'<title>불의 산, 물의 정원 구마모토 · 닷새 여행 매거진 · {SITE["name"]}</title>\n'
                    f'<meta name="description" content="{e(EXTRA[0]["ex"])}">\n<link rel="canonical" href="{SITE["url"]}/travel/kumamoto/">\n'
                    f'<meta property="og:title" content="불의 산, 물의 정원 구마모토"><meta property="og:image" content="{SITE["url"]}/travel/kumamoto/img/daikanbo_wide.jpg">\n'
                    '<link rel="icon" href="/favicon.svg" type="image/svg+xml">', 1)
    km = re.sub(r'<div><h1>구마모토 웹 잡지 33장, 모닝캄판</h1><div class="sub">[^<]*</div></div>',
                f'<div><h1><a href="/" style="color:inherit;text-decoration:none">← {SITE["name"]}</a> · 불의 산, 물의 정원 구마모토</h1>'
                '<div class="sub">렌터카로 닷새, 웹 매거진 33장 · 좌우 화살표로 넘겨 보세요</div></div>', km, count=1)
    write("/travel/kumamoto/", km)
    pages.append(("/travel/kumamoto/", "2026-12-15"))

    # 여행쿠폰함·교과서: 본문 조각에 사이트 머리말과 바닥글을 붙여요
    x = next(i for i in EXTRA if i["url"] == "/travel/coupons/")
    write(x["url"], head(x["url"], f"{x['title']} · {SITE['name']}", x["ex"], x["img"]) + header("coupons") +
          (SRC / "coupons.html").read_text() + footer(band=False))
    pages.append((x["url"], x["date"]))
    write("/books/", head("/books/", f"{BOOKS[0]} · {SITE['name']}", BOOKS[1]) + header("books") +
          (SRC / "books.html").read_text() + footer(band=False))
    pages.append(("/books/", "2027-01-02"))

    # 회원가입·구독
    price = f"<div class=pr>{e(SUB['price'])}</div>" if SUB["price"] else "<div class=pr>곧 공개</div>"
    write("/subscribe/", head("/subscribe/", f"회원가입·메일 구독 · {SITE['name']}",
                              f"매주 일요일 저녁, 주간 리포트와 다음 주 경제일정을 메일로. 처음 {SUB['trial']}일은 무료예요.") + header("subscribe") + f"""<main class="wrap narrow">
<section class="subhero"><span class="eyebrow">Plus Ultra 메일</span>
<h1>일요일 저녁 5분, <em>다음 주 시장</em>을 먼저</h1>
<p>지난주 예상판 채점, 다음 주 하이닉스·삼성전자 흐름과 경제일정·공모주를 일요일 저녁 메일로 보내 드려요. 매일 예상판은 사이트에서 누구나 무료로 볼 수 있어요.</p>
{sub_go()}
<div class="note">처음 {SUB['trial']}일 무료 · 체험 중 해지하면 결제되지 않아요 · 가입과 결제는 메일리(maily.so)에서 안전하게</div></section>
<div class="plans">
<div><h3>무료 회원</h3><div class="pr">0원</div><ul><li>사이트 글 전부 읽기</li><li>매일 예상판·경제일정 (사이트)</li></ul></div>
<div class="pick"><h3>{e(SUB["name"])}</h3>{price}<ul><li>매주 일요일 저녁, 결론부터 읽는 리포트</li><li>테마·종목 한눈에 보기 표 (관심 가격대·점검 기준)</li><li>차트 4장으로 보는 근거, 다음 주 경제일정·공모주</li><li>지난주 예상 채점표와 회원 전용 글</li><li>처음 {SUB['trial']}일 무료 체험</li></ul></div>
</div>
<div class="prose"><h2>리포트는 이렇게 생겼어요</h2></div>
<ol class="steps3"><li><b>먼저 볼 결론</b><br>한 주 동안 가장 중요했던 뉴스 하나와 "그래서 무엇을 볼까"를 다섯 줄로 먼저 적어요.</li>
<li><b>한눈에 보기 표</b><br>관련 종목마다 종가, 관심 가격대, 증권사 평균 목표가와 남은 여유, 생각을 다시 점검할 기준을 한 표에 담아요.</li>
<li><b>차트로 보는 근거</b><br>남은 여유, 올해 주가 성과, PER·PBR, 기관·외국인 수급을 차트 4장으로 보여 줘요.</li>
<li><b>뉴스 속 사실과 아직 아닌 것</b><br>발표문에 실제로 적힌 것과 시장 기대만 있는 것을 나눠 표로 정리해요.</li></ol>
<div class="prose"><h2>이렇게 시작해요</h2></div>
<ol class="steps3"><li><b>이메일로 회원가입</b><br>위 버튼을 누르면 구독 페이지가 열려요. 이메일만 적으면 무료 회원이 돼요.</li>
<li><b>{SUB['trial']}일 무료 체험</b><br>프리미엄을 고르고 카드를 등록하면 {SUB['trial']}일 동안 무료로 받아 봐요.</li>
<li><b>그다음부터 자동 유료 전환</b><br>체험이 끝나는 날 결제돼요. 그 전에 해지하면 돈이 나가지 않아요.</li></ol>
<div class="prose"><h2>자주 묻는 질문</h2>
<p><b>언제 오나요?</b> 매주 일요일 저녁에 보내요. 바쁜 월요일 전에 한 주를 미리 준비할 수 있어요.</p>
<p><b>해지는 어떻게 하나요?</b> 메일 맨 아래 '구독 관리'에서 언제든 할 수 있어요.</p>
<p><b>투자 추천인가요?</b> 아니에요. 정보 제공 목적이며 매수·매도 권유가 아니에요. 판단과 책임은 본인에게 있어요.</p></div>
</main>""" + footer(band=False))
    pages.append(("/subscribe/", TODAY))

    # 404, robots, sitemap
    write("/404.html", head("/404.html", f"페이지를 찾을 수 없어요 · {SITE['name']}", "없는 페이지") + header() +
          '<main class="wrap narrow"><div class="pagehead"><h1>여기는 아직 지도에 없는 곳이에요</h1><p><a href="/">홈으로 돌아가기 →</a></p></div></main>' + footer())
    (ROOT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nDisallow: /tools/\n\nSitemap: {SITE['url']}/sitemap.xml\n")
    sm = "".join(f"<url><loc>{SITE['url']}{p}</loc><lastmod>{dt}</lastmod></url>\n" for p, dt in pages)
    (ROOT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n{sm}</urlset>\n')
    (ROOT / ".nojekyll").write_text("")
    print(len(pages), "pages")


if __name__ == "__main__":
    build()
