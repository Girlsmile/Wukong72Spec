#!/usr/bin/env python3
"""Wukong72Spec workspace commands. No network, no third-party dependencies."""

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

sys.dont_write_bytecode = True
from boards import manifest, validate_board

TARGET = "最终交付"
ROUTE = "实现基准"
STACK = "实现技术栈"
STACKS = (
    "auto",
    "native",
    "flutter",
    "react-native",
    "expo",
    "uni-app",
    "web",
    "custom",
)
WEB_TARGETS = ("web", "h5")
SKILL = Path(__file__).resolve().parents[1]
ROOT = Path.cwd().resolve()
CHANGES = ROOT / "openspec/changes"
DECISIONS = ROOT / "产品资料/decisions.md"
STAGES = {
    "Explore": "explore",
    "Style": "style",
    "Design": "design",
    "Develop 试样": "trial",
    "Develop 实现": "build",
    "Verify": "verify",
}
STATES = ("进行中", "待确认", "受阻", "已暂停", "已完成")
STAGE, STATE, ACTIVE, CANDIDATE = "当前节点", "当前状态", "当前使用的版本", "待确认候选"
BLOCK, NEXT, BEFORE = "唯一待决定问题 / 受阻原因", "下一动作", "暂停前状态 / 恢复位置"
LAST, UPDATED, DECISION = "最后完成的动作", "更新时间 / 执行人", "最近有效决定"
DOC, FIG = "需求读取", "原稿读取"
VERSION = r"(?:explore|style|design|trial|build|verify)/v[0-9]{2,}"
ROW = re.compile(r"^\|\s*([^|\n]+?)\s*\|\s*([^|\n]*)\|\s*$", re.MULTILINE)


def require(cond, hint):
    if not cond:
        raise ValueError(hint)


def inside(path, base=ROOT):
    require(
        path.resolve().is_relative_to(base.resolve()) and path.resolve() == path,
        "路径越界或含符号链接",
    )
    return path


def read(p):
    return inside(p).read_text(encoding="utf8")


def write(path, data):
    inside(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", dir=path.parent, delete=False, encoding="utf8"
    ) as tmp:
        tmp.write(data)
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def url(value):
    u = urlsplit(value)
    host = u.hostname or ""
    require(
        u.scheme == "https" and not u.username and not u.password,
        "需要不含登录信息的 HTTPS 链接",
    )
    if host in ("figma.com", "www.figma.com"):
        require(
            re.match(r"^/(design|file)/[A-Za-z0-9]+(/|$)", u.path), "Figma 文件链接无效"
        )
        node = parse_qs(u.query).get("node-id", [""])[0].replace(":", "-")
        require(not node or re.fullmatch(r"\d+-\d+", node), "节点编号无效")
        return "https://" + host + u.path + ("?node-id=" + node if node else "")
    require(
        re.search(r"(^|\.)(feishu\.cn|larksuite\.com)$", host),
        "资料链接需来自飞书或 Figma",
    )
    return "https://" + host + u.path


def clean(value):
    value = re.sub(r"https?://[^\s|<>）。，]+", lambda m: url(m[0]), value)
    return " ".join(value.split()).replace("|", "｜")


def time_now():
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def fields(text):
    result = {}
    for key, value in ROW.findall(
        text.split("\n## 产物索引")[0].split("\n## 流转历史")[0]
    ):
        require(key not in result, "进度字段重复 " + key)
        result[key] = value.strip()
    return result


def update(text, values):
    head, sep, rest = text.partition("\n## 产物索引")
    if not sep:
        head, sep, rest = text.partition("\n## 流转历史")
    rows = fields(head)
    require(
        STATE in rows and STAGE in rows,
        "无法识别旧版进度表，请保留原文并按模板补齐当前字段",
    )
    for key, value in values.items():
        line = "| " + key + " | " + clean(value) + " |"
        if key in rows:
            head = re.sub(
                r"^\| *" + re.escape(key) + r" *\|[^\n]*$",
                lambda _, row=line: row,
                head,
                flags=re.MULTILINE,
            )
        else:
            pos = list(ROW.finditer(head))[-1].end()
            head = head[:pos].rstrip() + "\n" + line + "\n" + head[pos:].lstrip("\n")
    return head + sep + rest


def append_section(text, header, line):
    start = text.find("\n## " + header + "\n")
    if start < 0:
        return text.rstrip() + "\n\n## " + header + "\n\n" + line + "\n"
    end = text.find("\n## ", start + 2)
    end = len(text) if end < 0 else end
    return text[:end].rstrip() + "\n" + line + "\n" + text[end:]


