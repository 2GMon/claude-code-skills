#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     # crawl4ai は 0.9 系で DefaultMarkdownGenerator().generate_markdown(input_html=...).raw_markdown を使用。
#     # マイナーバージョン間でこの API 形状が変わってきた実績があるため、0.9 系に固定する。
#     # 上げるときは html_to_markdown() が新 API で動くことを確認して上限を引き上げること。
#     "crawl4ai>=0.9,<0.10",
#     "playwright>=1.40",
#     "tldextract>=5.1",
# ]
# ///
"""任意URLをCDPブラウザの新規タブで開き、crawl4aiのMarkdownを標準出力に返す。

    uv run fetch_url.py <URL> [--out <path.md>] [--wait <selector>]

- 既存CDPブラウザの既定コンテキストに新規タブを作成 → 遷移 → 取得完了後にタブを閉じる。
  既存タブには一切触らず、コンテキスト共有でクッキー/ログイン状態は流用される。
- 取得HTMLは crawl4ai の DefaultMarkdownGenerator で Markdown に変換して stdout に出力。
- `--out` を指定した場合のみファイルに書き出し、stdout にはパスと文字数を出力する。
  (Bashツールの出力上限を超えるような大きいページ向けの逃げ道)

認証検知 (exit code 3):
    遷移後の URL が以下のいずれかを満たす場合、認証が要求されたと判定し
    exit code 3 で終了する:
      - 登録可能ドメイン (eTLD+1) がリクエストURLと異なる (SSO/IdPへの遷移)
      - 同一ドメインだがパスが /(login|signin|sign-in|auth|sso|oauth) 系
    stderrに "AUTH_REQUIRED" と該当URLを出力するので、
    Claude Code側でユーザーにCDPブラウザでのログインを促すこと。

タイムアウト (exit code 4):
    page.goto (60s) または --wait セレクタ (30s) が制限時間内に完了しなかった場合、
    stderrに "FETCH_TIMEOUT" とステージ・タイムアウト値を出力して exit code 4 で終了する。

書き込み先の安全域 (exit code 5):
    --out に指定したパスが CWD 配下・/tmp 配下・$TMPDIR 配下のいずれでもない場合、
    stderrに "UNSAFE_OUT" を出して exit code 5 で終了する。事故で ~/.claude や /etc/
    を上書きしないための既定制限。範囲外に書きたい場合は --out-anywhere を指定。

環境変数:
    CDP_URL   接続先CDPエンドポイント (例: http://localhost:9222)
              未設定時は http://localhost:9222
"""
from __future__ import annotations

import argparse
import asyncio
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import tldextract
from crawl4ai import DefaultMarkdownGenerator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import async_playwright

DEFAULT_CDP_URL = "http://localhost:9222"

EXIT_AUTH_REQUIRED = 3
EXIT_TIMEOUT = 4
EXIT_UNSAFE_OUT = 5

# --verbose 指定時のみ stderr に進捗ログを出す。エラー系 (AUTH_REQUIRED / FETCH_TIMEOUT) は常に出す。
VERBOSE = False


def vlog(msg: str) -> None:
    if VERBOSE:
        print(msg, file=sys.stderr)


def _safe_out_roots() -> list[Path]:
    """--out の書き込みを許可するルート一覧。CWD, /tmp, $TMPDIR (設定されていれば)。"""
    roots = [Path.cwd().resolve(), Path("/tmp").resolve()]
    tmpdir = os.environ.get("TMPDIR")
    if tmpdir:
        try:
            resolved = Path(tmpdir).resolve()
            if resolved not in roots:
                roots.append(resolved)
        except Exception:
            pass
    return roots


def validate_out_path(out: Path, allow_anywhere: bool) -> Path:
    """--out の書き込み先を安全な範囲に制限する。範囲外なら SystemExit(5)。

    デフォルト許可: CWD 以下、/tmp 以下、または $TMPDIR (設定時) 以下。
    範囲外に書きたい場合は allow_anywhere=True (CLI では --out-anywhere)。
    """
    resolved = out.expanduser().resolve()
    if allow_anywhere:
        return resolved
    roots = _safe_out_roots()
    for root in roots:
        try:
            resolved.relative_to(root)
            return resolved
        except ValueError:
            continue
    root_list = ", ".join(str(r) for r in roots)
    print(
        f"UNSAFE_OUT: --out {resolved} は許可された書き込み範囲 ({root_list}) の外です。"
        f" 意図した場所なら --out-anywhere を指定してください。",
        file=sys.stderr,
    )
    sys.exit(EXIT_UNSAFE_OUT)

