"""Build the standalone handbook and both ZIPs from the repository root."""

import html
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from markdown_it import MarkdownIt

m = MarkdownIt().enable("table")
sections = [
    (
        "开始使用",
        [
            ("README.md", "启动与继续"),
            ("START.md", "启动说明"),
            ("core/flow.md", "节点流转表"),
        ],
    ),
    (
        "通用流程",
        [
            ("core/" + i.lower() + ".md", i + "　" + j)
            for i, j in [
                ("Explore", "产品定义"),
                ("Style", "风格选择"),
                ("Design", "交互稿"),
                ("Develop", "开工与实现"),
                ("Verify", "验收"),
            ]
        ],
    ),
    (
        "技术栈适配",
        [
            ("adapters/" + i + ".md", j)
            for i, j in [
                ("README", "如何选择"),
                ("ios", "iOS"),
                ("android", "Android"),
                ("flutter", "Flutter"),
                ("react-native", "React Native"),
                ("uniapp", "uni-app"),
                ("web", "Web / H5"),
            ]
        ],
    ),
    (
        "复用模板",
        [
            ("templates/" + i + ".md", j)
            for i, j in [
                ("README", "使用方法"),
                ("change/progress", "进度记录"),
                ("decisions", "四项决定"),
                ("change/proposal", "产品定义"),
                ("change/specs/capability-name/spec", "行为规格"),
                ("change/design", "技术方案"),
                ("change/tasks", "任务清单"),
                ("change/evidence", "验证证据"),
            ]
        ],
    ),
    (
        "完整示例",
        [
            ("examples/flow.md", "流转演练"),
            ("examples/README.md", "恢复草稿"),
            ("examples/openspec/specs/drafts/spec.md", "当前规格"),
        ]
        + [
            ("examples/openspec/changes/restore-draft/" + i + ".md", j)
            for i, j in [
                ("proposal", "提案"),
                ("specs/drafts/spec", "增量规格"),
                ("design", "技术决定"),
                ("tasks", "实施任务"),
                ("evidence", "证据示例"),
            ]
        ],
    ),
]
sections[0][1].append(("core/commands.md", "流程命令"))
pages = [f for _, items in sections for f, _ in items]
ids = {Path(f).resolve(): "s" + str(i) for i, f in enumerate(pages)}
nav = []
body = []


def render(path, group):
    def link(match):
        label, target = match.groups()
        if target.startswith("https://"):
            return match[0]
        return "[" + label + "](#" + ids[(path.parent / target).resolve()] + ")"

    raw = path.read_text(encoding="utf8")
    md = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, raw)
    content = (
        m.render(md)
        .replace("<table>", '<div class="grid"><table>')
        .replace("</table>", "</table></div>")
    )
    if path == Path("README.md"):
        stats = '<div class="stats"><b>2 <em>类资料</em></b><b>≤4 <em>次确认</em></b><b>5 <em>个阶段</em></b><b>6 <em>份适配指南</em></b></div>'
        launcher = Path("tools/launcher.html").read_text(encoding="utf8")
        content = content.replace("</h1>", "</h1>" + stats).replace(
            "<h2>在 Codex", launcher + "<h2>在 Codex"
        )
    elif group == "复用模板" and path.name != "README.md":
        content += (
            "<details><summary>查看可复制的 Markdown 模板</summary><pre>"
            + html.escape(raw)
            + "</pre></details>"
        )
    return content


for group, items in sections:
    nav.append(f"<small>{group}</small>")
    for filename, name in items:
        path = Path(filename)
        key = ids[path.resolve()]
        nav.append(f'<a href="#{key}">{name}</a>')
        body.append(
            f'<section id="{key}"><label>{group}　/　{filename}</label>{render(path, group)}</section>'
        )

page = Path("团队执行手册.html")
template = Path("tools/manual.html").read_text(encoding="utf8")
page.write_text(
    template.replace("{{nav}}", "".join(nav)).replace("{{sections}}", "".join(body)),
    encoding="utf8",
)


def package(name, paths, prefix=""):
    with ZipFile(name, "w") as archive:
        for path in sorted(paths):
            info = ZipInfo(prefix + path.as_posix())
            info.external_attr = 0o100644 << 16
            archive.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED)


files = [Path(p) for p in pages] + [
    p
    for p in Path("examples/handoff").rglob("*")
    if p.is_file() and p.suffix in (".md", ".html")
]
package("团队执行手册-文档版.zip", files + [page])
package(
    "Wukong72Spec-skill.zip",
    files
    + [
        Path(p)
        for p in (
            "SKILL.md",
            "agents/openai.yaml",
            "scripts/wukong.py",
            "scripts/boards.py",
        )
    ],
    "wukong72spec/",
)