def save(c, text, action, edits, index=None):
    before = fields(text)
    stamp = time_now()
    edits.update({UPDATED: stamp + " / Codex", LAST: action})
    new = update(text, edits)
    after = fields(new)
    if index:
        new = append_section(new, "产物索引", index)
    origin = (
        before[STAGE] + " / " + before[STATE]
        if (c / "progress.md").exists()
        else "启动"
    )
    cols = [
        stamp,
        origin,
        action,
        after.get(CANDIDATE, "无")
        if after.get(CANDIDATE) != "无"
        else after.get(DECISION, "无"),
        after[STAGE] + " / " + after[STATE],
        after[NEXT],
    ]
    line = " | ".join(clean(x) for x in cols)
    history = new.partition("## 流转历史")[2].split("\n## ")[0]
    new = append_section(
        new, "流转历史", "| " + line + " |" if "| 时间" in history else "- " + line
    )
    path = c / "progress.md"
    require(not path.exists() or read(path) == text, "进度已变化，重新读取后再操作")
    write(path, new)
    require(read(path) == new, "进度回读不一致")
    return new


NO_ORIGINAL = "原稿待补"
EXPORTED_ORIGINAL = "原稿导出图（见 Explore 快照及来源说明）"


def figma_link(value):
    link = url(value)
    require(urlsplit(link).hostname in ("www.figma.com", "figma.com"), "缺 Figma 链接")
    return link


def initialize(c, a):
    require(not inside(c / "progress.md").exists(), "已有记录，使用 status 或 resume")
    fig = figma_link(a.figma) if a.figma else NO_ORIGINAL
    if "://" in a.doc:
        doc = url(a.doc)
        require("figma.com" not in urlsplit(doc).hostname, "需求应为本地文件或飞书文档")
    else:
        p = Path(a.doc).resolve()
        require(p.is_file(), "需求文件不存在")
        doc = os.path.relpath(p, c)
    template = (SKILL / "templates/change/progress.md").read_text(encoding="utf8")
    text = template.replace("【变更名】", c.name)
    props = {
        "工作目标 / 本次做到哪里": a.goal,
        TARGET: a.target or "product",
        STACK: a.stack or "auto",
        ROUTE: "逐页设计稿",
        "输入": doc + " ＋ " + fig,
        STATE: "进行中",
        STAGE: "Explore",
        DOC: "待读取",
        FIG: "待读取",
        NEXT: "核对原版行为、源码与 SDK 契约，读取需求和原稿，整理功能复原与差异",
        **dict.fromkeys([ACTIVE, CANDIDATE, DECISION, BLOCK, BEFORE], "无"),
    }
    return save(c, text, "建立变更并登记资料", props)


def pause_resume(c, text, a):
    f = fields(text)
    status = f[STATE]
    if a.command == "pause":
        if status == "已暂停":
            return text
        require(status != "已完成", "已完成，不能暂停")
        return save(
            c,
            text,
            "暂停 " + a.reason,
            {STATE: "已暂停", BEFORE: f[STAGE] + " / " + status},
        )
    if status != "已暂停":
        return text
    previous = [s for s in STATES[:3] if s in f.get(BEFORE, "")]
    require(len(previous) == 1, "暂停前状态不明确，保留原状态")
    changes = {STATE: previous[0], BEFORE: "无"}
    if previous[0] == "待确认" and re.fullmatch(VERSION, f.get(CANDIDATE, "")):
        try:
            validate(c, text)
        except (ValueError, OSError, zipfile.BadZipFile) as exc:
            changes.update({STATE: "受阻", BLOCK: str(exc), NEXT: "复核快照与工作稿"})
    return save(c, text, "恢复至" + changes[STATE], changes)


def check_spec(base):
    proposal = read(base / "proposal.md")
    section = re.split(
        "^## ", proposal.partition("## Capabilities")[2], flags=re.MULTILINE
    )[0]
    names = set(re.findall(r"^[-*] +`([a-z0-9-]+)`", section, re.MULTILINE))
    specs = list((base / "specs").glob("*/spec.md"))
    require(
        names and names == {p.parent.name for p in specs},
        "提案能力名与 specs 目录不一致",
    )

    def ids(s):
        return set(re.findall(r"(?<![a-zA-Z0-9])F\d{2,}(?![a-zA-Z0-9])", s))

    covered = set()
    for path in specs:
        content = read(path)
        require("【" not in content and ids(content), "规格缺功能 ID 或含未填模板")
        require(
            "#### Scenario:" in content
            or "## REMOVED Requirements" in content
            or "## RENAMED Requirements" in content,
            "缺行为场景",
        )
        covered.update(ids(content))
    require(
        "【" not in proposal and ids(proposal) == covered,
        "提案与规格的功能 ID 不一致或含未填模板",
    )


