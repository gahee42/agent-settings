# Codex 왼쪽 패널

Codex CLI 에는 mod 가 없다. 그래서 셸 함수가 `codex` 를 감싸서, Codex 를 켜기 전에 왼쪽에 같은 세션 패널을 열고 Codex 가 끝나면 닫는다. Ghostty 에서만 된다.

패널에 나오는 것: 세션 제목, 세션 ID(누르면 복사), 모델 · effort · 브랜치 · 컨텍스트 · 토큰(`in` · `out`) · 시간, 이 세션이 만든 PR, 쓴 스킬, 하위 에이전트, Codex 사용량(주간 한도 등), 그리고 Claude Code 와 같은 세션 격자. 맨 위 줄은 Claude 계정 대신 `Codex` 다.

## 설정

1. `./install.sh` 가 `~/.zshrc` 맨 끝에 한 줄을 넣는다. `codex` 를 감싸는 다른 셸 함수(HUD 등)가 있으면 그보다 뒤에 있어야 한다.
2. `~/.codex/config.toml` 에 직접 넣는다. 패널이 열리는 실행은 같은 항목에 모델 이름을 더해 `-c` 로 넘기지만, 패널 없이 켠 Codex 창이 세션 격자에 나오려면 이 줄이 있어야 한다.

   ```toml
   [tui]
   terminal_title = ["spinner", "run-state", "thread-title", "thread-id"]
   ```

3. 새 터미널을 연다.

## 끄기

`.zshrc` 에 `export CODEX_SIDE=0`. 한 번만 끄려면 `CODEX_SIDE=0 codex`.

## 숨기는 것

패널이 열리면 `codex-hud`(Codex 아래에 모델 · 컨텍스트 · 한도를 따로 그리는 도구)는 그리지 않는다. 대부분 패널에 있는 값이라서다. 계획 진행(`계획 2/5`)과 지금 도는 도구 이름은 HUD 에만 있어서 같이 빠진다. HUD 의 자체 스위치 `CODEX_HUD_DISABLE=1` 을 그 실행에만 넘긴다.

Codex 가 입력 칸 아래에 직접 쓰는 상태 줄(`config.toml` 의 `status_line`: 모델 · 브랜치 · `Context N% left` · in/out · 한도)도 패널이 열리면 숨긴다. 같은 값이 패널에 있다. 그 실행에만 `-c` 로 넘기는 값이라 `config.toml` 은 바뀌지 않는다. 그 아래 단축키 안내(`← for agents · ? for shortcuts`)는 Codex 에 끄는 설정이 없어서 남는다.

패널이 열리지 않은 실행(tmux, 다른 터미널, `CODEX_SIDE=0`)에서는 둘 다 그대로 나온다.

## 알아 둘 것

