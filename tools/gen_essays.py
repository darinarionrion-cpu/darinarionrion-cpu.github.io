#!/usr/bin/env python3
"""경제 글(tools/src/essays/<id>.md)을 사이트 글 틀(tools/src/posts/<id>.html)로 바꿔요.

  python3 tools/gen_essays.py   (그다음 python3 tools/build.py)
build.py는 tools/src/essays/index.json 을 읽어 '경제 이슈' 칸에 붙여요.
"""
import html, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC, OUT = ROOT / "src" / "essays", ROOT / "src" / "posts"
e = html.escape

# id: (날짜, 그림, 부제)
META = {
    "korea-outlook-2027": ("2026-12-05", "desk", "2027 전망 · 한국 경제"),
    "us-outlook-2027": ("2026-12-04", "desk", "2027 전망 · 미국 경제"),
    "ust10y-2027": ("2026-12-08", "desk", "2027 전망 · 미국 국채금리"),
    "us-2027-slowdown": ("2026-11-24", "desk", "2027 전망 · 미국 경제와 증시"),
    "krw-2027": ("2026-11-14", "desk", "2027 전망 · 원달러 환율"),
    "election": ("2026-11-07", "desk", "크레마노트 긴 글 · AI와 선거"),
    "latte": ("2026-11-02", "beans", "크레마노트 긴 글 · AI와 취향"),
    "ai-money": ("2026-11-01", "desk", "크레마노트 긴 글 · AI는 돈을 벌까"),
    "big-hands": ("2026-11-23", "desk", "크레마노트 긴 글 · 반도체 급락"),
    "export-2026-11": ("2026-12-15", "desk", "수출 · 반도체"),
    "won-dollar-1320": ("2026-12-15", "desk", "환율"),
    "us-stocks-23h": ("2026-12-15", "desk", "미국 주식"),
    "buffett-96": ("2026-12-15", "beans", "투자 인물"),
    "debt-at-32": ("2026-12-15", "beans", "생활 경제"),
}


SHORT = {"korea-outlook-2027", "us-outlook-2027", "ust10y-2027", "us-2027-slowdown", "krw-2027"}


DROP = re.compile(r"대리나|누가 했나|각주|다른 안|뺀 그림|사실 대조|레퍼|점검")


def strip_draft(s):
    """작업 원고(긴 글)에서 작업용 메모·각주·내부 칸을 걷어내요."""
    lines = s.split("\n")
    start = next((i for i, l in enumerate(lines) if l.startswith("# ")), 0)
    out, skip, inmeta = [], None, False
    for l in lines[start:]:
        m = re.match(r"(#+) ", l)
        if m:
            lv = len(m.group(1))
            if skip is not None and lv <= skip:
                skip = None
            if skip is None and lv > 1 and DROP.search(l):
                skip = lv
                continue
        if skip is not None:
            continue
        if l.startswith("> **") or (inmeta and l.startswith(">")):
            inmeta = True
            continue
        inmeta = False
        if re.match(r"\s*—\s*(ED|MA|NV|DS|AC)-\d", l) or l.strip() == "---" or re.match(r"\s*\[\^\d+\]:", l) or re.match(r"\s*\[?그림\s*\d+", l):
            continue
        out.append(re.sub(r"\[\^\d+\]", "", l))
    t = "\n".join(out)
    return t.replace("# [크레마노트] ", "# ", 1)


LONG = {"election", "latte", "ai-money", "big-hands"}


def clean(s):
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = s.replace("슈프림 경제", "Plus Ultra").replace("슈프림경제", "Plus Ultra")
    return s


def inline(t):
    t = e(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"「(.+?)」", r"「\1」", t)
    return t


