#!/usr/bin/env python3
"""push-guard and mem-band for Codex, which has no mods: a PreToolUse hook on Codex's shell commands.

install.sh puts it in ~/.codex/hooks.json, and codex-guard.rules in ~/.codex/rules, where Codex itself asks before
a `git push`. A hook there can refuse a command but not ask, so this file does the refusing:
  - a push to a public GitHub repository whose commits hold a blocked word (the files and words are named);
  - a push Codex's rule would not see (`git -C … push`, `x=1 git push`) or that comes with other commands: the
    commits it sends could not be read yet, and nobody would be asked. `git push …` alone goes on to the question;
  - a heavy command while macOS has little memory free. MEM_BAND_OK=1 before it says the person said yes.

python3 ~/.claude/codex-guard.py words     type the blocked words in (hidden); they go to the macOS keychain only
"""
import getpass, json, os, re, subprocess, sys

# user knobs
ASK_BELOW = 12            # free memory in %, under which a heavy command is refused (mem-band's askBelow)
HEAVY = r"vitest[^;&|]*--browser|playwright\s+test|docker\s+(?:build|compose\s+up)|next\s+build"   # mem-band's heavyCommands
PUBLIC_REPOS = ()         # "owner/repo" to count as public where gh cannot tell (push-guard's publicRepos)

KEYCHAIN = "agent-settings.blocked-words"
MARK = "@@push-guard-commit@@"
MESSAGE = "커밋 메시지"
START = r"(?:^|[;&|\n(])\s*(?:\w+=\S*\s+)*"
PUSH = re.compile(START + r"git(?:\s+(?:-[cC]\s+\S+|--?[\w-]+(?:=\S+)?))*\s+push\b")
NEW_REPO = re.compile(START + r"gh\s+repo\s+create\b[^;&|\n]*\s--push\b")
PLAIN = re.compile(r"(?:git\s+push|gh\s+repo\s+create)\b[^;&|\n<>$`()]*")
WITH_VALUE = {"-o", "--push-option", "--receive-pack", "--exec", "--repo", "-s", "--source", "-d", "--description", "-h", "--homepage",
              "-t", "--team", "-p", "--template", "-l", "--license", "-g", "--gitignore", "-r", "--remote"}


def run(*args, cwd=None, seconds=30):
    done = subprocess.run(args, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=seconds)
    return done.stdout if done.returncode == 0 else None


def blocked_words():
    """The words in the keychain. `security` prints what is not plain ASCII as hex."""
    done = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN, "-g"], capture_output=True, text=True, timeout=10)
    found = re.search(r'(?m)^password: (?:0x([0-9A-F]+)|"(.*)"$)', done.stderr) if done.returncode == 0 else None
    text = "" if not found else bytes.fromhex(found[1]).decode("utf-8") if found[1] else found[2]
    return [word.strip() for word in re.split(r"[,\n]", text) if word.strip()]


def save_words():
    print(f"지금 저장된 금지어: {len(blocked_words())}개")
    text = getpass.getpass("새 목록 (쉼표로 구분, 화면에 보이지 않음. 그냥 Enter 면 그대로 둔다): ") if sys.stdin.isatty() else sys.stdin.read()
    if not text.strip(): return print("바꾸지 않았다.")
    order = f"add-generic-password -U -a agent-settings -s {KEYCHAIN} -X {text.strip().encode().hex()}\n"
    subprocess.run(["security", "-i"], input=order, text=True, capture_output=True, timeout=30)    # not in argv: ps would show it
    wanted = [word.strip() for word in re.split(r"[,\n]", text) if word.strip()]
    if blocked_words() != wanted: sys.exit("키체인에 저장하지 못했다.")
    print(f"저장했다: {len(wanted)}개")


def unquoted(command):
    """`command` without what its quotes and here-documents hold: a message may speak of a push."""
    command = re.sub(r"(?s)<<-?\s*(['\"]?)(\w+)\1.*?\n\s*\2\b", "<<", command)
    return re.sub(r"(?s)'[^']*'|\"(?:\\.|[^\"\\])*\"", "_", command)


def plain_arguments(words):
    """The arguments that are not options, nor the value of one."""
    out, skip = [], False
    for word in words:
        if skip: skip = False
        elif word in WITH_VALUE: skip = True
        elif not word.startswith("-"): out.append(word)
    return out


def github_slug(url):
    """owner/repo of a GitHub address, an ssh alias (git@github.com-work:…) included; None for any other."""
    found = re.search(r"github\.com[\w.-]*[:/]+([^/\s]+)/([^/\s]+?)(?:\.git)?/?$", (url or "").strip(), re.I)
    return f"{found[1]}/{found[2]}" if found else None


def is_public(slug):
    """Public by PUBLIC_REPOS or by gh; a repository gh cannot see counts as not public."""
    if slug.lower() in {repo.lower() for repo in PUBLIC_REPOS}: return True
    try: return (run("gh", "repo", "view", slug, "--json", "visibility", "-q", ".visibility", seconds=15) or "").strip() == "PUBLIC"
    except FileNotFoundError: return False


