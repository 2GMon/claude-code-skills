#!/usr/bin/env bash
# 相手の返答を待つ。Bash ツールの run_in_background で起動し、出来事が起きたら 1 行出して終了する
# (終了すると claude のセッションが呼び戻される)。
#
#   wait.sh SESSION_DIR [TIMEOUT_SEC]     (既定 7200 秒)
#
# 出力 (タブ区切り 1 行):
#   reply        返答のファイル   stance=agree|continue   往復の数/上限
#   ended        agreed|max-rounds   最後の発言のファイル     (相手の返答で終わる条件を満たした。窓は閉じた)
#   exited       理由                 返答を書かずに相手が終わった。理由が safeguard なら応答が安全チェックで止められた
#   stalled      N分                  相手の画面が STALL_SEC 以上変わっていない
#   broken       理由                 発言の並びか stance の行が壊れている
#   not-partner  judge.sh の出力      相手の番でない (claude が post.sh を呼んでいない)
#   tick                              時間切れ
#   superseded                        同じセッションに新しい wait.sh が起動された。これを受けたら起動し直さない
set -uo pipefail
PLUGIN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN="$PLUGIN/bin"
# shellcheck source=/dev/null
source "$PLUGIN/config.sh"
# shellcheck source=/dev/null
source "$PLUGIN/agents.sh"
dir="$(cd "${1:?SESSION_DIR が要る}" && pwd)"
timeout="${2:-7200}"
agent="$(cat "$dir/agent")"
agent_vars "$agent"
shopt -s nullglob

# 1 セッションに 1 本だけ。/clear の前に起動したものが残っていても、同じ返答を 2 回受け取らないため
pidfile="$dir/wait.pid"
if old="$(cat "$pidfile" 2>/dev/null)" && [[ "$old" != $$ ]] && kill -0 "$old" 2>/dev/null \
  && grep -q 'wait\.sh' "/proc/$old/cmdline" 2>/dev/null; then
  kill -TERM "$old"
fi
echo $$ > "$pidfile"
trap 'echo superseded; exit 0' TERM

window="$(cat "$dir/tmux_window" 2>/dev/null)"
pane() { "$BIN/tmux.sh" "$dir" capture-pane -p "$@" -t "$window" 2>/dev/null; }

pane_idle_sec() {
  local hash now seen_hash="" seen_at=0
  hash="$(pane | md5sum | cut -d' ' -f1)"
  now=$(date +%s)
  [[ -f "$dir/.pane-seen" ]] && read -r seen_hash seen_at < "$dir/.pane-seen"
  if [[ "$hash" != "$seen_hash" ]]; then
    echo "$hash $now" > "$dir/.pane-seen"
    echo 0
  else
    echo $(( now - seen_at ))
  fi
}

start=$(date +%s)
while :; do
  now=$(date +%s)
  # 書きかけのファイルを読まないよう、どの発言も 5 秒以上更新が止まってから判定する
  fresh=""
  for f in "$dir"/[0-9][0-9][0-9]-*.md; do
    (( now - $(stat -c %Y "$f") < 5 )) && fresh=1
  done
  if [[ -z "$fresh" ]]; then
    if ! j="$("$BIN/judge.sh" "$dir" 2>&1)"; then
      printf 'broken\t%s\n' "$j"; exit 0
    fi
    IFS=$'\t' read -r kind a b trips <<< "$j"
    if [[ "$kind" == ended ]]; then
      msgs=("$dir"/[0-9][0-9][0-9]-*.md)
      last="${msgs[-1]}"
      "$BIN/close.sh" "$dir" "$a" > /dev/null
      printf 'ended\t%s\t%s\n' "$a" "$last"; exit 0
    fi
    if [[ "$a" == claude ]]; then
      replies=("$dir"/[0-9][0-9][0-9]-"$agent".md)
      last="${replies[-1]:-}"
      if [[ -n "$last" && "$last" == "$(printf '%s/%03d-%s.md' "$dir" $(( 10#$(basename "$b" | cut -c1-3) - 1 )) "$agent")" ]]; then
        printf 'reply\t%s\tstance=%s\t%d/%d\n' "$last" "$(sed -n '1s/^stance:[[:space:]]*//p' "$last")" "$trips" "$MAX_ROUND_TRIPS"
      else
        printf 'not-partner\t%s\n' "$j"
      fi
      exit 0
    fi
  fi
  state="$(cut -f1 "$dir/status" 2>/dev/null)"
  if [[ "$state" != running ]]; then
    printf 'exited\t%s\n' "$(cat "$dir/status" 2>/dev/null || echo 'no-status')"; exit 0
  fi
  if ! "$BIN/tmux.sh" "$dir" list-windows -a -F '#{session_name}:#{window_id}' 2>/dev/null | grep -qxF "$window"; then
    printf 'exited\twindow-gone\n'; exit 0
  fi
  if [[ -n "$AGENT_BLOCKED_RE" ]] && pane -S -2000 | grep -q "$AGENT_BLOCKED_RE"; then
    printf 'exited\tsafeguard\n'; exit 0
  fi
  idle="$(pane_idle_sec)"
  if (( idle >= STALL_SEC )); then
    printf 'stalled\t%d分\n' $(( idle / 60 ))
    # 同じ止まり方を次に出すのは、さらに STALL_SEC たってから
    echo "$(cut -d' ' -f1 "$dir/.pane-seen") $(date +%s)" > "$dir/.pane-seen"
    exit 0
  fi
  if (( now - start > timeout )); then
    echo tick; exit 0
  fi
  # sleep を子プロセスで待つと TERM の trap が sleep の終わりまで遅れるので、wait で待つ
  sleep 5 &
  wait $!
done
