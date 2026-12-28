"""Build the static site from daily JSON files. Standard library only.

    python web/build.py --data data/sample --out dist

Every page is rebuilt each time from data/<set>/YYYY-MM-DD.json, so a day's
address (/daily/YYYY-MM-DD/, or /zh/daily/YYYY-MM-DD/ in Chinese) never changes when it moves to the archive.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import re
import shutil
from itertools import groupby
from pathlib import Path

WEB = Path(__file__).resolve().parent
NAV_DAYS = 7
DAY_FILE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FIELDS = ("headline", "what_changed", "why_it_matters", "try_it")
esc = lambda s: html.escape(str(s), quote=True)

# English pages live at the site root, Chinese ones at the same paths under zh/.
UI = {
    "en": {
        "html": "en-AU", "dir": "", "site": "AI frontier radar", "archive": "Archive", "week": "Last 7 days",
        "skip": "Skip to the brief", "gap": "No page for {}", "sample": "Sample content to show the layout. This is not news.",
        "what_changed": "What changed", "why_it_matters": "Why it matters for architecture", "try_it": "Try it in 15 minutes",
        "links": "Read more", "prev": "Previous: {}", "next": "Next: {}", "turn": "Previous and next day",
        "search": "Search archived pages", "total": "{} archived pages", "total1": "1 archived page",
        "empty": "Nothing here yet. Pages move here once they are more than 7 days old.",
        "match": "{shown} of {all} pages match", "none": "No archived page matches. Try fewer or shorter words.",
        "language": "Language",
    },
    "zh": {
        "html": "zh-Hans", "dir": "zh/", "site": "AI 前沿雷达", "archive": "归档", "week": "最近 7 天",
        "skip": "跳到正文", "gap": "{}没有页面", "sample": "示例内容，仅用于展示版式，并非新闻。",
        "what_changed": "有什么变化", "why_it_matters": "对架构有何影响", "try_it": "15 分钟动手试试",
        "links": "延伸阅读（英文）", "prev": "前一天：{}", "next": "后一天：{}", "turn": "前一天和后一天",
        "search": "搜索归档页面", "total": "共 {} 个归档页面", "total1": "共 1 个归档页面",
        "empty": "这里还没有内容。页面超过 7 天后会移到这里。",
        "match": "{all} 个页面中有 {shown} 个匹配", "none": "没有匹配的归档页面。请减少或缩短关键词。",
        "language": "语言",
    },
}
CURRENT = ' aria-current="true"'
ZH_DAYS = "一二三四五六日"


def long_date(d: dt.date, lang: str) -> str:
    if lang == "zh":
        return f"{d.year}年{d.month}月{d.day}日 星期{ZH_DAYS[d.weekday()]}"
    return f"{d:%A} {d.day} {d:%B %Y}"


def short_date(d: dt.date, lang: str) -> str:
    return f"{d.month}月{d.day}日 {weekday(d, lang)}" if lang == "zh" else f"{d:%a} {d.day} {d:%b}"


def weekday(d: dt.date, lang: str) -> str:
    return f"周{ZH_DAYS[d.weekday()]}" if lang == "zh" else f"{d:%a}"


def month_name(d: dt.date, lang: str) -> str:
    return f"{d.year}年{d.month}月" if lang == "zh" else f"{d:%B %Y}"


def check(day: dict, name: str) -> None:
    if day.get("date") != name:
        raise ValueError(f"{name}: date inside the file is {day.get('date')}")
    if not isinstance(day.get("sample"), bool):
        raise ValueError(f"{name}: 'sample' must be true or false")
    for lang in UI:
        text = day.get(lang)
        for key in FIELDS:
            if not isinstance(text, dict) or not isinstance(text.get(key), str) or not text[key].strip():
                raise ValueError(f"{name}: '{lang}.{key}' is missing or empty")
    words = len(" ".join(day["en"][k] for k in FIELDS[1:]).split())
    if not 100 <= words <= 200:
        raise ValueError(f"{name}: English brief has {words} words, needs 100 to 200")
    chars = len("".join(day["zh"][k] for k in FIELDS[1:]))
    if not 150 <= chars <= 450:
        raise ValueError(f"{name}: Chinese brief has {chars} characters, needs 150 to 450")
    links = day.get("links")
    if not isinstance(links, list) or not 2 <= len(links) <= 3:
        raise ValueError(f"{name}: needs 2 or 3 links")
    for link in links:
        if not link.get("title") or not link.get("title_zh") or not str(link.get("url", "")).startswith("https://"):
            raise ValueError(f"{name}: each link needs a title in both languages and an https address")


def load(folder: Path) -> dict[dt.date, dict]:
    days = {}
    for path in sorted(folder.glob("*.json")):
        if not DAY_FILE.match(path.stem):
            continue
        day = json.loads(path.read_text(encoding="utf-8"))
        check(day, path.stem)
        days[dt.date.fromisoformat(path.stem)] = day
    if not days:
        raise SystemExit(f"No daily files in {folder}")
    return days


def split(days: dict) -> tuple[list[dt.date], list[dt.date]]:
    """Return (the 7 calendar dates in the navigation, older dates that go to the archive)."""
    newest = max(days)
    week = [newest - dt.timedelta(days=n) for n in reversed(range(NAV_DAYS))]
    return week, sorted((d for d in days if d < week[0]), reverse=True)


def shell(lang: str, title: str, rel: str, days: dict, current, lead: str, body: str, scripts: str = "") -> str:
    """Wrap a page. rel is its folder within one language, such as "daily/2026-12-29/"."""
    t = UI[lang]
    up = "../" * rel.count("/")                      # to this language's home
    root = up + "../" * t["dir"].count("/")          # to the site's root
    week, _ = split(days)
    cells = []
    for d in week:
        inner = f"<small>{weekday(d, lang)}</small><b>{d.day}</b>"
        if d in days:
            mark = ' aria-current="page"' if d == current else ""
            cells.append(f'<li><a href="{up}daily/{d}/index.html" aria-label="{long_date(d, lang)}"{mark}>{inner}</a></li>')
        else:
            cells.append(f'<li><span class="gap" title="{t["gap"].format(long_date(d, lang))}">{inner}</span></li>')
    arch = ' aria-current="page"' if current == "archive" else ' aria-current="true"' if current not in week else ""
    switch = "".join(
        f'<a href="{root}{UI[x]["dir"]}{rel}index.html" lang="{UI[x]["html"]}" hreflang="{UI[x]["html"]}"'
        f'{CURRENT if x == lang else ""}>{label}</a>'
        for x, label in (("en", "English"), ("zh", "中文")))
    return f"""<!DOCTYPE html>