def scan(patch, words):
    """{file or MESSAGE: [words]} of the added lines and messages in `git log -p --format=MARK%n%B`."""
    found, place = {}, MESSAGE
    for line in patch.split("\n"):
        header = re.match(r'diff --git "?a/.* "?b/(.*?)"?$', line)
        if line == MARK or header: place = header[1] if header else MESSAGE; continue
        if place != MESSAGE and (not line.startswith("+") or line.startswith("+++")): continue
        low = line.lower()
        for word in words:
            if word.lower() in low and word not in found.setdefault(place, []): found[place].append(word)
    return {place: hits for place, hits in found.items() if hits}


def leak(command, cwd, words):
    """Why this push must not go out, or None."""
    args = [word.strip("'\"") for word in re.findall(r"'[^']*'|\"[^\"]*\"|\S+", command)]
    if args[0] == "gh":
        if "--public" not in args: return None
        slug, sent = (plain_arguments(args[3:]) or ["새 레포"])[0], ["HEAD"]
        for i, word in enumerate(args):
            if word in ("-s", "--source") and i + 1 < len(args): cwd = os.path.join(cwd, args[i + 1])
            elif word.startswith("--source="): cwd = os.path.join(cwd, word[9:])
    else:
        if {"--delete", "-d"} & set(args): return None         # sends no commits
        named = plain_arguments(args[2:])
        remote = named[0] if named else "origin"
        slug = github_slug(remote) or github_slug(run("git", "remote", "get-url", "--push", remote, cwd=cwd))
        if not slug or not is_public(slug): return None
        # every commit the push names (a branch, or HEAD), without those the remote has
        refs = [ref.lstrip("+").split(":")[0] for ref in named[1:]]
        sent = [ref for ref in refs if ref and run("git", "rev-parse", "--verify", "-q", ref + "^{commit}", cwd=cwd)] or ["HEAD"]
        if "--all" in args or "--mirror" in args: sent = ["--branches"]
        sent += ["--not", f"--remotes={'origin' if github_slug(remote) else remote}"]
    patch = run("git", "-c", "core.quotePath=false", "log", "-p", "--no-color", "--no-ext-diff", f"--format={MARK}%n%B", *sent, cwd=cwd)
    if patch is None: return "push-guard: 올라갈 커밋을 읽지 못해서 금지어를 확인할 수 없어요. 사용자에게 알리고, 사용자가 일반 터미널에서 직접 push 하게 해 주세요."
    hits = scan(patch, words)
    if not hits: return None
    where = ", ".join(f"{place} ({', '.join(found)})" for place, found in hits.items())
    return f"push-guard: 공개 레포 {slug}에 올리면 안 되는 말이 들어 있어요: {where}. 지우거나 바꾼 뒤 다시 push해 주세요. 이미 커밋에 들어갔으면 그 커밋에서도 지워야 해요."


def memory_level():
    """How much memory macOS has free, in %; None where it does not say."""
    try: return int((run("sysctl", "-n", "kern.memorystatus_level", seconds=3) or "").strip())
    except (ValueError, OSError, subprocess.TimeoutExpired): return None


def refusal(command, cwd):
    """Why `command` is refused, or None."""
    bare = unquoted(command)
    if PUSH.search(bare) or NEW_REPO.search(bare):
        if not PLAIN.fullmatch(bare.strip()) or re.search(r'"[^"]*[$`]', command):
            return "push-guard: push는 다른 명령과 묶지 말고 `git push …` 하나만 따로 실행해 주세요(-C 나 앞에 붙는 변수 없이, 폴더는 실행 폴더로 지정). 그래야 올라갈 커밋을 검사하고 사용자에게 확인을 받을 수 있어요."
        try:
            words = blocked_words()
            return leak(command.strip(), cwd, words) if words else None
        except Exception as error:
            return f"push-guard: 금지어를 검사하다 오류가 났어요({type(error).__name__}). 사용자에게 알리고, 사용자가 일반 터미널에서 직접 push 하게 해 주세요."
    if re.search(HEAVY, bare, re.I) and not re.search(r"\bMEM_BAND_OK=1\s", bare):
        level = memory_level()
        if level is not None and level < ASK_BELOW:
            return f"mem-band: 메모리 여유가 {level}%예요. 사용자에게 그래도 실행할지 물어보고, 실행하라고 하면 명령 앞에 MEM_BAND_OK=1 을 붙여 다시 실행해 주세요."
    return None


if __name__ == "__main__":
    if sys.argv[1:] == ["words"]: save_words(); sys.exit()
    call = json.load(sys.stdin)
    why = refusal((call.get("tool_input") or {}).get("command") or "", call.get("cwd") or os.getcwd())
    if why: print(json.dumps(dict(hookSpecificOutput=dict(hookEventName="PreToolUse", permissionDecision="deny", permissionDecisionReason=why)), ensure_ascii=False))
