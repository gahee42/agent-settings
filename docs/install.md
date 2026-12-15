# 설치

```bash
git clone https://github.com/gahee42/agent-settings.git ~/lucy/agent-settings
~/lucy/agent-settings/install.sh
```

예전 레포 이름은 `claude-setting` 이다. 옛 주소는 GitHub 가 새 주소로 넘겨 준다. 이미 `~/lucy/claude-setting` 에 받은 노트북은 폴더 이름을 바꾸지 않아도 된다. 폴더를 옮기면 `~/.claude` 의 링크와 mod 등록 경로가 끊긴다.

## `install.sh` 가 하는 일

여러 번 실행해도 결과가 같다.

| 상황 | 처리 |
|---|---|
| `~/.claude` 에 같은 파일이 없다 | 이 레포 파일로 심링크를 건다 |
| 이미 이 레포로 연결돼 있다 | 건너뛴다 |
| 내용이 같은 파일이 있다 | 백업 없이 링크로 바꾼다 |
| 내용이 다른 파일이 있다 | `파일.bak-날짜시각` 으로 백업한 뒤 링크로 바꾼다 |
| `settings.json` 에 다른 상태표가 있다 | 백업한 뒤 `statusLine` 만 교체 |
| 세션 제목 훅이 이미 있다 | 중복으로 넣지 않는다. 다른 훅·설정은 건드리지 않는다 |
| `settings.json` 이 깨져 있다 | 아무것도 바꾸지 않고 멈춘다 |
| mods 가 등록·설치돼 있지 않다 | 이 폴더를 mod 목록 `my-mods` 로 등록하고 `push-guard` · `mem-band` · `session-id` · `side-panel` 을 설치한다. 이미 있으면 건너뛴다 |
| `codex` 가 있고 `~/.zshrc` 에 패널 줄이 없다 | `.zshrc` 를 백업하고 맨 끝에 Codex 왼쪽 패널을 켜는 줄을 넣는다. Codex 설정(`config.toml`)은 고치지 않고 필요한 줄만 알려 준다 |
| `codex` 가 있다 | 백업한 뒤 `~/.codex/hooks.json` 끝에 push · 메모리 검사 훅을 더하고, push 전에 묻는 규칙을 `~/.codex/rules` 에 복사한다. 있던 훅과 규칙은 건드리지 않는다. 훅은 Codex 에서 `/hooks` 로 한 번 신뢰해야 돈다 |
| mod 목록이 예전 이름 `claude-setting` 으로 등록돼 있다 | 예전 등록을 지우고 `my-mods` 로 다시 단다 |
| `python3` · `gh` · `claude` 가 없다 | 설치는 진행하고 무엇이 빠졌는지 알려 준다 |

심링크라서 이후엔 `git pull` 만 하면 바로 반영된다. 반대로 이 폴더를 지우거나 옮기면 상태표가 사라지니, 옮긴 뒤엔 `install.sh` 를 다시 실행한다.

## 필요한 것

| 없으면 | 결과 |
|---|---|
| `python3` | 상태표 전체가 안 뜬다 |
| `gh` + `gh auth login` | PR 번호·링크만 뜨고 상태(`✓` · `merged`)는 안 붙는다 |
| `claude` 로그인 | 세션 제목, 모델별 주간 사용량이 안 뜬다 (토큰은 macOS 키체인에서 읽는다) |
| Nerd Font (예: MesloLGS NF) | 칩 양 끝의 둥근 모양이 네모로 깨진다 |
| OSC 8 링크를 지원하는 터미널 (Ghostty · iTerm2 · Kitty · WezTerm) | PR 번호를 눌러도 안 열린다 |

## 레포에 없는 것

`~/.claude/settings.json` 은 통째로 올리지 않는다 — 기기·회사마다 다른 설정(권한, auto mode 환경 설명, 다른 훅)이 섞여 있다. `install.sh` 가 필요한 두 항목(`statusLine`, 세션 제목 `Stop` 훅)만 넣는다. 대화 기록(`projects/`, `history.jsonl`)과 캐시도 올리지 않는다.

[README 로 돌아가기](../README.md)