# 同一ドメイン内でもログインページと判定するパスパターン
LOGIN_PATH_RE = re.compile(
    r"(^|/)(login|log-in|signin|sign-in|auth|authenticate|sso|oauth|oauth2|openid)(/|$)",
    re.IGNORECASE,
)

# tldextract を offline モードで使う (Public Suffix List のネット取得を避ける)
_tld = tldextract.TLDExtract(suffix_list_urls=())


class AuthRequired(Exception):
    """遷移後のURLが認証画面を示している。"""

    def __init__(self, requested_url: str, final_url: str, reason: str):
        self.requested_url = requested_url
        self.final_url = final_url
        self.reason = reason
        super().__init__(f"auth required at {final_url} ({reason})")


class FetchTimeout(Exception):
    """page.goto / wait_for_selector が制限時間内に完了しなかった。"""

    def __init__(self, url: str, stage: str, timeout_ms: int, selector: str | None = None):
        self.url = url
        self.stage = stage  # "goto" | "wait_selector"
        self.timeout_ms = timeout_ms
        self.selector = selector
        detail = f" selector={selector!r}" if selector else ""
        super().__init__(f"timeout at {stage} ({timeout_ms}ms) for {url}{detail}")


def _registrable_domain(host: str) -> str:
    """example.com, us.example.com → 'example.com'。IP/localhost はそのまま返す。"""
    if not host:
        return ""
    ext = _tld(host)
    if ext.domain and ext.suffix:
        return f"{ext.domain}.{ext.suffix}".lower()
    return host.lower()


def detect_auth_redirect(requested_url: str, final_url: str) -> str | None:
    """認証要求と判定した理由を返す。認証不要なら None。"""
    req = urlparse(requested_url)
    fin = urlparse(final_url)
    req_domain = _registrable_domain(req.hostname or "")
    fin_domain = _registrable_domain(fin.hostname or "")
    if req_domain and fin_domain and req_domain != fin_domain:
        return f"cross-domain redirect ({req_domain} -> {fin_domain})"
    if LOGIN_PATH_RE.search(fin.path or ""):
        return f"login-like path ({fin.path})"
    return None


async def fetch_html(url: str, cdp_url: str, wait_selector: str | None) -> str:
    """既存CDPブラウザに接続し、新規タブでURLを開いてHTMLを返す。

    タブライフサイクル:
        - browser.contexts[0] を共有 (=クッキー/ログイン継承)
        - context.new_page() で新規タブ作成
        - 取得完了後 page.close() で必ず閉じる

    認証検知:
        遷移後の URL がリクエストと別ドメインに飛んでいる、または
        ログイン系のパスに着地していれば AuthRequired を送出。
    """
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(cdp_url)
        try:
            context = browser.contexts[0] if browser.contexts else await browser.new_context()

            page = await context.new_page()
            # context.pages はイベントで非同期更新されるため件数は載せない (誤解を招く)
            vlog("[tab] created")

            try:
                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=60_000)
                except PlaywrightTimeoutError as e:
                    raise FetchTimeout(url, "goto", 60_000) from e
                if wait_selector:
                    try:
                        await page.wait_for_selector(wait_selector, timeout=30_000)
                    except PlaywrightTimeoutError as e:
                        raise FetchTimeout(url, "wait_selector", 30_000, wait_selector) from e
                else:
                    try:
                        await page.wait_for_load_state("networkidle", timeout=5_000)
                    except Exception:
                        pass

                # 認証要求検知: リクエストURLと最終URLの比較で判定
                reason = detect_auth_redirect(url, page.url)
                if reason:
                    raise AuthRequired(url, page.url, reason)

                html = await page.content()
            finally:
                await page.close()
                vlog("[tab] closed")
        finally:
            await browser.close()
    return html