- `codex` · `codex resume` · `codex fork` 처럼 대화를 여는 실행에서만 열린다. `codex exec` · `codex login` · `--help` 등은 그대로 돈다. 화면이 터미널이 아니거나 tmux 안이면 열지 않는다.
- 패널이 자리를 잡은 뒤 Codex 를 켜서, 시작이 1.3초쯤 늦어진다.
- 터미널이 110칸보다 좁으면 접힌 띠로 연다.
- 켜진 뒤에는 HUD 와 상태 줄을 저절로 다시 그릴 수 없다. 패널을 손으로 닫으면 Codex 를 다시 켤 때 돌아온다.
- 패널이 열린 Codex 안에서 `/statusline` 을 저장하지 않는다. 숨기려고 넘긴 목록이 고른 상태로 나와서, 저장하면 `config.toml` 의 원래 `status_line` 목록이 바뀐다. `/title` 도 같다.
- Codex 안에는 `/side` 가 없다. 손으로 닫은 패널은 Codex 를 다시 켜야 열린다. 자리가 좁으면 닫지 말고 `‹ 접기` 를 누른다.
- Codex 는 첫 메시지부터 기록을 남긴다. 그 전에는 모델과 effort 를 창 제목에서, 한도를 다른 세션의 기록에서 읽고, 컨텍스트와 토큰은 0 으로 보인다.
- 모델과 effort 는 창 제목이 먼저다. `/model` 로 바꾸면 바로 따라간다.
- Codex 안에서 `/new` · `/resume` 으로 세션을 바꾸면 패널도 따라간다.
- 컨텍스트 % 는 Codex 의 `Context N% left` 와 더해 100 이 된다.
- 사용량은 모든 Codex 세션의 기록 중 가장 최근 값이다. 10초마다 다시 본다. Codex 가 기록에 남기지 않은 값은 알 수 없어서, Codex 아래 줄의 숫자와 잠깐 다를 수 있다.
- 비용 · 아티팩트 · 백그라운드 셸 칸은 없다. Codex 기록에 없거나 확실하지 않다.
- PR 은 `gh pr create` 와 GitHub 연결 도구로 만든 것만 센다. 스킬은 이름으로 부른 것과 `SKILL.md` 를 읽은 것을 한 턴에 한 번 센다.
- Codex 기록의 모양은 공식으로 보장된 것이 아니다. Codex 0.177.4 에서 확인했다. 버전이 올라 모양이 바뀌면 일부 칸이 빈다.
- 패널은 Ghostty 의 `tty` 속성으로 자기 창을 찾는다. 1.4.0 에서 확인했다. 이 속성이 없는 버전이면 패널 없이 Codex 만 켜진다.

## push 확인 · 금지어 · 메모리

Claude Code 의 `push-guard` · `mem-band` 가 하는 일을 Codex 의 훅과 규칙으로 한다. 패널과 달리 Ghostty 가 아니어도 된다.

| 때 | Codex 가 하는 일 |
|---|---|
| `git push` · `gh repo create` | 실행 전에 확인창을 띄운다. 예전에 "항상 허용"을 골랐어도 묻는다 |
| 공개 레포로 가는 커밋에 금지어가 있다 | push 를 막고 파일 이름과 말을 알려 준다 |
| `git push` 를 다른 명령과 묶었다(`git commit … && git push`, `git -C … push`) | 막고, 따로 실행하라고 알려 준다. 묶여 있으면 올라갈 커밋을 검사할 수 없다 |
| 메모리 여유가 25% 밑이다 | 왼쪽 패널 맨 윗줄에 `메모리 여유 N%` 가 나온다. 12% 밑이면 빨강 |
| 메모리 여유가 12% 밑인데 무거운 명령(브라우저 테스트 · docker build 등)을 돌린다 | 막고, 사람에게 물어보라고 알려 준다. 실행하라고 하면 Codex 가 `MEM_BAND_OK=1` 을 붙여 다시 돌린다 |

### 켜기

1. `./install.sh` 가 훅(`~/.codex/hooks.json`)과 규칙(`~/.codex/rules/agent-settings.rules`)을 넣는다.
2. Codex 에서 `/hooks` 를 열어 `codex-guard.py` 훅을 신뢰한다. 노트북마다 한 번이다. 하기 전에는 금지어와 메모리를 검사하지 않는다.
3. 금지어를 넣는다. 입력한 글은 화면에 보이지 않고 macOS 키체인에만 들어간다.

   ```bash
   python3 ~/.claude/codex-guard.py words
   ```

금지어 목록은 Claude Code 의 `blockedWords` 와 따로 저장된다. 한쪽을 바꾸면 다른 쪽도 바꾼다.

### 바꾸기 · 끄기

- 무거운 명령과 기준 %는 `codex-guard.py` 의 `HEAVY` · `ASK_BELOW`, 패널에 알리는 기준은 `side.py` 의 `MEMORY_WARN`(0 이면 끔) · `MEMORY_LOW`.
- `gh` 로 공개 여부를 못 보는 레포도 공개로 보려면 `codex-guard.py` 의 `PUBLIC_REPOS` 에 적는다.
- push 확인 끄기: `~/.codex/rules/agent-settings.rules` 를 지운다. `install.sh` 를 다시 돌리면 또 생긴다.
- 금지어 · 메모리 검사 끄기: Codex 의 `/hooks` 에서 `codex-guard.py` 훅을 끈다.

