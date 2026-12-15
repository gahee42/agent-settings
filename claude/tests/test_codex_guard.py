import importlib.util, io, json, os, subprocess, sys, tempfile, unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location("codex_guard", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "codex-guard.py"))
guard = importlib.util.module_from_spec(spec); spec.loader.exec_module(guard)


class PushTest(unittest.TestCase):
    """A repository whose origin is called public; nothing here reaches GitHub, gh or the keychain."""
    def setUp(self):
        folder = tempfile.TemporaryDirectory(); self.addCleanup(folder.cleanup); self.root = folder.name
        self.public = Mock(return_value=True)
        for context in (patch.object(guard, "is_public", self.public), patch.object(guard, "blocked_words", return_value=["비밀사", "Acme Corp"])):
            context.start(); self.addCleanup(context.stop)
        self.git("init", "-q", "-b", "main"); self.git("config", "user.email", "t@example.com"); self.git("config", "user.name", "t")
        self.git("remote", "add", "origin", "git@github.com-work:me/open.git")
        self.commit("old.txt", "비밀사 was here already\n", "start"); self.git("update-ref", "refs/remotes/origin/main", "HEAD"); self.git("switch", "-q", "-c", "work")

    def git(self, *args): subprocess.run(["git", "-C", self.root, "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    def commit(self, name, words, message):
        with open(os.path.join(self.root, name), "w", encoding="utf-8") as f: f.write(words)
        self.git("add", "-A"); self.git("commit", "-q", "-m", message)

    def why(self, command): return guard.refusal(command, self.root)

    def test_a_clean_push_goes_on_to_codex_s_own_question(self):
        self.commit("a.txt", "fine\n", "fine")
        for command in ("git push", "git push -u origin work", "git push origin 'work'", "git push --force-with-lease"): self.assertIsNone(self.why(command), command)
        self.public.assert_called_with("me/open")

    def test_a_blocked_word_in_a_file_or_a_message_stops_it(self):
        self.commit("한글.txt", "hello ACME corp\n", "fine"); self.commit("b.txt", "x\n", "비밀사 이야기")
        why = self.why("git push -u origin work")
        for words in ("me/open", "커밋 메시지 (비밀사)", "한글.txt (Acme Corp)"): self.assertIn(words, why)

    def test_words_taken_out_and_private_repositories_are_fine(self):
        self.commit("old.txt", "gone\n", "clean up"); self.assertIsNone(self.why("git push"))
        self.commit("a.txt", "비밀사\n", "x"); self.public.return_value = False; self.assertIsNone(self.why("git push"))

    def test_the_branch_that_is_named_is_the_one_read(self):
        self.commit("a.txt", "비밀사\n", "x"); self.git("switch", "-q", "main")
        self.assertIsNone(self.why("git push"))
        for command in ("git push origin work", "git push origin +work:other", "git push origin main work", "git push --all origin"): self.assertIn("a.txt", self.why(command) or "", command)
        self.assertIsNone(self.why("git push origin --delete work"))

    def test_a_push_the_rule_would_not_see_is_sent_back(self):
        for command in ("git add -A && git commit -m x && git push", "cd . && git push", "git -C . push", "A=1 git push", "git push 2>&1 | tail", 'git push origin "$B"', "git status\ngit push"):
            self.assertIn("따로", self.why(command) or "", command)

    def test_talk_of_a_push_is_not_a_push(self):
        for command in ("git commit -m 'then; git push'", "git stash push", "git log | grep push", "cat > n <<'E'\ngit push\nE", "gh pr view 1"): self.assertIsNone(self.why(command), command)

    def test_a_new_public_repository_is_read_whole(self):
        self.assertIn("old.txt", self.why("gh repo create me/new --public --source . --push"))
        self.assertIsNone(self.why("gh repo create me/new --private --source . --push"))

    def test_a_check_that_breaks_does_not_let_the_push_go(self):
        with patch.object(guard, "blocked_words", side_effect=OSError): self.assertIn("오류", self.why("git push"))
        with patch.object(guard, "blocked_words", return_value=[]): self.assertIsNone(self.why("git push"))


class MemoryTest(unittest.TestCase):
    def test_a_heavy_command_waits_only_while_memory_is_low(self):
        for level, refused in ((11, True), (12, False), (None, False)):
            with patch.object(guard, "memory_level", return_value=level):
                for command in ("docker build .", "cd web && npx playwright test", "npx vitest --browser", "next build"):
                    self.assertEqual(bool(guard.refusal(command, "/")), refused, (level, command))
                for command in ("MEM_BAND_OK=1 docker build .", "npm test", "git commit -m 'docker build 고침'"): self.assertIsNone(guard.refusal(command, "/"), command)


class WordsTest(unittest.TestCase):
    def read(self, code, stderr):
        with patch.object(guard.subprocess, "run", return_value=Mock(returncode=code, stderr=stderr, stdout="")): return guard.blocked_words()

    def test_words_come_back_as_they_were_typed(self):
        self.assertEqual(self.read(0, 'password: "acme, some corp,"\n'), ["acme", "some corp"])
        self.assertEqual(self.read(0, f'password: 0x{"비밀사, b".encode().hex().upper()}  "\\353\\271"\n'), ["비밀사", "b"])
        self.assertEqual(self.read(44, "security: not found"), [])


class AnswerTest(unittest.TestCase):
    def test_codex_gets_a_denial_it_understands_or_nothing(self):
        path = guard.__spec__.origin
        ask = lambda command: subprocess.run([sys.executable, path], input=json.dumps(dict(cwd="/", tool_name="Bash", tool_input=dict(command=command))), text=True, capture_output=True)
        said = ask("cd / && git push"); self.assertEqual(said.returncode, 0)
        self.assertEqual(json.loads(said.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
        said = ask("ls"); self.assertEqual((said.returncode, said.stdout), (0, ""))


if __name__ == "__main__": unittest.main()
