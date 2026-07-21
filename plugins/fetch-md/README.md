# fetch-md

任意のWebページの内容を Claude Code 自身が把握して、ユーザーの質問に答えるためのプラグイン。

## 何をするか

1. 既存の CDP 接続ブラウザ (Chromium を `--remote-debugging-port=9222` などで起動したもの) に接続
2. 既存タブに触れずに新規タブを開き、対象URLへ遷移 (`browser.contexts[0]` 共有でクッキー/ログイン継承)
3. HTML 取得後にタブを close
4. `Crawl4AI` の `DefaultMarkdownGenerator` で Markdown 化して**標準出力に返す**
5. Claude Code はその Markdown を直接読んで内容を把握し、ユーザーに回答

目的は **Claude Code がページ内容を理解して質問に答えること**。標準出力に返るので中間ファイルは基本不要。巨大ページ用に `--out` でファイル書き出しも可能。

## セットアップ

CDP 有効で Chromium 系ブラウザを起動:

```bash
google-chrome --remote-debugging-port=9222 --user-data-dir=/tmp/chrome-cdp
```

事前にログイン/年齢認証/ダイアログを済ませておくと、以降の fetch で再利用される。

## 使い方

```bash
uv run scripts/fetch_url.py <URL> [--out <path.md>] [--wait <CSSセレクタ>] [--cdp-url <URL>] [-v|--verbose] [--out-anywhere]
```

`uv run` が PEP 723 の inline script metadata から Crawl4AI / Playwright を自動解決するため、事前の `pip install` は不要。

### オプション

| フラグ | デフォルト | 説明 |
|--------|------------|------|
| (なし) | stdout に Markdown 本体を出力 | Claude はツール結果からそのまま読む |
| `--out <パス>` | なし | ファイルに書き出し、stdout はパスと文字数のみ (大ページ用) |
| `--wait <CSSセレクタ>` | なし (networkidle を最大5秒待機) | 指定セレクタ出現まで待つ |
| `--cdp-url <URL>` | `$CDP_URL` or `http://localhost:9222` | CDP エンドポイント上書き |
| `-v` / `--verbose` | 無音 | 進捗ログ (`[cdp]`, `[tab] created/closed`) を stderr に出す。エラー系 (`AUTH_REQUIRED`, `FETCH_TIMEOUT`) は常に出るので、後段パーサに対して stderr を「エラーの有無」で判定させたい場合はこのフラグを付けない |
| `--out-anywhere` | 無効 (制限あり) | `--out` の書き込み先制限 (CWD / `/tmp` / `$TMPDIR` 配下) を解除する。既定では範囲外は exit 5 (`UNSAFE_OUT`) で拒否 — `~/.claude` や `/etc/` の事故上書き防止 |

### 環境変数

| 変数 | 説明 | デフォルト |
|------|------|------------|
| `CDP_URL` | 接続先 CDP エンドポイント (`--cdp-url` が優先) | `http://localhost:9222` |

例: `CDP_URL=http://oikawa.example.ts.net:9222`

## 終了コード

| exit | 意味 | stderr の主なマーカー |
|------|------|-----------------------|
| 0 | 成功 | (なし) |
| 3 | 認証要求 | `AUTH_REQUIRED: ...` |
| 4 | タイムアウト (goto 60s / `--wait` セレクタ 30s) | `FETCH_TIMEOUT: stage=... timeout_ms=... url=...` |
| 5 | `--out` が許可範囲外 (CWD / `/tmp` / `$TMPDIR` の外) | `UNSAFE_OUT: ...` |

### 認証要求 (exit 3)

以下のいずれかで判定する:

- 遷移後URLの登録可能ドメイン (eTLD+1) がリクエストURLと異なる (SSO/IdPへ飛ばされた)
- 同一ドメインでもパスが `/(login|signin|sign-in|auth|sso|oauth)` 系に着地

CDPブラウザで対象URLにログインしてからリトライすること。

### タイムアウト (exit 4)

`page.goto` (60秒) または `--wait` のセレクタ待機 (30秒) が制限内に完了しなかった場合。stderr には `stage=goto|wait_selector` とタイムアウト値、`--wait` 指定時はセレクタも含まれる。セレクタ・ネットワーク・対象サーバの状態を確認してリトライする。

### `--out` の書き込み先制限 (exit 5)

`--out` に指定したパスが CWD 配下・`/tmp` 配下・`$TMPDIR` (設定時) 配下のいずれでもない場合、`UNSAFE_OUT: ...` を stderr に出して exit 5 で終了する。`~/.claude` や `/etc/` の事故上書きを防ぐための既定制限。範囲外に書きたい場合は `--out-anywhere` を明示指定する。

## 使用例

```bash
# 標準：stdout に Markdown が返ってくる
uv run scripts/fetch_url.py https://news.yahoo.co.jp/

# リモートCDPを指定
CDP_URL=http://tailscale-host:9222 \
  uv run scripts/fetch_url.py https://example.com/dashboard

# SPAの特定要素が描画されるまで待つ
uv run scripts/fetch_url.py https://spa.example.com --wait '.article-list li'

# 巨大ページはファイル経由
uv run scripts/fetch_url.py https://very-long-doc.example.com/ --out /tmp/doc.md
```

## 注意

- 初回実行時は `uv run` の依存解決で数十秒かかることがある
- CDP が `/json/version` に応答しない場合は接続失敗 — ブラウザ起動を先に確認
- Markdown には広告/ナビが混入するため、回答時は本文にフォーカスすること

## ライセンス

MIT (parent marketplace の LICENSE 準拠)
