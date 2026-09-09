---
description: seisho の hook（触れた Markdown を控え、ターン終了時に清書の対象かを判断させる）を settings.json に入れる。--remove で外す
argument-hint: [--remove] [--dry-run] [--settings <path>]
allowed-tools: [Bash, Read]
---

# seisho の hook を設定する

`${CLAUDE_PLUGIN_ROOT}/scripts/install-hooks.sh` を実行する。引数はそのまま渡す: `$ARGUMENTS`

既定の対象は `~/.claude/settings.json` で、全プロジェクトに効く。特定のプロジェクトだけに
効かせたいときは `--settings <プロジェクト>/.claude/settings.json` を渡す。

## 手順

1. **何をするのか先に見せる。** `--dry-run` を付けて実行し、`hooks.PostToolUse` と
   `hooks.Stop` がどうなるかをユーザーに示す。`--dry-run` が引数に含まれていた場合は
   ここで終わる。

2. **実行する。** `--dry-run` 無しでもう一度実行する。スクリプトは実行前に
   `settings.json.<日時>.bak` へ控えを取り、既存の seisho の項目を取り除いてから
   入れ直す（二重登録と、更新でずれた古いパスの残骸を防ぐ）。他の hook には触らない。

3. **結果を伝える。** 書き込んだファイル、控えの場所、登録した2つの hook のパスを示す。
   反映されるタイミングは環境によるので、確実に効かせたいならセッションを開き直すよう
   添える。

## 注意

**⚠️ パスは書いた時点のものが固定される。** マーケットプレイス経由で入れた実体は
`~/.claude/plugins/cache/<マーケットプレイス>/seisho/<ハッシュ>/` に置かれ、このハッシュは
プラグインの更新のたびに変わる。更新後は設定に残ったパスが存在しなくなるので、この
コマンドを実行し直す。リポジトリを手元に置いていて、そちらの `plugins/seisho` から
実行した場合はこの問題は起きない。

`jq` が要る。無ければその旨を伝えて終わる。