<html lang="{t["html"]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>{esc(title)}</title>
<link rel="icon" href="data:,">
<link rel="stylesheet" href="{root}assets/style.css">
</head>
<body>
<a class="skip" href="#main">{t["skip"]}</a>
<header class="band">
<div class="wrap top"><a class="name" href="{up}index.html">{t["site"]}</a><nav class="switch" aria-label="{t["language"]}">{switch}</nav><a class="to-archive" href="{up}archive/index.html"{arch}>{t["archive"]}</a></div>
<nav class="wrap" aria-label="{t["week"]}"><ol class="week">{''.join(cells)}</ol></nav>
<div class="wrap lead">{lead}</div>
</header>
<main id="main" class="wrap">
{body}
</main>
{scripts}</body>
</html>
"""


def day_page(lang: str, d: dt.date, days: dict, rel: str) -> str:
    t, day = UI[lang], days[d]
    text = day[lang]
    up = "../" * rel.count("/")
    order = sorted(days)
    i = order.index(d)
    prev = order[i - 1] if i else None
    nxt = order[i + 1] if i + 1 < len(order) else None
    turn = "".join(
        f'<a href="{up}daily/{x}/index.html">{t[word].format(short_date(x, lang))}</a>' if x else "<span></span>"
        for x, word in ((prev, "prev"), (nxt, "next")))
    links = "".join(f'<li><a href="{esc(l["url"])}" rel="noopener noreferrer">{esc(link_title(l, lang))}</a></li>'
                    for l in day["links"])
    note = f'<p class="sample">{t["sample"]}</p>' if day["sample"] else ""
    body = f"""{note}
