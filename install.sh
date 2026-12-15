#!/usr/bin/env bash
# agent-settings 설치 — 이 레포의 파일을 ~/.claude 에 심링크로 잇고, settings.json 에 두 항목만 넣는다.
# codex 가 있으면 ~/.zshrc 끝에 Codex 왼쪽 패널을 켜는 한 줄을, ~/.codex 에 push · 메모리 검사 훅과 규칙을 넣는다.
# 여러 번 실행해도 결과가 같다. 설정 파일은 통째로 덮지 않는다(기기마다 다른 설정이 있으므로).
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DIR="$HOME/.claude"
SETTINGS="$DIR/settings.json"
STAMP="$(date +%Y%m%d-%H%M%S)"
FILES=(statusline.py statusline-usage.py side.py codex-side.py codex-side.zsh codex-guard.py hooks/session-title.py)
MODS=(push-guard mem-band session-id side-panel)         # mods/ 아래, .claude-plugin/marketplace.json 에 적힌 것
MARKET=my-mods                                  # .claude-plugin/marketplace.json 의 name
OLD_MARKETS=(claude-setting)                    # mod 목록의 예전 이름 — 남아 있으면 지우고 새 이름으로 다시 단다

has() { command -v "$1" >/dev/null 2>&1; }

# settings.json 을 고치는 부분. check = 읽을 수 있는지만 본다 / apply = 두 항목을 넣는다.
merge_settings() {
  python3 - "$SETTINGS" "$STAMP" "$1" <<'PY'
import json, os, shutil, sys

path, stamp, mode = sys.argv[1:4]
STATUS = {"type": "command", "command": 'python3 "$HOME/.claude/statusline.py"', "padding": 0}
TITLE = {"type": "command", "command": 'python3 "$HOME/.claude/hooks/session-title.py" 2>/dev/null || true', "timeout": 5}

def stop_here(why):
    print(f"  ✗ {path} 을 읽을 수 없습니다 ({why}). 아무것도 바꾸지 않고 멈춥니다.")
    sys.exit(2)

raw = None
try:
    with open(path, encoding="utf-8") as f: raw = f.read()
    s = json.loads(raw) if raw.strip() else {}
except FileNotFoundError:
    s = {}
except ValueError as e:
    stop_here(e)
hooks = s.get("hooks", {}) if isinstance(s, dict) else None
if not isinstance(hooks, dict) or not isinstance(hooks.get("Stop", []), list):
    stop_here("예상과 다른 모양")
if mode == "check":
    sys.exit(0)

changed = False
if s.get("statusLine") == STATUS:
    print("  = statusLine: 이미 설정됨")
else:
    print("  ↺ statusLine: 기존 값을 교체" if s.get("statusLine") else "  + statusLine: 추가")
    s["statusLine"] = STATUS
    changed = True

stop = s.setdefault("hooks", {}).setdefault("Stop", [])
if any("session-title.py" in str(h.get("command") or "")
       for g in stop if isinstance(g, dict) for h in g.get("hooks") or [] if isinstance(h, dict)):
    print("  = Stop 훅: 세션 제목 훅이 이미 있음")
else:
    stop.append({"hooks": [TITLE]})
    print("  + Stop 훅: 세션 제목 훅 추가")
    changed = True

if changed:
    real = os.path.realpath(path)                        # settings.json 이 심링크여도 그 대상에 쓴다
    os.makedirs(os.path.dirname(real), exist_ok=True)
    if raw is not None:
        shutil.copy2(real, f"{real}.bak-{stamp}")
        print(f"    (백업: {os.path.basename(real)}.bak-{stamp})")
    with open(real + ".tmp", "w", encoding="utf-8") as f:
        f.write(json.dumps(s, indent=2, ensure_ascii=False) + "\n")
    os.replace(real + ".tmp", real)
PY
}

