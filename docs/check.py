#!/usr/bin/env python3
"""Keeps README.md in step with the code, for Claude Code and Codex alike.

python3 docs/check.py          what is wrong or undecided on this branch (exit 1 if anything)
python3 docs/check.py hook     the same as a PreToolUse hook: stops `git push` and `gh pr create` and says why.
                               .claude/settings.json and .codex/hooks.json call it; both tools read the same answer.

Two checks. The pages must be true where a program can tell: every mod is named where mods are listed, every link
and picture exists. And a branch that changes what people see or install (CODE) must have looked at README.md:
either it changes README.md, or a commit message says `README: 그대로 — why`. Anything unexpected lets the push go.
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
# changed path -> the page that explains it, besides README.md
CODE = ((r"mods/side-panel/(hooks/|\.claude-plugin/)|claude/side\.py$", "docs/side-panel.md"),
        (r"mods/[^/]+/(hooks/|\.claude-plugin/)|\.claude-plugin/", "docs/mods.md"),
        (r"claude/codex", "docs/codex.md"),
        (r"claude/(statusline[^/]*\.py$|hooks/)", "docs/statusline.md"),
        (r"install\.sh$", "docs/install.md"))
DRAWN = ("claude/side.py", "claude/statusline.py")             # what docs/pictures.py draws with
KEPT = re.compile(r"""(?m)(?:^|["'])[ \t]*README:[ \t]*그대로[ \t]*[—–-]+[ \t]*(?!이유|<)\S.{3,}""")
PUSH = re.compile(r"(?:^|[;&|\n(])\s*(?:\w+=\S*\s+)*(?:git((?:\s+-[cC]\s+\S+|\s+--?[\w=/.-]+)*)\s+push\b([^;&|\n]*)|gh\s+pr\s+create\b)")


def git(root, *args):
    done = subprocess.run(["git", "-C", root, *args], capture_output=True, text=True)
    return done.stdout if done.returncode == 0 else None


def read(root, path):
    try:
        with open(os.path.join(root, path), encoding="utf-8") as f: return f.read()
    except OSError: return ""


def anchor(heading): return re.sub(r"[^\w\s-]", "", heading.strip().lower()).replace(" ", "-")


def untrue(root):
    """What the pages get wrong, a line each."""
    found, folder = [], os.path.join(root, "mods")
    mods = sorted(m for m in os.listdir(folder) if os.path.isdir(os.path.join(folder, m, ".claude-plugin"))) if os.path.isdir(folder) else []
    listed = re.search(r"(?m)^MODS=\(([^)]*)\)", read(root, "install.sh"))
    for mod in mods:
        if f'"{mod}"' not in read(root, ".claude-plugin/marketplace.json"): found.append(f".claude-plugin/marketplace.json 에 {mod} 가 없다")
        if not listed or mod not in listed[1].split(): found.append(f"install.sh 의 MODS 에 {mod} 가 없다")
        found += [f"{page} 에 `{mod}` 가 없다" for page in ("README.md", "docs/mods.md", "docs/install.md") if f"`{mod}`" not in read(root, page)]
    docs = os.path.join(root, "docs")
    for page in ["README.md"] + sorted(f"docs/{n}" for n in (os.listdir(docs) if os.path.isdir(docs) else []) if n.endswith(".md")):
        for link in re.findall(r'(?:\]\(|src=")([^)"\s]+)', re.sub(r"(?s)```.*?```|`[^`\n]*`", "", read(root, page))):
            if re.match(r"\w+:", link): continue
            path, _, part = link.partition("#")
            target = os.path.normpath(os.path.join(os.path.dirname(page), path)) if path else page
            if not os.path.exists(os.path.join(root, target)): found.append(f"{page} 의 링크 {link} 가 가리키는 파일이 없다")
            elif part and part not in map(anchor, re.findall(r"(?m)^#+ (.*)$", read(root, target))): found.append(f"{page} 의 링크 {link} 가 가리키는 제목이 없다")
    return found


def undecided(root, command="", uncommitted=True):
    """Why README.md still has to be looked at on this branch, or None. `command` may carry the commit message itself."""
    base = (git(root, "merge-base", "HEAD", "origin/main") or "").strip()
    if not base: return None
    files = set((git(root, "diff", "--name-only", "-z", base, *([] if uncommitted else ["HEAD"])) or "").split("\0"))
    if uncommitted: files |= set((git(root, "ls-files", "-o", "--exclude-standard", "-z") or "").split("\0"))
    changed = {f: next(page for rule, page in CODE if re.match(rule, f)) for f in sorted(files) if any(re.match(rule, f) for rule, _ in CODE)}
    if not changed or "README.md" in files or KEPT.search((git(root, "log", "--format=%B", f"{base}..HEAD") or "") + "\n" + command): return None
    names = list(changed)
    lines = [f"이 브랜치가 기능 코드를 바꿨는데 README.md 를 봤다는 표시가 없다: {', '.join(names[:6])}{f' 외 {len(names) - 6}개' if len(names) > 6 else ''}",
             f"README.md 와 {', '.join(sorted(set(changed.values())))} 를 열어 이번 변경과 맞는지 본다.",
             "- 맞지 않으면 고쳐서 커밋한다. 사람이 새로 할 수 있게 된 일은 README.md 에, 설정과 한계는 docs/ 에 적는다.",
             "- README.md 를 고칠 것이 없으면 이유를 남긴다: git commit --allow-empty -m 'README: 그대로 — <이유>'"]
    if set(DRAWN) & set(names): lines.append("- 화면 모양이 바뀌었으면 python3 docs/pictures.py 로 그림을 다시 만든다.")
    return "\n".join(lines)


def pushed_from(command, cwd):
    """The folder a `git push` or `gh pr create` in `command` runs in, or None if there is none to check."""
    bare = re.sub(r"(?s)<<-?\s*(['\"]?)(\w+)\1.*?\n\s*\2\b", " ", command)             # messages may speak of pushing
    quoted = []
    bare = re.sub(r"(?s)'[^']*'|\"(?:\\.|[^\"\\])*\"", lambda m: quoted.append(m[0][1:-1]) or f"\1{len(quoted) - 1}\1", bare)
    found = PUSH.search(bare)
    if not found or re.search(r"\s(--delete|-d)\b", found[2] or ""): return None
    plain = lambda word: os.path.expanduser(re.sub("\1(\\d+)\1", lambda m: quoted[int(m[1])], word))
    for step in re.findall(r"(?:^|[;&|\n(])\s*cd\s+([^\s;&|)]+)", bare[:found.start() + 1]) + re.findall(r"-C\s+(\S+)", found[1] or ""):
        if os.path.isdir(there := os.path.join(cwd, plain(step))): cwd = there
    return cwd


def hook():
    call = json.load(sys.stdin)
    command = (call.get("tool_input") or {}).get("command") or ""
    folder = pushed_from(command, call.get("cwd") or os.getcwd()) if "push" in command or "pr" in command else None
    home = lambda path: os.path.realpath(os.path.join(path, (git(path, "rev-parse", "--git-common-dir") or "").strip()))
    if not folder or home(folder) != home(HERE): return         # another repository's push
    root = (git(folder, "rev-parse", "--show-toplevel") or "").strip()
    why = untrue(root) + [w for w in [undecided(root, command, bool(re.search(r"\bgit\b[^;&|\n]*\bcommit\b", command)))] if w]
    if why: print(json.dumps(dict(hookSpecificOutput=dict(hookEventName="PreToolUse", permissionDecision="deny",
        permissionDecisionReason="docs/check.py 가 올리기를 멈췄다.\n" + "\n".join(why))), ensure_ascii=False))


if __name__ == "__main__":
    if sys.argv[1:] == ["hook"]: hook()
    else:
        root = os.path.dirname(HERE)
        why = untrue(root) + [w for w in [undecided(root)] if w]
        print("\n".join(why) or "문서 확인: 이상 없음")
        sys.exit(bool(why))
