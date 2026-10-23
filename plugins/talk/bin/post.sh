#!/usr/bin/env bash
# claude が書いた発言を相手に渡す。相手の窓が無ければ起動し、あれば窓へ入力として送る。
# 渡す前に judge.sh で終わる条件を見て、終わっていれば渡さずに閉じる。
#
#   post.sh SESSION_DIR
#
# 出力 (タブ区切り 1 行):
#   sent    相手が返答を書くファイル   往復の数/上限
#   ended   agreed|max-rounds
# 終了コード: 0 上のどちらか / 2 claude の発言が無い・並びが壊れている / 1 起動か送信に失敗
set -euo pipefail
PLUGIN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BIN="$PLUGIN/bin"
# shellcheck source=/dev/null
source "$PLUGIN/config.sh"
# shellcheck source=/dev/null
source "$PLUGIN/agents.sh"
dir="$(cd "${1:?SESSION_DIR が要る}" && pwd)"
agent="$(cat "$dir/agent")" mode="$(cat "$dir/mode")" repo="$(cat "$dir/repo")"
agent_vars "$agent"
tm() { "$BIN/tmux.sh" "$dir" "$@"; }

IFS=$'\t' read -r kind a b trips < <("$BIN/judge.sh" "$dir")
if [[ "$kind" == ended ]]; then
  "$BIN/close.sh" "$dir" "$a" > /dev/null
  printf 'ended\t%s\n' "$a"
  exit 0
fi
if [[ "$a" == claude ]]; then
  echo "claude の発言がまだ無い: $b" >&2
  exit 2
fi
next="$b"
prev="$(printf '%s/%03d-claude.md' "$dir" $(( 10#$(basename "$next" | cut -c1-3) - 1 )))"
briefs="$PLUGIN/BRIEF.md と $PLUGIN/modes/$mode.md"

alive() {
  [[ "$(cut -f1 "$dir/status" 2>/dev/null)" == running ]] \
    && tm list-windows -a -F '#{session_name}:#{window_id}' 2>/dev/null | grep -qxF "$(cat "$dir/tmux_window" 2>/dev/null)"
}

if alive; then
  "$BIN/send.sh" "$dir" "$prev が届いた。$briefs の手順どおりに読み、返答を $next に書く。"
else
  # 窓が落ちていた (相手が終わった・人間が閉じた) ときは、新しい相手に経緯ごと読ませる
  prompt_head="あなたはclaudeとの会話の相手"
  echo "あなたは claude との会話の相手。claude が作業している repo は $repo、往復の上限は $MAX_ROUND_TRIPS。$briefs を読み、その手順に従って、$dir にあるこれまでの発言を番号順に読んだうえで $prev に返答し、$next に書く。" > "$dir/prompt.txt"
  if [[ -n "${TMUX:-}" ]]; then
    target=()
  else
    tm has-session -t =talk 2>/dev/null || tm new-session -d -s talk -c "$repo"
    target=(-t =talk:)
  fi
  rm -f "$dir/status" "$dir/.pane-seen"
  window="$(tm new-window -d -P -F '#{session_name}:#{window_id}' "${target[@]}" \
    -n "tk:$agent:$(basename "$dir" | cut -d- -f3-)" -c "$dir" "$BIN/run.sh $dir")"
  echo "$window" > "$dir/tmux_window"
  ready="" trusted=0
  for _ in $(seq 1 120); do
    screen="$(tm capture-pane -p -t "$window" 2>/dev/null || true)"
    # repo を相手が信頼済みとして保存していないと、確認の画面で止まって先へ進まない。
    # 起動の画面にも製品名などが出るので、起動できたかより先に見る
    if grep -q "$AGENT_TRUST_RE" <<< "$screen"; then
      if [[ "$AUTO_TRUST" != 1 ]]; then
        tm kill-window -t "$window" 2>/dev/null || true
        echo "$agent が $repo を信頼済みとして扱っていない。sandbox なしの $agent を $repo で起動して信頼を選ぶか、AUTO_TRUST=1 でやり直す" >&2
        exit 1
      fi
      # キーが届く前に画面を読み直して 2 回送らないよう、送ったら画面が変わるまで間を置く。3 回送っても消えなければ諦める
      if (( trusted >= 3 )); then
        tm kill-window -t "$window" 2>/dev/null || true
        echo "$agent の信頼の確認にキー ($AGENT_TRUST_KEY) を送っても進まない。画面の文言が変わった可能性がある (agents.sh)" >&2
        exit 1
      fi
      tm send-keys -t "$window" "$AGENT_TRUST_KEY"
      trusted=$((trusted + 1))
      sleep 2
      continue
    fi
    # 起動の見出しなどは信頼の確認より先に出ることがあるので印にしない。会話が始まると渡した指示が履歴として画面に出る。
    # 画面は幅で折り返して字下げが入るので、空白と改行を除いて比べる
    if tr -d '\n' <<< "$screen" | sed 's/[[:space:] ]//g' | grep -qF "$prompt_head"; then
      ready=1; break
    fi
    sleep 0.5
  done
  { [[ -n "$ready" ]] && alive; } || { echo "$agent の起動に失敗: $(cat "$dir/status" 2>/dev/null)" >&2; exit 1; }
fi
printf 'sent\t%s\t%d/%d\n' "$next" "$trips" "$MAX_ROUND_TRIPS"
