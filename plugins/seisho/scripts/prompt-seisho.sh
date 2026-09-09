#!/usr/bin/env bash
# 触れた Markdown を Claude に差し戻す（Stop）。
#
# ⚠️ Stop の additionalContext は助言に見えて、その場で会話を継続させる。声をかけるたびに
#    必ず1回呼び戻されるので、「同じ内容について二度は言わない」ことが要る——パスと内容
#    ハッシュの組を控え、既出なら黙る。清書して内容が変われば新しい組になるため確認が
#    一度だけ入り、そこで終われる。
set -u

input=$(cat)

# 継続中に声をかけると、自分が起こした継続でまた自分が発火する。
[ "$(printf '%s' "$input" | jq -r '.stop_hook_active // false')" = "true" ] && exit 0

sid=$(printf '%s' "$input" | jq -r '.session_id // ""' | tr -cd 'A-Za-z0-9_-')
[ -n "$sid" ] || exit 0

store="/tmp/seisho-${sid}.paths"
seen="/tmp/seisho-${sid}.seen"
[ -f "$store" ] || exit 0
touch "$seen"

candidates=""
while IFS= read -r p; do
    [ -f "$p" ] || continue
    key="$(sha256sum "$p" | cut -d' ' -f1) $p"
    grep -qxF "$key" "$seen" && continue
    printf '%s\n' "$key" >> "$seen"
    candidates="${candidates}- ${p}"$'\n'
done < <(sort -u "$store")

[ -n "$candidates" ] || exit 0

msg="このターンで次の Markdown に触れた。

${candidates}
seisho スキルを読み、それぞれがスキルの言う清書の対象に当たるかを判断すること。当たらないものには何もせず、報告も要らない。"

jq -n --arg m "$msg" \
    '{hookSpecificOutput:{hookEventName:"Stop",additionalContext:$m}}'
exit 0
