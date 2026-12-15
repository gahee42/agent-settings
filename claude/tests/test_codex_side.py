"""Run with python3 -m unittest discover -s claude/tests -v. No live sessions, Ghostty or Codex required."""
import importlib.util
import json
import os
from pathlib import Path
import pty
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch


CLAUDE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("codex_side", CLAUDE / "codex-side.py")
codex_side = importlib.util.module_from_spec(spec)
spec.loader.exec_module(codex_side)
side = codex_side.side


class ArgumentTests(unittest.TestCase):
    def test_a_chat_opens_a_panel_in_its_folder(self):
        for args, folder in (([], "/w"), (["고쳐 줘"], "/w"), (["resume", "--last"], "/w"), (["fork"], "/w"), (["-m", "exec"], "/w"),
                             (["-C", "/x", "hi"], "/x"), (["--cd=sub"], "/w/sub"), (["-C/x"], "/x"), (["-C=/x"], "/x"), (["-i", "a.png", "b.png"], "/w"),
                             (["hi", "exec"], "/w"), (["--", "exec"], "/w")):
            with self.subTest(args=args): self.assertEqual(codex_side.chat_folder(args, "/w"), folder)

    def test_anything_else_does_not(self):
        for args in (["exec", "hi"], ["-m", "x", "review"], ["--help"], ["-V"], ["resume", "--help"], ["login"], ["queue"]):
            with self.subTest(args=args): self.assertIsNone(codex_side.chat_folder(args, "/w"))


class PanelTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.asked = []
        for context in (patch.object(side, "FEED_DIR", tmp.name), patch.dict(os.environ, TERM_PROGRAM="ghostty", CODEX_HOME="/c"),
                        patch.object(side, "ghostty_pid", return_value=9), patch.object(codex_side, "settle"),
                        patch.object(codex_side.sys, "stdin"), patch.object(codex_side.os, "isatty", return_value=True),
                        patch.object(codex_side.os, "ttyname", return_value="/dev/ttys9"),
                        patch.object(codex_side, "ask", side_effect=self.ask)):
            context.start()
            self.addCleanup(context.stop)
        self.columns, self.answers = 180, ["OWN", "MADE"]
        size = patch.object(codex_side.os, "get_terminal_size", side_effect=lambda fd: os.terminal_size((self.columns, 40)))
        size.start()
        self.addCleanup(size.stop)

    def ask(self, body):
        self.asked.append(body)
        return self.answers[len(self.asked) - 1]

    def feeds(self):
        return [json.loads(p.read_text()) for p in self.folder.glob("*.json")]

    def test_splits_its_own_terminal_and_writes_the_feed(self):
        key = codex_side.open_panel(77, ["-C", "/x"])
        feed, = self.feeds()
        self.assertEqual({k: feed[k] for k in ("app", "key", "pid", "termId", "sessionTermId", "cwd", "codexHome")},
                         dict(app="codex", key=key, pid=77, termId="MADE", sessionTermId="OWN", cwd="/x", codexHome="/c"))
        self.assertIn('"/dev/ttys9"', self.asked[0])
        self.assertIn('terminal("OWN")', self.asked[1])
        self.assertNotIn("--folded", self.asked[1])

    def test_a_narrow_terminal_opens_it_folded(self):
        self.columns = 90
        codex_side.open_panel(77, [])
        self.assertIn(" --folded", self.asked[1])

    def test_leaves_nothing_behind_where_no_split_is_made(self):
        for answers in ([""], ["OWN", ""]):
            with self.subTest(answers=answers):
                self.answers, self.asked = answers, []
                self.assertEqual(codex_side.open_panel(77, []), "")
                self.assertEqual(self.feeds(), [])

    def test_not_outside_ghostty_nor_for_other_commands(self):
        self.assertEqual(codex_side.open_panel(77, ["exec", "hi"]), "")
        with patch.dict(os.environ, TERM_PROGRAM="tmux"): self.assertEqual(codex_side.open_panel(77, []), "")
        self.assertEqual(self.asked, [])

    def test_close_marks_the_feed_and_skips_a_panel_closed_by_hand(self):
        key = codex_side.open_panel(77, [])
        codex_side.close_panel(key)
        self.assertTrue(self.feeds()[0]["closed"])
        codex_side.close_panel("no-such")
        self.assertEqual(len(self.feeds()), 1)


@unittest.skipUnless(shutil.which("zsh"), "no zsh")
class ShellTests(unittest.TestCase):
    """codex-side.zsh around a stand-in codex. Without a terminal it must only run Codex."""

    def run_zsh(self, script):
        with tempfile.TemporaryDirectory() as tmp:
            codex = Path(tmp, "codex")
            codex.write_text('#!/bin/sh\necho "codex: $*"; exit 7\n')
            codex.chmod(0o755)
            ran = subprocess.run(["zsh", "-f", "-c", f'path=({tmp} $path); HOME={tmp}; S={CLAUDE}/codex-side.zsh\n{script}'],
                                 capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=20)
            return ran.stdout.split("\n")[:-1], ran.stderr

    def test_runs_codex_with_its_arguments_and_exit_code(self):
        self.assertEqual(self.run_zsh('source $S; source $S; codex a "b c"; echo $?'), (["codex: a b c", "7"], ""))

    def test_keeps_a_codex_function_defined_before_it(self):
        out, _ = self.run_zsh('function codex { echo hud; command codex "$@" }\nsource $S; source $S; codex x; echo $?')
        self.assertEqual(out, ["hud", "codex: x", "7"])

    def in_terminal(self, opens, script):
        """What `script` prints in a terminal that calls itself Ghostty, with a stand-in codex-side.py printing `opens`."""
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, ".claude").mkdir()
            Path(tmp, ".claude", "codex-side.py").write_text(f"import sys\nif sys.argv[1] == 'open': print({opens!r}, end='')\n")
            ours, theirs = pty.openpty()
            env = {k: v for k, v in os.environ.items() if k not in ("TMUX", "CODEX_SIDE", "CODEX_HUD_DISABLE")}
            hud = 'function codex { echo "hud off: ${CODEX_HUD_DISABLE-no}"; print -rl -- "$@"; return 7 }'
            subprocess.run(["zsh", "-f", "-c", f"{hud}\nsource {CLAUDE}/codex-side.zsh\n{script}"], timeout=20,
                           env={**env, "HOME": tmp, "TERM_PROGRAM": "ghostty"}, stdin=theirs, stdout=theirs, stderr=theirs)
            out = os.read(ours, 4096).decode()                 # before closing: macOS drops what is unread then
            os.close(theirs)
            os.close(ours)
            return out.split("\r\n")[:-1]

    def test_the_hud_and_the_status_line_are_off_only_beside_a_panel(self):
        script = 'codex resume "a b"; echo $?; echo "after: ${CODEX_HUD_DISABLE-no}"'
        ours = ["-c", 'tui.status_line=["raw-output"]',
                "-c", 'tui.terminal_title=["spinner","run-state","thread-title","thread-id","model","reasoning"]']
        self.assertEqual(self.in_terminal("KEY", script), ["hud off: 1", *ours, "resume", "a b", "7", "after: no"])
        self.assertEqual(self.in_terminal("", script), ["hud off: no", "resume", "a b", "7", "after: no"])   # no panel opened
        self.assertEqual(self.in_terminal("KEY", "CODEX_SIDE=0 codex x"), ["hud off: no", "x"])


if __name__ == "__main__":
    unittest.main()
