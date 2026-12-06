"""Run the workflow's actual shell steps against isolated local fixtures."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path


WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/auto_update_site.yml"


def workflow_script(step_id: str) -> str:
    """Extract a literal run block; no third-party YAML parser is needed at runtime."""
    lines = WORKFLOW.read_text(encoding="utf-8").splitlines()
    position = next(i for i, line in enumerate(lines) if line.strip() == f"id: {step_id}")
    for start in range(position + 1, len(lines)):
        line = lines[start]
        if line.strip() == "run: |":
            indent = len(line) - len(line.lstrip())
            end = start + 1
            while end < len(lines):
                candidate = lines[end]
                if candidate.strip() and len(candidate) - len(candidate.lstrip()) <= indent:
                    break
                end += 1
            return textwrap.dedent("\n".join(lines[start + 1 : end])) + "\n"
    raise AssertionError(f"No literal shell block for workflow step {step_id!r}")


def execute(script: str, cwd: Path, extra_env: dict[str, str]) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env.update(extra_env)
    return subprocess.run(
        ["bash", "-e", "-o", "pipefail", "-c", script],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )


@unittest.skipUnless(shutil.which("bash"), "bash is required")
class BotCommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin_dir = self.root / "bin"
        self.bin_dir.mkdir()
        python = self.bin_dir / "python"
        python.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, pathlib, sys\n"
            "pathlib.Path(os.environ['CAPTURE_ARGS']).write_text(json.dumps(sys.argv[1:]))\n",
            encoding="utf-8",
        )
        python.chmod(0o755)
        self.captured = self.root / "arguments.json"

    def invoke(self, **overrides: str) -> list[str]:
        env = {
            "PATH": str(self.bin_dir) + os.pathsep + os.environ["PATH"],
            "CAPTURE_ARGS": str(self.captured),
            "BUILD_ONLY": "false",
            "DRY_RUN": "false",
            "ARTICLES_PER_RUN": "4",
        }
        env.update(overrides)
        result = execute(workflow_script("run-bot"), self.root, env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(self.captured.read_text(encoding="utf-8"))

    def test_scheduled_run_explicitly_disables_social_sending(self) -> None:
        self.assertEqual(self.invoke(), ["main.py", "--no-share", "--count", "4"])

    def test_build_only_dry_run_preserves_both_flags(self) -> None:
        self.assertEqual(
            self.invoke(BUILD_ONLY="true", DRY_RUN="true"),
            ["main.py", "--no-share", "--build-only", "--dry-run"],
        )

    def test_count_is_an_argument_and_never_shell_code(self) -> None:
        count = "4; touch should-not-exist; $(touch also-should-not-exist)"
        self.assertEqual(self.invoke(ARTICLES_PER_RUN=count)[-1], count)
        self.assertFalse((self.root / "should-not-exist").exists())
        self.assertFalse((self.root / "also-should-not-exist").exists())


@unittest.skipUnless(shutil.which("git") and shutil.which("bash"), "git and bash are required")
class PublicationStateTests(unittest.TestCase):
    def git(self, cwd: Path, *arguments: str) -> str:
        return subprocess.run(
            ["git", *arguments],
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
            timeout=15,
        ).stdout.strip()

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.remote = self.root / "remote.git"
        self.source = self.root / "source"
        self.checkout = self.root / "checkout"
        self.artifact = self.root / "artifact"
        self.source.mkdir()
        self.git(self.root, "init", "--bare", "--initial-branch=main", str(self.remote))
        self.git(self.source, "init", "--initial-branch=main")
        self.git(self.source, "config", "user.name", "Workflow test")
        self.git(self.source, "config", "user.email", "test@example.invalid")
        (self.source / "data").mkdir()
        (self.source / "docs").mkdir()
        (self.source / "data/articles.json").write_text('{"articles": []}\n', encoding="utf-8")
        (self.source / "docs/index.html").write_text("<h1>Existing website</h1>\n", encoding="utf-8")
        (self.source / "docs/old.html").write_text("Old page\n", encoding="utf-8")
        (self.source / "docs/.nojekyll").write_text("", encoding="utf-8")
        (self.source / "docs/CNAME").write_text("vpspromos.com\n", encoding="utf-8")
        (self.source / "README.md").write_text("Source documentation\n", encoding="utf-8")
        self.git(self.source, "add", ".")
        self.git(self.source, "commit", "-m", "Initial fixture")
        self.git(self.source, "remote", "add", "origin", str(self.remote))
        self.git(self.source, "push", "origin", "main")
        self.git(self.root, "clone", str(self.remote), str(self.checkout))
        self.original_head = self.git(self.checkout, "rev-parse", "HEAD")
        shutil.copytree(self.source / "data", self.artifact / "data")
        shutil.copytree(self.source / "docs", self.artifact / "docs")

    def publish(self) -> subprocess.CompletedProcess:
        return execute(
            workflow_script("save-generated-state"),
            self.checkout,
            {
                "EXPECTED_HEAD": self.original_head,
                "PUBLISH_BRANCH": "main",
                "PUBLISH_ARTIFACT": str(self.artifact),
            },
        )

    def remote_head(self) -> str:
        return self.git(self.remote, "rev-parse", "main")

    def test_unchanged_output_does_not_make_a_commit(self) -> None:
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.remote_head(), self.original_head)

    def test_publish_saves_state_replaces_stale_pages_and_preserves_domain(self) -> None:
        (self.artifact / "data/articles.json").write_text('{"articles": [{"slug": "new-deal"}]}\n', encoding="utf-8")
        status = {"mode": "hunt", "created": 1, "dry_run": False}
        (self.artifact / "data/run_status.json").write_text(json.dumps(status), encoding="utf-8")
        (self.artifact / "data/.bot.lock").write_text("", encoding="utf-8")
        (self.artifact / "data/unexpected.json").write_text("{}", encoding="utf-8")
        (self.artifact / "docs/index.html").write_text("<h1>New website</h1>\n", encoding="utf-8")
        (self.artifact / "docs/old.html").unlink()
        (self.artifact / "docs/new.html").write_text("New deal\n", encoding="utf-8")
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotEqual(self.remote_head(), self.original_head)
        self.assertEqual(self.git(self.remote, "show", "main:docs/CNAME"), "vpspromos.com")
        self.assertEqual(self.git(self.remote, "show", "main:docs/new.html"), "New deal")
        self.assertNotIn("docs/old.html", self.git(self.remote, "ls-tree", "-r", "--name-only", "main"))
        self.assertEqual(self.git(self.remote, "show", "main:README.md"), "Source documentation")
        self.assertIn("new-deal", self.git(self.remote, "show", "main:data/articles.json"))
        self.assertEqual(json.loads(self.git(self.remote, "show", "main:data/run_status.json")), status)
        published_files = self.git(self.remote, "ls-tree", "-r", "--name-only", "main").splitlines()
        self.assertNotIn("data/.bot.lock", published_files)
        self.assertNotIn("data/unexpected.json", published_files)

    def test_invalid_optional_run_status_is_rejected_before_copying(self) -> None:
        (self.artifact / "data/run_status.json").write_text("[]", encoding="utf-8")
        result = self.publish()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.remote_head(), self.original_head)
        self.assertEqual(self.git(self.checkout, "status", "--porcelain"), "")

    def test_newer_remote_commit_is_never_overwritten(self) -> None:
        (self.source / "README.md").write_text("A concurrent user change\n", encoding="utf-8")
        self.git(self.source, "add", "README.md")
        self.git(self.source, "commit", "-m", "Concurrent edit")
        self.git(self.source, "push", "origin", "main")
        newer_head = self.remote_head()
        result = self.publish()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.remote_head(), newer_head)
        self.assertEqual(self.git(self.checkout, "status", "--porcelain"), "")

    def test_artifact_cannot_replace_custom_domain(self) -> None:
        (self.artifact / "docs/CNAME").write_text("different.example\n", encoding="utf-8")
        result = self.publish()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.remote_head(), self.original_head)
        self.assertEqual(self.git(self.checkout, "status", "--porcelain"), "")

    def test_symbolic_links_are_rejected_before_copying(self) -> None:
        target = self.root / "outside.txt"
        target.write_text("Not a publication file\n", encoding="utf-8")
        (self.artifact / "docs/link.txt").symlink_to(target)
        result = self.publish()
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.remote_head(), self.original_head)
        self.assertEqual(self.git(self.checkout, "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
