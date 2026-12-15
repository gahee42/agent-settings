#!/usr/bin/env python3
"""What a Codex session wrote about itself, for side.py's panel beside Codex.

Codex keeps a log per session, <CODEX_HOME>/sessions/<yyyy>/<mm>/<dd>/rollout-<time>-<session id>.jsonl, one JSON
record a line. Its docs call the format no stable interface, so every field is optional here: what is missing
leaves its place in the panel empty. Only what the panel draws is kept; messages and tool output are not.
Looked at with Codex 0.177.4.
"""
import datetime, glob, json, os, re, time

LIMITS_EVERY = 10         # seconds between looks for the newest usage limits in the other sessions' logs
LIMIT_LOGS = 6            # how many of the most recently written logs that look reads
TAIL = 512 * 1024         # bytes of each one's end it reads
BASELINE = 12000          # tokens Codex leaves out of both sides of its "Context N% left"
WINDOWS = {300: "five_hour", 10080: "seven_day"}   # a limit's length in minutes: the status line's name for it

PR_URL = r"https://github\.com/[\w.-]+/[\w.-]+/pull/(\d+)"
SKILL_READ = re.compile(r"\b(?:cat|sed|head|tail|nl|bat)\b[^|;&\n]*SKILL\.md")
WANTED = (b'"session_meta"', b'"turn_context"', b'"thread_settings_applied"', b'"token_count"', b'"compacted"',
          b'"CommandExecution"', b'"McpToolCall"', b'"SubAgentActivity"', b'"UserMessage"', b'"agent_message"')


def home():
    return os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex")


def find(codex_home, sid):
    """The log of the session whose id starts with `sid` (Codex cuts the id short in the terminal's title); "" for none."""
    if not re.fullmatch(r"[0-9a-f-]{23,36}", sid or ""): return ""
    found = glob.glob(os.path.join(glob.escape(codex_home), "sessions", "*", "*", "*", f"rollout-*-{sid}*.jsonl"))
    return found[0] if len(found) == 1 else ""


def epoch(stamp):
    try: return datetime.datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError: return 0.0


def number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def windows(limits):
    """Codex's `rate_limits` as the status line's: {"five_hour" | "seven_day" | "<n>h": {used_percentage, resets_at}}.
    A window that has reset since is left out: its figure is of the one before."""
    out = {}
    for slot in ("primary", "secondary"):
        w = limits.get(slot) if isinstance(limits, dict) else None
        used, minutes = (number(w.get("used_percent")), number(w.get("window_minutes"))) if isinstance(w, dict) else (None, None)
        if used is None or not minutes: continue
        resets = number(w.get("resets_at"))
        if resets and resets < time.time(): continue
        out[WINDOWS.get(int(minutes), f"{round(minutes / 60)}h")] = {"used_percentage": used, "resets_at": resets}
    return out


def account_limits(record):
    """The `rate_limits` of a token_count record when they are the account's; None for one model's own (limit_id)."""
    limits = record.get("rate_limits")
    return limits if isinstance(limits, dict) and limits.get("limit_id") in (None, "codex") else None


_limits = {"at": 0.0, "home": "", "found": (0.0, {})}


def newest_limits(codex_home):
    """(when, rate_limits) last written by any session: every session spends the same limits, and one that has
    been quiet still holds the figure of its own last turn."""
    now = time.time()
    if _limits["home"] == codex_home and now - _limits["at"] < LIMITS_EVERY: return _limits["found"]
    best = (0.0, {})
    def written(path):
        try: return os.path.getmtime(path)
        except OSError: return 0.0
    logs = glob.glob(os.path.join(glob.escape(codex_home), "sessions", "*", "*", "*", "rollout-*.jsonl"))
    for path in sorted(logs, key=written, reverse=True)[:LIMIT_LOGS]:
        try:
            with open(path, "rb") as f:
                f.seek(max(0, os.path.getsize(path) - TAIL)); lines = f.read().split(b"\n")
        except OSError: continue
        for line in reversed(lines):
            if b'"token_count"' not in line: continue
            try: d = json.loads(line); limits = account_limits(d["payload"])
            except Exception: continue
            if not limits: continue
            best = max(best, (epoch(d.get("timestamp")), limits), key=lambda x: x[0])
            break
    _limits.update(at=now, home=codex_home, found=best)
    return best


_names = {"at": None, "names": {}}


def title(codex_home, sid):
    """The whole title Codex gave the session; "" before it has one. The terminal's title holds only its start."""
    path = os.path.join(codex_home, "session_index.jsonl")
    try: at = (path, os.stat(path).st_mtime_ns)
    except OSError: return ""
    if at != _names["at"]:
        names = {}
        try:
            with open(path, encoding="utf-8") as f:
                for line in f:                                  # a renamed session has a line per name: the last one counts
                    try: d = json.loads(line); names[d["id"]] = str(d.get("thread_name") or "").strip()
                    except Exception: continue
        except OSError: return ""
        _names.update(at=at, names=names)
    return next((name for key, name in _names["names"].items() if sid and key.startswith(sid)), "")


