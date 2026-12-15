# agent-settings

**Claude Code 와 Codex 를 여러 개 띄워 놓고 일할 때 쓰는 개인 설정. 어느 세션이 일하는 중이고 어느 세션이 나를 기다리는지 한 화면에서 본다.**

<img src="docs/images/sessions.gif" width="720" alt="세션마다 캐릭터가 하나씩 있고, 일하는 중 · 허락 기다림 · 선택 기다림 · 끝남이 표시된다">

세션마다 캐릭터가 하나씩 붙는다. 캐릭터를 누르면 그 세션이 있는 창으로 간다. 캐릭터 옆의 작은 아이콘으로 Claude Code 와 Codex 를 구별한다.

## 무엇이 달라지나

| 전 | 후 |
|---|---|
| 세션이 끝났는지 보려고 창을 하나씩 열어 본다 | Ghostty 에 열린 모든 세션과 상태가 패널 하나에 보인다 |
| 허락을 기다리며 멈춘 세션을 늦게 발견한다 | `❗확인` 이 뜬다. 누르면 그 창으로 간다 |
| 이 세션이 만든 PR 을 GitHub 에서 다시 찾는다 | PR 번호와 CI 결과가 패널에 있다. 누르면 열린다 |
| 사용 한도에 걸리고 나서야 안다 | 5시간 · 7일 · 모델별 사용량이 늘 보인다 |
| 공개 레포에 올리면 안 되는 말이 섞여 올라간다 | 막을 말을 적어 두면 push 전에 찾아서 막는다 |
| 메모리가 모자란데 무거운 테스트를 돌린다 | 메모리가 모자라면 알려 주고, 무거운 명령은 실행 전에 묻는다 |

## 왼쪽 패널

Ghostty 에서 `claude` 나 `codex` 를 켜면 왼쪽에 저절로 열린다.

<img src="docs/images/panel.png" width="620" alt="왼쪽은 Claude Code 옆 패널, 오른쪽은 Codex 옆 패널">

| 칸 | 보이는 것 | 누르면 |
|---|---|---|
| 맨 위 | 세션 제목과 ID, 모델, 브랜치, 컨텍스트, 비용(Codex 는 토큰), 시간 | ID 를 복사한다 |
| 아티팩트 · PR | 이 세션이 만든 것. PR 은 CI 결과와 merge 여부도 | 브라우저로 연다 |
| 스킬 · 에이전트 · 백그라운드 | 쓴 스킬, 지금 도는 에이전트와 셸 | |
| 사용량 | 한도별로 쓴 %와 초기화 시각(하루 넘게 남았으면 남은 시간) | |
| 세션 | 열려 있는 모든 세션. 레포별로 묶인다 | 그 창으로 간다 |

더 보기: [왼쪽 패널](docs/side-panel.md) · [Codex 에서 쓰기](docs/codex.md)

## 상태표

Ghostty 가 아닌 터미널이거나 패널을 닫았을 때는 같은 값이 입력창 아래 세 줄로 나온다(Claude Code 만).

<img src="docs/images/statusline.png" width="888" alt="모델, 브랜치, 컨텍스트, 비용, PR, 사용량이 세 줄로 나온다">

더 보기: [상태표](docs/statusline.md)

## 같이 들어 있는 mods

Claude Code 안에서 도는 작은 플러그인이다. Codex 에는 mod 가 없어서 같은 일을 훅과 규칙으로 한다.

| mod | 하는 일 | Codex 에서는 |
|---|---|---|
| `side-panel` | 위의 왼쪽 패널 | 같다 |
| `push-guard` | `git push` 전에 확인을 받는다. 공개 레포면 막아 둔 말이 있는지 찾아 막는다 | 같다 |
| `mem-band` | 메모리 여유가 25% 밑이면 알리고, 12% 밑이면 무거운 명령을 실행하기 전에 묻는다 | 같다. 알림은 왼쪽 패널 맨 윗줄에 나온다 |
| `session-id` | `/sid` 로 세션 ID 를 복사한다. 다른 세션에 일을 보낼 때 쓴다 | 왼쪽 패널의 ID 를 누른다 |

더 보기: [mods](docs/mods.md) · [Codex 의 push · 메모리 검사](docs/codex.md#push-확인--금지어--메모리)

## 설치

```bash
git clone https://github.com/gahee42/agent-settings.git ~/lucy/agent-settings
~/lucy/agent-settings/install.sh
```

여러 번 실행해도 결과가 같다. 내용이 다른 파일과 설정은 백업한 뒤 바꾼다. 업데이트는 `git pull` 이고, mods 는 그 뒤 Claude Code 에서 `/reload-plugins` 를 해야 바뀐다.

| 필요한 것 | 없으면 |
|---|---|
| macOS 와 [Ghostty](https://ghostty.org) | 패널이 저절로 열리지 않는다. 상태표는 나온다 |
| `python3` | 상태표와 패널이 안 뜬다 |
| `gh` 로그인 | PR 번호만 나오고 CI 결과는 안 나온다 |
| Nerd Font | 아이콘과 둥근 모양이 깨진다 |

Codex 는 설정 한 줄과 훅 신뢰(`/hooks`)가 더 필요하다: [Codex 에서 쓰기](docs/codex.md#설정)

## 끄기

| 무엇 | 방법 |
|---|---|
| 패널 열고 닫기 (Claude Code) | `/side` |
| 패널이 저절로 열리는 것 | `/plugin` 에서 side-panel 의 `autoOpen` |
| Codex 패널 | `.zshrc` 에 `export CODEX_SIDE=0` |
| mod 하나 | `claude plugin disable push-guard@my-mods` |

## 문서

| 문서 | 내용 |
|---|---|
| [왼쪽 패널](docs/side-panel.md) | 상태를 아는 방법, 격자, 캐릭터, 접기, 설정값 |
| [Codex 에서 쓰기](docs/codex.md) | 설정, 숨기는 것, 알아 둘 것 |
| [상태표](docs/statusline.md) | 줄마다 보이는 것, 끄기 |
| [mods](docs/mods.md) | mod 별 설정과 한계 |
| [설치](docs/install.md) | `install.sh` 가 바꾸는 것, 레포에 없는 것 |

캐릭터 그림의 출처와 권리는 [assets/chiikawa](claude/assets/chiikawa/README.md) 에 적었다. 앱 아이콘은 각 회사의 것이다. 이 페이지의 그림은 예시 세션을 실제 그리기 코드로 그린 것이다(`python3 docs/pictures.py`).
