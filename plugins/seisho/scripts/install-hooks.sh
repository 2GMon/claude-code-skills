#!/usr/bin/env bash
# seisho の hook を settings.json へ入れる／外す。
#
# ⚠️ スクリプトの絶対パスは自分の位置から求める。マーケットプレイス経由で入れた実体は
#    ~/.claude/plugins/cache/<マーケットプレイス>/seisho/<ハッシュ>/ に置かれ、この
#    ハッシュは更新のたびに変わる。設定に書いたパスは追随しないので、更新後は入れ直す。
set -eu

usage() {
    cat >&2 <<'USAGE'
使い方: install-hooks.sh [--remove] [--dry-run] [--settings <path>]

  --remove          入れる代わりに外す
  --dry-run         書き込まず、書き込む内容を標準出力に出す
  --settings <path> 対象の設定ファイル（既定: ~/.claude/settings.json）
USAGE
    exit 2
}

remove=0
dry=0
settings="${HOME}/.claude/settings.json"

while [ $# -gt 0 ]; do
    case "$1" in
        --remove)   remove=1; shift ;;
        --dry-run)  dry=1; shift ;;
        --settings) [ $# -ge 2 ] || usage; settings="$2"; shift 2 ;;
        -h|--help)  usage ;;
        *)          usage ;;
    esac
done

command -v jq >/dev/null 2>&1 || { echo "jq が要る" >&2; exit 1; }

root=$(cd "$(dirname "$0")/.." && pwd -P)
rec="${root}/scripts/record-md.sh"
pro="${root}/scripts/prompt-seisho.sh"

[ -x "$rec" ] && [ -x "$pro" ] || { echo "hook スクリプトが見つからない: $root/scripts" >&2; exit 1; }

if [ -f "$settings" ]; then
    jq -e . "$settings" >/dev/null 2>&1 || { echo "設定ファイルが JSON として読めない: $settings" >&2; exit 1; }
    current=$(cat "$settings")
else
    current='{}'
fi

# 既存の seisho の項目は、入れる場合も一度すべて取り除く。二重登録とパスの古い残骸を防ぐ。
stripped=$(printf '%s' "$current" | jq '
    def drop(k):
        (.hooks[k] // [])
        | map(.hooks = ((.hooks // []) | map(select((.command // "") | test("/(record-md|prompt-seisho)\\.sh$") | not))))
        | map(select((.hooks | length) > 0));
    if (.hooks | type) == "object" then
        .hooks.PostToolUse = drop("PostToolUse")
      | .hooks.Stop        = drop("Stop")
    else . end
')

if [ "$remove" -eq 1 ]; then
    updated="$stripped"
else
    updated=$(printf '%s' "$stripped" | jq --arg rec "$rec" --arg pro "$pro" '
        .hooks //= {}
      | .hooks.PostToolUse = ((.hooks.PostToolUse // []) + [{
            matcher: "Write|Edit|Bash",
            hooks: [{ type: "command", command: $rec, timeout: 10 }]
        }])
      | .hooks.Stop = ((.hooks.Stop // []) + [{
            hooks: [{ type: "command", command: $pro, timeout: 15, statusMessage: "触れた Markdown を確認中" }]
        }])
    ')
fi

if [ "$dry" -eq 1 ]; then
    printf '%s\n' "$updated"
    exit 0
fi

mkdir -p "$(dirname "$settings")"
if [ -f "$settings" ]; then
    backup="${settings}.$(date +%Y%m%d%H%M%S).bak"
    cp -p "$settings" "$backup"
    echo "控え: $backup" >&2
fi

tmp="${settings}.seisho.tmp"
printf '%s\n' "$updated" > "$tmp"
mv "$tmp" "$settings"

if [ "$remove" -eq 1 ]; then
    echo "外した: $settings" >&2
else
    echo "入れた: $settings" >&2
    echo "  PostToolUse: $rec" >&2
    echo "  Stop:        $pro" >&2
fi
