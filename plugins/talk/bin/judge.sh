#!/usr/bin/env bash
# セッションの発言を読み、終わったか・次にどちらが何番のファイルに書くかを 1 行で出す。
# 終わる条件を変えるときは、このファイルの ended_after と config.sh (plugin の root) だけを直す。
#
#   judge.sh SESSION_DIR
#
# 発言のファイルは NNN-claude.md と NNN-{相手}.md (相手はセッションの agent ファイル) で、001 の claude から交互。
# 出力 (タブ区切り 1 行):
#   ended   agreed|max-rounds
#   turn    claude|{相手}   次に書くファイルのパス   往復の数
# 終了コード: 0 判定できた / 2 発言の並びか stance の行が壊れている、終わった後に発言がある、設定が不正 (理由は標準エラー)
set -uo pipefail
PLUGIN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$PLUGIN/config.sh"
dir="${1%/}"
partner="$(cat "$dir/agent" 2>/dev/null)" || { echo "セッションに agent ファイルが無い: $dir" >&2; exit 2; }
shopt -s nullglob

# --- 終わる条件 ---
# 発言を 1 つ足すごとに呼ぶ。終わっていれば理由を出す。引数: 発言の数 往復の数 最後の発言者 最後の stance 1 つ前の stance
# 合意: 続く 2 つの発言 (claude と相手 1 つずつ) が両方 agree。
# 上限: 相手の返答が MAX_ROUND_TRIPS 個たまって合意していない。ただし最後の相手の発言が agree なら、
#       claude が 1 回だけ追認できる (数え方のせいで合意を取りこぼさないため)。追認しなければ上限で終わる。
ended_after() {
  local n="$1" trips="$2" last="$3" last_stance="$4" prev_stance="$5"
  if (( n >= 2 )) && [[ "$last_stance" == agree && "$prev_stance" == agree ]]; then
    echo agreed; return
  fi
  if (( trips >= MAX_ROUND_TRIPS )) && [[ "$last" == claude || "$last_stance" == continue ]]; then
    echo max-rounds; return
  fi
}
# --- ここまで ---

n=0 trips=0 last="" last_stance="" prev_stance="" ended=""
for f in "$dir"/[0-9][0-9][0-9]-*.md; do
  name="$(basename "$f")"
  [[ "$name" =~ ^([0-9]{3})-([a-z]+)\.md$ ]] && [[ "${BASH_REMATCH[2]}" == claude || "${BASH_REMATCH[2]}" == "$partner" ]] \
    || { echo "発言のファイル名が違う: $name (NNN-claude.md か NNN-$partner.md)" >&2; exit 2; }
  seq=$((10#${BASH_REMATCH[1]})) author="${BASH_REMATCH[2]}"
  [[ -z "$ended" ]] || { echo "$ended で終わった後に発言がある: $name" >&2; exit 2; }
  (( seq == n + 1 )) || { echo "発言の番号が飛んでいる: $name ($((n + 1)) 番が無い)" >&2; exit 2; }
  want=claude; (( seq % 2 == 0 )) && want="$partner"
  [[ "$author" == "$want" ]] || { echo "$name は $want の番" >&2; exit 2; }
  stance="$(sed -n '1s/^stance:[[:space:]]*\([a-z]*\)[[:space:]]*$/\1/p' "$f")"
  [[ "$stance" == agree || "$stance" == continue ]] || { echo "$name の 1 行目が 'stance: agree' か 'stance: continue' でない" >&2; exit 2; }
  n=$((n + 1))
  [[ "$author" == "$partner" ]] && trips=$((trips + 1))
  prev_stance="$last_stance" last="$author" last_stance="$stance"
  ended="$(ended_after "$n" "$trips" "$last" "$last_stance" "$prev_stance")"
done

if [[ -n "$ended" ]]; then
  printf 'ended\t%s\n' "$ended"; exit 0
fi
next=$((n + 1))
who=claude; (( next % 2 == 0 )) && who="$partner"
printf 'turn\t%s\t%s/%03d-%s.md\t%d\n' "$who" "$dir" "$next" "$who" "$trips"