def sources(value):
    if not isinstance(value, str):
        return set()
    parts = [v.strip() for v in value.split("+")]
    return set(parts) if len(set(parts)) == len(parts) else set()


def parity(proposal):
    """Read the feature map in the reviewed proposal, without a second scope file."""
    section = re.split(
        "^## ", proposal.partition("## 功能复原与差异")[2], flags=re.MULTILINE
    )[0]
    modes = {}
    for line in section.splitlines():
        row = [v.strip() for v in line.strip().strip("|").split("|")]
        if not re.fullmatch(r"F[0-9]{2,}", row[0]):
            continue
        feature = row[0]
        require(
            len(row) == 8 and all(row) and feature not in modes,
            feature + " 复原表需八列、每项一行且不得留空",
        )
        methods = sources(row[-1])
        require(
            row[-1] in ("excluded", "pending")
            or (methods and methods <= {"local", "service", "sdk"}),
            feature + " 验证方式不明确",
        )
        modes[feature] = methods
    expected = set(re.findall(r"(?<![a-zA-Z0-9])F[0-9]{2,}(?![a-zA-Z0-9])", proposal))
    require(
        modes and set(modes) == expected,
        "请在提案的「功能复原与差异」表逐项说明产品行为和技术约束",
    )
    return modes


def check_features(c, base, f, report):
    if STACK not in f:  # original snapshots did not have a feature matrix
        return
    approved = re.findall(r"explore/v[0-9]{2,}", f.get(ACTIVE, ""))
    require(len(approved) == 1, "缺已批准的产品定义")
    expected = parity(read(c / "artifacts" / approved[0] / "proposal.md"))
    results = report.get("features")
    require(isinstance(results, dict), "缺各端功能验证明细")
    for platform in targets(f[TARGET]):
        checks = results.get(platform)
        require(
            isinstance(checks, dict) and set(checks) == set(expected),
            platform + " 功能覆盖与提案不符",
        )
        for feature, methods in expected.items():
            item = checks[feature]
            name = platform + " " + feature
            require(
                "pending" not in methods
                and isinstance(item, dict)
                and sources(item.get("mode")) == methods
                and item.get("status") == "pass",
                name + " 未按约定来源完成实测",
            )
            evidence = item.get("evidence")
            if len(methods) == 1:
                evidence = {next(iter(methods)): evidence}
            require(
                isinstance(evidence, dict) and set(evidence) == methods,
                name + " 需为每种约定来源提供实测记录",
            )
            for method, path in evidence.items():
                label = name + " " + method
                require(
                    isinstance(path, str)
                    and path.strip()
                    and not Path(path).is_absolute(),
                    label + " 缺实测记录",
                )
                proof = inside(base / path, base)
                require(
                    proof.is_file()
                    and proof.stat().st_size
                    and proof != base / "result.json",
                    label + " 证据不可用",
                )
            require(
                len(set(evidence.values())) == len(methods), name + " 各来源需独立证据"
            )


def digest(base):
    result = {}
    for p in sorted(base.rglob("*")):
        inside(p, base)
        if p.is_file():
            h = hashlib.sha256()
            with p.open("rb") as handle:
                for part in iter(lambda: handle.read(1024 * 512), b""):
                    h.update(part)
            result[p.relative_to(base).as_posix()] = h.hexdigest()
    return result


def fingerprint(base):
    return hashlib.sha256(json.dumps(digest(base), sort_keys=True).encode()).hexdigest()


def check_links(base):
    for p in base.rglob("*.md"):
        for value in re.findall(r"https?://[^\s`<>()|。，）]+", read(p)):
            host = urlsplit(value).hostname or ""
            if re.search(r"(^|\.)(figma\.com|feishu\.cn|larksuite\.com)$", host):
                require(url(value) == value, "先移除临时链接参数 " + p.name)


def image(p):
    if not p.is_file():
        return False
    with p.open("rb") as f:
        magic = f.read(12)
    return (
        magic.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff"))
        or magic[:4] == b"RIFF"
        and magic[8:] == b"WEBP"
    ) and p.stat().st_size > 24


