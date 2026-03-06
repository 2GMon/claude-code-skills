#!/usr/bin/env node
import { parseArgs } from 'node:util';
import { execSync } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import { createInterface } from 'node:readline';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { homedir } from 'node:os';

const __dirname = dirname(fileURLToPath(import.meta.url));
const pluginDir = join(__dirname, '..');

// node_modules が存在しなければ自動インストール
if (!existsSync(join(pluginDir, 'node_modules'))) {
  process.stderr.write('[fetch-spa] npm install を実行中...\n');
  execSync('npm install', { cwd: pluginDir, stdio: 'inherit' });
}

const { chromium } = await import('playwright-core');

// 引数パース
const { values, positionals } = parseArgs({
  args: process.argv.slice(2),
  options: {
    'wait-sec': { type: 'string', default: '3' },
    'selector': { type: 'string', default: 'body' },
    'auth-file': { type: 'string' },
    'auth': { type: 'boolean', default: false },
    'keep-open': { type: 'boolean', default: false },
  },
  allowPositionals: true,
});

const url = positionals[0];
if (!url) {
  process.stderr.write('使い方: fetch-spa.mjs [OPTIONS] <URL>\n');
  process.stderr.write('オプション:\n');
  process.stderr.write('  --wait-sec <秒>      レンダリング待機秒数 (デフォルト: 3)\n');
  process.stderr.write('  --selector <CSS>     コンテンツ抽出セレクタ (デフォルト: body)\n');
  process.stderr.write('  --auth-file <パス>   認証状態JSONファイルパス\n');
  process.stderr.write('  --auth               インタラクティブログインモード\n');
  process.stderr.write('  --keep-open          コンテンツ取得後にブラウザを閉じず待機 (デバッグ用)\n');
  process.exit(1);
}

const wsEndpoint = process.env.PLAYWRIGHT_WS_ENDPOINT || 'ws://localhost:3000';
const waitSec = parseInt(values['wait-sec'], 10) || 3;
const selector = values['selector'];

// 認証ファイルの自動解決
function resolveAuthFile(url, authFileArg) {
  if (authFileArg) return authFileArg;
  const hostname = new URL(url).hostname;
  const defaultPath = join(homedir(), '.fetch-spa-auth', `${hostname}.json`);
  if (existsSync(defaultPath)) return defaultPath;
  return null;
}

function ensureAuthDir() {
  const dir = join(homedir(), '.fetch-spa-auth');
  if (!existsSync(dir)) mkdirSync(dir, { recursive: true });
  return dir;
}

async function waitForEnter() {
  const rl = createInterface({ input: process.stdin });
  return new Promise((resolve) => {
    rl.once('line', () => {
      rl.close();
      resolve();
    });
  });
}

async function main() {
  let browser;
  try {
    process.stderr.write(`[fetch-spa] リモートブラウザに接続中: ${wsEndpoint}\n`);
    browser = await chromium.connect(wsEndpoint);

    if (values['auth']) {
      // インタラクティブログインモード
      const context = await browser.newContext();
      const page = await context.newPage();

      process.stderr.write(`[fetch-spa] ${url} に移動中...\n`);
      await page.goto(url, { waitUntil: 'networkidle' });

      // スクリーンショット（ヘッドレス環境向け）
      const screenshotPath = `/tmp/fetch-spa-${Date.now()}.png`;
      await page.screenshot({ path: screenshotPath, fullPage: false });
      process.stderr.write(`[fetch-spa] スクリーンショット保存: ${screenshotPath}\n`);

      process.stderr.write('\nブラウザでログインしてから Enter を押してください...\n');
      await waitForEnter();

      // 認証状態を保存
      const saveDir = ensureAuthDir();
      const hostname = new URL(url).hostname;
      const savePath = values['auth-file'] || join(saveDir, `${hostname}.json`);
      await context.storageState({ path: savePath });
      process.stderr.write(`[fetch-spa] 認証状態を保存しました: ${savePath}\n`);

      await context.close();
    } else {
      // 通常フェッチフロー
      const authFile = resolveAuthFile(url, values['auth-file']);
      if (authFile) {
        process.stderr.write(`[fetch-spa] 認証状態を使用: ${authFile}\n`);
      }

      const contextOptions = authFile ? { storageState: authFile } : {};
      const context = await browser.newContext(contextOptions);
      const page = await context.newPage();

      process.stderr.write(`[fetch-spa] ${url} に移動中...\n`);
      await page.goto(url, { waitUntil: 'networkidle' });

      if (waitSec > 0) {
        process.stderr.write(`[fetch-spa] ${waitSec}秒待機中...\n`);
        await page.waitForTimeout(waitSec * 1000);
      }

      const element = await page.$(selector);
      if (!element) {
        throw new Error(`セレクタ "${selector}" が見つかりませんでした`);
      }

      const text = await element.innerText();
      process.stdout.write(text);
      if (!text.endsWith('\n')) process.stdout.write('\n');

      await context.close();
    }
  } catch (err) {
    process.stderr.write(`[fetch-spa] エラー: ${err.message}\n`);
    if (!values['keep-open']) process.exit(1);
  } finally {
    if (values['keep-open']) {
      process.stderr.write('[fetch-spa] --keep-open: Enter を押すとブラウザを閉じます...\n');
      await waitForEnter();
    }
    if (browser) {
      await browser.close();
    }
  }
}

await main();
