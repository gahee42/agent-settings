"""Run with python3 -m unittest discover -s claude/tests -v. Made-up Codex logs only, in a temporary folder."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import time
import unittest


spec = importlib.util.spec_from_file_location("codex_log", Path(__file__).resolve().parents[1] / "codex_log.py")
codex_log = importlib.util.module_from_spec(spec)
spec.loader.exec_module(codex_log)

SID = "01a20000-1111-7222-8333-444455556666"
CUT = SID[:29]                                                 # as the terminal's title holds it


def stamp(ago=0):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - ago)) + ".000Z"


def record(kind, ago=0, **payload):
    return dict(timestamp=stamp(ago), type=kind, payload=payload)


def done(item, turn="t1"):
    return record("event_msg", type="item_completed", turn_id=turn, item=item)


def command(text, output="", exit_code=0, turn="t1"):
    return done(dict(type="CommandExecution", command=["/bin/zsh", "-lc", text], exit_code=exit_code, aggregated_output=output), turn)


def tokens(last, total, used=3.0, ago=0, resets=3600, **limits):
    return record("event_msg", ago, type="token_count",
                  info=dict(last_token_usage=dict(total_tokens=last), total_token_usage=dict(input_tokens=total, output_tokens=9), model_context_window=237500),
                  rate_limits=dict(limit_id="codex", primary=dict(used_percent=used, window_minutes=10080, resets_at=time.time() + resets),
                                   secondary=None) | limits)


class LogTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = tmp.name
        codex_log._limits.update(at=0.0, home="")
        codex_log._names.update(at=None, names={})

    def path(self, sid=SID):
        folder = Path(self.home, "sessions", "2026", "12", "15")
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"rollout-2026-12-15T12-00-00-{sid}.jsonl"

    def write(self, *records, sid=SID):
        with open(self.path(sid), "a", encoding="utf-8") as f:
            for r in records: f.write(json.dumps(r, ensure_ascii=False) + "\n")

    def log(self):
        log = codex_log.Log(self.home, CUT)
        self.assertTrue(log.read())
        return log

    def test_no_log_before_the_first_message_then_found_by_the_cut_id(self):
        log = codex_log.Log(self.home, CUT)
        self.assertFalse(log.read())
        self.write(tokens(1, 1, used=8.0), sid="01a20001" + SID[8:])        # another session's: the account's limits
        st = log.status()
        self.assertEqual((st["in_out"], st["context_window"]["used_percentage"]), ((0, 0), 0.0))
        self.assertEqual(st["rate_limits"]["seven_day"]["used_percentage"], 8.0)
        self.write(record("session_meta", id=SID, cwd="/w", timestamp=stamp(60)))
        self.assertTrue(log.read())
        self.assertEqual((log.id, log.cwd), (SID, "/w"))
        self.assertAlmostEqual(log.status()["cost"]["total_duration_ms"], 60_000, delta=3_000)

    def test_an_odd_or_short_id_finds_nothing(self):
        self.write(record("session_meta", id=SID))
        for sid in ("", "01a20000", "*" * 30, "../" * 10):
            with self.subTest(sid=sid): self.assertEqual(codex_log.find(self.home, sid), "")

    def test_model_effort_tokens_and_the_context_codex_shows(self):
        self.write(record("turn_context", model="gpt-x", effort="high", cwd="/w"), tokens(118_000, 24_063_145))
        st = self.log().status()
        self.assertEqual((st["model"]["display_name"], st["effort"]["level"], st["in_out"]), ("gpt-x", "high", (24_063_145, 9)))
        self.assertAlmostEqual(st["context_window"]["used_percentage"], 47.0, delta=0.1)   # Codex: "Context 53% left"

    def test_settings_changed_between_turns_and_a_compaction(self):
        self.write(record("turn_context", model="gpt-x", effort="high"), tokens(50_000, 60_000))
        log = self.log()
        self.write(record("event_msg", type="thread_settings_applied", thread_settings=dict(model="gpt-y", reasoning_effort="low")),
                   record("compacted", message=""))
        log.read()
        self.assertEqual((log.model, log.effort, log.context()), ("gpt-y", "low", None))

    def test_only_whole_lines_are_read_and_a_broken_one_is_skipped(self):
        self.write(record("turn_context", model="gpt-x"))
        line = json.dumps(record("turn_context", model="gpt-y"))
        with open(self.path(), "a") as f: f.write('{"type":"turn_context", broken\n' + line[:40])
        log = self.log()
        self.assertEqual(log.model, "gpt-x")
        with open(self.path(), "a") as f: f.write(line[40:] + "\n")
        log.read()
        self.assertEqual(log.model, "gpt-y")

    def test_agents_run_till_they_complete_fail_or_stop(self):
        def act(path, kind): return done(dict(type="SubAgentActivity", agent_path=path, kind=kind, model="m"))
        def says(path, text):
            return record("response_item", type="agent_message", author=path, content=[dict(type="input_text", text=text)])
        self.write(*(act(f"/root/{n}", "started") for n in "abcde"), act("/root/a", "completed"), act("/root/b", "interrupted"),
                   says("/root/c", "Message Type: FINAL_ANSWER\nPayload:\nAgent errored: no such model"),
                   says("/root/d", "Message Type: FINAL_ANSWER\nPayload:\nfine"), says("/root/e", "Message Type: MESSAGE\nhi"),
                   says("/root/unknown", "Message Type: FINAL_ANSWER"))
        rows = self.log().agent_rows()
        self.assertEqual({r["type"]: r["status"] for r in rows},
                         dict(a="completed", b="killed", c="failed", d="completed", e="running"))
        self.assertEqual(rows[0], dict(type="e", label="m", status="running"))

    def test_skills_count_once_a_turn_and_only_when_read(self):
        self.write(done(dict(type="UserMessage", content=[dict(type="skill", name="done-check"), dict(type="text", text="x")])),
                   command("sed -n 1,200p .agents/skills/review/SKILL.md"), command("sed -n 200,400p .agents/skills/review/SKILL.md"),
                   command("cat a/plan/SKILL.md b/ship/SKILL.md; ls", turn="t2"), command("cat skills/review/SKILL.md", turn="t2"),
                   command("git diff skills/other/SKILL.md"), command("rg x skills/other/SKILL.md"), command("cat gone/SKILL.md", exit_code=1))
        self.assertEqual(self.log().skills, [["done-check", 1], ["plan", 1], ["ship", 1], ["review", 2]])

    def test_prs_it_made_and_not_those_it_only_saw(self):
        url = "https://github.com/o/r/pull/"
        self.write(command("gh pr create --fill", f"Creating pull request\n{url}7\n"), command("gh pr view 8", f"{url}8\n"),
                   command("echo gh pr create", f"see {url}9 there\n"),
                   done(dict(type="McpToolCall", tool="github.create_pull_request", status="completed",
                             result=dict(structuredContent=dict(url=f"{url}10")))),
                   done(dict(type="McpToolCall", tool="github.create_pull_request", status="failed", result=None)))
        self.assertEqual(self.log().prs, [[f"{url}7", 7], [f"{url}10", 10]])

    def test_limits_are_the_newest_of_any_session_and_the_accounts_own(self):
        self.write(tokens(1, 1, used=5.0, ago=600))
        self.write(tokens(1, 1, used=2.0, ago=60), tokens(1, 1, used=90.0, limit_id="codex_spark"), sid="01a20001" + SID[8:])
        self.assertEqual(self.log().status()["rate_limits"]["seven_day"]["used_percentage"], 2.0)

    def test_limit_windows_by_length_and_not_one_that_has_reset(self):
        now = time.time()
        found = codex_log.windows(dict(primary=dict(used_percent=1, window_minutes=300, resets_at=now + 9),
                                       secondary=dict(used_percent=2, window_minutes=10080, resets_at=now - 9)))
        self.assertEqual(list(found), ["five_hour"])
        self.assertEqual(codex_log.windows(None), {})

    def test_the_title_is_the_last_one_given(self):
        index = Path(self.home, "session_index.jsonl")
        self.assertEqual(codex_log.title(self.home, CUT), "")
        index.write_text("\n".join(json.dumps(dict(id=SID, thread_name=n)) for n in ("처음", "나중")) + "\nbroken\n")
        self.assertEqual(codex_log.title(self.home, CUT), "나중")
        self.assertEqual(codex_log.title(self.home, ""), "")


if __name__ == "__main__":
    unittest.main()
