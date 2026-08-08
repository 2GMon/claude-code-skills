#!/usr/bin/env python3
"""docs/decisions/ のフロントマターから索引 docs/decisions/INDEX.md を作り直す。

  python3 scripts/gen_decisions_index.py          # 索引を書き、逆引きを各ファイルに書き戻す
  python3 scripts/gen_decisions_index.py --check  # 書かずに、索引と逆引きが最新かだけ見る

1決定=1行。本文は載せない（読む量を決定数に比例させないため）。

**決定どうしの関係は `relations` に型を付けて手で書く**（自分から相手へ。必ず自分より若い番号を指す）。

  amends      相手の結論の一部を変えた。**何を変えたか（note）を必ず書く**
  supersedes  相手を丸ごと置き換えた
  depends-on  相手を前提にしている。**相手が覆ったら自分も再検討が要る**
  references  言及しただけ。結論には影響しない
  relates-to  種別未確定（過去の記録からの移行分。新しく書かない）

型を分ける前は全ての関係を1つの欄に入れていたため、476件が「修正」に見えて実際は
言及が大半という状態だった。**「修正された」と「触れただけ」を混ぜると、
訂正済みの決定を見落とす危険と、無害な関係のノイズが同じ重みで積み上がる**。

逆引き（`amended-by` / `depended-on-by`）はこのスクリプトが導出して書き戻す。**手で書かない。**
決定ファイル単体を開いたときに「後で訂正された」と分かる必要があるので、索引だけでなく
ファイルにも書く。`relates-to` の逆引きは書き戻さない（種別未確定の関係を各ファイルに
撒くとフロントマターが膨れるだけなので、索引に件数だけ出す）。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("PyYAML が要る: pip install pyyaml", file=sys.stderr)
    raise

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "docs" / "decisions"
INDEX = DIR / "INDEX.md"

# 逆引きをファイルに書き戻す型 -> 書き戻し先の欄名
DERIVED = {"amends": "amended-by", "depends-on": "depended-on-by"}
# 索引に相手の名前を出す型 -> 表示語
NAMED = {"amends": "が修正", "supersedes": "が置き換え", "depends-on": "が前提にしている"}

HEADER = """# 決定の索引（自動生成）

<!-- python3 scripts/gen_decisions_index.py が docs/decisions/ のフロントマターから生成する。手で編集しない。 -->

**1決定=1ファイル（`NNNN-概要.md`）・基本は変更禁止。** 理由が要る決定だけ本文を開く。
- 新しい決定: 番号は最大+1。雛形は下。**「これが誤りだと分かる条件」は省略しない**（書けない決定はまだ好み）。
- **他の決定に関わるときは `relations` に型を付けて書く**（自分から相手へ・必ず自分より若い番号）。
  `amends`（結論の一部を変えた・**何を変えたかを必ず書く**）/ `supersedes`（丸ごと置き換えた）/
  `depends-on`（前提にした・**相手が覆れば自分も再検討**）/ `references`（言及しただけ）。
  古い側のファイルは触らない——逆引きは生成が書き戻す。**手で書くと検査が弾く。**
  丸ごと置き換えたときは、加えて古い側の `status` を `superseded`・`superseded-by` を新しい番号にする。
  理由を残したいときだけ古い側の末尾に `## 追記` 節を足す。**それ以外の本文変更は検査が弾く。**
- status: `accepted`（有効）/ `superseded`（丸ごと上書きされた）/ `on-hold`（保留）/ `deprecated`（もう使わない）
- **論点から引くときは、この索引のタイトルではなく決定の本文を検索する**——
  `python3 scripts/find_decisions.py '<論点>'`。タイトルに出る語は本文に出る語の1割ほどしかない。

```markdown
---
id: D-NNNNNN
title: "決定の一文要約"
date: YYYY-MM-DD
status: accepted
superseded-by:
relations:
  - type: amends
    target: D-MMMMMM
    note: "その決定の何を変えたかを一文で"
---

# D-NNNNNN: 決定の一文要約

- **決定**: 何をする／しないと決めたか
- **理由**: なぜ。反証や代替案を検討したならそれも書く
- **根拠となった観測**: findings.jsonl の id、または「実測なし・演繹のみ」
- **これが誤りだと分かる条件**: 何が観測されたらこの決定を見直すか
```