# Codex 의 hooks.json 끝에 push · 메모리 검사 훅을 하나 더한다. 앞에 있는 훅의 순서는 그대로 둔다 —
# Codex 는 사람이 신뢰한 훅을 순서 번호로 기억해서, 중간에 끼우면 다른 훅까지 다시 신뢰해야 한다.
add_codex_hook() {
  python3 - "$1" "$STAMP" <<'PY'
import json, os, shutil, sys

path, stamp = sys.argv[1:3]
HOOK = {"type": "command", "command": '[ ! -r "$HOME/.claude/codex-guard.py" ] || python3 "$HOME/.claude/codex-guard.py"', "timeout": 60}
raw = None
try:
    with open(path, encoding="utf-8") as f: raw = f.read()
    s = json.loads(raw) if raw.strip() else {}
    groups = s.setdefault("hooks", {}).setdefault("PreToolUse", [])
    known = [h for g in groups for h in g["hooks"]]
    if not isinstance(groups, list): raise ValueError("예상과 다른 모양")
except FileNotFoundError:
    s = {"hooks": {"PreToolUse": []}}; groups = s["hooks"]["PreToolUse"]; known = []
except (ValueError, KeyError, TypeError, AttributeError) as e:
    print(f"  ! {path} 을 읽을 수 없어 건너뜀 ({e})")
    sys.exit(0)
if any("codex-guard.py" in str(h.get("command") or "") for h in known):
    print("  = 훅: 이미 들어 있음")
    sys.exit(0)
groups.append({"matcher": "^Bash$", "hooks": [HOOK]})
real = os.path.realpath(path)
os.makedirs(os.path.dirname(real), exist_ok=True)
if raw is not None:
    shutil.copy2(real, f"{real}.bak-{stamp}")
    print(f"    (백업: {os.path.basename(real)}.bak-{stamp})")
with open(real + ".tmp", "w", encoding="utf-8") as f:
    f.write(json.dumps(s, indent=2, ensure_ascii=False) + "\n")
os.replace(real + ".tmp", real)
print("  + 훅 추가 — Codex 에서 /hooks 로 한 번 신뢰해야 돈다")
PY
}

# 1. 설정 파일이 깨져 있으면 아무것도 건드리기 전에 멈춘다.
if has python3; then merge_settings check || exit 1; fi

# 2. 파일 연결
echo "파일 연결 ($DIR)"
mkdir -p "$DIR"
for rel in "${FILES[@]}"; do
  src="$REPO/claude/$rel"; dst="$DIR/$rel"
  mkdir -p "$(dirname "$dst")"
  if [ -L "$dst" ] && [ "$(readlink "$dst")" = "$src" ]; then
    echo "  = $rel: 이미 연결됨"; continue
  fi
  if [ -f "$dst" ] && cmp -s "$src" "$dst"; then
    echo "  ↺ $rel: 내용이 같은 파일을 링크로 바꿈"
  elif [ -e "$dst" ] || [ -L "$dst" ]; then
    mv "$dst" "$dst.bak-$STAMP"
    echo "  ↺ $rel: 기존 파일을 $rel.bak-$STAMP 로 백업"
  else
    echo "  + $rel"
  fi
  ln -s "$src" "$dst.link-$$" && mv -f "$dst.link-$$" "$dst"   # 교체 순간에도 상태표가 끊기지 않게 한 번에 바꾼다
done

# 3. settings.json
echo "설정 ($SETTINGS)"
if has python3; then
  merge_settings apply
else
  echo "  ! python3 가 없어 건너뜀 — 설치한 뒤 다시 실행하세요"
fi

# 4. mods — 이 폴더를 mod 목록(Claude Code 용어로 마켓플레이스)으로 등록하고 설치한다.
#    외부 장터가 아니라 이 폴더 자체다. 설치본도 이 폴더를 직접 읽으므로
#    이후엔 git pull 뒤 Claude Code 에서 /reload-plugins 만 하면 반영된다.
echo "mods"
if has claude; then
  markets="$(claude plugin marketplace list 2>/dev/null || true)"
  for old in "${OLD_MARKETS[@]}"; do
    grep -q "❯ $old\$" <<<"$markets" || continue
    for mod in "${MODS[@]}"; do claude plugin uninstall "$mod@$old" >/dev/null 2>&1 || true; done
    if claude plugin marketplace remove "$old" >/dev/null 2>&1; then
      echo "  ↺ mod 목록 이름 변경: $old → $MARKET"
    else
      echo "  ! 예전 목록 $old 를 못 지움 — 직접: claude plugin marketplace remove $old"
    fi
  done
  if grep -q "❯ $MARKET\$" <<<"$markets"; then
    echo "  = mod 목록 $MARKET: 이미 등록됨 (이 폴더)"
  elif claude plugin marketplace add "$REPO" >/dev/null 2>&1; then
    echo "  + mod 목록 $MARKET 등록 (이 폴더, 외부 마켓 아님)"
  else
    echo "  ! mod 목록 등록 실패 — 직접: claude plugin marketplace add \"$REPO\""
  fi
  installed="$(claude plugin list 2>/dev/null || true)"
  for mod in "${MODS[@]}"; do
    if grep -q "❯ $mod@$MARKET\$" <<<"$installed"; then
      echo "  = $mod: 이미 설치됨"
    elif claude plugin install "$mod@$MARKET" >/dev/null 2>&1; then
      echo "  + $mod"
    else
      echo "  ! $mod 설치 실패 — 직접: claude plugin install $mod@$MARKET"
    fi
  done
