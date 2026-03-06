---
name: fetch-spa
description: SPA（シングルページアプリケーション）やJavaScriptが必要なWebサイトのコンテンツを取得するとき、WebFetchツールで不完全な結果が返るとき、Playwrightによるブラウザ自動化が必要なとき、またはログイン済みページのコンテンツ取得が必要なときに使用する。
version: 1.0.0
---

# fetch-spa スキル

Playwright リモートブラウザを使ってSPA/JS必須サイトのコンテンツを取得する。

## 使用条件

- SPA（React, Vue, Angular等）サイトのコンテンツ取得
- WebFetchツールで空またはJS未実行の結果が返る場合
- Playwrightブラウザ自動化が明示的に要求された場合
- ログイン済みセッションが必要なページの取得

## 使い方

```bash
node /path/to/plugins/fetch-spa/scripts/fetch-spa.mjs [OPTIONS] <URL>
```

スクリプトパスは実際の設置場所に合わせて変更すること。

### オプション

| フラグ | デフォルト | 説明 |
|--------|------------|------|
| `--wait-sec <秒>` | `3` | レンダリング待機秒数 |
| `--selector <CSS>` | `body` | コンテンツ抽出CSSセレクタ |
| `--auth-file <パス>` | なし | 認証状態JSONファイルパス |
| `--auth` | false | インタラクティブログインモード |

### 環境変数

- `PLAYWRIGHT_WS_ENDPOINT`: Playwright リモートブラウザの WebSocket エンドポイント
  - 未設定時のデフォルト: `ws://localhost:3000`

### 自動 npm install

スクリプト起動時に `node_modules` が存在しなければ自動的に `npm install` を実行する。手動インストール不要。

## 使用例

```bash
# 基本的なフェッチ
node scripts/fetch-spa.mjs https://example.com

# 特定セレクタで抽出、10秒待機
node scripts/fetch-spa.mjs --selector "#main-content" --wait-sec 10 https://spa-site.com

# リモートブラウザ指定
PLAYWRIGHT_WS_ENDPOINT=ws://192.168.1.100:3000 node scripts/fetch-spa.mjs https://example.com

# ログインして認証状態を保存
node scripts/fetch-spa.mjs --auth https://example.com/login

# 保存済み認証状態を使ってフェッチ
node scripts/fetch-spa.mjs --auth-file ~/.fetch-spa-auth/example.com.json https://example.com/dashboard
# または自動検出（~/.fetch-spa-auth/<hostname>.json が存在すれば自動使用）
node scripts/fetch-spa.mjs https://example.com/dashboard
```

## 認証フロー

1. `node scripts/fetch-spa.mjs --auth <URL>` でログインモード起動
2. ブラウザがURLに移動し、スクリーンショットが `/tmp/fetch-spa-*.png` に保存される
3. ブラウザ側でログイン操作後、Enterキーを押す
4. 認証状態が `~/.fetch-spa-auth/<hostname>.json`（または `--auth-file` 指定パス）に保存される
5. 以降のフェッチでは自動的に認証状態が使用される

## 注意事項

- Playwright リモートブラウザが起動していること（`ws://localhost:3000` 等）
- リモートブラウザはヘッドレスモードのため、`--auth` モードではスクリーンショットで状態確認
