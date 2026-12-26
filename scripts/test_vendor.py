import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory


class VendorTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.source = Path(tmp.name) / "source"
        self.project = Path(tmp.name) / "project"
        self.project.mkdir()
        self.skill = self.source / "skills/contribute"
        self.tool = self.source / "scripts/vendor.py"
        self.tool.parent.mkdir(parents=True)
        shutil.copyfile(Path(__file__).with_name("vendor.py"), self.tool)
        self.copy = self.project / ".agents/skills/contribute"
        self.lock = self.project / ".agents/contribute.lock.json"
        self.git("init", "-q")
        legacy = self.source / "skills/contribution-flow"
        legacy.mkdir(parents=True)
        (legacy / "SKILL.md").write_bytes(b"legacy\n")
        self.legacy = self.commit()
        legacy.rename(self.skill)
        (self.skill / "SKILL.md").write_bytes(b"first\n")
        self.first = self.commit()
        (self.skill / "SKILL.md").write_bytes(b"second\n")
        (self.skill / "guide.md").write_bytes(b"guide\n")
        self.second = self.commit()
        (self.skill / "SKILL.md").write_bytes(b"not committed\n")
        self.run_tool("--to", self.first)

    def git(self, *args):
        return (
            subprocess.check_output(
                [
                    "git",
                    "-c",
                    "user.name=Test",
                    "-c",
                    "user.email=test@example.org",
                    "-c",
                    "commit.gpgsign=false",
                    "-c",
                    "core.hooksPath=/dev/null",
                    *args,
                ],
                cwd=self.source,
            )
            .decode()
            .strip()
        )

    def commit(self):
        self.git("add", "skills")
        self.git("commit", "-qm", "Test snapshot")
        return self.git("rev-parse", "HEAD")

    def run_tool(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, self.tool, self.project, *args],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout

    def files(self):
        return {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()}

    def test_pinned_upgrade_and_rollback(self):
        original = self.files()
        self.run_tool("--to", self.second)
        self.assertEqual((self.copy / "SKILL.md").read_bytes(), b"second\n")
        self.assertEqual((self.copy / "guide.md").read_bytes(), b"guide\n")
        self.assertEqual(json.loads(self.lock.read_bytes())["commit"], self.second)
        upgraded = self.files()
        self.run_tool("--to", self.second)
        self.assertEqual(self.files(), upgraded)
        self.run_tool("--to", self.first)
        self.assertEqual(self.files(), original)

    def test_migrate_and_roll_back_with_the_original_lock(self):
        current = self.files()
        self.run_tool("--to", self.legacy)
        old_copy = self.project / ".agents/skills/contribution-flow"
        old_lock = self.project / ".agents/contribution-flow.lock.json"
        self.assertFalse(self.copy.exists())
        self.assertFalse(self.lock.exists())
        self.assertEqual((old_copy / "SKILL.md").read_bytes(), b"legacy\n")
        self.assertEqual(
            json.loads(old_lock.read_bytes())["path"], "skills/contribution-flow"
        )
        self.run_tool("--offline")
        original = self.files()

        (old_copy / "SKILL.md").write_bytes(b"local edit\n")
        before = self.files()
        self.run_tool("--to", self.first, success=False)
        self.assertEqual(self.files(), before)
        (old_copy / "SKILL.md").write_bytes(b"legacy\n")

        self.run_tool("--to", self.first)
        self.assertEqual(self.files(), current)
        self.assertFalse(old_copy.exists())
        self.run_tool("--to", self.legacy)
        self.assertEqual(self.files(), original)

    def test_mixed_installations_block_writes(self):
        leftover = self.project / ".agents/contribution-flow.lock.json"
        leftover.write_bytes(b"unverified")
        before = self.files()
        self.run_tool("--offline", success=False)
        self.run_tool("--to", self.second, success=False)
        self.assertEqual(self.files(), before)

    def test_drift_blocks_all_writes(self):
        neighbor = self.copy.parent / "neighbor/SKILL.md"
        neighbor.parent.mkdir()
        neighbor.write_bytes(b"neighbor")
        entry = self.copy / "SKILL.md"
        for name, data in [
            ("extra", b"local"),
            ("SKILL.md", None),
            ("SKILL.md", b"edit"),
        ]:
            with self.subTest(name=name, data=data):
                item = self.copy / name
                if data is None:
                    item.unlink()
                else:
                    item.write_bytes(data)
                before = self.files()
                self.run_tool("--offline", success=False)
                self.run_tool("--to", self.second, success=False)
                self.assertEqual(self.files(), before)
                item.unlink(missing_ok=True)
                entry.write_bytes(b"first\n")

    def test_deleted_tracked_copy_is_not_a_fresh_install(self):
        subprocess.run(["git", "init", "-q"], cwd=self.project, check=True)
        subprocess.run(["git", "add", ".agents"], cwd=self.project, check=True)
        shutil.rmtree(self.copy)
        self.lock.unlink()
        self.run_tool("--to", self.second, success=False)
        self.assertFalse(self.copy.exists())
        self.assertFalse(self.lock.exists())

    def test_missing_commit_is_not_provenance(self):
        lock = json.loads(self.lock.read_bytes())
        lock["commit"] = "0" * 40
        self.lock.write_text(json.dumps(lock, indent=2) + "\n")
        before = self.files()
        self.assertIn("upstream not checked", self.run_tool("--offline"))
        self.run_tool("--to", self.second, success=False)
        self.assertEqual(self.files(), before)
