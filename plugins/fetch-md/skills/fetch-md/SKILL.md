---
name: fetch-md
description: 任意のWebページの内容をClaude Code自身が把握してユーザーの質問に答えたいときに使う。既存CDP接続ブラウザ(例: --remote-debugging-port で起動したChrome)の新規タブで対象URLを開き、Crawl4AIでMarkdown化して標準出力に返す。ClaudeはそのMarkdownを読んで質問に答える。SPA/JS必須サイト、ログイン済みセッションや年齢認証を突破済みのブラウザを再利用したい場合に有効。「このURLをまとめて」「このページに書いてあることを教えて」「このサイトの◯◯は？」のような依頼で、対象がSPAだったり動的レンダリング必須の場合はこのスキルを選ぶ。WebFetchで中身が取れない場合のフォールバックとしても使う。
version: 1.0.0
---

# fetch-md スキル

**目的**: 任意のWebページの内容を Claude Code 自身が把握して、ユーザーの質問に答える。
Markdown は標準出力に返り、そのままツール結果として文脈に入る。

## いつ使うか

- ユーザーが URL / サイトの内容について質問・要約・抽出を求めている
- 対象が SPA/JS 必須で `WebFetch` では中身が取れない (または不完全)
- 既にログイン/年齢認証/ダイアログを通過済みの CDP ブラウザを再利用したい
- サイト固有パーサを書きたくない — Markdown 経由で Claude 自身が判断する

## 実行フロー

1. 対象URLを特定。ユーザー入力に無ければ確認する
2. まず `WebFetch` を試す (軽量)。空/JSエラー/明らかに不足なら本スキルへ
3. `uv run <plugin-dir>/scripts/fetch_url.py <URL>` を実行
4. **stdout に返ってきた Markdown をそのまま読む** — 追加でファイルを開く必要はない
5. 広告/ナビ/フッタは無視し、本文を根拠に回答を組み立てる
6. ページに書かれていることだけ答える。書かれていなければ「取得ページに記載無し」と伝える

コマンド構文・オプション詳細・CDP ブラウザの起動方法は plugin ルートの [README.md](../../README.md) を参照。

## 大きなページ (ツール結果上限を超えそう)

`--out <path.md>` を付けるとファイルに書き出し、stdout はパスと文字数のみになる。
`Read` で offset/limit 分割読みできる。事前に大きいと判っている場合だけ使う。

**書き込み先の既定制限**: `--out` は CWD 配下・`/tmp` 配下・`$TMPDIR` (設定時) 配下のいずれかに制限される。範囲外を指定すると exit 5 (`UNSAFE_OUT`) で落ちる。scratchpad があるならそこ、なければ `/tmp/fetch-md-*.md` のような一時パスにする。範囲外に書く必要がある場合のみ `--out-anywhere` を付ける (`~/.claude` や `/etc/` の事故上書き防止のための制限)。

## 認証要求 (exit code 3)

遷移後URLが以下のいずれかに該当すると認証要求と判定し、次で終了する:

- 登録可能ドメイン (eTLD+1) がリクエストURLと異なる (SSO/IdPへリダイレクト)
- 同一ドメインでもパスが `/(login|signin|sign-in|auth|sso|oauth)` に着地

```
stderr: AUTH_REQUIRED: requested=<URL> redirected_to=<最終URL> reason=<理由>
exit code: 3
```

対応手順:

1. exit 3 と stderr の `AUTH_REQUIRED` を検知
2. ユーザーに通知:
   > 対象ページが認証を要求しています。CDPブラウザで `<URL>` を開いてログインしてから、
   > 「再実行して」と指示してください。
3. ユーザーが再認証を済ませたら同じコマンドをリトライ
4. 2回目も AUTH_REQUIRED なら SSO 先 URL も伝えて原因調査を依頼

## タイムアウト (exit code 4)

`page.goto` (60秒) または `--wait` セレクタ (30秒) が制限時間内に完了しないと、次で終了する:

```
stderr: FETCH_TIMEOUT: stage=<goto|wait_selector> timeout_ms=<ms> url=<URL> [selector=<セレクタ>]
exit code: 4
```

対応手順:

1. exit 4 と stderr の `FETCH_TIMEOUT` を検知 — Python traceback ではなく構造化メッセージなのでそのまま解釈可能
2. `stage=wait_selector` なら `--wait` のセレクタがページに出現しないケース: ユーザーにセレクタを見直すか無指定でのリトライを提案
3. `stage=goto` ならページ遷移自体の遅延: ネットワーク/対象サーバ/CDPブラウザの状態確認をユーザーに促す

## `--out` の書き込み先エラー (exit code 5)

`--out` が CWD/`$TMPDIR` 配下外だと exit 5 で落ちる:

```
stderr: UNSAFE_OUT: --out <解決後パス> は許可された書き込み範囲 (...) の外です。 意図した場所なら --out-anywhere を指定してください。
exit code: 5
```

対応: パスを安全な範囲 (scratchpad または `$TMPDIR/...`) に置き換えてリトライ。ユーザーが意図的に範囲外へ書きたい場合のみ `--out-anywhere` を付ける。
