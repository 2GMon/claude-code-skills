#!/usr/bin/env bash
# tmux の窓の中で会話の相手を対話モードで動かし、終わったら status に残す。
# status は `state<TAB>詳細` の 1 行: running / exited
set -uo pipefail
dir="$1"
PLUGIN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$PLUGIN/config.sh"
# shellcheck source=/dev/null
source "$PLUGIN/agents.sh"

set_status() { printf '%s\t%s\n' "$1" "$2" > "$dir/status.tmp" && mv "$dir/status.tmp" "$dir/status"; }

set_status running "$(date -Is) pid=$$"
# cwd をセッションのディレクトリにし、書ける範囲をそこだけにする。相手に repo の本体を書き換えさせない
cd "$dir"
agent_exec "$(cat "$dir/agent")" "$dir" "$(cat "$dir/prompt.txt")"
set_status exited "$(date -Is) rc=$?"
