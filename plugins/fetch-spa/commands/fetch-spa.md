---
description: Playwright リモートブラウザを使ってSPA/JS必須サイトのコンテンツを取得する
argument-hint: <URL> [--wait-sec <秒>] [--selector <CSS>] [--auth-file <パス>] [--auth]
allowed-tools: [Bash, Read]
---

# fetch-spa コマンド

引数: $ARGUMENTS

## 手順

1. 引数から URL とオプションを解析する
   - 最初の非フラグ引数を URL とする
   - `--wait-sec`, `--selector`, `--auth-file`, `--auth` フラグを認識する

2. このプラグインのスクリプトパスを特定する
   - このコマンドファイルの場所から `../scripts/fetch-spa.mjs` を導出する

3. 以下のコマンドを Bash で実行する:
   ```
   node <スクリプトパス>/scripts/fetch-spa.mjs $ARGUMENTS
   ```

4. 出力を整形してユーザーに提示する
   - stdoutの内容がページのテキストコンテンツ
   - stderrは進捗ログ（ユーザーへの表示は任意）

## エラー時

- 接続失敗: `PLAYWRIGHT_WS_ENDPOINT` 環境変数を確認するよう案内する
- セレクタ未発見: セレクタを変更して再試行を提案する
- npm install 失敗: プラグインディレクトリで手動 `npm install` を提案する
