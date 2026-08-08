#!/usr/bin/env python3
"""セッション起動時に1回叩く。プロジェクトの現在地の把握は、これ1本で足りるようにする。

  python3 scripts/brief.py

**目的は記憶させることではなく、セッションを失っても現在地を再構成できるようにすること**。
だから出すものは「再構成に要る最小限」に限り、最後にその読書量を数字で出す。

出すもの:
  1. 構造検査（scripts/check.py）の結果
  2. 前セッション以降に変わった決定（git の差分から機械的に。索引の通し読みは廃止——
     旧 DECISIONS_INDEX.md 6,037行の毎回読みが最大の固定コストだった）
  3. 前回の作業地点（最後のコミットと未コミットの変更。保存せず毎回 git から作る）
  4. docs/tasks.md の全文（毎回読む唯一の作業文書。冒頭の「現在の段階」が現在地）
  5. この起動で読ませた行数（**測らない目標は掲げない**）

「前セッション」の目印は var/brief_last_commit（git 管理外）。表示のあと HEAD に進める。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARK = ROOT / "var" / "brief_last_commit"
DECISIONS = ROOT / "docs" / "decisions"


def git(*args: str) -> str:
    # core.quotepath=false: 日本語ファイル名をエスケープさせない（引用符で包まれるとパス照合が外れる）
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args], cwd=ROOT, capture_output=True, text=True
    ).stdout


_read_lines = 0


def out(s: str = "") -> None:
    """出力しながら行数を数える。**再構成にかかるコストを毎回測るため**。

    この体系の目的は「セッションを失っても現在地を再構成できること」なので、
    再構成に要る読書量は目標そのものの指標になる。測らない目標は掲げない。
    """
    global _read_lines
    _read_lines += max(1, len(str(s).splitlines()))
    print(s)


def title_of(rel: str) -> str:
    p = ROOT / rel
    if not p.exists():
        return "（削除済み）"
    # 題名は1行に収まる。[^\n]* にしないと、後ろの行にある引用符（amends の要点など）まで
    # 飲み込んで、決定1件の表示にフロントマター数行が混ざる（実運用で踏んだ）。
    m = re.search(r'^id: (D-\d{5})$.*?^title: "([^\n]*)"$', p.read_text(), re.M | re.S)
    return f"{m.group(1)} {m.group(2)}" if m else rel


def body_of(text: str) -> str:
    """フロントマターを外し、「## 追記」節より前の本文を返す（check.py と同じ扱い）。"""
    m = re.match(r"^---\n.*?\n---\n", text, re.S)
    if m:
        text = text[m.end():]
    return text.split("\n## 追記", 1)[0].rstrip()


def frontmatter_only(ref: str, rel: str) -> bool:
    """ref 時点と比べて、変わったのがフロントマターだけか。

    修正関係（amended-by）は生成が全ファイルに書き戻すので、これを分けないと
    書き戻すたびに全件が「変わった決定」に見えて差分読みが埋まる。
    """
    old = git("show", f"{ref}:{rel}")
    now = (ROOT / rel).read_text() if (ROOT / rel).exists() else ""
    return bool(old) and bool(now) and body_of(old) == body_of(now)


def main() -> int:
    out("== 検査 ==")
    r = subprocess.run([sys.executable, "scripts/check.py"], cwd=ROOT, capture_output=True, text=True)
    out((r.stdout + r.stderr).strip() or "ok")

    out("\n== 前セッション以降に変わった決定 ==")
    head = git("rev-parse", "HEAD").strip()
    last = MARK.read_text().strip() if MARK.exists() else ""
    changed: list[str] = []
    if last and last != head and git("cat-file", "-t", last).strip() == "commit":
        # -M と --name-status: リネームを1行で受け取り、末尾の列（新しいパス）だけ取る。
        # 旧パスを拾うと、実在しないファイルを「削除済み」と表示してしまう（実運用で踏んだ）。
        for line in git("diff", "-M", "--name-status", f"{last}..HEAD", "--", "docs/decisions").splitlines():
            path = line.split("\t")[-1]
            if path.endswith(".md"):
                changed.append(path)
    elif not last:
        out("（目印が無い＝この環境で初回。直近の決定5件だけ示す）")
        changed = sorted(str(p.relative_to(ROOT)) for p in DECISIONS.glob("[0-9]*.md"))[-5:]
    uncommitted = []
    for line in git("status", "--porcelain", "docs/decisions").splitlines():
        path = line[3:]                      # 先頭2文字は状態、3文字目は空白
        if " -> " in path:                   # リネームは「旧 -> 新」
            path = path.split(" -> ", 1)[1]
        if path.endswith(".md"):
            uncommitted.append(path)
    # 本文が変わったものだけ名前で挙げ、修正関係の記録だけの変更は件数に畳む。
    fm_only = 0
    for f in sorted(set(changed)):
        if "INDEX" in f:
            continue
        if last and frontmatter_only(last, f):
            fm_only += 1
            continue
        out(f"- {title_of(f)}")
    for f in sorted(set(uncommitted)):
        if "INDEX" in f:
            continue
        if frontmatter_only("HEAD", f):
            fm_only += 1
            continue
        out(f"- {title_of(f)}（未コミット）")
    if fm_only:
        out(f"（ほか {fm_only}件は修正関係の記録だけの変更。本文は変わっていないので開かなくてよい）")
    if not changed and not uncommitted:
        out("（変更なし）")
    out("読み方: 上の決定だけ本文を開く。一覧が要るときは docs/decisions/INDEX.md（1決定1行）。")

    MARK.parent.mkdir(exist_ok=True)
    MARK.write_text(head + "\n")

    # 決定にもタスクにも書くほどではない「作業途中の痕跡」は、ここが唯一の手がかりになる。
    # ファイルに保存せず毎回 git から作る——保存すると、それ自体が古くなる写しになる。
    out("\n== 前回の作業地点（git から毎回導出。保存はしない）==")
    last_commit = git("log", "-1", "--format=%h %ar 「%s」").strip()
    out(f"最後のコミット: {last_commit or '（なし）'}")
    dirty = [ln for ln in git("status", "--porcelain").splitlines()
             if ln and "docs/decisions/" not in ln]
    if dirty:
        out(f"未コミットの変更 {len(dirty)}件——**ここで手が止まっている可能性がある**:")
        for ln in dirty[:8]:
            out(f"  {ln}")
        if len(dirty) > 8:
            out(f"  （ほか {len(dirty) - 8}件）")
    else:
        out("未コミットの変更: なし（区切りのついた状態）")

    out("\n== docs/tasks.md ==")
    out((ROOT / "docs" / "tasks.md").read_text().rstrip())
    out("\n== 次にやること ==")
    out("タスク表に従う。表と各節が、次にやることの唯一の出所。")
    print(f"\n（この起動で読んだ量: {_read_lines}行。決定 {len(list(DECISIONS.glob('[0-9]*.md')))}件に対して"
          f"固定で読む量が増え続けていないかを、この数字で見る）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
