#!/usr/bin/env bash
# 会話のセッションを 1 つ作る。相手はまだ起動しない (最初の発言を post.sh で渡すときに起動する)。
# セッションは、今いるディレクトリの git の root (git の外なら今いるディレクトリ) の .talk/sessions/ に置く。
#
#   start.sh --agent codex|grok --mode review|research SLUG
#     SLUG は英小文字・数字・ハイフン。何の会話かが分かる短い名前
#
# 出力 (タブ区切り 1 行): セッションのディレクトリ   最初の発言を書くファイル
set -euo pipefail
PLUGIN="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=/dev/null
source "$PLUGIN/agents.sh"

agent="" mode="" slug=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --agent) agent="$2"; shift 2 ;;
    --mode) mode="$2"; shift 2 ;;
    -*) echo "unknown arg: $1" >&2; exit 2 ;;
    *) slug="$1"; shift ;;
  esac
done
agent_vars "$agent" || exit 2
[[ -f "$PLUGIN/modes/$mode.md" ]] || { echo "--mode は $(cd "$PLUGIN/modes" && ls -1 | sed 's/\.md$//' | paste -sd'|'): '$mode'" >&2; exit 2; }
[[ "$slug" =~ ^[a-z0-9][a-z0-9-]*$ ]] || { echo "SLUG は英小文字・数字・ハイフン: '$slug'" >&2; exit 2; }

repo="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
mkdir -p "$repo/.talk"
# 使う側の repo の .gitignore を書き換えずに済むよう、.talk/ 自身に全部を無視させる
[[ -f "$repo/.talk/.gitignore" ]] || echo '*' > "$repo/.talk/.gitignore"

dir="$repo/.talk/sessions/$(date +%Y%m%d-%H%M%S)-$slug"
mkdir -p "$dir/files"
echo "$agent" > "$dir/agent"
echo "$mode" > "$dir/mode"
echo "$repo" > "$dir/repo"
# 今の tmux server の socket を残し、以後の tmux 操作はすべてそれを指す (tmux.sh)
if [[ -n "${TMUX:-}" ]]; then
  echo "${TMUX%%,*}" > "$dir/tmux_socket"
else
  echo "/tmp/tmux-$(id -u)/default" > "$dir/tmux_socket"
fi
printf '%s\t%s\n' "$dir" "$dir/001-claude.md"
