#!/usr/bin/env bash
# 触れた Markdown を控える（PostToolUse・Write/Edit/Bash）。
#
# ここではスキルを起動しない。判断は Stop 側に一本化してあり、この hook は候補を溜めるだけ。
#
# ⚠️ Bash が実際にどのファイルへ書いたかを知る手段はないので、コマンド文字列に現れた .md を
#    すべて拾う。読んだだけのファイルも混ざるが、対象かどうかの選別は後段に任せる。
set -u

input=$(cat)
sid=$(printf '%s' "$input" | jq -r '.session_id // ""' | tr -cd 'A-Za-z0-9_-')
[ -n "$sid" ] || exit 0

cwd=$(printf '%s' "$input" | jq -r '.cwd // ""')
tool=$(printf '%s' "$input" | jq -r '.tool_name // ""')

case "$tool" in
    Write|Edit)
        paths=$(printf '%s' "$input" | jq -r '.tool_input.file_path // empty')
        ;;
    Bash)
        # 引用符・パイプ・リダイレクトの記号で区切り、.md で終わる語だけを取る。
        paths=$(printf '%s' "$input" | jq -r '.tool_input.command // empty' \
            | grep -oE "[^[:space:]\"'<>|;&()]+\.md" || true)
        ;;
    *)
        exit 0
        ;;
esac

[ -n "$paths" ] || exit 0

store="/tmp/seisho-${sid}.paths"
while IFS= read -r p; do
    [ -n "$p" ] || continue
    case "$p" in
        /*) abs="$p" ;;
        *)  abs="${cwd%/}/$p" ;;
    esac
    printf '%s\n' "$abs" >> "$store"
done <<< "$paths"

exit 0