---
"""

FM = re.compile(r"^---\n(.*?)\n---\n", re.S)


def parse(path: Path) -> dict | None:
    m = FM.match(path.read_text())
    if not m:
        return None
    d = yaml.safe_load(m.group(1)) or {}
    if not isinstance(d, dict):
        return None
    d["_file"] = path.name
    d["_path"] = path
    d["_fm"] = m.group(1)
    d["_end"] = m.end()
    return d


def load() -> dict:
    out = {}
    for p in sorted(DIR.glob("[0-9]*.md")):
        d = parse(p)
        if not d or not d.get("id"):
            print(f"WARN フロントマターが読めない: {p.name}", file=sys.stderr)
            continue
        out[d["id"]] = d
    return out


def incoming(files: dict) -> dict:
    """相手から自分へ向かう関係を、型ごとに集める。"""
    rev = {i: {} for i in files}
    for i, d in files.items():
        for r in (d.get("relations") or []):
            if not isinstance(r, dict):
                continue
            t, target = r.get("type"), r.get("target")
            if target in rev:
                rev[target].setdefault(t, []).append((i, r.get("note") or ""))
    for i in rev:
        for t in rev[i]:
            rev[i][t].sort(key=lambda kv: int(kv[0][2:]))
    return rev


def write_back(files: dict, rev: dict, check_only: bool) -> list[str]:
    """導出できる逆引きの欄を書き戻す。ずれていたファイル名を返す。"""
    stale = []
    for i, d in files.items():
        want = []
        for typ, field in DERIVED.items():
            src = [f for f, _ in rev[i].get(typ, [])]
            if src:
                want.append(f"{field}: [{', '.join(src)}]")
        lines = [ln for ln in d["_fm"].splitlines()
                 if not any(ln.startswith(f"{f}:") for f in DERIVED.values())]
        new_fm = lines + want
        if new_fm == d["_fm"].splitlines():
            continue
        stale.append(d["_file"])
        if check_only:
            continue
        text = d["_path"].read_text()
        d["_path"].write_text("---\n" + "\n".join(new_fm) + "\n---\n" + text[d["_end"]:])
    return stale


def build(files: dict, rev: dict) -> str:
    rows = []
    for i in sorted(files, key=lambda x: int(x[2:])):
        d = files[i]
        tail = ""
        if d.get("superseded-by"):
            tail += f" → {d['superseded-by']} が置き換え"
        for typ, word in NAMED.items():
            src = [f for f, _ in rev[i].get(typ, [])]
            if src:
                tail += f"（→ {', '.join(src)} {word}）"
        # 種別未確定・単なる言及は件数だけ。名前を並べても読む手がかりにならない。
        vague = sum(len(rev[i].get(t, [])) for t in ("relates-to", "references"))
        if vague:
            tail += f"（ほか関係{vague}件・種別未確定）"
        rows.append(f"- **{i}** [{d.get('status', '?')}] {d.get('title', '')}{tail}")
        # 「何を変えたか」が書いてある修正だけ、本文を開かずに読めるよう展開する。
        for typ in NAMED:
            for src, note in rev[i].get(typ, []):
                if note:
                    rows.append(f"  - ← {src}: {note}")
    return HEADER + "\n".join(rows) + "\n"


def main() -> int:
    check_only = "--check" in sys.argv
    files = load()
    rev = incoming(files)
    stale = write_back(files, rev, check_only)
    text = build(files, rev)

    if check_only:
        problems = []
        if stale:
            problems.append(f"逆引きの欄が導出値とずれている {len(stale)}件: {', '.join(stale[:3])}…")
        if not INDEX.exists() or INDEX.read_text() != text:
            problems.append("索引が古い")
        if problems:
            print("; ".join(problems) + "。python3 scripts/gen_decisions_index.py を走らせること")
            return 1
        return 0

    INDEX.write_text(text)
    note = f"・逆引きを書き戻し {len(stale)}件" if stale else ""
    print(f"生成: {INDEX.relative_to(ROOT)}（{len(text.splitlines())}行）{note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
