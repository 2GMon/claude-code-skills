#!/usr/bin/env bash
# 相手の tmux 窓へ、人間が打ち込んだのと同じ形で 1 件の入力を送り、送信されたことを確かめる。
#   send.sh SESSION_DIR TEXT
# 終了コード: 0 送信した。1 入力欄に文が残ったまま (送信を確かめられない)。それ以外 窓が無いなど
#
# codex は長い文を少しずつ取り込み、取り込みの途中に来た Enter は捨てる。
# そのため文の末尾が画面に出るまで待ってから Enter を送り、入力欄が空くまで送り直す。
set -euo pipefail
dir="$1" text="$2"
PLUGIN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$PLUGIN/agents.sh"
agent_vars "$(cat "$dir/agent")"
window="$(cat "$dir/tmux_window")"
tm() { "$PLUGIN/bin/tmux.sh" "$dir" "$@"; }

# 画面は入力欄の幅で折り返され、折り返しの位置に字下げが入るので、空白と改行を除いて比べる
squash() { tr -d '\n' | sed 's/[[:space:] ]//g'; }
flat="$(printf '%s' "$text" | squash)"
head="${flat:0:12}"
tail="${flat: -12}"

# 送った後は、入力欄の最後の行に文の先頭が残っていない
pending() {
  tm capture-pane -p -t "$window" | grep -E "$AGENT_INPUT_RE" | tail -1 | squash | grep -qF -- "$head"
}

tm send-keys -t "$window" -l "$text"

for _ in $(seq 1 120); do
  tm capture-pane -p -t "$window" | squash | grep -qF -- "$tail" && break
  sleep 0.5
done
sleep 0.5

for _ in $(seq 1 6); do
  tm send-keys -t "$window" Enter
  sleep 1.5
  pending || exit 0
done
echo "送信を確かめられない (入力欄に文が残っている): $window" >&2
exit 1