def check_stage(base, stage):
    required = {
        "explore": ["source-notes.md"],
        "style": ["comparison.md"],
        "design": ["index.html", "offline.zip", "checks.md"],
        "trial": ["trial.md"],
        "build": ["build.md"],
        "verify": [
            "ui.md",
            "regression.md",
            "quality.md",
            "similarity.md",
            "evidence.md",
        ],
    }
    for name in required[stage]:
        path = inside(base / name)
        require(path.is_file() and path.stat().st_size, "缺少产物 " + name)
    if stage == "explore":
        check_spec(base)
        require(any(image(p) for p in base.glob("original.*")), "缺可核验原稿")
    if stage == "verify":
        report = json.loads(read(base / "result.json"))
        require(
            isinstance(report, dict) and report.get("build") and report.get("baseline"),
            "缺 build 和 baseline 版本标识",
        )
        for check in ("ui", "regression", "quality"):
            require(report.get(check) == "pass", "验收未通过 " + check)
        total = report.get("total")
        require(type(total) is int and total > 0, "缺少可比较的业务符号总数")
        for check in ("exact", "normalized"):
            count = report.get(check)
            require(
                type(count) is int and 0 <= count and count * 20 < total,
                "缺少有效结果或覆盖率达到 5% " + check,
            )
    if stage == "style":
        require(sum(image(p) for p in base.rglob("*")) >= 10, "需十套预览")
    if stage == "design":
        with zipfile.ZipFile(base / "offline.zip") as z:
            require(
                z.testzip() is None
                and any(Path(n).name == "index.html" for n in z.namelist()),
                "离线 ZIP 不完整",
            )
    check_links(base)


def targets(value):
    items = value.split(",")
    require(
        all(re.fullmatch(r"[a-z][a-z0-9-]*", v) for v in items),
        "目标端应为小写英文短名",
    )
    require(len(items) == len(set(items)), "目标端重复")
    require(
        len(items) == 1 or not set(items).intersection({"design", "product", "app"}),
        "请列出具体目标端，不能混用泛指目标",
    )
    return items


def project_file(root, value):
    require(
        isinstance(value, str) and value.strip() and not Path(value).is_absolute(),
        "缺项目相对路径",
    )
    path = inside(ROOT / value)
    require(
        path.exists() and not path.is_relative_to(root / "artifacts"),
        "工程文件缺失或指向快照",
    )
    require(
        not any(
            (d / "boards.json").is_file()
            for d in [path.parent, path.parent.parent]
            if d.is_relative_to(ROOT)
        ),
        "不能将设计画板当作工程",
    )
    return path


def check_project(c, target, stack, run):
    project = project_file(c, run.get("project"))
    if stack == "auto":
        stack = (
            "web"
            if target in WEB_TARGETS
            else "native"
            if target in ("ios", "android")
            else "custom"
        )
    if stack == "native" and target == "ios":
        require(
            project.is_dir()
            and project.suffix in (".xcworkspace", ".xcodeproj")
            and inside(
                project
                / (
                    "contents.xcworkspacedata"
                    if project.suffix == ".xcworkspace"
                    else "project.pbxproj"
                )
            ).is_file(),
            "缺 iOS 工程或工作区",
        )
        return
    require(
        project.is_file()
        and project.stat().st_size > 0
        and project.suffix.lower() not in (".zip", ".md"),
        "缺工程入口文件",
    )
    if stack == "native" and target == "android":
        require(
            project.name
            in (
                "settings.gradle",
                "settings.gradle.kts",
                "build.gradle",
                "build.gradle.kts",
            ),
            "缺 Android Gradle 工程",
        )
        return
    if stack == "web":
        require(target in WEB_TARGETS, "网页交付不能代替其他目标端")
        require(
            project.name == "package.json"
            or project.suffix.lower()
            in (
                ".html",
                ".htm",
                ".js",
                ".ts",
                ".tsx",
                ".jsx",
                ".mjs",
                ".vue",
                ".svelte",
                ".php",
                ".py",
            ),
            "缺 Web 项目入口",
        )
    else:
        require(
            project.suffix.lower() not in (".html", ".htm"),
            "离线设计稿不能代替目标工程",
        )
    entry = project_file(
        c, run.get("entry", run.get("project") if stack == "web" else None)
    )
    require(
        entry.is_file()
        and entry.stat().st_size
        and entry.suffix.lower() not in (".json", ".zip", ".md"),
        "缺实际业务入口",
    )
    if stack == "custom" and target not in WEB_TARGETS:
        require(entry.suffix.lower() not in (".html", ".htm"), "需提供宿主或业务入口")
    if stack == "flutter":
        require(
            project.name == "pubspec.yaml"
            and re.search(r"(?m)^\s*flutter\s*:", read(project))
            and entry.suffix == ".dart",
            "需 Flutter 清单和 Dart 入口",
        )
    if stack in ("react-native", "expo"):
        require(
            project.name == "package.json"
            and entry.suffix in (".js", ".jsx", ".tsx", ".ts", ".mjs", ".cjs"),
            "需 React Native 或 Expo 清单及 JS/TS 入口",
        )
        manifest_data = json.loads(read(project))
        require(
            isinstance(manifest_data, dict)
            and isinstance(manifest_data.get("dependencies"), dict)
            and (
                "expo" in manifest_data["dependencies"]
                if stack == "expo"
                else {"react-native", "expo"}.intersection(
                    manifest_data["dependencies"]
                )
            ),
            "找不到对应的运行依赖",
        )
    if stack == "uni-app":
        require(
            project.name == "pages.json"
            and inside(project.with_name("manifest.json")).is_file()
            and entry.suffix.lower()
            in (".vue", ".nvue", ".uvue", ".uts", ".js", ".ts"),
            "需 uni-app 页面配置、应用配置与入口",
        )