else
  echo "  ! claude 명령이 없어 건너뜀"
fi

# 5. Codex 왼쪽 패널 — codex 를 감싸는 다른 셸 함수(HUD 등)보다 뒤에 와야 해서 ~/.zshrc 맨 끝에 넣는다.
if has codex; then
  echo "Codex 패널"
  ZSHRC="${ZDOTDIR:-$HOME}/.zshrc"
  if grep -qs 'codex-side\.zsh' "$ZSHRC"; then
    echo "  = $ZSHRC: 이미 들어 있음"
  else
    if [ -f "$ZSHRC" ]; then
      cp -p "$ZSHRC" "$ZSHRC.bak-$STAMP"
      echo "    (백업: $(basename "$ZSHRC").bak-$STAMP)"
      [ -z "$(tail -c 1 "$ZSHRC")" ] || echo >> "$ZSHRC"
    fi
    cat >> "$ZSHRC" <<'ZSH'

# Codex 왼쪽에 세션 패널을 연다 (agent-settings). codex 를 감싸는 다른 줄보다 뒤에 둔다.
[[ ! -r "$HOME/.claude/codex-side.zsh" ]] || source "$HOME/.claude/codex-side.zsh"
ZSH
    echo "  + $ZSHRC: 한 줄 추가 — 새로 여는 터미널부터"
  fi
  if grep -qsE '^[[:space:]]*terminal_title[[:space:]]*=.*"thread-id"' "${CODEX_HOME:-$HOME/.codex}/config.toml"; then
    echo "  = Codex 창 제목: 세션 ID 가 들어 있음"
  else
    echo "  ! Codex 창 제목 설정이 필요 — ${CODEX_HOME:-$HOME/.codex}/config.toml 의 [tui] 아래에 직접:"
    echo '      terminal_title = ["spinner", "run-state", "thread-title", "thread-id"]'
  fi
fi

# 6. Codex 의 push 확인 · 금지어 · 메모리 검사 — Codex 에는 mod 가 없어서 훅과 규칙으로 넣는다.
if has codex && has python3; then
  echo "Codex 검사"
  CODEX_DIR="${CODEX_HOME:-$HOME/.codex}"
  add_codex_hook "$CODEX_DIR/hooks.json"
  rules="$CODEX_DIR/rules/agent-settings.rules"           # 링크로 두면 Codex 가 읽지 않아서 복사한다
  if cmp -s "$REPO/claude/codex-guard.rules" "$rules"; then
    echo "  = 규칙: 이미 같음"
  else
    mkdir -p "$CODEX_DIR/rules"
    cp "$REPO/claude/codex-guard.rules" "$rules"
    echo "  + 규칙: git push 전에 묻기 — 새로 켜는 Codex 부터"
  fi
  if security find-generic-password -s agent-settings.blocked-words >/dev/null 2>&1; then
    echo "  = 금지어: 키체인에 있음"
  else
    echo "  ! 금지어가 아직 없음 — 직접: python3 ~/.claude/codex-guard.py words"
  fi
fi

# 7. 없으면 일부 칸만 비는 것들
echo "확인"
missing=0
note() { echo "  ! $1"; missing=1; }
has python3 || note "python3 없음 — 상태표 전체가 동작하지 않습니다"
if ! has gh; then note "gh 없음 — PR 번호·링크만 뜨고 상태(✓ · merged)는 안 붙습니다"
elif ! gh auth status >/dev/null 2>&1; then note "gh 로그인 전 — 'gh auth login' 후 PR 상태가 붙습니다"; fi
has claude || note "claude 명령을 못 찾음 — 오른쪽 세션 제목이 안 뜹니다"
[ "$missing" = 0 ] && echo "  ✓ python3 · gh · claude 모두 있음"
echo "완료. 상태표는 다음 갱신부터, 세션 제목 훅과 mods 는 새로 여는 세션부터 확실히 적용됩니다."
