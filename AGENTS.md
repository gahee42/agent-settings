# agent-settings 작업 규칙 (Codex)

작업 규칙은 [CLAUDE.md](CLAUDE.md) 에 있다. Codex 는 그 파일을 저절로 읽지 않으니, 파일을 고치기 전에 열어서 읽고 그대로 따른다. 공개 레포라 올리면 안 되는 것도 거기에 있다.

- **README 확인**: 기능 코드를 바꾸면 올리기 전에 `README.md` 를 열어 이번 변경과 맞는지 본다. 맞지 않으면 고치고, 고칠 것이 없으면 커밋 메시지에 `README: 그대로 — <이유>` 를 적는다. 자세한 기준은 `CLAUDE.md` 의 "README 확인".
- `git push` 와 `gh pr create` 때 `.codex/hooks.json` 의 훅이 이것을 검사한다. 훅은 노트북마다 Codex 에서 `/hooks` 로 한 번 신뢰해야 돈다. 훅이 돌지 않으면 올리기 전에 `python3 docs/check.py` 를 직접 돌린다.
- **merge 는 Codex 가 하지 않는다.** Lucy 가 그 대화에서 merge 하라고 했을 때만 한다. `CLAUDE.md` 의 "묻지 않고 merge" 는 Claude Code 에만 해당한다.