def check_delivery(c, base, f):
    # Snapshots made before target-specific evidence was required remain readable.
    if STACK not in f and f.get(TARGET) in (None, "web", "product"):
        return
    platforms = targets(f.get(TARGET, "product"))
    for platform in platforms:
        folder = inside(base / "runs" / platform) if len(platforms) > 1 else base
        run = json.loads(read(folder / "run.json"))
        require(
            isinstance(run, dict)
            and run.get("target") == platform
            and run.get("mode") == ("web" if platform in WEB_TARGETS else "app"),
            platform + " 运行入口不符，预览不能替代实际交付",
        )
        expected = f.get(STACK, "auto")
        stack = run.get("stack", expected)
        require(
            stack in STACKS and expected in ("auto", stack),
            platform + " 技术栈与约定不符",
        )
        check_project(c, platform, stack, run)
        require(
            isinstance(run.get("launch"), str)
            and run["launch"].strip()
            and read(folder / "run.log").strip()
            and any(image(p) for p in folder.glob("launch.*")),
            platform + " 缺启动方式、运行日志或截图",
        )


def check_new_design(c, base):
    validate_board(base)
    ids = set(
        re.findall(
            r"(?<![A-Za-z0-9])F[0-9]{2,}(?![A-Za-z0-9])", read(c / "proposal.md")
        )
    )
    data = manifest(base)
    covered = set()
    for page in data["pages"]:
        covered.update(re.findall(r"F[0-9]{2,}", page["features"]))
    nonvisual = data.get("nonvisual", {})
    require(
        isinstance(nonvisual, dict)
        and all(isinstance(v, str) and v.strip() for v in nonvisual.values()),
        "非界面能力需写实测方式",
    )
    require(
        covered and ids == covered.union(nonvisual),
        "画板功能覆盖不匹配 "
        + str(sorted(ids.symmetric_difference(covered.union(nonvisual)))),
    )


def snapshot(c, text, a):
    f = fields(text)
    stage = STAGES[f[STAGE]]
    require(stage == "explore" or not (a.figma or a.preview), "原稿仅在 Explore 录入")
    target = inside(c / "artifacts" / stage)
    n = (
        max(
            (int(p.name[1:]) for p in target.glob("v*") if p.name[1:].isdigit()),
            default=0,
        )
        + 1
    )
    version = f"{stage}/v{n:02d}"
    blocked = (a.blocked or "").strip()
    edits = {}
    with tempfile.TemporaryDirectory(dir=c) as tmp:
        base = Path(tmp)
        if stage == "explore":
            doc, sep, source = f.get("输入", "").rpartition(" ＋ ")
            if a.figma:
                require(sep and doc, "缺少需求来源")
                edits["输入"] = doc + sep + figma_link(a.figma)
            elif a.preview and source == NO_ORIGINAL:
                edits["输入"] = doc + sep + EXPORTED_ORIGINAL
            check_spec(c)
            if STACK in f and not blocked:
                parity(read(c / "proposal.md"))
            for name in ["proposal.md", "source-notes.md"]:
                shutil.copyfile(inside(c / name), base / name)
            for spec in (c / "specs").glob("*/spec.md"):
                out = base / spec.relative_to(c)
                out.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(inside(spec), out)
            require(bool(read(base / "source-notes.md").strip()), "缺来源说明")
            if a.preview:
                preview = inside(ROOT / a.preview)
                require(image(preview), "需要真实 PNG、JPEG 或 WebP 原稿")
                shutil.copyfile(preview, base / ("original" + preview.suffix.lower()))
            if not a.preview and not blocked:
                blocked = "请补充可访问的 Figma 原稿或节点导出图"
            edits.update({DOC: "已读取", FIG: "已读取" if a.preview else "受阻"})
        else:
            require(a.directory, "使用 --dir 指定本次独立产物目录")
            src = inside(ROOT / a.directory)
            require(src.is_dir() and not c.is_relative_to(src), "需要独立的产物目录")
            digest(src)  # refuse symlinks before copying
            shutil.copytree(src, base, dirs_exist_ok=True)
        check_links(base)
        if stage == "verify" and not blocked:
            check_build(c, base, f)
        if not blocked:
            check_stage(base, stage)
            if stage == "design":
                check_new_design(c, base)
            if stage == "build":
                check_delivery(c, base, f)
        sha = fingerprint(base)
        target.mkdir(parents=True, exist_ok=True)
        final = target / version.split("/")[1]
        require(not final.exists(), "快照已存在")
        base.rename(final)
    state = (
        "受阻"
        if blocked
        else ("待确认" if stage not in ("build", "verify") else "进行中")
    )
    todo = {
        "explore": "确认产品定义",
        "style": "选择视觉方向",
        "design": "确认逐页画板和状态说明",
        "trial": "核实开工授权",
        "build": "进入 Verify",
        "verify": "核对全部验收结论",
    }
    edits.update(
        {
            CANDIDATE: version,
            STATE: state,
            NEXT: blocked or todo[stage],
            BLOCK: blocked or (todo[stage] if state == "待确认" else "无"),
        }
    )
    index = f"| {version} | {f.get(ACTIVE, '无')} | artifacts/{version}/ | sha256={sha} | {state} |"
    return save(c, text, "保存快照 " + version, edits, index)