def html_to_markdown(html: str) -> str:
    """crawl4ai の DefaultMarkdownGenerator で Markdown 化する。

    API 形状が pin 範囲外で変わっていた場合は AttributeError/TypeError を握って
    バージョン不一致だと明示する (謎の AttributeError で沈黙するのを防ぐ)。
    """
    try:
        result = DefaultMarkdownGenerator().generate_markdown(input_html=html)
        return result.raw_markdown
    except (AttributeError, TypeError) as e:
        try:
            # crawl4ai は __version__ が「文字列を持つサブモジュール」なので二段で取る
            from crawl4ai.__version__ import __version__ as version
        except Exception:
            version = "unknown"
        raise RuntimeError(
            f"crawl4ai API 不一致 (installed={version}): "
            f"DefaultMarkdownGenerator().generate_markdown(input_html=...).raw_markdown "
            f"が期待通り呼べません。fetch_url.py の依存 pin (crawl4ai>=0.9,<0.10) を確認するか、"
            f"新 API に合わせて html_to_markdown() を更新してください。元エラー: {e!r}"
        ) from e


async def amain(url: str, out: Path | None, wait_selector: str | None, cdp_url: str, allow_out_anywhere: bool = False) -> None:
    # 書き込み先はネットワーク処理より前に検証する (無駄なfetchを避ける)
    if out is not None:
        out = validate_out_path(out, allow_out_anywhere)
    try:
        html = await fetch_html(url, cdp_url, wait_selector)
    except AuthRequired as e:
        print(
            f"AUTH_REQUIRED: requested={e.requested_url} redirected_to={e.final_url} reason={e.reason}",
            file=sys.stderr,
        )
        print(
            f"CDPブラウザで {e.requested_url} を開いてログインしてから再実行してください。",
            file=sys.stderr,
        )
        sys.exit(EXIT_AUTH_REQUIRED)
    except FetchTimeout as e:
        selector_part = f" selector={e.selector!r}" if e.selector else ""
        print(
            f"FETCH_TIMEOUT: stage={e.stage} timeout_ms={e.timeout_ms} url={e.url}{selector_part}",
            file=sys.stderr,
        )
        if e.stage == "wait_selector":
            print(
                f"--wait のセレクタ {e.selector!r} が {e.timeout_ms}ms 以内に出現しませんでした。"
                " セレクタ・待機対象・ページ側の描画を確認してください。",
                file=sys.stderr,
            )
        else:
            print(
                f"ページ遷移が {e.timeout_ms}ms 以内に完了しませんでした。"
                " ネットワーク/対象サーバ/CDPブラウザの状態を確認してください。",
                file=sys.stderr,
            )
        sys.exit(EXIT_TIMEOUT)
    md = html_to_markdown(html)
    if out is None:
        # stdout に Markdown 本体をそのまま出す
        sys.stdout.write(md)
        if not md.endswith("\n"):
            sys.stdout.write("\n")
    else:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(md, encoding="utf-8")
        print(f"{out}\t{len(md)} chars")


def main() -> None:
    # stdout/stderr を UTF-8 に固定 (cp932 / LANG=C 環境での UnicodeEncodeError 回避)
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8")

    ap = argparse.ArgumentParser(
        description="任意URLを既存CDPブラウザの新規タブで取得し、Markdownを標準出力に返す。",
    )
    ap.add_argument("url", help="取得対象URL")
    ap.add_argument("--out", type=Path, default=None,
                    help="出力ファイルパス。指定するとstdoutにはパスのみ、指定なしはMarkdown本体をstdoutへ")
    ap.add_argument("--wait", dest="wait_selector", default=None,
                    help="ページロード後に出現を待つCSSセレクタ (任意)")
    ap.add_argument("--cdp-url", default=None,
                    help="CDPエンドポイント (未指定時は環境変数 CDP_URL、それも無ければ http://localhost:9222)")
    ap.add_argument("-v", "--verbose", action="store_true",
                    help="stderr に進捗ログ ([cdp], [tab] created/closed) を出力する。既定は無音 (エラー時のみ出力)")
    ap.add_argument("--out-anywhere", action="store_true",
                    help="--out の書き込み先制限 (CWD/$TMPDIR 配下) を解除する。既定では範囲外を拒否 (exit 5)")
    args = ap.parse_args()

    global VERBOSE
    VERBOSE = args.verbose

    cdp_url = args.cdp_url or os.environ.get("CDP_URL") or DEFAULT_CDP_URL
    vlog(f"[cdp] {cdp_url}")
    asyncio.run(amain(args.url, args.out, args.wait_selector, cdp_url, args.out_anywhere))


if __name__ == "__main__":
    main()
