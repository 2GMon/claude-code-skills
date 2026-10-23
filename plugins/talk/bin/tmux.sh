#!/usr/bin/env bash
# 相手の窓を作った tmux server に、socket を明示 (-S) して tmux のコマンドを送る。
#   tmux.sh SESSION_DIR TMUX_ARGS...
# TMUX_TMPDIR に server を選ばせると、場所が無いとき黙って別の server に繋ぎ、人間の窓を操作しかねない。
set -euo pipefail
dir="$1"; shift
exec tmux -S "$(cat "$dir/tmux_socket")" "$@"