def verify_version(c, text, version, working=False):
    require(re.fullmatch(VERSION, version), "无可用快照，请先 snapshot")
    base = inside(c / "artifacts" / version)
    stage = version.split("/")[0]
    require(base.is_dir(), "找不到快照 " + version)
    entry = [
        line for line in text.splitlines() if line.startswith("| " + version + " |")
    ]
    require(
        len(entry) == 1
        and "sha256=" + fingerprint(base) in entry[0]
        and "受阻" not in entry[0],
        "快照不完整、已受阻或内容已改变 " + version,
    )
    check_stage(base, stage)
    if stage == "explore" and working:
        check_spec(c)
        for p in base.rglob("*.md"):
            require(
                inside(c / p.relative_to(base)).read_bytes() == p.read_bytes(),
                "工作稿已变，请另存新版",
            )


def check_build(c, base, f):
    builds = re.findall(r"build/v[0-9]{2,}", f.get(ACTIVE, ""))
    data = json.loads(read(base / "result.json"))
    require(
        builds and isinstance(data, dict) and data.get("build") == builds[-1],
        "报告与生效构建不符",
    )

    check_features(c, base, f, data)


def validate(c, text):
    f = fields(text)
    require(
        f[STATE] != "受阻"
        and not (f[STATE] == "已暂停" and "受阻" in f.get(BEFORE, "")),
        f.get(BLOCK, "受阻"),
    )
    require(f.get(DOC) == f.get(FIG) == "已读取", "需求和原稿尚未核验")
    doc, sep, figma = f.get("输入", "").rpartition(" ＋ ")
    require(
        sep and doc and (figma == EXPORTED_ORIGINAL or figma == figma_link(figma)),
        "资料引用不完整",
    )
    if not doc.startswith("https://"):
        require((c / doc).is_file(), "需求文件已移动，请恢复对应相对路径")
    else:
        require(doc == url(doc), "请使用永久文档链接")
    versions = re.findall(VERSION, f.get(ACTIVE, ""))
    required = list(STAGES.values())[: list(STAGES).index(f[STAGE])]
    if f.get(ROUTE) == "选定风格直接实现" and "design" in required:
        required.remove("design")
    require(
        [v.split("/")[0] for v in versions][: len(required)] == required,
        "上游版本缺失或顺序不符",
    )
    candidate = f.get(CANDIDATE, "无")
    if candidate != "无":
        require(candidate.startswith(STAGES[f[STAGE]] + "/"), "候选与当前节点不匹配")
        versions.append(candidate)
    require(versions, "没有可校验的快照")
    for version in versions:
        check_working = not candidate.startswith("explore/") or version == candidate
        verify_version(c, text, version, working=check_working)
        if version.startswith("build/"):
            check_delivery(c, c / "artifacts" / version, f)
        if version.startswith("verify/"):
            check_build(c, c / "artifacts" / version, f)
    if f.get(DECISION, "无") != "无":
        require(
            DECISIONS.is_file() and f[DECISION] in read(DECISIONS), "无法定位产品决定"
        )


