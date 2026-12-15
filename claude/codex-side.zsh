# side.py's panel left of Codex. Sourced from ~/.zshrc after anything else that defines `codex` (install.sh adds
# the line at its end): that function, or the codex command itself, still runs Codex; this opens the panel before
# it and closes the panel after it. CODEX_SIDE=0 turns the panel off.
# What the panel shows is not drawn twice: beside it Codex runs without codex-hud's lines (CODEX_HUD_DISABLE=1, that
# tool's own switch) and without its own status line. "raw-output" is the item that shows only in raw output mode: an
# empty list would bring back Codex's "N% context left". The window title tells the panel the session and its model.
# These hold for that run only, and the same options given to codex by hand win. No panel, no change.

if [[ ${functions[codex]-} != *_codex_side_run* ]]; then      # sourced again: ours is already around it
  if (( $+functions[codex] )); then
    functions[_codex_side_run]=$functions[codex]
  else
    _codex_side_run() { command codex "$@" }
  fi
fi

function codex {
  local key=
  if [[ ${CODEX_SIDE-1} != 0 && $TERM_PROGRAM == ghostty && -z ${TMUX-} && -t 0 && -t 1 ]]; then
    key=$(python3 "$HOME/.claude/codex-side.py" open $$ "$@" 2>/dev/null)
  fi
  {
    if [[ -n $key ]]; then
      CODEX_HUD_DISABLE=1 _codex_side_run -c 'tui.status_line=["raw-output"]' \
        -c 'tui.terminal_title=["spinner","run-state","thread-title","thread-id","model","reasoning"]' "$@"
    else
      _codex_side_run "$@"
    fi
  } always {
    [[ -z $key ]] || python3 "$HOME/.claude/codex-side.py" close "$key" 2>/dev/null
  }
}
