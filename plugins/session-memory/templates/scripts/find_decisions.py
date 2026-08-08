#!/usr/bin/env python3
"""論点から決定を引く。索引のタイトルではなく本文を検索する。

  python3 scripts/find_decisions.py 閾値 出来高      # 語を並べるほど絞られる
  python3 scripts/find_decisions.py --all 委譲       # 上位10件で切らずに全部出す

**返すのは本文ではなく候補の一覧。** どれを開くかは呼んだ側が決める——
本文をそのまま返すと、読む量を索引で抑えた意味が消える。

**候補には「後で訂正されたか」を必ず付ける。** 本文を検索して決定を直接開く経路では、
索引を経由しないので逆引きが目に入らない。訂正済みの決定をそのまま信じるのが
この仕組みで最も高くつく事故なので、検索結果の側で先に警告する。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "docs" / "decisions"
FM = re.compile(r"^---\n(.*?)\n---\n", re.S)


def load() -> dict:
    out = {}
    for p in sorted(DIR.glob("[0-9]*.md")):
        text = p.read_text()
        m = FM.match(text)
        if not m:
            continue
        fm = yaml.safe_load(m.group(1)) or {}
        if not fm.get("id"):
            continue
        out[fm["id"]] = {"fm": fm, "body": text[m.end():], "path": p}
    return out


def amended_by(files: dict) -> dict:
    """誰に訂正されたか（結論が変わった関係だけ。単なる言及は数えない）。"""
    rev: dict[str, list] = {i: [] for i in files}
    for i, d in files.items():
        for r in (d["fm"].get("relations") or []):
            if isinstance(r, dict) and r.get("type") in ("amends", "supersedes"):
                if r.get("target") in rev:
                    rev[r["target"]].append((i, r.get("note") or ""))
    return rev


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    show_all = "--all" in sys.argv
    if not args:
        print(__doc__.strip().splitlines()[2].strip(), file=sys.stderr)
        return 2

    files = load()
    rev = amended_by(files)
    hits = []
    for i, d in files.items():
        text = d["fm"].get("title", "") + "\n" + d["body"]
        counts = [len(re.findall(re.escape(w), text, re.I)) for w in args]
        if not all(counts):                      # 全ての語を含むものだけ
            continue
        # 最初の語が出てくる行を1つだけ抜粋に使う
        line = next((ln.strip(" -*#>\t") for ln in d["body"].splitlines()
                     if args[0].lower() in ln.lower() and len(ln.strip()) > 10), "")
        hits.append((sum(counts), i, d, line))

    hits.sort(key=lambda h: (-h[0], int(h[1][2:])))
    if not hits:
        print(f"該当なし: {' '.join(args)}")
        return 1

    shown = hits if show_all else hits[:10]
    print(f"{len(hits)}件が該当（{'全部' if show_all else f'上位{len(shown)}件'}）: {' '.join(args)}\n")
    for score, i, d, line in shown:
        status = d["fm"].get("status", "?")
        warn = ""
        if rev[i]:
            who = ", ".join(f for f, _ in rev[i])
            warn = f"  ⚠️ 後で訂正されている（{who}）——先にそちらを読むこと"
        print(f"- {i} [{status}] {d['fm'].get('title', '')}（{score}回）")
        if line:
            print(f"    …{line[:100]}")
        if warn:
            print(warn)
        for who, note in rev[i]:
            if note:
                print(f"    ← {who}: {note}")
    if not show_all and len(hits) > len(shown):
        print(f"\n（ほか {len(hits) - len(shown)}件。全部見るには --all）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
