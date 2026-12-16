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

    def init(self):
        self.cli(
            "init",
            "reader",
            "--doc",
            self.prd.name,
            "--figma",
            "https://www.figma.com/design/ABC/Hello?node-id=17-23&t=REMOVE_ME#bad",
        )
        (self.change / "proposal.md").write_text(
            "F01 书签\n## Capabilities\n### New Capabilities\n- `marks`\n## Impact\n网页",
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

    def to_style(self):
        self.init()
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
        self.to_style()
        self.accept("style/v01", "--decision", "选择 03")
        design = self.root / "design"
        design.mkdir()
        with zipfile.ZipFile(design / "offline.zip", "w") as z:
            z.writestr("index.html", "checked")
        self.stage("design", ["index.html", "checks.md"])
        self.accept("design/v01", "--decision", "只做试样")
        self.stage("trial", ["trial.md"])
        self.accept("trial/v01", ok=False)
        self.accept("trial/v01", "--decision", "按确认稿开发")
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
        self.to_style()
        self.accept("style/v01", "--decision", "选择 01")
        design = self.root / "design"
        design.mkdir()
        with zipfile.ZipFile(design / "offline.zip", "w") as z:
            z.writestr("index.html", "checked")
        self.stage("design", ["index.html", "checks.md"])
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
