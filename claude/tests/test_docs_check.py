import importlib.util, io, json, os, subprocess, sys, tempfile, unittest
from unittest.mock import patch

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
spec = importlib.util.spec_from_file_location("docs_check", os.path.join(ROOT, "docs", "check.py"))
check = importlib.util.module_from_spec(spec); spec.loader.exec_module(check)

PAGES = {"README.md": "# a\n`one` [p](docs/mods.md#끄기--고치기)\n", "docs/mods.md": "## 끄기 · 고치기\n`one`\n", "docs/install.md": "`one`\n",
         "install.sh": "MODS=(one)   # list\n", ".claude-plugin/marketplace.json": '{"name": "one"}', "mods/one/.claude-plugin/plugin.json": "{}", "claude/side.py": "1\n"}


class Repo(unittest.TestCase):
    """A repository whose branch starts at origin/main."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup)
        self.root = os.path.realpath(folder.name)
        self.git("init", "-q", "-b", "main"); self.git("config", "user.email", "t@example.com"); self.git("config", "user.name", "t")
        for path, words in PAGES.items(): self.write(path, words)
        self.commit("start"); self.git("update-ref", "refs/remotes/origin/main", "HEAD"); self.git("switch", "-q", "-c", "work")

    def git(self, *args): subprocess.run(["git", "-C", self.root, "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    def write(self, path, words):
        path = os.path.join(self.root, path); os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f: f.write(words)

    def commit(self, *message): self.git("add", "-A"); self.git("commit", "-q", *(x for m in message for x in ("-m", m)))

    def answer(self, command, cwd=None):
        """What the hook prints for `command`, the script standing in this repository."""
        out = io.StringIO()
        with patch.object(check, "HERE", os.path.join(self.root, "docs")), patch.object(sys, "stdout", out), \
             patch.object(sys, "stdin", io.StringIO(json.dumps(dict(cwd=cwd or self.root, tool_name="Bash", tool_input=dict(command=command))))):
            check.hook()
        return json.loads(out.getvalue())["hookSpecificOutput"] if out.getvalue() else None


class DecisionTest(Repo):
    def test_code_without_a_look_at_the_readme_is_stopped(self):
        self.write("claude/side.py", "2\n"); self.commit("side.py: new look")
        answer = self.answer("git push -u origin work")
        self.assertEqual((answer["hookEventName"], answer["permissionDecision"]), ("PreToolUse", "deny"))
        for words in ("claude/side.py", "README.md", "docs/side-panel.md", "docs/pictures.py"): self.assertIn(words, answer["permissionDecisionReason"])
        self.assertIsNotNone(self.answer("gh pr create --title 'x' --body 'y'"))

    def test_a_changed_readme_or_a_reason_lets_it_go(self):
        self.write("claude/side.py", "2\n"); self.commit("side.py: fix")
        for message in ("README: 그대로", "README: 그대로 — ", "README: 그대로 — <이유>", "README: 그대로 — 이유"):
            self.git("commit", "-q", "--allow-empty", "-m", message); self.assertIsNotNone(self.answer("git push"), message)
        self.git("commit", "-q", "--allow-empty", "-m", "side.py: more", "-m", "README: 그대로 — 보이는 것은 같고 속도만 바뀐다")
        self.assertIsNone(self.answer("git push"))
        self.git("reset", "-q", "--hard", "HEAD~5"); self.write("claude/side.py", "3\n"); self.write("README.md", PAGES["README.md"] + "new\n"); self.commit("both")
        self.assertIsNone(self.answer("git push"))

    def test_documents_and_tests_need_no_decision(self):
        self.write("docs/mods.md", PAGES["docs/mods.md"] + "more\n"); self.write("claude/tests/test_x.py", ""); self.commit("docs")
        self.assertIsNone(self.answer("git push"))

    def test_uncommitted_files_count_only_when_the_command_commits_them(self):
        self.write("claude/side.py", "2\n")
        self.assertIsNone(self.answer("git push"))
        self.assertIsNotNone(self.answer("git add -A && git commit -m 'side.py: x' && git push"))
        self.assertIsNone(self.answer("git add -A && git commit -m 'side.py: x' -m 'README: 그대로 — 주석만 고쳤다' && git push"))

    def test_without_origin_main_nothing_is_stopped(self):
        self.git("update-ref", "-d", "refs/remotes/origin/main"); self.write("claude/side.py", "2\n"); self.commit("x")
        self.assertIsNone(self.answer("git push"))


class CommandTest(Repo):
    def test_only_a_push_from_this_repository_is_checked(self):
        self.write("claude/side.py", "2\n"); self.commit("x")
        for command in ("git status", "echo 'git push'", "git commit -m \"then git push\"", "git push origin --delete old", "git log | grep push",
                        "cat <<'E' > note\ngit push\nE", "gh pr view 3", "git stash push -m x"):
            self.assertIsNone(self.answer(command), command)
        for command in ("git fetch && git push", "cd . && git push", "GIT_TRACE=1 git push", "git -c a=b push --force-with-lease", "x=1\ngit push", f"git -C '{self.root}' push"):
            self.assertIsNotNone(self.answer(command), command)

    def test_another_repository_is_left_alone(self):
        self.write("claude/side.py", "2\n"); self.commit("x")
        with tempfile.TemporaryDirectory() as other:
            subprocess.run(["git", "init", "-q", other], check=True)
            for command in (f"cd {other} && git push", f"git -C {other} push", f'cd "{other}"; git push'): self.assertIsNone(self.answer(command), command)
            self.assertIsNone(self.answer("git push", cwd=other)); self.assertIsNotNone(self.answer(f"cd {self.root} && git push", cwd=other))

    def test_a_worktree_is_checked_by_its_own_branch(self):
        with tempfile.TemporaryDirectory() as folder:
            tree = os.path.join(folder, "tree"); self.git("worktree", "add", "-q", "-b", "other", tree)
            with open(os.path.join(tree, "install.sh"), "a", encoding="utf-8") as f: f.write("x\n")
            subprocess.run(["git", "-C", tree, "-c", "commit.gpgsign=false", "commit", "-qam", "x"], check=True)
            self.assertIn("docs/install.md", self.answer("git push", cwd=tree)["permissionDecisionReason"]); self.assertIsNone(self.answer("git push"))


class FactsTest(Repo):
    def test_this_repository_s_pages_are_true(self): self.assertEqual(check.untrue(ROOT), [])

    def test_a_mod_missing_from_a_list_is_found(self):
        self.assertEqual(check.untrue(self.root), [])
        self.write("mods/two/.claude-plugin/plugin.json", "{}")
        self.assertEqual([line.split(" ")[0] for line in check.untrue(self.root)], [".claude-plugin/marketplace.json", "install.sh", "README.md", "docs/mods.md", "docs/install.md"])

    def test_links_to_nothing_are_found(self):
        self.write("README.md", PAGES["README.md"] + '[a](docs/gone.md) [b](docs/mods.md#없음) <img src="docs/x.png"> [c](https://example.com) `[d](no.md)`\n')
        self.assertEqual(len(check.untrue(self.root)), 3)
        self.assertIn("docs/gone.md", self.answer("git push")["permissionDecisionReason"])


if __name__ == "__main__": unittest.main()
