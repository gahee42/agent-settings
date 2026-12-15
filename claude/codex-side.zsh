# side.py's panel left of Codex. Sourced from ~/.zshrc after anything else that defines `codex` (install.sh adds
# the line at its end): that function, or the codex command itself, still runs Codex; this opens the panel before
# it and closes the panel after it. CODEX_SIDE=0 turns the panel off.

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
    _codex_side_run "$@"
  } always {
    [[ -z $key ]] || python3 "$HOME/.claude/codex-side.py" close "$key" 2>/dev/null
  }
}
