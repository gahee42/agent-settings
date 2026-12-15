# mods

Claude Code 안에서 도는 작은 플러그인. `install.sh` 가 이 폴더를 mod 목록 `my-mods` 로 등록하고 설치한다.

설치본이 이 폴더를 직접 읽으므로 이후엔 `git pull` 뒤 Claude Code 에서 `/reload-plugins` 만 하면 반영된다.

| mod | 하는 일 |
|---|---|
| `push-guard` | `git push` · `gh repo create --push` 전에 확인을 받는다. 방금 직접 보낸 메시지에 push · 푸시 · 올려 같은 말이 있으면 묻지 않는다. 공개 레포로 가는 push 는 올라갈 커밋(추가된 줄과 커밋 메시지)에서 막아 둔 말을 찾아, 있으면 파일 이름과 함께 막는다 |
| `mem-band` | 15초마다 macOS 메모리 여유를 읽는다. 25% 밑이면 입력창 위에 한 줄, 12% 밑이면 토스트를 한 번 띄우고 무거운 명령(브라우저 테스트 · docker build 등)은 실행 전에 묻는다 |
| `session-id` | `sid 앞8자리` 를 보여 주고(터미널은 상태표 셋째 줄 오른쪽, 데스크톱 앱은 입력창 오른쪽), `/sid` 로 전체 세션 ID 를 복사한다. 다른 세션에 "세션 `<ID>` 에 …라고 전해 줘" 처럼 붙여 넣으면 그 세션으로 메시지가 간다 |
| `side-panel` | 왼쪽 세션 패널. [side-panel.md](side-panel.md) 에 따로 적었다 |

Codex 에서 `push-guard` · `mem-band` 가 하는 일은 [codex.md](codex.md#push-확인--금지어--메모리) 에 따로 적었다.

## 설정

Claude Code 의 `/plugin` 메뉴에서 바꾸고, 터미널에서는 `claude plugin configure push-guard@my-mods` 로 현재 값을 본다. 값은 기기마다 따로 저장된다.

- `blockedWords` — 공개 레포에 올리면 안 되는 말(쉼표 구분). **레포에는 적지 않는다.** 이 기기의 보안 저장소에만 들어가고, 비어 있으면 검사하지 않는다.
- `publicRepos` — `gh` 로 공개 여부를 못 볼 때도 공개로 볼 레포(`owner/repo`, 쉼표 구분).
- `askOnPush` · `trustPrompt` — push 전 확인, 요청 직후에는 묻지 않기.
- mem-band 는 `warnAt` · `askBelow` · `heavyCommands`(정규식).

## 끄기

`claude plugin disable push-guard@my-mods`

## 알아 둘 것

- push-guard 는 사람이 직접 보낸 메시지(터미널 입력, 폰의 Remote Control)만 요청으로 본다. `claude -p`, 예약 작업, 다른 세션이 시작한 턴에서는 요청 없는 push 를 막는다.
- 공개 여부는 `gh repo view` 로 본다. `gh` 가 없거나 볼 수 없는 레포(회사 org 등)는 공개로 보지 않는다. 필요하면 `publicRepos` 에 적는다.
- 금지어를 적어 두었으면, 공개 레포로 가는 push 는 커밋과 따로 실행해야 한다. `git commit … && git push` 처럼 묶으면 새 커밋을 검사할 수 없어서 돌려보낸다. Claude 가 나눠서 다시 실행한다.
- 금지어 검사는 현재 브랜치(HEAD)가 upstream 보다 앞선 커밋만 읽는다. 다른 브랜치를 이름으로 push 하면 그 브랜치는 읽지 않는다.
- session-id 의 입력창 오른쪽 칸은 데스크톱 앱 Code 탭에서만 쓴다. 터미널에서 그 칸을 쓰면 입력창과 상태표가 그만큼 화면 높이 내내 좁아져 빈 칸이 남고 상태표 오른쪽 알약이 `…` 로 잘려서, 터미널에서는 상태표(`statusline.py` 의 `SID_LINE`)가 대신 보여 준다.
- `/sid` 는 어디서나 된다. 받는 세션이 권한 모드가 다르면 메시지를 바로 읽지 않고 그쪽 사람의 승인을 기다린다.
- mod API 는 아직 early access 라 Claude Code 버전마다 바뀔 수 있다. 기기끼리 버전을 맞춘다. 테스트는 `claude plugin test mods/push-guard`.

## mod 목록이 왜 필요한가

mod 목록은 Claude Code 용어로 마켓플레이스다. 외부 장터가 아니라 "어떤 mod 가 어느 폴더에 있는지" 적은 파일(`.claude-plugin/marketplace.json`) 하나다. Claude Code 는 계속 켜 둘 플러그인을 이런 목록을 거쳐서만 설치하므로 필요하다. 그래서 mod 이름이 `push-guard@my-mods` 처럼 `mod@목록` 꼴이 된다.

[README 로 돌아가기](../README.md)
