"""Exercise the public commands from a separate workspace."""

import base64
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/wukong.py"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="冷启动 test ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.change = self.root / "openspec/changes/reader"
        self.progress = self.change / "progress.md"
        self.prd = self.root / "产品 需求.md"
        self.prd.write_text("# 书签\n最多十二条。", encoding="utf8")

    def cli(self, *args, ok=True):
        p = subprocess.run(
            [sys.executable, str(SCRIPT), *args],
            cwd=self.root,
            capture_output=True,
            check=False,
            encoding="utf8",
        )
        self.assertEqual(p.returncode, 0 if ok else 1, (args, p.stderr, p.stdout))
        return p.stdout if ok else p.stderr

    def init(self, target="product", *extra, original=True):
        self.cli(
            "init",
            "reader",
            "--target",
            target,
            *extra,
            "--doc",
            self.prd.name,
            *(
                [
                    "--figma",
                    "https://www.figma.com/design/ABC/Hello?node-id=17-23&t=REMOVE_ME#bad",
                ]
                if original
                else []
            ),
        )
        (self.change / "proposal.md").write_text(
            "F01 书签\n## Capabilities\n### New Capabilities\n- `marks`\n## 功能复原与差异\n| F01 | 书签需求 | 刷新仍保留 | 布局 | 状态管理 | 本地存储 | 刷新后读取 | local |\n## Impact\n网页",
            encoding="utf8",
        )
        self.spec = self.change / "specs/marks/spec.md"
        self.spec.parent.mkdir(parents=True)
        self.spec.write_text(
            "## ADDED Requirements\n### Requirement: 添加书签\n系统 SHALL 保存。\n#### Scenario: 添加 F01\n- **WHEN** 添加\n- **THEN** 成功",
            encoding="utf8",
        )
        (self.change / "source-notes.md").write_text("需求第 1 页。", encoding="utf8")
        (self.root / "shot.png").write_bytes(PNG)

    def snapshot(self, *extra):
        self.cli("snapshot", "reader", "--preview", "shot.png", *extra)

    def text(self):
        return self.progress.read_text(encoding="utf8")

    def hashes(self):
        return {
            p.relative_to(self.root): hashlib.sha256(p.read_bytes()).digest()
            for p in self.root.rglob("*")
            if p.is_file()
        }

    def test_source_only_then_figma(self):
        self.init("android", "--target", "ios", "--stack", "flutter", original=False)
        self.cli("snapshot", "reader", "--blocked", "尚缺原稿")
        self.assertIn("原稿待补", self.text())
        self.assertIn("| 最终交付 | android,ios |", self.text())
        self.accept("explore/v01", "--decision", "开始", ok=False)
        self.cli("pause", "reader")
        self.cli("resume", "reader")
        self.assertIn("| 当前状态 | 受阻 |", self.text())
        self.cli(
            "snapshot",
            "reader",
            "--figma",
            "https://demo.feishu.cn/wiki/test",
            "--preview",
            "shot.png",
            ok=False,
        )
        self.snapshot("--figma", "https://www.figma.com/design/ABC/Foo?t=REMOVE_ME")
        self.assertNotIn("REMOVE_ME", self.text())
        self.assertIn("https://www.figma.com/design/ABC/Foo", self.text())
        self.accept("explore/v02", "--decision", "确认范围")
        self.cli("validate", "reader")

    def test_source_only_then_export(self):
        self.init(original=False)
        self.cli("snapshot", "reader")
        self.cli("validate", "reader", ok=False)
        self.snapshot()
        self.assertIn("原稿导出图", self.text())
        self.cli("validate", "reader")

    def test_missing_preview_pause_resume(self):
        self.init()
        self.assertNotIn("REMOVE_ME", self.text())
        self.assertIn("../../../产品 需求.md", self.text())
        self.cli("snapshot", "reader", "--blocked", "无原稿")
        self.assertIn("| 当前状态 | 受阻 |", self.text())
        v1 = self.change / "artifacts/explore/v01/proposal.md"
        self.assertTrue(v1.is_file())
        self.cli(
            "advance",
            "reader",
            "--version",
            "explore/v01",
            "--decision",
            "可以",
            ok=False,
        )
        self.cli("pause", "reader")
        self.cli("resume", "reader")
        self.assertIn("| 当前状态 | 受阻 |", self.text())
        self.snapshot()
        self.assertIn("explore/v02", self.text())
        self.assertIn("| 当前状态 | 待确认 |", self.text())
        self.cli("validate", "reader")

    def test_handoff(self):
        shutil.copytree(ROOT / "examples/handoff", self.root, dirs_exist_ok=True)
        self.progress = self.root / "openspec/changes/add-reader/progress.md"
        self.cli("resume", "add-reader")
        self.assertIn("| 当前状态 | 待确认 |", self.text())
        self.assertIn("恢复", self.text())
        self.assertNotIn("| 更新时间 / 执行人 | 2026-12-01", self.text())
        before = self.hashes()
        self.cli("status")
        self.cli("resume", "add-reader")
        self.assertEqual(before, self.hashes())
        self.cli("pause", "add-reader")
        self.assertIn("待确认", self.text())
        self.assertIn("| 当前状态 | 已暂停 |", self.text())

    def test_stale_or_mutated_candidate(self):
        self.init()
        self.snapshot()
        for path in (self.spec, self.change / "artifacts/explore/v01/proposal.md"):
            old = path.read_bytes()
            path.write_bytes(old + b" drift")
            self.cli(
                "advance",
                "reader",
                "--version",
                "explore/v01",
                "--decision",
                "确认",
                ok=False,
            )
            path.write_bytes(old)
        self.cli(
            "advance",
            "reader",
            "--version",
            "explore/v02",
            "--decision",
            "确认",
            ok=False,
        )
        self.cli("advance", "reader", "--version", "explore/v01", ok=False)
        self.assertIn("| 当前节点 | Explore |", self.text())

    def test_coverage(self):
        self.init()
        for bad in ["F02", "F01 F02", ""]:
            self.spec.write_text("#### Scenario: 测试 " + bad, encoding="utf8")
            self.cli("snapshot", "reader", "--preview", "shot.png", ok=False)
        self.spec.write_text("#### Scenario: 测试 F01", encoding="utf8")
        self.spec.parent.rename(self.spec.parent.with_name("other"))
        self.cli("snapshot", "reader", "--preview", "shot.png", ok=False)
        self.assertFalse((self.change / "artifacts/explore/v01").exists())

    def test_reject_overwrite_and_escape(self):
        self.init()
        before = self.hashes()
        for name in ["../bad", "reader", "/tmp/foo", "archive"]:
            self.cli(
                "init",
                name,
                "--doc",
                self.prd.name,
                "--figma",
                "https://figma.com/file/a",
                ok=False,
            )
        self.assertEqual(before, self.hashes())

    def accept(self, version, *args, ok=True):
        self.cli("advance", "reader", "--version", version, *args, ok=ok)

    def stage(self, name, files):
        directory = self.root / name
        directory.mkdir(exist_ok=True)
        for file in files:
            (directory / file).write_bytes(PNG if file.endswith(".png") else b"checked")
        self.cli("snapshot", "reader", "--dir", name)

    def to_style(self, target="product", *extra):
        self.init(target, *extra)
        self.snapshot()
        self.accept("explore/v01", "--decision", "范围确认")
        self.stage("options", ["comparison.md"] + [str(i) + ".png" for i in range(10)])

    def test_rollback_preserves_authorization(self):
        self.to_style()
        decisions = self.root / "产品资料/decisions.md"
        before = decisions.read_bytes()
        self.cli(
            "rollback", "reader", "--version", "explore/v01", "--reason", "范围改动"
        )
        self.assertIn("| 当前节点 | Explore |", self.text())
        self.assertEqual(decisions.read_bytes(), before)
        self.assertTrue((self.change / "artifacts/style/v01/comparison.md").exists())
        self.accept("style/v01", "--decision", "确认", ok=False)
        self.accept("explore/v01", "--decision", "继续", ok=False)
        self.snapshot()
        self.accept("explore/v02", "--decision", "确认新版")
        self.assertIn("reader D02", self.text())

    def test_full_flow(self):
        self.to_style("web")
        self.accept("style/v01", "--decision", "选择 03")
        self.boards()
        self.accept("design/v01", "--decision", "只做试样")
        self.stage("trial", ["trial.md"])
        self.accept("trial/v01", ok=False)
        self.accept("trial/v01", "--decision", "按确认稿开发")
        self.write_run(
            self.root / "build", "web", "public/main.html", "public/main.html", "web"
        )
        self.stage("build", ["build.md"])
        self.accept("build/v01", ok=False)
        for name in ["tasks.md", "design.md"]:
            (self.change / name).write_text("tested")
        self.accept("build/v01")
        self.assertIn("| 当前节点 | Verify |", self.text())
        self.cli("advance", "reader", "--version", "build/v01", "--passed", ok=False)
        result = self.root / "verify/result.json"
        result.parent.mkdir()
        report = {
            "build": "build/v01",
            "features": {
                "web": {
                    "F01": {
                        "mode": "local",
                        "status": "pass",
                        "evidence": "regression.md",
                    }
                }
            },
            "baseline": "fixture",
            "ui": "pass",
            "regression": "pass",
            "quality": "pass",
            "total": 1000,
            "exact": 49,
            "normalized": 49,
        }
        for name in [
            "ui.md",
            "quality.md",
            "regression.md",
            "similarity.md",
            "evidence.md",
        ]:
            (result.parent / name).write_text("test evidence")
        for overrides in (
            {"total": 0},
            {"exact": 50},
            {"normalized": 50},
            {"baseline": ""},
            {"build": "build/v02"},
            {"ui": "blocked"},
            {"features": {}},
            {
                "features": {
                    "web": {
                        "F01": {
                            "mode": "mock",
                            "status": "pass",
                            "evidence": "regression.md",
                        }
                    }
                }
            },
            {
                "features": {
                    "web": {
                        "F01": {
                            "mode": "local",
                            "status": "pass",
                            "evidence": "gone.md",
                        }
                    }
                }
            },
        ):
            result.write_text(json.dumps({**report, **overrides}))
            self.cli("snapshot", "reader", "--dir", "verify", ok=False)
        result.write_text(json.dumps(report))
        self.stage(
            "verify",
            ["ui.md", "quality.md", "regression.md", "similarity.md", "evidence.md"],
        )
        self.accept("verify/v01", ok=False)
        self.accept("verify/v01", "--passed")
        self.assertIn("| 当前状态 | 已完成 |", self.text())
        self.cli("validate", "reader")

    def test_symlinks(self):
        self.init()
        (self.change / "artifacts").symlink_to(self.root, target_is_directory=True)
        self.cli("snapshot", "reader", "--preview", "shot.png", ok=False)
        self.assertFalse((self.root / "explore").exists())

    def test_url_scrubbing(self):
        self.cli(
            "init",
            "reader",
            "--doc",
            "https://demo.feishu.cn/wiki/abc?disposable_login_token=REMOVE_ME",
            "--figma",
            "https://figma.com/file/abc?t=REMOVE_ME&node-id=5:6",
        )
        self.assertNotIn("REMOVE_ME", self.text())
        self.assertIn("node-id=5-6", self.text())

    def test_invalid_reference_blocks_resume(self):
        self.init()
        self.snapshot()
        self.cli("pause", "reader")
        self.prd.rename(self.root / "moved.md")
        self.cli("resume", "reader")
        self.assertIn("| 当前状态 | 受阻 |", self.text())
        self.assertIn("需求文件已移动", self.text())
        self.accept("explore/v01", "--decision", "确认", ok=False)

    def test_no_image_never_means_ready(self):
        self.init()
        self.cli("snapshot", "reader")
        self.assertIn("| 原稿读取 | 受阻 |", self.text())
        self.assertIn("| 当前状态 | 受阻 |", self.text())
        self.assertIn("| 当前使用的版本 | 无 |", self.text())
        self.cli("validate", "reader", ok=False)
        self.assertFalse((self.root / "产品资料/decisions.md").exists())

    def test_invalid_decision_no_side_effects(self):
        self.init()
        self.snapshot()
        before = self.hashes()
        self.accept("explore/v01", "--decision", "继续", ok=False)
        self.accept("explore/v01", "--decision", "Yes", "--design-only", ok=False)
        self.assertEqual(before, self.hashes())

    def test_file_link_and_preview_type(self):
        self.cli(
            "init",
            "reader",
            "--doc",
            self.prd.name,
            "--figma",
            "https://figma.com/design/AbC/Foo?t=REMOVEME",
        )
        self.assertNotIn("REMOVEME", self.text())
        self.assertIn("https://figma.com/design/AbC/Foo", self.text())

    def test_invalid_preview_and_unsanitized_source_do_not_create_versions(self):
        self.init()
        (self.root / "not-a-shot.png").write_text("placeholder")
        self.cli("snapshot", "reader", "--preview", "not-a-shot.png", ok=False)
        (self.change / "source-notes.md").write_text(
            "https://figma.com/file/ABC?t=REMOVE_ME"
        )
        self.cli("snapshot", "reader", "--preview", "shot.png", ok=False)
        self.assertFalse((self.change / "artifacts/explore/v01").exists())

    def test_design_only_never_enters_develop(self):
        self.to_style("design")
        self.accept("style/v01", "--decision", "选择 01")
        self.boards()
        self.accept("design/v01", "--decision", "只做设计，采用第一版", "--design-only")
        self.assertIn("| 当前状态 | 已完成 |", self.text())
        self.assertIn("| 当前节点 | Design |", self.text())
        before = self.hashes()
        self.cli("resume", "reader")
        self.assertEqual(before, self.hashes())
        self.cli("validate", "reader")

    def test_legacy_prose_read_only(self):
        self.change.mkdir(parents=True)
        self.progress.write_text("当前节点 Verify，受阻，缺少原版。", encoding="utf8")
        before = self.hashes()
        self.assertIn("Verify", self.cli("status", "reader"))
        self.cli("resume", "reader", ok=False)
        self.assertEqual(before, self.hashes())

    def boards(self):
        d = self.root / "design"
        (d / "pages").mkdir(parents=True)
        pages = []
        for key in ["empty", "list"]:
            (d / "pages" / (key + ".html")).write_text("<main>" + key + "</main>")
            pages.append(
                {
                    "id": key,
                    "title": key,
                    "group": "Bookmarks",
                    "features": "F01",
                    "note": "检查内容",
                    "width": 390,
                    "height": 844,
                }
            )
        (d / "boards.json").write_text(json.dumps({"title": "Reader", "pages": pages}))
        (d / "checks.md").write_text("Two states")
        subprocess.run(
            [sys.executable, str(SCRIPT.with_name("boards.py")), str(d)], check=True
        )
        self.cli("snapshot", "reader", "--dir", "design")

    def test_app_cannot_finish_as_html(self):
        self.to_style("ios")
        self.accept("style/v01", "--decision", "选第六版")
        self.boards()
        before = self.hashes()
        self.accept("design/v01", "--decision", "做 iOS", "--design-only", ok=False)
        self.assertEqual(before, self.hashes())
        self.accept("design/v01", "--decision", "做 iOS")
        self.assertIn("Develop 试样", self.text())

    def test_direct_app_and_runtime_evidence(self):
        self.to_style("ios")
        self.accept(
            "style/v01", "--decision", "选 06 直接按这版还原 iOS", "--start-app"
        )
        self.assertIn("| 当前节点 | Develop 试样 |", self.text())
        self.assertFalse((self.change / "artifacts/design").exists())
        self.stage("trial", ["trial.md"])
        self.accept("trial/v01", "--decision", "试样通过，沿用已确认开工授权")
        d = self.root / "build"
        d.mkdir()
        (d / "build.md").write_text("iOS")
        (d / "index.html").write_text("mock app")
        self.cli("snapshot", "reader", "--dir", "build", ok=False)
        (d / "run.log").write_text("test build log")
        (d / "launch.png").write_bytes(PNG)
        for mode, path in [
            ("app", "build/index.html"),
            ("preview", "Demo.xcodeproj"),
            ("app", "Demo.xcodeproj"),
        ]:
            (d / "run.json").write_text(
                json.dumps(
                    {
                        "target": "ios",
                        "mode": mode,
                        "project": path,
                        "launch": "Demo on simulator",
                    }
                )
            )
            self.cli("snapshot", "reader", "--dir", "build", ok=False)
        (self.root / "Demo.xcodeproj").mkdir()
        (self.root / "Demo.xcodeproj/project.pbxproj").write_text("test")
        self.cli("snapshot", "reader", "--dir", "build")
        self.cli("validate", "reader")

    def test_reject_single_page_app_and_drift(self):
        self.to_style()
        self.accept("style/v01", "--decision", "选 06")
        d = self.root / "prototype"
        d.mkdir()
        (d / "index.html").write_text("<script>simulate()</script>")
        (d / "checks.md").write_text("mock")
        with zipfile.ZipFile(d / "offline.zip", "w") as z:
            z.write(d / "index.html", "index.html")
        self.cli("snapshot", "reader", "--dir", "prototype", ok=False)
        self.boards()
        leaf = self.root / "design/pages/list.html"
        leaf.write_text("<main>changed without updating the ZIP</main>")
        self.cli("snapshot", "reader", "--dir", "design", ok=False)
        leaf.write_text("<script>simulate()</script>")
        self.cli("snapshot", "reader", "--dir", "design", ok=False)

    def test_later_app_instruction_on_selected_style(self):
        self.to_style()
        self.accept("style/v01", "--decision", "选择第六套")
        self.assertIn("| 当前节点 | Design |", self.text())
        self.accept(
            "style/v01", "--decision", "开始还原 iOS", "--start-app", "--target", "ios"
        )
        self.assertIn("| 最终交付 | ios |", self.text())
        self.assertIn("| 当前节点 | Develop 试样 |", self.text())
        self.cli("validate", "reader")

    def write_run(self, folder, platform, project, entry, stack):
        folder.mkdir(parents=True, exist_ok=True)
        for filename in (project, entry):
            path = self.root / filename
            path.parent.mkdir(exist_ok=True, parents=True)
            if not path.exists():
                path.write_text("test entry")
        run = {
            "target": platform,
            "stack": stack,
            "project": project,
            "entry": entry,
            "mode": "web" if platform in ("web", "h5") else "app",
            "launch": "fixture " + platform,
        }
        (folder / "run.json").write_text(json.dumps(run))
        (folder / "run.log").write_text("test launch " + platform)
        (folder / "launch.png").write_bytes(PNG)
        return run

    def test_require_original_analysis(self):
        self.init("web")
        path = self.change / "proposal.md"
        path.write_text(path.read_text().replace("## 功能复原与差异", "## 设计构想"))
        self.cli("snapshot", "reader", "--preview", "shot.png", ok=False)

    def test_external_features_require_approved_sources(self):
        self.init("android")
        path = self.change / "proposal.md"
        path.write_text(
            path.read_text().replace(
                "| 本地存储 | 刷新后读取 | local |",
                "| 同步协议 | 刷新后读取 | service |\n"
                "| F02 | 分享 | 返回结果 | 图标 | 桥接 | 分享 SDK | 回调 | sdk |\n"
                "| F03 | 识别 | 查询结果 | 布局 | 桥接 | 扫码及查询 | 联调 | sdk + service |",
            )
        )
        self.spec.write_text(
            self.spec.read_text()
            + "\n#### Scenario: 分享 F02 和识别 F03\n- **WHEN** 分享\n- **THEN** 回调"
        )
        self.snapshot()
        self.accept("explore/v01", "--decision", "确认同步和分享")
        self.stage("options", ["comparison.md"] + [str(i) + ".png" for i in range(10)])
        self.accept("style/v01", "--decision", "直接开发", "--direct")
        self.stage("trial", ["trial.md"])
        self.accept("trial/v01", "--decision", "实施")
        self.write_run(
            self.root / "build",
            "android",
            "settings.gradle.kts",
            "MainActivity.kt",
            "native",
        )
        self.stage("build", ["build.md"])
        for name in ["tasks.md", "design.md"]:
            (self.change / name).write_text("tested")
        self.accept("build/v01")
        d = self.root / "verify"
        d.mkdir()
        for name in ("ui", "quality", "regression", "similarity", "evidence"):
            (d / (name + ".md")).write_text("fixture")
        complete = {"sdk": "sdk.md", "service": "service.md"}
        for filename in complete.values():
            (d / filename).write_text("fixture")
        for first, second, evidence, ok in (
            ("local", "sdk", complete, False),
            ("service", "local", complete, False),
            ("service", "mock", complete, False),
            ("service", "sdk", {"sdk": "sdk.md"}, False),
            ("service", "sdk", {"sdk": "sdk.md", "service": "sdk.md"}, False),
            ("service", "sdk", {"sdk": "sdk.md", "service": "missing.md"}, False),
            ("service", "sdk", complete, True),
        ):
            checks = {
                key: {"mode": mode, "status": "pass", "evidence": "regression.md"}
                for key, mode in (("F01", first), ("F02", second))
            }
            checks["F03"] = {
                "mode": "service+sdk",
                "status": "pass",
                "evidence": evidence,
            }
            report = {
                "build": "build/v01",
                "features": {"android": checks},
                "baseline": "fixture",
                "ui": "pass",
                "regression": "pass",
                "quality": "pass",
                "total": 1000,
                "exact": 10,
                "normalized": 20,
            }
            (d / "result.json").write_text(json.dumps(report))
            self.cli("snapshot", "reader", "--dir", "verify", ok=ok)

    def test_flutter_two_targets(self):
        self.to_style("ios", "--target", "android", "--stack", "flutter")
        self.accept("style/v01", "--decision", "按 06 开始做双端", "--direct")
        self.stage("trial", ["trial.md"])
        self.accept("trial/v01", "--decision", "开始双端实现")
        d = self.root / "build"
        run = self.write_run(
            d / "runs/ios", "ios", "app/pubspec.yaml", "app/lib/main.dart", "flutter"
        )
        (self.root / run["project"]).write_text(
            "dependencies:\n  flutter:\n    sdk: flutter"
        )
        (d / "build.md").write_text("dual build")
        self.cli("snapshot", "reader", "--dir", "build", ok=False)
        self.write_run(
            d / "runs/android", "android", run["project"], run["entry"], "flutter"
        )
        self.cli("snapshot", "reader", "--dir", "build")
        self.cli("validate", "reader")
        self.assertIn("| 最终交付 | ios,android |", self.text())

    def test_individual_stacks(self):
        fixtures = [
            ("android", "native", "settings.gradle.kts", "MainActivity.kt"),
            ("android", "react-native", "rn/package.json", "rn/index.js"),
            ("ios", "expo", "expo/package.json", "expo/app/index.tsx"),
            ("mp-weixin", "uni-app", "src/pages.json", "src/App.vue"),
            ("h5", "web", "web/package.json", "web/src/app.ts"),
            ("desktop", "custom", "desktop/CMakeLists.txt", "desktop/main.cpp"),
        ]
        for platform, stack, project, entry in fixtures:
            with self.subTest(platform=platform, stack=stack):
                temp = self.root / (platform + "-" + stack)
                temp.mkdir()
                old = self.root
                self.root = temp
                self.prd = temp / "doc.md"
                self.prd.write_text("test")
                self.change = temp / "openspec/changes/reader"
                self.progress = self.change / "progress.md"
                self.to_style(platform, "--stack", stack)
                self.accept("style/v01", "--decision", "开发", "--direct")
                self.stage("trial", ["trial.md"])
                self.accept("trial/v01", "--decision", "实施")
                d = temp / "build"
                (temp / "build").mkdir()
                (d / "build.md").write_text("test")
                run = self.write_run(d, platform, project, entry, stack)
                if stack in ("react-native", "expo"):
                    (temp / project).write_text(
                        json.dumps({"dependencies": {stack: "1"}})
                    )
                if stack == "uni-app":
                    (temp / "src/manifest.json").write_text("{}")
                (d / "run.json").write_text(json.dumps({**run, "mode": "preview"}))
                self.cli("snapshot", "reader", "--dir", "build", ok=False)
                (d / "run.json").write_text(json.dumps(run))
                self.cli("snapshot", "reader", "--dir", "build")
                self.root = old