def advance(c, text, a):
    f = fields(text)
    stage = f[STAGE]
    key = STAGES[stage]
    if a.stack:
        require(
            key in ("style", "design", "trial")
            and f.get(STACK, "auto") in ("auto", a.stack),
            "不能静默更换已确定的技术栈",
        )
        f[STACK] = a.stack
    if a.target:
        require(
            key in ("style", "design", "trial")
            and f.get(TARGET, "product") in ("product", "app", a.target),
            "不能静默更换已确定的平台",
        )
        f[TARGET] = a.target
    selected = (
        a.direct
        and key == "design"
        and f.get(CANDIDATE) == "无"
        and f[STATE] == "进行中"
        and a.version.startswith("style/")
        and a.version in re.findall(VERSION, f.get(ACTIVE, ""))
    )
    require(selected or f.get(CANDIDATE) == a.version, "必须是当前候选版本")
    validate(c, text)
    active = re.findall(VERSION, f.get(ACTIVE, ""))
    if not selected:
        active = [v for v in active if v.split("/")[0] != key] + [a.version]
    edits = {ACTIVE: "、".join(active), CANDIDATE: "无", STATE: "进行中", BLOCK: "无"}
    if a.target:
        edits[TARGET] = a.target
    if a.stack:
        edits[STACK] = a.stack
    require(not (a.design_only and a.direct), "不能同时指定只做设计和直接实现")
    require(not a.design_only or key == "design", "仅 Design 可按只做设计结束")
    require(
        not a.design_only or f.get(TARGET) == "design",
        "应用目标不能以 HTML 结束",
    )
    require(
        f.get(TARGET) != "design" or key != "design" or a.design_only,
        "仅设计目标不能默认开工",
    )
    if a.direct:
        require(
            (key == "style" or selected) and f.get(TARGET, "product") != "design",
            "仅工程交付可在选定风格后直接开工",
        )
        edits[ROUTE] = "选定风格直接实现"
    elif key in ("style", "design"):
        edits[ROUTE] = "逐页设计稿"
    if key in ("explore", "style", "design", "trial"):
        require(
            (selected or f[STATE] == "待确认") and a.decision and a.decision.strip(),
            "尚缺用户明确决定",
        )
        require(
            a.decision.strip() not in ("继续", "继续。", "继续项目"), "继续不是授权"
        )
        old = read(DECISIONS) if DECISIONS.exists() else "# 产品决定记录\n"
        number = 1 + max(
            [
                int(i)
                for i in re.findall(
                    r"^- " + re.escape(c.name) + r" D(\d+) ", old, re.MULTILINE
                )
            ],
            default=0,
        )
        ident = f"{c.name} D{number:02d}"
        write(
            DECISIONS,
            old.rstrip()
            + "\n\n- "
            + ident
            + " "
            + a.version
            + " "
            + clean(a.decision)
            + "\n",
        )
        edits[DECISION] = ident
    if key == "verify":
        require(a.passed, "必须核对并明确 --passed，不能依据文件存在推定通过")
    if key == "build":
        require(
            all(
                inside(c / p).is_file() and read(c / p).strip()
                for p in ("design.md", "tasks.md")
            ),
            "缺技术方案或任务清单",
        )
    if key == "verify" or a.design_only:
        edits.update({STATE: "已完成", NEXT: "查看 artifacts/" + a.version})
    else:
        nxt = list(STAGES)[list(STAGES).index(stage) + 1]
        if a.direct:
            nxt = "Develop 试样"
        edits.update({STAGE: nxt, NEXT: "按已确认范围执行 " + nxt})
        if nxt.startswith("Develop") and f.get(TARGET, "product") != "design":
            edits[NEXT] = (
                "在独立 "
                + f.get(TARGET, "product")
                + " 工程执行"
                + nxt
                + "，在每个目标端运行真实工程，分别保留启动证据"
            )
        if nxt == "Design":
            edits[NEXT] = "逐页制作设计画板，保留最终目标 " + f.get(TARGET, "原目标")
    return save(c, text, "采用 " + a.version, edits)


