#!/usr/bin/env python3
"""구마모토 잡지(tools/src/kumamoto.html)를 브런치처럼 글 한 편씩 나눠요.

  python3 tools/gen_kumamoto.py   (그다음 python3 tools/build.py)
- 글 본문: tools/src/posts/kumamoto-NN.html
- 목록: tools/src/kumamoto-index.json (build.py가 여행 칸에 붙여요)
잡지 원본 페이지(/travel/kumamoto/)는 그대로 두고, 글마다 /travel/kumamoto-NN/ 이 생겨요.
"""
import html, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT.parent
e = html.escape

s = (ROOT / "src" / "kumamoto.html").read_text()
D = json.loads(re.search(r"const D=(\{.*?\});\n", s[s.rfind("<script"):], re.S).group(1))
CK = D["CK"]
IMG = {p.stem: p.name for p in (SITE / "travel" / "kumamoto" / "img").iterdir()}
SKIP = {1, 2, 32, 33}
DATE = "2026-12-15"


def img(name, cls=""):
    f = IMG.get(name)
    if not f:
        return ""
    cap = CK.get(name, "")
    return (f'<figure class="ph{(" " + cls) if cls else ""}"><img src="/travel/kumamoto/img/{f}" alt="{e(cap)}" loading="lazy">'
            + (f"<figcaption>{e(cap)}</figcaption>" if cap else "") + "</figure>")


def box(t):
    if not t:
        return ""
    return (f'<div class="sum"><h2>{e(t.get("title", "알아 두면 좋은 것"))}</h2><ul>' +
            "".join(f"<li>{e(x)}</li>" for x in t.get("lines", [])) + "</ul></div>")


def table(head, rows):
    return ('<table class="stack"><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>" +
            "".join("<tr>" + "".join(f'<td{" class=n" if j == 0 else ""}>{e(str(c))}</td>' for j, c in enumerate(r)) + "</tr>" for r in rows) +
            "</tbody></table>")


def render(p):
    b = []
    for para in p.get("paras", []):
        b.append(f"<p>{e(para)}</p>")
    if p.get("extra"):
        b.append(f"<p>{e(p['extra'])}</p>")
    for ph in p.get("photos", []):
        b.append(img(ph))
    if p.get("grid"):
        b.append('<div class="phgrid">' + "".join(img(x) for x in p["grid"]) + "</div>")
    if p.get("glance"):
        b.append("<h2>한눈에</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in p["glance"]) + "</ul>")
    if p.get("spots"):
        b.append("<h2>지나간 곳</h2>" + table(["번호", "곳", "언제"], [x[:3] for x in p["spots"]]))
    if p.get("items"):
        b.append("<h2>목록</h2>" + table(["번호", "이름", "설명"], [[x[0], x[1], x[3]] for x in p["items"]]))
    if p.get("varieties"):
        b.append("<h2>품종</h2>" + table(["품종", "설명"], [[f"{x[1]} ({x[0]})", x[3]] for x in p["varieties"]]))
    if p.get("months"):
        b.append("<h2>제철 달</h2>" + table(["과일", "나오는 달"], [[x[0], ", ".join(f"{m}월" for m in x[2])] for x in p["months"]]))
    if p.get("stats"):
        b.append('<div class="cards">' + "".join(f'<div class="kc"><b>{e(x[0])}</b><span>{e(x[1])}</span></div>' for x in p["stats"]) + "</div>")
    if p.get("courses"):
        for c in p["courses"]:
            b.append(f"<h2>{e(c[0])}: {e(c[2])}</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in c[4]) + "</ul>")
    if p.get("near"):
        b.append("<h2>이웃 도시</h2>" + table(["곳", "가는 길"], [[x[0], x[2]] for x in p["near"]]))
    if p.get("rows"):
        b.append("<h2>써 본 다이어리</h2>" + table(["다이어리", "써 본 느낌"], [[x[0], x[3]] for x in p["rows"]]))
    if p.get("goals"):
        b.append("<ul>" + "".join(f"<li>{e(x[0])}</li>" for x in p["goals"]) + "</ul>")
    b.append(box(p.get("how")))
    b.append(box(p.get("tip")))
    return "\n".join(x for x in b if x)


def main():
    posts = [p for p in D["P"] if p["no"] not in SKIP]
    idx = []
    for i, p in enumerate(posts):
        pid = f"kumamoto-{p['no']:02d}"
        hero = p.get("photo") or (p.get("photos") or p.get("grid") or [None])[0]
        prev_, next_ = (posts[i - 1] if i else None), (posts[i + 1] if i + 1 < len(posts) else None)
        nav = '<div class="series">' + \
            (f'<a href="/travel/kumamoto-{prev_["no"]:02d}/">← 이전 글<b>{e(prev_["title"])}</b></a>' if prev_ else "<span></span>") + \
            (f'<a class="nx" href="/travel/kumamoto-{next_["no"]:02d}/">다음 글 →<b>{e(next_["title"])}</b></a>' if next_ else "<span></span>") + "</div>"
        first = (p.get("paras") or [p.get("deck", "")])[0]
        ex = first[:130].rstrip() + ("…" if len(first) > 130 else "")
        body = (f'<p class="crumb"><a href="/">홈</a> / <a href="/travel/">여행</a> / <a href="/travel/asia/">아시아</a> / <a href="/travel/asia/japan/">일본</a> / <a href="/travel/asia/japan/kumamoto/">구마모토</a> / {i + 1}편</p>\n'
                f'<article class="post">\n<h1>{e(p["title"])}<span class="sub">{e(p.get("deck", ""))}</span></h1>\n'
                f'<div class="by"><span><b>Plus Ultra 에디터</b> · 구마모토 닷새 {i + 1}/{len(posts)}편</span><span>2026년 12월 4~8일 여행</span><span>업데이트 {DATE}</span></div>\n'
                + (img(hero, "hero") if hero else "") + "\n<div class=\"prose\">\n" + render(p) + "\n</div>\n" + nav +
                '\n<h2>함께 읽으면 좋은 글</h2>\n<div class="rel" id="rel"></div>\n'
                '<div class="share"><button type="button" id="copy">링크 복사</button> <a href="/travel/kumamoto/">잡지로 한 번에 보기 →</a></div>\n'
                '<div class="author"><div class="av" data-art="beans"></div><div><b>Plus Ultra 에디터</b><p>두 달에 한 번 소도시 한 곳을 찾아가요. '
                '값과 시간은 2026년 12월 여행 때 영수증과 공식 안내에서 읽었어요. 가기 전에 한 번 더 확인해 주세요.</p></div></div>\n</article>\n')
        (ROOT / "src" / "posts" / f"{pid}.html").write_text(body)
        idx.append({"sec": "travel", "id": pid, "art": "beans", "date": DATE, "title": f"{p['title']}",
                    "sub": f"구마모토 닷새 {i + 1}편", "ex": ex,
                    "img": f"/travel/kumamoto/img/{IMG[hero]}" if hero and hero in IMG else None})
    # 대표 사진이 없는 편은 앞 편 사진을 써요
    last = "/travel/kumamoto/img/daikanbo_wide.jpg"
    for x in idx:
        x["img"] = x["img"] or last
        last = x["img"]
    (ROOT / "src" / "kumamoto-index.json").write_text(json.dumps(idx, ensure_ascii=False, indent=1))
    print(len(idx), "posts")


if __name__ == "__main__":
    main()
