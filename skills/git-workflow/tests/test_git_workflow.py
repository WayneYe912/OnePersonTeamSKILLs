"""Isolated local Git tests. No product repo writes, network, push or PR calls."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "inspect_repo.py"
spec = importlib.util.spec_from_file_location("git_workflow_inspect", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@unittest.skipUnless(shutil.which("git"), "Git not available")
class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="git-workflow-test-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "repo with spaces"
        self.root.mkdir()
        self.git("init", "-b", "main")
        self.git("config", "user.name", "Skill Test")
        self.git("config", "user.email", "skill-test@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("config", "core.hooksPath", str(Path(self.temp.name) / "no-hooks"))
        (self.root / "app.py").write_text("def original():\n    return 'main'\n", encoding="utf-8")
        self.commit("initial")
        self.git("switch", "-c", "feature/demo")

    def git(self, *args, check=True):
        result = subprocess.run(["git", "-C", str(self.root), *args],
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        if check and result.returncode:
            self.fail("Git fixture failed: " + result.stderr.decode(errors="replace"))
        return result

    def commit(self, message):
        self.git("add", "--", ".")  # Fixtures only; not the Skill's product commit strategy.
        self.git("commit", "-m", message)

    def test_clean_repository(self):
        value = module.snapshot(self.root)
        self.assertEqual(value["branch"], "feature/demo")
        self.assertFalse(value["dirty"])
        self.assertEqual(value["write_blockers"], [])
        self.assertIsNone(value["upstream"])

    def test_staged_unstaged_untracked_and_read_only(self):
        path = self.root / "app.py"
        path.write_text(path.read_text() + "\ndef staged():\n    return 1\n")
        self.git("add", "--", "app.py")
        path.write_text(path.read_text() + "\ndef unstaged():\n    return 2\n")
        odd = "未跟踪 file\nwith newline.txt"
        (self.root / odd).write_text("local")
        before_index = (self.root / ".git" / "index").read_bytes()
        before_head = self.git("rev-parse", "HEAD").stdout
        before_status = self.git("status", "--porcelain=v1", "-z").stdout
        value = module.snapshot(self.root)
        self.assertIn({"index": "M", "worktree": "M", "path": "app.py"}, value["changes"])
        self.assertIn({"index": "?", "worktree": "?", "path": odd}, value["changes"])
        self.assertEqual(before_head, self.git("rev-parse", "HEAD").stdout)
        self.assertEqual(before_index, (self.root / ".git" / "index").read_bytes())
        self.assertEqual(before_status, self.git("status", "--porcelain=v1", "-z").stdout)
        self.assertEqual((self.root / odd).read_text(), "local")

    def test_rename(self):
        self.git("mv", "app.py", "renamed app.py")
        value = module.snapshot(self.root)
        self.assertEqual(value["changes"][0]["original_path"], "app.py")
        self.assertEqual(value["changes"][0]["path"], "renamed app.py")

    def test_detached_head(self):
        self.git("checkout", "--detach")
        value = module.snapshot(self.root)
        self.assertIsNone(value["branch"])
        self.assertIn("detached_head", value["write_blockers"])

    def test_unborn_repository(self):
        empty = Path(self.temp.name) / "empty"
        empty.mkdir()
        subprocess.run(["git", "-C", str(empty), "init", "-b", "main"],
                       check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        value = module.snapshot(empty)
        self.assertIsNone(value["head"])
        self.assertIn("unborn_head", value["write_blockers"])

    def test_cached_ref_comparison(self):
        self.git("update-ref", "refs/remotes/origin/main", "main")
        (self.root / "new.txt").write_text("feature")
        self.commit("feature")
        value = module.snapshot(self.root, "refs/remotes/origin/main")
        self.assertEqual(value["comparison"]["head_only"], 1)
        self.assertEqual(value["comparison"]["base_only"], 0)
        self.assertEqual(value["comparison"]["freshness"], "not_fetched")

    def test_missing_and_invalid_ref(self):
        value = module.snapshot(self.root, "refs/remotes/origin/main")
        self.assertFalse(value["comparison"]["available"])
        for ref in ("main", "--help", "refs/heads/a..b"):
            with self.assertRaises(module.InspectError):
                module.snapshot(self.root, ref)

    def test_remote_redaction_and_explicit_upstream(self):
        self.git("remote", "add", "origin", "https://user:secret-token@github.com/org/repo.git?key=private")
        self.git("remote", "set-url", "--push", "origin", "git@gitlab.com:other/repo.git")
        self.git("update-ref", "refs/remotes/origin/feature/demo", "HEAD")
        self.git("branch", "--set-upstream-to", "origin/feature/demo")
        self.git("config", "branch.feature/demo.pushRemote", "origin")
        value = module.snapshot(self.root)
        output = json.dumps(value)
        self.assertNotIn("secret-token", output)
        self.assertNotIn("private", json.dumps(value["remotes"]))
        self.assertEqual(value["upstream"], "origin/feature/demo")
        self.assertEqual(value["remotes"][0]["fetch"][0]["platform_hint"], "github")
        self.assertEqual(value["remotes"][0]["push"][0]["platform_hint"], "gitlab")
        self.assertEqual(value["push_remote_config"], "origin")

    def test_text_conflict_detected_and_not_resolved_by_script(self):
        self.git("switch", "main")
        (self.root / "app.py").write_text("def original():\n    return 'updated-main'\n")
        self.commit("main behavior")
        self.git("switch", "feature/demo")
        (self.root / "app.py").write_text("def original():\n    return 'feature-choice'\n")
        self.commit("feature behavior")
        result = self.git("merge", "--no-ff", "--no-commit", "main", check=False)
        self.assertNotEqual(result.returncode, 0)
        before = (self.root / "app.py").read_bytes()
        value = module.snapshot(self.root)
        self.assertEqual(value["conflicts"], ["app.py"])
        self.assertIn("merge", value["operations"])
        self.assertIn("unmerged_entries", value["write_blockers"])
        self.assertEqual(before, (self.root / "app.py").read_bytes())

    def test_disjoint_local_merge_keeps_both_behaviors(self):
        self.git("switch", "main")
        (self.root / "main_added.py").write_text("def fixed():\n    return 10\n")
        self.commit("main addition")
        main_sha = self.git("rev-parse", "HEAD").stdout.decode().strip()
        self.git("switch", "feature/demo")
        (self.root / "feature_added.py").write_text("def new_feature():\n    return 20\n")
        self.commit("feature addition")
        self.git("merge", "--no-ff", "--no-commit", "main")
        value = module.snapshot(self.root)
        self.assertIn("merge", value["operations"])
        self.assertEqual(value["conflicts"], [])
        namespace = {}
        for file in ("app.py", "main_added.py", "feature_added.py"):
            exec((self.root / file).read_text(), namespace)
        self.assertEqual(namespace["original"](), "main")
        self.assertEqual(namespace["fixed"](), 10)
        self.assertEqual(namespace["new_feature"](), 20)
        self.git("commit", "-m", "merge verified fixture")
        self.git("merge-base", "--is-ancestor", main_sha, "HEAD")
        self.assertEqual(module.snapshot(self.root)["operations"], [])

    def test_stash_apply_index_preserves_untracked_and_staging(self):
        path = self.root / "app.py"
        path.write_text(path.read_text() + "\ndef staged():\n    return 1\n")
        self.git("add", "--", "app.py")
        path.write_text(path.read_text() + "\ndef unstaged():\n    return 2\n")
        (self.root / "untracked.txt").write_text("user content")
        before_cached = self.git("diff", "--cached").stdout
        before_unstaged = self.git("diff").stdout
        self.git("stash", "push", "--include-untracked", "-m", "fixture-stash")
        oid = self.git("rev-parse", "refs/stash").stdout.decode().strip()
        self.assertFalse(module.snapshot(self.root)["dirty"])
        self.git("stash", "apply", "--index", oid)
        self.assertEqual(before_cached, self.git("diff", "--cached").stdout)
        self.assertEqual(before_unstaged, self.git("diff").stdout)
        self.assertEqual((self.root / "untracked.txt").read_text(), "user content")
        self.assertEqual(self.git("rev-parse", "refs/stash").stdout.decode().strip(), oid)

    def local_remote_with_new_main(self):
        remote = Path(self.temp.name) / "remote.git"
        subprocess.run(["git", "clone", "--bare", str(self.root), str(remote)],
                       check=True, capture_output=True)
        self.git("remote", "add", "origin", str(remote))
        self.git("fetch", "--no-tags", "origin", "refs/heads/main:refs/remotes/origin/main")
        old_main = self.git("rev-parse", "refs/remotes/origin/main").stdout.strip()
        self.git("switch", "main")
        (self.root / "main-latest.txt").write_text("latest main content")
        self.commit("latest main fixture")
        latest = self.git("rev-parse", "HEAD").stdout.strip()
        self.git("push", "origin", "HEAD:refs/heads/main")  # Local temp bare repo only.
        self.git("switch", "feature/demo")
        self.assertNotEqual(old_main, latest)
        return remote, old_main, latest

    def test_branch_created_from_fresh_main_without_wrong_upstream(self):
        remote, old_main, latest = self.local_remote_with_new_main()
        self.assertEqual(self.git("rev-parse", "refs/remotes/origin/main").stdout.strip(), latest)
        # Deliberately stale tracking ref to prove fetch is necessary.
        self.git("update-ref", "refs/remotes/origin/main", old_main.decode())
        old_branch_sha = self.git("rev-parse", "feature/demo").stdout
        local_main_sha = self.git("rev-parse", "main").stdout
        self.git("fetch", "--no-tags", "origin", "refs/heads/main:refs/remotes/origin/main")
        fetched = self.git("rev-parse", "refs/remotes/origin/main").stdout.strip().decode()
        self.assertEqual(fetched, latest.decode())
        self.git("switch", "--no-track", "-c", "feat/new-feature", fetched)
        value = module.snapshot(self.root)
        self.assertEqual(value["head"], fetched)
        self.assertEqual(value["branch"], "feat/new-feature")
        self.assertIsNone(value["upstream"])
        self.assertEqual(old_branch_sha, self.git("rev-parse", "feature/demo").stdout)
        self.assertEqual(local_main_sha, self.git("rev-parse", "main").stdout)
        self.assertEqual((self.root / "main-latest.txt").read_text(), "latest main content")
        self.assertEqual(self.git("ls-remote", "origin", "refs/heads/feat/new-feature").stdout, b"")

    def test_branch_name_collision_does_not_reset_existing_branch(self):
        self.git("branch", "feat/topic", "HEAD")
        original = self.git("rev-parse", "feat/topic").stdout
        result = self.git("switch", "--no-track", "-c", "feat/topic", "main", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(original, self.git("rev-parse", "feat/topic").stdout)
        self.assertEqual(module.snapshot(self.root)["branch"], "feature/demo")
        self.git("switch", "--no-track", "-c", "feat/topic-2", "main")
        self.assertEqual(module.snapshot(self.root)["branch"], "feat/topic-2")
        self.assertIsNone(module.snapshot(self.root)["upstream"])

    def test_new_branch_restores_authorized_staged_unstaged_and_untracked(self):
        remote, old_main, latest = self.local_remote_with_new_main()
        path = self.root / "app.py"
        path.write_text(path.read_text() + "\ndef staged():\n    return 1\n")
        self.git("add", "--", "app.py")
        path.write_text(path.read_text() + "\ndef unstaged():\n    return 2\n")
        (self.root / "untracked.txt").write_text("authorized local work")
        cached = self.git("diff", "--cached").stdout
        unstaged = self.git("diff").stdout
        old_branch = self.git("rev-parse", "feature/demo").stdout
        self.git("stash", "push", "--include-untracked", "-m", "new-branch-fixture")
        oid = self.git("rev-parse", "refs/stash").stdout.decode().strip()
        self.git("fetch", "--no-tags", "origin", "refs/heads/main:refs/remotes/origin/main")
        self.git("switch", "--no-track", "-c", "feat/carried-work", latest.decode())
        self.git("stash", "apply", "--index", oid)
        self.assertEqual(cached, self.git("diff", "--cached").stdout)
        self.assertEqual(unstaged, self.git("diff").stdout)
        self.assertEqual((self.root / "untracked.txt").read_text(), "authorized local work")
        self.assertEqual(module.snapshot(self.root)["head"], latest.decode())
        self.assertEqual(old_branch, self.git("rev-parse", "feature/demo").stdout)
        self.assertEqual(self.git("rev-parse", "refs/stash").stdout.decode().strip(), oid)

    def test_missing_remote_main_blocks_branch_preparation(self):
        remote = Path(self.temp.name) / "no-main.git"
        subprocess.run(["git", "init", "--bare", str(remote)], check=True, capture_output=True)
        self.git("remote", "add", "origin", str(remote))
        before = self.git("rev-parse", "HEAD").stdout
        result = self.git("fetch", "--no-tags", "origin", "refs/heads/main:refs/remotes/origin/main", check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(before, self.git("rev-parse", "HEAD").stdout)
        self.assertEqual(module.snapshot(self.root)["branch"], "feature/demo")
        self.assertNotEqual(self.git("show-ref", "--verify", "refs/heads/feat/new", check=False).returncode, 0)

    def test_worktree_operation_paths(self):
        worktree = Path(self.temp.name) / "linked worktree"
        self.git("worktree", "add", "-b", "feature/linked", str(worktree))
        value = module.snapshot(worktree)
        self.assertEqual(value["branch"], "feature/linked")
        self.assertEqual(value["operations"], [])

    def test_cli_and_nonrepo_error(self):
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--repo", str(self.root)],
                                capture_output=True, check=False)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["branch"], "feature/demo")
        result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--repo", self.temp.name],
                                capture_output=True, check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "invalid")


class ParserTests(unittest.TestCase):
    def test_known_platforms_and_self_hosted_unknown(self):
        for raw, hint in (("https://github.com/org/repo.git", "github"),
                          ("git@gitlab.com:group/sub/repo.git", "gitlab"),
                          ("ssh://git@code.byted.org/group/repo.git", "codebase"),
                          ("https://gitlab.example.invalid/group/repo.git", "unknown")):
            self.assertEqual(module.redact_remote(raw)["platform_hint"], hint)

    def test_remote_helpers_local_paths_and_credentials_redacted(self):
        samples = ("https://user:secret@github.com/org/repo.git?token=secret#secret",
                   "ssh://secret@gitlab.com/org/repo.git",
                   "secret@github.com:org/repo.git?secret",
                   "ext::tool --secret", "/home/secret/repo", "C:\\secret\\repo",
                   "file:///secret/repo", "https://[invalid/secret",
                   "https://github.com/token%40secret/repo.git")
        for raw in samples:
            self.assertNotIn("secret", json.dumps(module.redact_remote(raw)))

    def test_malformed_status_rejected(self):
        for value in (b"broken\0", b"R  target\0"):
            with self.assertRaises(module.InspectError):
                module.parse_status(value)

    def test_branch_creation_rules_cover_scope_and_recovery(self):
        skill = SCRIPT.parents[1]
        text = (skill / "SKILL.md").read_text()
        branches = (skill / "references/branches.md").read_text()
        self.assertIn("references/branches.md", text)
        self.assertIn("拉取最新 main 并创建分支", text)
        self.assertIn("git switch --no-track -c", branches)
        self.assertIn("HEAD **等于** fetched main SHA", branches)
        self.assertIn("-2", branches)
        self.assertIn("用户指定名", branches)
        self.assertIn("不能从旧缓存/本地 main", branches)
        self.assertIn("不另开分支或重置其提交", branches)
        self.assertIn("未明确如何处理脏工作区时询问", branches)
        self.assertIn("创建不 push", branches)
        self.assertIn("禁止", text)

    def test_skill_references_and_required_policies(self):
        skill = SCRIPT.parents[1]
        text = (skill / "SKILL.md").read_text()
        self.assertTrue(text.startswith("---\nname: git-workflow\n"))
        self.assertNotIn("TODO", text)
        for path in ("references/conflicts.md", "references/pull-requests.md", "scripts/inspect_repo.py"):
            self.assertTrue((skill / path).is_file())
        self.assertIn("默认 **merge，不 rebase**", text)
        self.assertIn("功能互斥", text)
        self.assertIn("create 返回异常/超时先查", text)
        self.assertIn("不自动合并 PR", text)
        self.assertIn("不能用旧缓存称为“最新”", text)


if __name__ == "__main__":
    unittest.main()
