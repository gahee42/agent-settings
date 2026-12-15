# 상태표 (status line)

<img src="images/statusline.png" alt="세 줄짜리 상태표">

패널이 없을 때 입력창 아래에 세 줄로 나온다.

## 줄마다 보이는 것

- **1줄**: 모델 · 레포 · 브랜치(변경 수), 오른쪽에 **세션 제목**(첫 대화를 작은 모델이 요약)
- **2줄**: 컨텍스트 · 비용 · 경과 시간, 오른쪽에 **이 세션이 만든 아티팩트**와 **올린 PR**
  - 아티팩트 제목이나 PR 번호를 **Cmd+클릭**하면 열린다
  - 아티팩트는 최근 2개(넘으면 `+N`)다. `Artifact` 도구와 claude-artifacts MCP(`publish_files` · `publish_version` · `edit_version` · `create_from_type`)로 게시한 것을 센다.
  - 제목은 발행한 페이지의 `<title>`(MCP 는 그 답에 온 아티팩트 제목), 없으면 파일 이름이다. `Artifact` 도구로 지운 아티팩트는 빠진다. MCP 로 지운 것은 남는다. 폭이 모자라면 PR 을 남기고 아티팩트가 먼저 빠진다
  - `✓` CI 통과 · `✗` 실패 · `⋯` 도는 중 · `draft` · `merged` · `closed`, 3개를 넘으면 `+N`
- **3줄**: 5시간 · 7일 · 모델별 주간 사용량과 초기화 시각, 오른쪽에 **세션 ID 앞 8자리**(다른 세션에 일을 보낼 때. 전체는 `/sid`)
- 오른쪽 칸(제목 · 아티팩트 · PR · 세션 ID)은 끝을 맞춘 알약이고, 앞에 Nerd Font 아이콘이 붙는다

## 끄기 · 고치기

`claude/statusline.py` 맨 위 `user knobs` 에서 바꾼다.

- `TITLE_LINE = -1` — 세션 제목 끄기
- `PR_LINE = -1` — PR 칸 끄기
- `SID_LINE = -1` — 세션 ID 칸 끄기
- `ART_LINE = -1` — 아티팩트 칸 끄기 (`ART_MAX` 개수, `ART_TITLE_MAX` 제목 폭)
- `RIGHT_ICONS = False` — 오른쪽 칸의 아이콘 끄기(`PR` · `sid` 글자로 돌아간다)
- `LINES` — 줄 구성과 순서
- `SAVE_FOR_PANEL = False` — side-panel 에 넘길 값을 파일로 남기지 않기(패널의 모델 · 브랜치 · 컨텍스트 · 사용량 칸이 빈다)

## 어떻게 동작하나

- **세션 제목**: 첫 답변이 끝날 때(`Stop` 훅) `hooks/session-title.py` 가 `claude -p --model haiku` 로 한 번 요약해 `~/.claude/session-titles/` 에 둔다.
- **PR**: Claude Code 가 세션 기록(transcript)에 `gh pr create` · `gh pr edit` 결과를 `gitOperation.pr` 로 남긴다. 새로 붙은 부분만 읽는다.
- 명령에 `gh pr create` 라는 글자만 들어가도 기록이 찍히는 오탐이 있어서, 출력에 PR 주소가 한 줄로 단독 찍힌 것만 믿는다. 상태·CI 는 백그라운드에서 `gh pr view` 로 받아 캐시한다(열린 PR 60초, 머지·종료 1시간).
- **사용량**: 5h·7d 는 Claude Code 가 넘겨주는 값, 모델별 주간 한도는 `statusline-usage.py` 가 5분마다 백그라운드로 받는다.

[README 로 돌아가기](../README.md)
