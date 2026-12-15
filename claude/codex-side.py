#!/usr/bin/env python3
"""Opens and closes side.py's panel beside a Codex session; codex-side.zsh runs it around `codex`.

    codex-side.py open <shell pid> [codex's arguments]   splits this Ghostty terminal to the left running side.py and
                                                         prints the panel's key; prints nothing where no panel opens
    codex-side.py close <key>                            tells that panel to close

Claude Code's panel is opened and fed by the side-panel mod. Codex runs no mods, so the feed, ~/.claude/side/<key>.json,
is written once here: which terminal the session is in, and the shell that started Codex. side.py reads the rest from
the terminal's title and Codex's own log (codex_log.py). The panel also closes when that shell is gone.
"""
import importlib.util, json, os, shlex, subprocess, sys, time, uuid

WIDE_COLUMNS = 110        # in a narrower terminal the panel opens folded, as the side-panel mod's does
SETTLE = 1.5              # seconds to wait at most for the panel to take its width, so Codex starts at its final one

HERE = os.path.dirname(os.path.realpath(__file__))
spec = importlib.util.spec_from_file_location("side", os.path.join(HERE, "side.py"))
side = importlib.util.module_from_spec(spec); spec.loader.exec_module(side)

# codex 0.177.4 --help: what starts no chat in this terminal, and the options that take a value
OTHER_COMMANDS = set("""agents exec e review login logout mcp mcp-server plugin app-server remote-control app completion update
doctor sandbox debug apply a queue archive delete migrate-rollouts migrate-nfs-db unarchive cloud exec-server features help""".split())
VALUE_OPTIONS = set("""-c --config --enable --disable --remote --remote-auth-token-env -m --model --local-provider -p --profile
-s --sandbox --add-dir -a --ask-for-approval --env""".split())


def chat_folder(args, cwd):
    """The folder Codex will work in when `args` start a chat in this terminal, else None (codex exec, --help, …)."""
    folder, i, seen = cwd, 0, False
    while i < len(args):
        arg = args[i]; i += 1
        if arg == "--": break
        if arg in ("--help", "--version") or arg[:2] in ("-h", "-V"): return None
        if arg in ("-C", "--cd"):
            if i < len(args): folder = args[i]
            i += 1
        elif arg.startswith("--cd="): folder = arg[5:]
        elif arg.startswith("-C"): folder = arg[2:].removeprefix("=")
        elif arg in VALUE_OPTIONS: i += 1
        elif arg in ("-i", "--image"):
            while i < len(args) and not args[i].startswith("-"): i += 1
        elif not arg.startswith("-") and not seen:
            if arg in OTHER_COMMANDS: return None
            seen = True
    return os.path.normpath(os.path.join(cwd, os.path.expanduser(folder)))


def ask(body):
    """What a script for this Ghostty prints; "" when it fails."""
    try:
        ran = subprocess.run(["osascript", "-l", "JavaScript", "-e", side.ghostty_js(side.ghostty_pid(), body)],
                             capture_output=True, text=True, timeout=5)
        return ran.stdout.strip() if ran.returncode == 0 else ""
    except Exception: return ""


def own_terminal(tty):
    """The id of the Ghostty terminal drawn on `tty`; "" for none (a Ghostty that does not tell its terminals' tty)."""
    return ask("\n".join(["const T = every('Gtrm', null)", "const ids = get(prop('ID  ', T))",
                          f"ids[get(prop('Gtty', T)).indexOf({json.dumps(tty)})] || ''"]))


def split_left(term_id, command, env, folder):
    """Split `term_id` to the left running `command` and give the keys back to it; the new terminal's id, "" for none.
    The side-panel mod's splitScript (mods/side-panel/hooks/side.ts) does the same for Claude Code."""
    text = lambda s: f"D.descriptorWithString({json.dumps(s)})"
    return ask("\n".join([
        "const cfg = D.recordDescriptor, env = D.listDescriptor",
        f"cfg.setDescriptorForKeyword({text(command)}, code('GScC'))",
        f"cfg.setDescriptorForKeyword({text(folder)}, code('GScD'))",
        *(f"env.insertDescriptorAtIndex({text(e)}, {n})" for n, e in enumerate(env, 1)),
        "cfg.setDescriptorForKeyword(env, code('GScE'))",
        "cfg.setDescriptorForKeyword(D.descriptorWithBoolean(false), code('GScW'))",   # closes as side.py exits
        f"const t = terminal({json.dumps(term_id)})",
        "const made = send('GhstSplt', t, { GSpd: D.descriptorWithEnumCode(code('GSlf')), GSpS: cfg })",
        "send('GhstFcus', t)",
        "get(prop('ID  ', made))"]))


def feed_path(key): return os.path.join(side.FEED_DIR, f"{key}.json")


def write_feed(feed):
    os.makedirs(side.FEED_DIR, exist_ok=True)
    tmp = f"{feed_path(feed['key'])}.{os.getpid()}"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(feed, f)
    os.replace(tmp, feed_path(feed["key"]))


def settle(fd, columns, is_folded):
    """Wait till the split and side.py's fit_width have left this terminal its width: steady for 0.4 seconds, the
    panel at its own width (unless folded: how far that goes is Ghostty's to say)."""
    until, last, since = time.time() + SETTLE, None, time.time()
    while time.time() < until:
        now = os.get_terminal_size(fd).columns
        if now != last: last, since = now, time.time()
        if now < columns and time.time() - since >= 0.4 and (is_folded or columns - now <= side.WIDTH + 3): return
        time.sleep(0.05)


def open_panel(shell_pid, args):
    """The key of the panel opened beside this terminal; "" where none is."""
    fd = sys.stdin.fileno()
    if os.environ.get("TERM_PROGRAM") != "ghostty" or not os.isatty(fd): return ""
    folder = chat_folder(args, os.getcwd())
    if folder is None or not side.ghostty_pid(): return ""      # 0: no Ghostty above, as in tmux
    term_id, columns = own_terminal(os.ttyname(fd)), os.get_terminal_size(fd).columns
    if not term_id: return ""
    is_folded = columns < WIDE_COLUMNS
    feed = dict(app="codex", key=str(uuid.uuid4()), pid=shell_pid, termId="", sessionTermId=term_id, cwd=folder,
                codexHome=side.codex_log.home(), at=time.time() * 1000)
    write_feed(feed)
    home = os.path.expanduser("~")
    command = f"python3 {shlex.quote(os.path.join(home, '.claude', 'side.py'))} {feed['key']}" + (" --folded" if is_folded else "")
    made = split_left(term_id, command, [f"PATH={os.environ.get('PATH') or '/usr/bin:/bin'}"], home)
    if not made:
        os.unlink(feed_path(feed["key"])); return ""
    write_feed({**feed, "termId": made})
    settle(fd, columns, is_folded)
    return feed["key"]


def close_panel(key):
    feed = side.read_feed(key)                                  # none: the panel was closed by hand
    if feed: write_feed({**feed, "closed": True})


def main(argv):
    if len(argv) >= 2 and argv[0] == "open" and argv[1].isdigit():
        key = open_panel(int(argv[1]), argv[2:])
        if key: print(key)
    elif len(argv) == 2 and argv[0] == "close": close_panel(argv[1])
    else: print(__doc__.strip(), file=sys.stderr); return 2
    return 0


if __name__ == "__main__":
    try: sys.exit(main(sys.argv[1:]))
    except Exception as e: print(f"codex-side: {e}", file=sys.stderr); sys.exit(1)   # Codex starts all the same