def md(s):
    lines = s.split("\n")
    out, i, title = [], 0, None
    para = []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()
    while i < len(lines):
        L = lines[i].rstrip()
        st = L.strip()
        if not st:
            flush(); i += 1; continue
        if st.startswith("!["):
            flush(); i += 1; continue
        m = re.match(r"^#{1,2}\s*Macro View\s*:\s*제목=\s*(.+)$", st)
        if m:
            flush(); title = title or m.group(1).strip(); i += 1; continue
        if st.startswith("# ") and title is None:
            flush(); title = st[2:].strip(); i += 1; continue
        if st.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            if rows:
                h, *b = rows
                out.append('<table class="stack"><thead><tr>' + "".join(f"<th>{inline(c)}</th>" for c in h) + "</tr></thead><tbody>" +
                           "".join("<tr>" + "".join(f'<td{" class=n" if j == 0 else ""}>{inline(c)}</td>' for j, c in enumerate(r)) + "</tr>" for r in b) +
                           "</tbody></table>")
            continue
        if re.match(r"^(-|·|\*)\s+", st):
            flush()
            items = []
            while i < len(lines) and re.match(r"^\s*(-|·|\*)\s+", lines[i]):
                items.append(re.sub(r"^\s*(-|·|\*)\s+", "", lines[i]).strip()); i += 1
            out.append("<ul>" + "".join(f"<li>{inline(x)}</li>" for x in items) + "</ul>")
            continue
        if st.startswith("### "):
            flush(); out.append(f"<h3>{inline(st[4:])}</h3>"); i += 1; continue
        if re.match(r"^#+\s*\**(자료|출처)\s*:", st):
            flush(); out.append(f'<p class="cap">{inline(st.lstrip("#").strip().strip("*"))}</p>'); i += 1; continue
        if st.startswith("## ") or st.startswith("# "):
            flush(); out.append(f"<h2>{inline(st.lstrip('#').strip())}</h2>"); i += 1; continue
        if st.startswith(">"):
            flush(); out.append(f'<p class="cap">{inline(st.lstrip("> ").strip())}</p>'); i += 1; continue
        if re.match(r"^\**자료\s*:", st):
            flush(); out.append(f'<p class="cap">{inline(st.strip("*"))}</p>'); i += 1; continue
        if re.match(r"^[①②③④⑤⑥⑦⑧⑨⑩]", st):
            flush(); out.append(f"<p>{inline(st)}</p>"); i += 1; continue
        para.append(st); i += 1
    flush()
    return title, out


def main():
    idx = []
    for pid, (date, art, sub) in META.items():
        s = clean((SRC / f"{pid}.md").read_text())
        if pid in LONG:
            s = strip_draft(s)
        title, body = md(s)
        if pid in SHORT:
            keep, n = [], 0
            for b in body:
                if n >= 1500 and b.startswith("<h2>"):
                    break
                keep.append(b); n += len(re.sub("<[^>]+>", "", b))
            body = keep + ['<p class="cap">요약판이에요. 기관별 전망 숫자와 핵심 판단만 추렸어요.</p>']
        title = title.replace(" : ", ": ")
        first = next((re.sub("<[^>]+>", "", b) for b in body if b.startswith("<p>") and len(b) > 60), "")
        ex = first[:140].rstrip() + ("…" if len(first) > 140 else "")
        mins = max(3, round(sum(len(b) for b in body) / 900))
        html_ = (f'<p class="crumb"><a href="/">홈</a> / <a href="/econ/">경제 이슈</a> / {e(sub)}</p>\n<article class="post">\n'
                 f'<h1>{e(title)}<span class="sub">{e(sub)}</span></h1>\n'
                 f'<div class="by"><span><b>Plus Ultra 에디터</b> · 경제 이슈</span><span>읽는 시간 {mins}분</span><span>작성 {date}</span></div>\n'
                 f'<div class="hero-art" data-art="{art}"></div>\n<div class="prose">\n' + "\n".join(body) + "\n</div>\n"
                 '\n<h2>함께 읽으면 좋은 글</h2>\n<div class="rel" id="rel"></div>\n'
                 '<div class="share"><button type="button" id="copy">링크 복사</button></div>\n'
                 '<div class="author"><div class="av" data-art="beans"></div><div><b>Plus Ultra 에디터</b><p>더 멀리 가는 노마드의 여행·경제·투자 노트. '
                 '리서치와 초안에 AI를 활용했고, 사람이 직접 확인·편집했습니다.</p></div></div>\n'
                 '<p class="disc">이 글은 작성일 기준 정보이며 특정 종목의 매수·매도를 권유하지 않습니다. 투자 판단과 책임은 투자자 본인에게 있습니다.</p>\n</article>\n')
        (OUT / f"{pid}.html").write_text(html_)
        idx.append({"sec": "econ", "id": pid, "art": art, "date": date, "title": title, "sub": sub, "ex": ex})
    idx.sort(key=lambda x: x["date"], reverse=True)
    (SRC / "index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1))
    for x in idx:
        print(x["date"], x["title"][:60])


if __name__ == "__main__":
    main()