def rollback(c, text, a):
    f = fields(text)
    verify_version(c, text, a.version)
    key = a.version.split("/")[0]
    order = list(STAGES.values())
    idx = order.index(key)
    require(idx <= order.index(STAGES[f[STAGE]]), "不能向后跳过节点")
    entry = next(
        line for line in text.splitlines() if line.startswith("| " + a.version + " |")
    )
    previous = re.findall(VERSION, entry.split("|")[2])
    active = re.findall(VERSION, f[ACTIVE])
    require(
        [v for v in previous if order.index(v.split("/")[0]) < idx]
        == [v for v in active if order.index(v.split("/")[0]) < idx],
        "上游已变，需重新出稿",
    )
    if key == "build":
        keep = [v for v in active if order.index(v.split("/")[0]) < idx]
        return save(
            c,
            text,
            "退回实现 " + a.reason,
            {
                STAGE: "Develop 实现",
                STATE: "进行中",
                CANDIDATE: "无",
                ACTIVE: "、".join(keep),
                NEXT: "修复并保存新构建，重验受影响的场景",
                BLOCK: "无",
            },
        )
    require(key != "verify", "复测需要新证据，返工请指定原构建")
    keep = [v for v in active if order.index(v.split("/")[0]) <= idx]
    edits = {
        STAGE: list(STAGES)[idx],
        STATE: "待确认",
        CANDIDATE: a.version,
        ACTIVE: "、".join(keep) or "无",
        NEXT: "复核回退候选与工作稿，重新确认，重验下游",
        BLOCK: "回退版本是否采用？",
    }
    return save(c, text, "回退候选 " + a.version + " " + a.reason, edits)


def main():
    p = argparse.ArgumentParser(description="在产品项目根目录执行，路径相对工作区。")
    sub = p.add_subparsers(dest="command", required=True)
    for name in (
        "init",
        "status",
        "pause",
        "resume",
        "block",
        "snapshot",
        "validate",
        "advance",
        "rollback",
    ):
        q = sub.add_parser(name)
        if name == "status":
            q.add_argument("change", nargs="?")
        else:
            q.add_argument("change")
        if name in ("init", "advance"):
            q.add_argument(
                "--target",
                action="append",
                help="目标端，可重复，例如 --target ios --target android",
            )
            q.add_argument("--stack", choices=STACKS)
        if name == "init":
            q.add_argument("--doc", required=True)
            q.add_argument("--figma", help="原稿链接，缺失时可先保存受阻草稿")
            q.add_argument("--goal", default="按产品定义完成本次变更")
        if name in ("pause", "block", "rollback"):
            q.add_argument("--reason", default="用户要求", required=name != "pause")
        if name == "snapshot":
            q.add_argument("--preview")
            q.add_argument("--figma", help="Explore 补录的原稿链接")
            q.add_argument("--dir", dest="directory")
            q.add_argument("--blocked")
        if name in ("advance", "rollback"):
            q.add_argument("--version", required=True)
        if name == "advance":
            q.add_argument("--decision")
            q.add_argument("--design-only", action="store_true")
            q.add_argument(
                "--direct", "--start-app", dest="direct", action="store_true"
            )
            q.add_argument("--passed", action="store_true")
    a = p.parse_args()
    cmd = a.command
    if cmd in ("init", "advance") and a.target:
        a.target = ",".join(targets(",".join(a.target)))
        require(
            cmd == "init" or a.target != "design", "不能在实施时将交付目标改成设计稿"
        )
    if not a.change:
        paths = sorted(inside(CHANGES).glob("*/progress.md"))
        for path in paths:
            if path.parent.name != "archive":
                print(path.parent.name, read(path), sep="\n")
        if not paths:
            print("没有进度记录")
        return
    require(
        re.fullmatch(r"[\w][\w.-]*", a.change) and a.change != "archive", "变更名无效"
    )
    c = inside(CHANGES / a.change)
    if cmd == "status":
        print(read(c / "progress.md"))
        return
    require(not ROOT.is_relative_to(SKILL), "请在技能目录以外的产品工作区执行")
    if cmd == "init":
        result = initialize(c, a)
    else:
        text = read(c / "progress.md")
        f = fields(text)
        require(
            f.get(STAGE) in STAGES and f.get(STATE) in STATES and NEXT in f,
            "旧进度缺少结构化字段，请保留原文，按模板补齐后再写",
        )
        if cmd in ("pause", "resume"):
            result = pause_resume(c, text, a)
        elif cmd == "validate":
            validate(c, text)
            print("结构通过，实际审批与验收仍需证据。")
            return
        else:
            require(f[STATE] != "已暂停", "请先恢复")
            require(f[STATE] != "已完成" or cmd == "rollback", "变更已完成")
            if cmd == "block":
                require(a.reason.strip(), "请填写受阻原因")
                result = save(
                    c,
                    text,
                    "记录受阻",
                    {STATE: "受阻", BLOCK: a.reason, NEXT: a.reason},
                )
            else:
                result = {
                    "snapshot": snapshot,
                    "advance": advance,
                    "rollback": rollback,
                }[cmd](c, text, a)
    print(result.partition("## 产物索引")[0])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        print("未通过：", error, file=sys.stderr)
        sys.exit(1)
