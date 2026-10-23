#!/usr/bin/env bash
# 相手の窓を閉じ、セッションの結果を result に残す。終わる条件を満たしたとき (post.sh / wait.sh が呼ぶ) と、
# 途中でやめるときに使う。result がもうあれば書き換えない。
#   close.sh SESSION_DIR REASON     (REASON: agreed / max-rounds / aborted など)
set -uo pipefail
dir="${1%/}" reason="${2:?REASON が要る}"
window="$(cat "$dir/tmux_window" 2>/dev/null)"
[[ -n "$window" ]] && "$(dirname "$0")/tmux.sh" "$dir" kill-window -t "$window" 2>/dev/null
# kill-window で run.sh も止まり status を書けないことがあるので、ここで確定させる
[[ "$(cut -f1 "$dir/status" 2>/dev/null)" == running ]] && printf 'exited\t%s closed\n' "$(date -Is)" > "$dir/status"
[[ -f "$dir/result" ]] || printf '%s\t%s\n' "$reason" "$(date -Is)" > "$dir/result"
cat "$dir/result"