class Log:
    """One session's log, read on from where the last read stopped."""

    def __init__(self, codex_home, sid):
        self.home, self.asked, self.path = codex_home, sid, ""
        self.reset()

    def reset(self):
        self.offset, self.id, self.cwd, self.started = 0, "", "", 0.0
        self.model, self.effort = "", ""
        self.used, self.window, self.spent, self.limits = 0, None, (0, 0), (0.0, {})
        self.agents, self.skills, self.prs, self.turns = {}, [], [], set()

    def read(self):
        """Take in what was added since; True once the session has a log (Codex starts one at the first message)."""
        self.path = self.path or find(self.home, self.asked)
        if not self.path: return False
        try:
            size = os.path.getsize(self.path)
            if size < self.offset: self.reset()                 # rewritten: from the start
            if size > self.offset:
                with open(self.path, "rb") as f: f.seek(self.offset); chunk = f.read(size - self.offset)
                end = chunk.rfind(b"\n") + 1                    # a half-written last line waits for the next read
                self.offset += end
                for line in chunk[:end].split(b"\n"):
                    if not any(kind in line for kind in WANTED): continue
                    try: self.take(json.loads(line))
                    except Exception: continue
        except OSError: self.path = ""
        return bool(self.path)

    def take(self, record):
        p, kind = record["payload"], record.get("type")
        name = p.get("type")
        if kind == "session_meta":
            self.id, self.cwd = str(p.get("id") or self.asked), p.get("cwd") or ""
            self.started = epoch(p.get("timestamp") or record.get("timestamp"))
        elif kind == "turn_context":
            self.model, self.effort = p.get("model") or self.model, p.get("effort") or ""
            self.cwd = p.get("cwd") or self.cwd
        elif kind == "compacted": self.used = None              # unknown till the next answer
        elif name == "thread_settings_applied":
            s = p["thread_settings"]
            self.model, self.effort = s.get("model") or self.model, s.get("reasoning_effort") or ""
            self.cwd = s.get("cwd") or self.cwd
        elif name == "token_count":
            info = p.get("info") or {}
            if info:
                self.window = number(info.get("model_context_window")) or self.window
                self.used = number((info.get("last_token_usage") or {}).get("total_tokens"))
                total = info.get("total_token_usage") or {}
                self.spent = tuple(number(total.get(side)) or 0 for side in ("input_tokens", "output_tokens"))
            limits = account_limits(p)
            if limits: self.limits = (epoch(record.get("timestamp")), limits)
        elif name == "agent_message" and kind == "response_item": self.agent_answer(p)
        elif name == "item_completed": self.item(p["item"], p.get("turn_id"))

    def item(self, item, turn):
        kind = item.get("type")
        if kind == "SubAgentActivity" and item.get("agent_path"):
            status = dict(completed="completed", interrupted="killed").get(item.get("kind"), "running")
            old = self.agents.pop(item["agent_path"], {}) if status == "running" else self.agents.get(item["agent_path"], {})
            self.agents[item["agent_path"]] = dict(model=item.get("model") or old.get("model") or "", status=status)
        elif kind == "UserMessage":                             # a skill the person named with $
            for part in item.get("content") or []:
                if part.get("type") == "skill" and part.get("name"): self.skill(part["name"], turn)
        elif kind == "McpToolCall":
            if str(item.get("tool")).endswith("create_pull_request") and item.get("status") == "completed":
                self.pr((item["result"].get("structuredContent") or {}).get("url"))
        elif kind == "CommandExecution" and item.get("exit_code") == 0:
            command = " ".join(item.get("command") or [])
            for read in SKILL_READ.findall(command):
                for name in re.findall(r"([\w.:-]+)/SKILL\.md", read): self.skill(name, turn)
            if "gh pr create" in command:                       # gh prints the new PR's address alone on a line
                for url in re.findall(rf"(?m)^\s*({PR_URL})\s*$", item.get("aggregated_output") or ""): self.pr(url[0])

    def agent_answer(self, p):
        """A subagent's last word: it is done, or failed, even where no "completed" activity follows."""
        agent = self.agents.get(p.get("author"))
        text = " ".join(str(part.get("text") or "") for part in p.get("content") or [] if isinstance(part, dict))
        if agent and "Message Type: FINAL_ANSWER" in text:
            agent["status"] = "failed" if re.search(r"(?m)^Agent errored", text) else "completed"

    def skill(self, name, turn):
        """Counted once a turn: Codex reads a long skill file in pieces."""
        if (turn, name) in self.turns: return
        self.turns.add((turn, name))
        uses = next((n for known, n in self.skills if known == name), 0)
        self.skills = [s for s in self.skills if s[0] != name] + [[name, uses + 1]]

    def pr(self, url):
        m = re.fullmatch(PR_URL, url or "")
        if m: self.prs = [p for p in self.prs if p[0] != url] + [[url, int(m[1])]]

    def context(self):
        """How full the context window is, in percent, so that it and Codex's own "N% left" add up to 100."""
        if self.used == 0: return 0.0                           # nothing sent yet
        if self.used is None or not self.window or self.window <= BASELINE: return None
        return min(100.0, max(0, self.used - BASELINE) * 100 / (self.window - BASELINE))

    def status(self):
        """The session's figures in the shape statusline.py keeps Claude Code's, so side.py draws both alike.
        Before the first message there is no log, but nothing spent and the account's limits are known all the same."""
        limits = max(self.limits, newest_limits(self.home), key=lambda x: x[0])[1]
        st = dict(model=dict(display_name=self.model), effort=dict(level=self.effort), cwd=self.cwd,
                  context_window=dict(used_percentage=self.context()), rate_limits=windows(limits), in_out=self.spent)
        if self.started: st["cost"] = dict(total_duration_ms=max(0.0, time.time() - self.started) * 1000)
        return st

    def agent_rows(self, most=8):
        """The running subagents first, then the latest of the others, as the side-panel mod lists Claude Code's."""
        rows = [dict(type=path.rsplit("/", 1)[-1], label=a["model"], status=a["status"]) for path, a in self.agents.items()]
        running = [r for r in rows if r["status"] == "running"]
        return (running + [r for r in rows if r["status"] != "running"][::-1])[:most]
