"""Build an offline overview and independently addressable design sheets."""

import argparse
import json
import re
from html import escape
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

CSS = """
*{box-sizing:border-box}body{margin:0;font:15px/1.55 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;color:#292227;background:#f6f4f2}
a{text-decoration:none;color:inherit}a:focus-visible{outline:3px solid #af4966;outline-offset:5px}
main{max-width:1540px;margin:auto;padding:0 clamp(20px,5vw,78px) 60px}header,nav,.row{display:flex;align-items:center;justify-content:space-between;gap:16px}
header{border-bottom:1px solid #dbd6d2;min-height:76px}nav{gap:20px;flex-wrap:wrap}header nav{justify-content:flex-end}
mark{background:#661f38;color:white;border-radius:9px;display:inline-grid;place-items:center;width:31px;height:31px;margin-right:11px;font:italic bold 22px Georgia}
small,.num{font:12px ui-monospace,monospace;letter-spacing:.06em;color:#776971}.num{color:#953956}
h1{font-size:clamp(29px,4vw,48px);letter-spacing:-.04em;line-height:1.15;margin:0 0 12px}
.hero{margin:44px 0 27px}p{margin:7px 0;color:#70666c}h2{margin:47px 0 18px;font-size:21px;letter-spacing:-.02em}h2 small{margin-left:12px}
.groups{justify-content:flex-start;gap:9px}.groups a,.pill{background:#fff;border:1px solid #e2dad7;padding:8px 17px;border-radius:40px;font-size:14px}
.groups a:hover,.pill:hover{border-color:#a4425e;color:#8b2d4b}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(212px,100%),1fr));gap:36px 2.2vw}
.card{min-width:0;max-width:355px}strong{font-size:16px;font-weight:600}h2,article{scroll-margin:20px}
.frame{display:block;overflow:hidden;position:relative;width:100%;container-type:inline-size;border-radius:12px;box-shadow:0 4px 16px #301a2114;pointer-events:none;background:white}
iframe{position:absolute;inset:0;transform-origin:0 0;border:0;pointer-events:none}
.card:hover .frame{box-shadow:0 6px 28px #480d2528;outline:2px solid #a95974}.card .row{margin:15px 0 4px;justify-content:flex-start;gap:10px}
.card p{font-size:13px}.card .row:after{content:"↗";color:#876876;margin-left:auto}
.detail{display:flex;align-items:center;justify-content:center;gap:clamp(42px,8vw,120px);padding-top:30px}
.detail .sheet{width:min(100%,var(--w),calc((100dvh - 134px)*var(--ratio)));flex-shrink:0}
aside{max-width:340px}.detail h1{font-size:33px;margin:14px 0}.detail nav{margin-top:26px;justify-content:flex-start}
aside hr{border:0;border-top:1px solid #d8d2cc;margin:25px 0}
@media(max-width:760px){.detail{flex-direction:column-reverse;gap:20px}.detail .sheet{width:min(100%,var(--w))}aside{max-width:none;width:100%}aside hr{display:none}.detail nav{margin-top:12px}.detail h1{font-size:24px;margin:5px 0}.card{max-width:none}header small{display:none}.hero{margin:28px 0 20px}header nav{gap:5px}header{min-height:64px}.grid{gap:30px 16px}}
"""


def manifest(root):
    data = json.loads((root / "boards.json").read_text(encoding="utf8"))
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("pages"), list)
        or not data["pages"]
    ):
        raise ValueError("缺少画板清单")
    seen = set()
    for item in data["pages"]:
        if not isinstance(item, dict) or not all(
            isinstance(item.get(k), str) and item[k].strip()
            for k in ("id", "group", "title", "note", "features")
        ):
            raise ValueError("每张画板需有 id、group、title、note 和 features")
        key = item["id"]
        if not re.fullmatch("[a-z0-9-]+", key) or key in seen:
            raise ValueError("画板编号重复或无效")
        seen.add(key)
        for dim in ("width", "height"):
            if type(item.get(dim)) is not int or not 100 <= item[dim] <= 12000:
                raise ValueError("请记录实际画板宽高")
        path = root / "pages" / (key + ".html")
        content = path.read_text(encoding="utf8")
        if not content.strip() or re.search(
            r"<(?:script|iframe|object|embed)\b|\son\w+\s*=|javascript:",
            content,
            re.IGNORECASE,
        ):
            raise ValueError("独立画板必须是无脚本的静态 HTML " + key)
    return data


