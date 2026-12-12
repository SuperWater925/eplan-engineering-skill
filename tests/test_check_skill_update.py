"""Exercise the repository update decision without contacting GitHub."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_skill_update import check_update


REPOSITORY = "SuperWater925/eplan-engineering-skill"
INSTALLED = "1" * 40
LATEST = "2" * 40
FIRST = "3" * 40


class FakeGitHub:
    def __init__(self, head=LATEST, comparison=None):
        self.head = head
        self.comparison = comparison
        self.requests = []

    def __call__(self, endpoint):
        self.requests.append(endpoint)
        if endpoint == "commits?per_page=1":
            return [{"sha": self.head}]
        if self.comparison is not None and endpoint == f"compare/{INSTALLED}...{self.head}?per_page=100":
            return self.comparison
        raise AssertionError(f"Unexpected GitHub request {endpoint!r}")


class SkillUpdateCheckTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "SKILL.md").write_text("Local customization\n", encoding="utf-8")

    def write_receipt(self, repository=REPOSITORY, commit=INSTALLED):
        (self.root / "config").mkdir(exist_ok=True)
        (self.root / "config" / "skill-source.json").write_text(
            json.dumps({"repository": repository, "commit": commit}), encoding="utf-8")

    def files(self):
        return {path.relative_to(self.root): path.read_bytes()
                for path in self.root.rglob("*") if path.is_file()}

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args],
                                       encoding="utf-8", stderr=subprocess.STDOUT).strip()

    def init_checkout(self, origin):
        self.git("init", "-q")
        if origin:
            self.git("remote", "add", "origin", origin)
        self.git("add", "SKILL.md")
        self.git("-c", "user.email=test@example.invalid", "-c", "user.name=Test",
                 "-c", "commit.gpgsign=false", "commit", "-qm", "installed")
        return self.git("rev-parse", "HEAD")

    def test_same_commit_checks_tip_once_and_preserves_installed_files(self):
        self.write_receipt()
        api = FakeGitHub(head=INSTALLED)
        before = self.files()
        result = check_update(self.root, get_json=api)
        self.assertEqual(result["status"], "up_to_date")
        self.assertEqual(result["local_commit"], INSTALLED)
        self.assertEqual(result["remote_commit"], INSTALLED)
        self.assertEqual(api.requests, ["commits?per_page=1"])
        self.assertEqual(before, self.files())

    def test_new_commits_have_user_visible_summaries_and_do_not_install(self):
        self.write_receipt()
        api = FakeGitHub(comparison={
            "status": "ahead", "ahead_by": 2, "behind_by": 0, "total_commits": 2,
            "commits": [
                {"sha": FIRST, "commit": {"message": "修正端子排编号\n\nAdditional detail"}},
                {"sha": LATEST, "commit": {"message": "Add A4 drawing template"}},
            ],
        })
        before = self.files()
        result = check_update(self.root, get_json=api)
        self.assertEqual(result["status"], "update_available")
        self.assertEqual(result["ahead_by"], 2)
        self.assertFalse(result["commits_truncated"])
        self.assertEqual([(c["sha"], c["subject"]) for c in result["commits"]],
                         [(FIRST, "修正端子排编号"), (LATEST, "Add A4 drawing template")])
        self.assertEqual(result["compare_url"],
                         f"https://github.com/{REPOSITORY}/compare/{INSTALLED}...{LATEST}")
        self.assertEqual(before, self.files())

    def test_more_than_one_page_of_changes_is_labeled_as_partial(self):
        self.write_receipt()
        api = FakeGitHub(comparison={
            "status": "ahead", "ahead_by": 120, "behind_by": 0, "total_commits": 120,
            "commits": [{"sha": f"{i:040x}", "commit": {"message": f"Refine report {i}"}}
                        for i in range(1, 101)],
        })
        result = check_update(self.root, get_json=api)
        self.assertEqual(result["status"], "update_available")
        self.assertTrue(result["commits_truncated"])
        self.assertEqual(result["ahead_by"], 120)
        self.assertEqual(len(result["commits"]), 100)

    def test_local_build_ahead_and_divergent_histories_are_distinct(self):
        self.write_receipt()
        for relation, ahead, expected in [("behind", 0, "local_ahead"), ("diverged", 1, "diverged")]:
            with self.subTest(relation=relation):
                api = FakeGitHub(comparison={"status": relation, "ahead_by": ahead,
                                             "behind_by": 1, "commits": []})
                self.assertEqual(check_update(self.root, get_json=api)["status"], expected)

    def test_network_timeout_is_reported_and_preserves_installed_files(self):
        def timeout(endpoint):
            raise TimeoutError("Read timed out")

        self.write_receipt()
        before = self.files()
        self.assertEqual(check_update(self.root, get_json=timeout)["status"], "unavailable")
        self.assertEqual(before, self.files())

    def test_no_baseline_does_not_treat_remote_head_as_installed(self):
        api = FakeGitHub()
        before = self.files()
        result = check_update(self.root, get_json=api)
        self.assertEqual(result["status"], "baseline_unknown")
        self.assertEqual(result["remote_commit"], LATEST)
        self.assertEqual(before, self.files())

    def test_receipt_from_another_repository_and_invalid_commit_are_rejected(self):
        for repository, commit in [("example/another-repository", INSTALLED), (REPOSITORY, "main")]:
            with self.subTest(repository=repository, commit=commit):
                self.write_receipt(repository=repository, commit=commit)
                result = check_update(self.root, get_json=FakeGitHub())
                self.assertEqual(result["status"], "baseline_unknown")

    @unittest.skipUnless(shutil.which("git"), "requires git")
    def test_checkout_checks_its_own_head_and_ignores_enclosing_repositories(self):
        head = self.init_checkout(f"https://github.com/{REPOSITORY}.git")
        self.write_receipt()
        result = check_update(self.root, get_json=FakeGitHub(head=head))
        self.assertEqual(result["status"], "up_to_date")
        self.assertEqual(result["local_commit"], head)

        nested = self.root / "nested" / "eplan-engineering"
        nested.mkdir(parents=True)
        (nested / "SKILL.md").write_text("Unversioned installation", encoding="utf-8")
        self.assertEqual(check_update(nested, get_json=FakeGitHub(head=head))["status"],
                         "baseline_unknown")

    @unittest.skipUnless(shutil.which("git"), "requires git")
    def test_foreign_or_missing_origin_does_not_send_local_sha_or_offer_update(self):
        self.init_checkout("https://github.com/example/eplan-engineering-skill.git")
        for origin in ("fork", "missing"):
            with self.subTest(origin=origin):
                if origin == "missing":
                    self.git("remote", "remove", "origin")
                api = FakeGitHub()
                before = self.files()
                result = check_update(self.root, get_json=api)
                self.assertEqual(result["status"], "baseline_unknown")
                self.assertIsNone(result["local_commit"])
                self.assertEqual(api.requests, ["commits?per_page=1"])
                self.assertEqual(before, self.files())

    @unittest.skipUnless(shutil.which("git"), "requires git")
    def test_official_ssh_remotes_work_in_a_linked_worktree(self):
        head = self.init_checkout(f"git@github.com:{REPOSITORY}.git")
        worktree = self.root / "linked-worktree"
        self.git("worktree", "add", "--detach", "-q", str(worktree), head)
        for origin in (f"git@github.com:{REPOSITORY}.git", f"ssh://git@github.com/{REPOSITORY}.git"):
            with self.subTest(origin=origin):
                self.git("remote", "set-url", "origin", origin)
                result = check_update(worktree, get_json=FakeGitHub(head=head))
                self.assertEqual(result["status"], "up_to_date")
                self.assertEqual(result["local_commit"], head)


if __name__ == "__main__":
    unittest.main()
