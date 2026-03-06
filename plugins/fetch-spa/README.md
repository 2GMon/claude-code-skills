# fetch-spa プラグイン

Playwright リモートブラウザ（WebSocket接続）を使ってSPA（シングルページアプリケーション）や JavaScript が必要な Web サイトのコンテンツを取得する Claude Code プラグイン。

## 前提条件

- Node.js 18+
- Playwright リモートブラウザが起動していること（デフォルト: `ws://localhost:3000`）

### リモートブラウザの起動方法

**ヘッドレス（標準）:**

```bash
npx -y playwright@1.58.2 run-server --port 3000
```

**GUI あり（リモートマシンにディスプレイがある場合）:**

`playwright run-server` は headless の制御ができないため、`launchServer` API を使用する。

`~/.bashrc` または `~/.zshrc` に以下を追加:

```bash
playwright-server() {
  local port=${1:-3000}
  local pw_path=$(npm root -g)/playwright/index.js
  node --input-type=module --eval "
    import pkg from '${pw_path}';
    const { chromium } = pkg;
    const server = await chromium.launchServer({ headless: false, port: ${port}, host: '0.0.0.0', wsPath: 'browser' });
    process.stderr.write('Playwright server: ' + server.wsEndpoint() + '\n');
  "
}
```

事前に playwright をグローバルインストールしておく:

```bash
npm install -g playwright
npx playwright install chromium
```

実行:

```bash
playwright-server        # ws://0.0.0.0:3000/browser
playwright-server 3001   # ポート指定
```

## インストール

```bash
cd plugins/fetch-spa
npm install
```

`npm install` はスクリプト起動時に自動実行されるため、手動インストールは任意。

## 使い方

### スラッシュコマンド

```
/fetch-spa https://example.com
/fetch-spa https://example.com --selector "#content" --wait-sec 5
/fetch-spa https://example.com/login --auth
```

### 直接実行

```bash
# 基本フェッチ
node scripts/fetch-spa.mjs https://example.com

# セレクタ指定・待機時間調整
node scripts/fetch-spa.mjs --selector "#app" --wait-sec 5 https://spa-site.com

# リモートブラウザ指定
PLAYWRIGHT_WS_ENDPOINT=ws://192.168.1.100:3000 node scripts/fetch-spa.mjs https://example.com
```

## 認証

### ログイン状態を保存

```bash
node scripts/fetch-spa.mjs --auth https://example.com/login
# → ブラウザでログイン後 Enter → ~/.fetch-spa-auth/example.com.json に保存
```

### 認証済みセッションでフェッチ

```bash
# 自動検出（~/.fetch-spa-auth/<hostname>.json が存在すれば自動使用）
node scripts/fetch-spa.mjs https://example.com/dashboard

# ファイル明示指定
node scripts/fetch-spa.mjs --auth-file ./my-auth.json https://example.com/dashboard
```

## オプション

| オプション | デフォルト | 説明 |
|------------|------------|------|
| `--wait-sec <秒>` | `3` | JS レンダリング待機秒数 |
| `--selector <CSS>` | `body` | 抽出するCSSセレクタ |
| `--auth-file <パス>` | 自動 | 認証状態JSONファイルパス |
| `--auth` | false | インタラクティブログインモード |
| `--keep-open` | false | 取得後にブラウザを閉じず待機（デバッグ用） |

## 環境変数

| 変数 | デフォルト | 説明 |
|------|------------|------|
| `PLAYWRIGHT_WS_ENDPOINT` | `ws://localhost:3000` | Playwright リモートブラウザ WebSocket エンドポイント |