### 한계

- Claude Code 는 방금 push 를 요청했으면 묻지 않지만, Codex 는 늘 묻는다. Codex 규칙은 앞의 대화를 보지 않는다.
- `codex exec` 처럼 답할 사람이 없는 실행에서는 push 가 거절된다.
- 규칙 파일은 링크가 아니라 복사본이다. Codex 가 링크를 읽지 않는다. `codex-guard.rules` 를 고치면 `install.sh` 를 다시 돌린다.
- 셸 명령만 검사한다. GitHub 연결 도구로 파일을 올리는 것은 보지 못한다.
- Codex 0.177.4 에서 확인했다.

## 세션 격자에 나오게 하기

- **Codex 세션**도 같은 격자에 나온다. 캐릭터 오른쪽 아래의 작은 아이콘으로 Claude Code 세션과 구별한다. 누르면 그 창으로 간다.
- Codex 가 창 제목에 쓰는 글로 알아보므로 [설정](#설정)의 `terminal_title` 줄이 있어야 한다. `install.sh` 는 이 줄을 넣지 않고 알려만 준다.

| Codex 창 제목 | 표시 |
|---|---|
| `Ready \| 제목 \| 세션 ID` | `💤` |
| `⠸ Working \| 제목 \| 세션 ID` (`Thinking` · `Waiting` · `Starting` 도) | `💦` · 주황 `━━` |
| `[ ! ] Action Required \| 제목 \| 세션 ID` | `❗` · 빨강 `❗확인` |

- `thread-id` 는 격자에는 없어도 된다. Codex 왼쪽 패널이 자기 세션을 찾는 데 쓴다.
- `spinner` 를 빼면 허락을 기다릴 때도 제목이 `Working` 이라 `❗` 가 나오지 않는다.
- 이미 열린 Codex 세션은 다시 켠 뒤부터 나온다. 첫 메시지를 보내기 전에는 제목이 `새 세션` 이다.
- Codex 를 감싸서 화면을 대신 그리는 도구(HUD 등)를 쓰면, 그 도구가 창 제목(OSC 0 · 2)을 터미널로 넘겨야 나온다.
- Codex 제목은 무엇을 기다리는지 알려 주지 않아서 `？` 는 나오지 않는다. 턴이 끝난 뒤 도는 백그라운드 작업도 알 수 없어 `💤` 로 보인다.
- 아이콘은 이 노트북에 깔린 `Claude.app` 과 `ChatGPT.app`(Codex 아이콘이 들어 있다)에서 읽어 `~/.claude/side/icon-*.png` 에 작게 저장해 쓴다. 로고는 각 회사의 것이라 로고 파일은 이 레포에 넣지 않는다.
- 쓰는 파일은 `side.py` 의 `APP_ICONS` 에서 바꾸고, `()` 로 두면 아이콘을 그리지 않는다.
- 앱이 없어 Codex 아이콘을 못 그리면 짧은 제목이 청록색이고 긴 제목이 `Codex · ` 로 시작한다. 접힌 띠는 좁아서 늘 청록색으로만 구별한다.
- 색은 `side.py` 의 `CODEX_FG`(일하거나 기다릴 때, 마쳤을 때), 첫 메시지 전 제목은 `CODEX_UNNAMED`.

## 파일

| 파일 | 하는 일 |
|---|---|
| `claude/codex-side.zsh` | `codex` 를 감싸는 셸 함수 |
| `claude/codex-side.py` | Ghostty 창을 왼쪽으로 나눠 패널을 열고 닫는다 |
| `claude/codex_log.py` | Codex 가 남기는 세션 기록(`~/.codex/sessions`)에서 패널에 그릴 값을 읽는다 |
| `claude/side.py` | 패널을 그린다(Claude Code 와 같은 파일) |
| `claude/codex-guard.py` | 금지어가 든 push 와, 메모리가 모자랄 때의 무거운 명령을 막는 훅 |
| `claude/codex-guard.rules` | `git push` 전에 묻게 하는 Codex 규칙 |

[README 로 돌아가기](../README.md)