def validate_board(root):
    data = manifest(root)
    with ZipFile(root / "offline.zip") as z:
        files = ["index.html", "boards.json", "checks.md", "review.css"]
        for item in data["pages"]:
            key = item["id"]
            files.extend(["pages/" + key + ".html", "review-" + key + ".html"])
        files += [
            p.relative_to(root).as_posix()
            for p in (root / "assets").rglob("*")
            if p.is_file() and not p.name.startswith(".")
        ]
        if any(
            f not in z.namelist() or z.read(f) != (root / f).read_bytes() for f in files
        ):
            raise ValueError("离线包缺少画板、样式或素材，或与当前版本不一致")
        html = (root / "index.html").read_text(encoding="utf8")
        if any(
            'href="review-' + item["id"] + '.html"' not in html
            for item in data["pages"]
        ):
            raise ValueError("总览缺少画板入口")


def build(root):
    if root.is_symlink() or any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("不支持符号链接")
    data = manifest(root)
    pages = data["pages"]
    title = escape(data.get("title", "页面设计稿"))
    groups = list(dict.fromkeys(p["group"] for p in pages))
    brand = f'<a href="index.html"><mark>{title[0]}</mark><b>{title}</b></a>'

    fallback = """<script>if(!CSS.supports('transform','scale(calc(1px / 1px))')){const fit=()=>document.querySelectorAll('iframe').forEach(f=>f.style.transform='scale('+f.parentElement.clientWidth/Number(f.width)+')');fit();window.addEventListener('resize',fit)}</script>"""

    def layout(name, head, content):
        return f'<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{name} · {title}</title><link rel="stylesheet" href="review.css"><main><header>{brand}{head}</header>{content}</main>{fallback}</html>'

    def file(i):
        return "review-" + pages[i]["id"] + ".html"

    def save(name, content):
        (root / name).write_text(content, encoding="utf8")

    save("review.css", CSS)
    nav = "".join(f'<a href="#g{i}">{escape(g)}</a>' for i, g in enumerate(groups))
    intro = escape(data.get("subtitle", "选择画板查看页面细节与状态说明。"))
    body = f'<div class="hero"><h1>页面设计稿</h1><p>{intro}</p></div><nav class="groups">{nav}</nav>'
    cards = {g: [] for g in groups}
    for i, item in enumerate(pages):
        g = groups.index(item["group"])
        w, h = item["width"], item["height"]
        path = "pages/" + item["id"] + ".html"
        name = escape(item["title"])
        note = escape(item["note"])
        number = f"{i + 1:02}"
        frame = f'<span class="frame" style="aspect-ratio:{w}/{h}"><iframe sandbox="allow-same-origin" tabindex="-1" title="{name}" src="{path}" width="{w}" height="{h}" style="transform:scale(calc(100cqw / {w}px))"></iframe></span>'
        cards[item["group"]].append(
            f'<a class="card" href="{file(i)}">{frame}<div class="row"><span class="num">{number}</span><strong>{name}</strong></div><p>{note}</p></a>'
        )
        arrows = "".join(
            f'<a class="pill" href="{file(j)}">{text}</a>'
            for j, text in [(i - 1, "← 上一页"), (i + 1, "下一页 →")]
            if 0 <= j < len(pages)
        )
        head = f'<nav><small>{number} / {len(pages):02}</small><a href="index.html#g{g}">全部画板</a></nav>'
        info = f'<aside><span class="num">{number}　{escape(item["group"])}</span><h1>{name}</h1><p>{note}</p><hr><p>{escape(item["features"])}</p><a href="{path}" target="_blank">查看原尺寸　{w} × {h} ↗</a><nav>{arrows}</nav></aside>'
        content = f'<article class="detail"><div class="sheet" style="--w:{w}px;--ratio:{w / h}">{frame}</div>{info}</article>'
        save(file(i), layout(name, head, content))
    for i, g in enumerate(groups):
        body += f'<h2 id="g{i}">{escape(g)}<small>{len(cards[g]):02}</small></h2><div class="grid">{"".join(cards[g])}</div>'
    save(
        "index.html",
        layout(
            "总览", f"<small>{len(groups)} 组　/　{len(pages)} 张画板</small>", body
        ),
    )
    files = ["index.html", "review.css", "checks.md", "boards.json"] + [
        file(i) for i in range(len(pages))
    ]
    files += ["pages/" + p["id"] + ".html" for p in pages]
    files += [
        p.relative_to(root).as_posix()
        for p in sorted((root / "assets").rglob("*"))
        if p.is_file() and not p.name.startswith(".")
    ]
    with ZipFile(root / "offline.zip", "w", ZIP_DEFLATED) as z:
        for name in files:
            z.write(root / name, name)
    validate_board(root)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(
        description="由独立静态页面生成画板总览、逐页审阅和离线包。"
    )
    cli.add_argument("directory", type=Path)
    build(cli.parse_args().directory)
