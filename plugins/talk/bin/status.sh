#!/usr/bin/env bash
# 今いる repo (git の root。git の外なら今いるディレクトリ) の会話のセッションの一覧 (新しい順 10 件)。
# 列: セッション / 相手 / 目的 / 結果か次の番 / 往復の数 / 相手の窓の状態
set -uo pipefail
PLUGIN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$PLUGIN/config.sh"
shopt -s nullglob
repo="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
dirs=("$repo"/.talk/sessions/*/)
(( ${#dirs[@]} )) || { echo "セッションが無い: $repo/.talk/sessions"; exit 0; }
for d in $(ls -1dt "${dirs[@]}" | head -10); do
  d="${d%/}"
  agent="$(cat "$d/agent" 2>/dev/null)"
  replies=("$d"/[0-9][0-9][0-9]-"$agent".md)
  trips=${#replies[@]}
  if [[ -f "$d/result" ]]; then
    state="終了: $(cut -f1 "$d/result")"
  elif j="$("$PLUGIN/bin/judge.sh" "$d" 2>&1)"; then
    state="$(cut -f1-2 <<< "$j" | tr '\t' ' ')"
  else
    state="壊れている: $j"
  fi
  echo "- $d / $agent / $(cat "$d/mode" 2>/dev/null) / $state / $trips/$MAX_ROUND_TRIPS 往復 / 窓 $(cut -f1 "$d/status" 2>/dev/null || echo 未起動)"
done