<article class="brief">
<div class="read">
<section><h2>{t["what_changed"]}</h2><p>{esc(text["what_changed"])}</p></section>
<section><h2>{t["why_it_matters"]}</h2><p>{esc(text["why_it_matters"])}</p></section>
</div>
<div>
<section class="try"><h2>{t["try_it"]}</h2><p>{esc(text["try_it"])}</p></section>
<section class="links"><h2>{t["links"]}</h2><ul>{links}</ul></section>
</div>
</article>
<nav class="turn" aria-label="{t["turn"]}">{turn}</nav>"""
    lead = f'<p><time datetime="{d}">{long_date(d, lang)}</time></p><h1>{esc(text["headline"])}</h1>'
    return shell(lang, f'{text["headline"]} | {t["site"]}', rel, days, d, lead, body)


def link_title(link: dict, lang: str) -> str:
    return link["title_zh" if lang == "zh" else "title"]


def archive_page(lang: str, days: dict) -> str:
    t = UI[lang]
    _, old = split(days)
    months = ""
    for month, group in groupby(old, key=lambda d: month_name(d, lang)):
        rows = "".join(
            f'<li data-day="{d}"><a href="../daily/{d}/index.html"><time datetime="{d}">{short_date(d, lang)}</time>'
            f'<strong>{esc(days[d][lang]["headline"])}</strong></a></li>' for d in group)
        months += f'<section class="month"><h2>{month}</h2><ol>{rows}</ol></section>'
    n = len(old)
    total = t["empty"] if not n else t["total1"] if n == 1 else t["total"].format(n)
    form = f"""<form class="find" role="search" hidden><label for="q">{t["search"]}</label>
<input id="q" type="search" autocomplete="off" spellcheck="false"></form>""" if n else ""
    body = (f'{form}<p class="count" id="count" role="status" data-all="{total}" data-match="{t["match"]}" '
            f'data-none="{t["none"]}">{total}</p>{months}')
    scripts = '<script src="index.js"></script>\n<script src="ROOTassets/archive.js"></script>\n' if n else ""
    scripts = scripts.replace("ROOT", "../" + "../" * t["dir"].count("/"))
    return shell(lang, f'{t["archive"]} | {t["site"]}', "archive/", days, "archive", f'<h1>{t["archive"]}</h1>', body, scripts)


def search_index(lang: str, days: dict) -> str:
    text = {str(d): " ".join([long_date(d, lang)] + [days[d][lang][k] for k in FIELDS]
                             + [link_title(l, lang) for l in days[d]["links"]]) for d in split(days)[1]}
    return "window.RADAR_INDEX = " + json.dumps(text, ensure_ascii=False) + ";\n"


def not_found(base: str) -> str:
    # Served at any depth, so it needs the site's base path rather than relative links.
    return f"""<!DOCTYPE html>
<html lang="en-AU"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Page not found | AI frontier radar</title><link rel="stylesheet" href="{esc(base)}assets/style.css"></head>
<body><header class="band"><div class="wrap lead"><h1>There is no page at this address</h1><p lang="zh-Hans">此地址没有页面</p></div></header>
<main class="wrap find"><p><a href="{esc(base)}index.html">Open the latest brief</a> or <a href="{esc(base)}archive/index.html">search the archive</a>.</p>
<p lang="zh-Hans"><a href="{esc(base)}zh/index.html">查看最新内容</a>或<a href="{esc(base)}zh/archive/index.html">搜索归档</a>。</p></main></body></html>
"""


def build(data: Path, out: Path, base: str = "/") -> dict:
    days = load(data)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(WEB / "assets", out / "assets")

    def write(rel: str, text: str) -> None:
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    for lang, t in UI.items():
        for d in days:
            write(f"{t['dir']}daily/{d}/index.html", day_page(lang, d, days, f"daily/{d}/"))
        write(t["dir"] + "index.html", day_page(lang, max(days), days, ""))
        write(t["dir"] + "archive/index.html", archive_page(lang, days))
        write(t["dir"] + "archive/index.js", search_index(lang, days))
    write("404.html", not_found(base))
    return days


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("dist"))
    p.add_argument("--base", default="/", help="path the site is served under, e.g. /ai-frontier-radar/")
    a = p.parse_args()
    built = build(a.data, a.out, a.base)
    print(f"Built {len(built)} days into {a.out}, newest {max(built)}")
