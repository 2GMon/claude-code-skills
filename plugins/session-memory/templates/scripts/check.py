#!/usr/bin/env python3
"""文書体系の構造検査。

  python3 scripts/check.py          # 全部の検査を走らせて報告
  python3 scripts/check.py --hook   # Stop フック用。問題があるときだけ stderr に出して exit 2

見るのは「内容の写しの鮮度」ではなく構造だけ。写しそのものを書き込み規則で禁止したので、
写しの鮮度を照合する検査（旧 check_state の写した数字・旧 check_thresholds）は持たない。

検査:
  1. 行数上限 — CLAUDE.md ≤ 100行・docs/tasks.md ≤ 150行（肥大は役割の混在の症状。過去に状態の文書が9倍に膨れた）
  2. 決定ファイルの不変性 — コミット済みの本文（フロントマターと「## 追記」節以外）を変えていないか。
     ファイル名の変更は id の付け替えに伴うぶんだけ許す（それ以外の本文差分は弾く）
  3. 決定ファイルの体裁 — フロントマターの必須キー・status の語彙・id とファイル名の一致・**id の重複**
     （実運用では id の重複が179件目まで検知されずに残っていた）
  4. 決定どうしの関係 — 型の語彙・向き（必ず自分より若い番号）・相手の実在・
     **amends には「何を変えたか」が添えてあるか**。逆向きは生成物なので手で書かない
  5. 参照の解決 — 文書中の D-NNN が実在するか
  6. タスク表 — 状態の語彙・閉じ方の形式・「閉じる条件が既に満たされているのに行が残っていないか」
  7. 索引の鮮度 — INDEX.md と各ファイルの逆引きの欄が導出値と一致するか
  8. 現在地の入口 — 「現在の方針」「現在の段階」の各行が決定番号を持つか・参照が古すぎないか。
     **この体系の目的は記憶ではなく、セッションを失っても現在地を再構成できること**
  9. 生成が実際に走るか — 索引の生成を実行して確かめる。**検査が全部 ok でも生成だけが
     例外で落ちていることがある。** 測定記録などの層を足したら、その生成もここに足すこと。
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DECISIONS = ROOT / "docs" / "decisions"
TASKS = ROOT / "docs" / "tasks.md"

SIZE_LIMITS = {"CLAUDE.md": 100, "docs/tasks.md": 150}
STATUSES = {"accepted", "superseded", "on-hold", "deprecated"}
TASK_STATES = {"未着手", "進行中", "検証待ち", "保留"}
# 決定どうしの関係の型。amends は「何を変えたか」を必ず添える
RELATION_TYPES = {"amends", "supersedes", "depends-on", "references", "relates-to"}
# 生成が書き戻す欄。手で書かせない
DERIVED_FIELDS = ("amended-by", "depended-on-by")

problems: list[str] = []


def say(msg: str) -> None:
    problems.append(msg)


def git(*args: str) -> str:
    # core.quotepath=false: 日本語ファイル名をエスケープさせない（引用符で包まれるとパス照合が外れる）
    return subprocess.run(
        ["git", "-c", "core.quotepath=false", *args], cwd=ROOT, capture_output=True, text=True
    ).stdout


def body_of(text: str) -> str:
    """フロントマターを外し、「## 追記」節より前の本文を返す。"""
    m = re.match(r"^---\n.*?\n---\n", text, re.S)
    if m:
        text = text[m.end():]
    return text.split("\n## 追記", 1)[0].rstrip()


def frontmatter(text: str) -> dict:
    # amends は「相手 → 何を変えたか」の対応表なので、行を割るだけの読み方では取れない。
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    try:
        d = yaml.safe_load(m.group(1))
    except yaml.YAMLError as e:
        return {"_error": str(e).splitlines()[0]}
    return d if isinstance(d, dict) else {}


def check_sizes() -> None:
    for rel, limit in SIZE_LIMITS.items():
        p = ROOT / rel
        if not p.exists():
            say(f"{rel} が無い")
            continue
        n = len(p.read_text().splitlines())
        if n > limit:
            say(f"{rel} が {n}行（上限{limit}）。役割の混在か写しを疑うこと")


def check_decision_files() -> tuple[set, int, dict]:
    ids: set[str] = set()
    owner: dict[str, str] = {}   # id -> 最初にその id を名乗ったファイル名（重複の検出用）
    relations: dict[str, list] = {}
    max_num = 0
    for p in sorted(DECISIONS.glob("[0-9]*.md")):
        fm = frontmatter(p.read_text())
        if fm.get("_error"):
            say(f"decisions/{p.name}: フロントマターが YAML として読めない（{fm['_error']}）")
            continue
        did = fm.get("id", "")
        if not re.fullmatch(r"D-\d{6}", str(did)):
            say(f"decisions/{p.name}: id が読めない")
            continue
        num = int(did[2:])
        if did in owner:
            say(f"decisions/{p.name}: id {did} が {owner[did]} と重複している。"
                "片方を新しい番号に付け替えること（参照側も一緒に直す）")
        else:
            owner[did] = p.name
        ids.add(did)
        max_num = max(max_num, num)
        if int(p.name[:6]) != num:
            say(f"decisions/{p.name}: ファイル名の連番と id {did} が食い違う")
        if fm.get("status") not in STATUSES:
            say(f"decisions/{p.name}: status '{fm.get('status')}' は語彙に無い（{'/'.join(sorted(STATUSES))}）")
        if fm.get("status") == "superseded" and not fm.get("superseded-by"):
            say(f"decisions/{p.name}: superseded なのに superseded-by が空")
        if not fm.get("date"):
            say(f"decisions/{p.name}: date が無い")

        for field in DERIVED_FIELDS:
            if field in fm and not isinstance(fm.get(field), list):
                say(f"decisions/{p.name}: {field} は生成物。手で書かず gen_decisions_index.py に作らせること")

        rels = fm.get("relations") or []
        if not isinstance(rels, list):
            say(f"decisions/{p.name}: relations は型付きの一覧で書く（いまは {type(rels).__name__}）")
            rels = []
        relations[did] = rels
        for r in rels:
            if not isinstance(r, dict) or "type" not in r or "target" not in r:
                say(f"decisions/{p.name}: relations の要素は type と target を持つこと（{r}）")
                continue
            typ, target = r["type"], str(r["target"])
            if typ not in RELATION_TYPES:
                say(f"decisions/{p.name}: 関係の型 '{typ}' は語彙に無い（{'/'.join(sorted(RELATION_TYPES))}）")
            if typ == "amends" and not (r.get("note") or "").strip():
                say(f"decisions/{p.name}: {target} を amends（結論の一部を変えた）と書くなら "
                    "note に「何を変えたか」を書くこと。書けないなら references か relates-to")
            if not re.fullmatch(r"D-\d{6}", target):
                say(f"decisions/{p.name}: relations の相手 '{target}' が決定番号ではない")
            elif int(target[2:]) >= num:
                say(f"decisions/{p.name}: relations が自分より新しい（または同じ）{target} を指している。"
                    "関係は必ず自分より若い番号へ向く。相手から見た向きは生成物として出る")
    return ids, max_num, relations


def check_relation_refs(ids: set, relations: dict) -> None:
    for did, rels in relations.items():
        for r in rels:
            if not isinstance(r, dict):
                continue
            t = str(r.get("target", ""))
            if re.fullmatch(r"D-\d{6}", t) and t not in ids:
                say(f"{did}: relations が実在しない決定 {t} を指している")


def check_immutability() -> None:
    # -M でリネームを1件の変更として受け取る。id を付け替えるとファイル名も変わるので、
    # これが無いと「決定が削除された」と誤って報告する（id の付け替えで踏んだ）。
    for line in git("diff", "HEAD", "-M", "--name-status", "--", "docs/decisions").splitlines():
        cols = line.split("\t")
        if cols[0].startswith("R") and len(cols) >= 3:
            old_rel, rel = cols[1], cols[2]
        elif len(cols) >= 2:
            old_rel = rel = cols[1]
        else:
            continue
        if not re.search(r"/\d{6}-.*\.md$", rel):
            continue
        now = (ROOT / rel).read_text() if (ROOT / rel).exists() else ""
        if not now:
            say(f"{rel}: コミット済みの決定が削除されている（決定は消さない）")
            continue
        old = git("show", f"HEAD:{old_rel}")
        if old and old_rel != rel:
            # id の付け替えに伴う番号の置換だけは許す。それ以外の本文差分は下で弾く。
            m_old = re.search(r"/(\d{6})-", old_rel)
            m_new = re.search(r"/(\d{6})-", rel)
            if m_old and m_new:
                old_id = f"D-{int(m_old.group(1)):06d}"
                new_id = f"D-{int(m_new.group(1)):06d}"
                if body_of(old).replace(old_id, new_id) == body_of(now):
                    continue
        if old and body_of(old) != body_of(now):
            say(
                f"{rel}: 本文が変わっている。変えてよいのはフロントマターと「## 追記」節だけ。"
                "内容を直したいなら新しい決定を足すこと"
            )


def check_refs(ids: set, max_num: int) -> None:
    targets = [ROOT / "CLAUDE.md", *sorted((ROOT / "docs").rglob("*.md"))]
    for p in targets:
        if "archive" in p.parts or p.parent == DECISIONS:
            continue
        for did in set(re.findall(r"D-\d{6}", p.read_text())):
            if did not in ids and int(did[2:]) <= max_num:
                say(f"{p.relative_to(ROOT)}: 実在しない決定 {did} を参照している")


def check_tasks(ids: set) -> None:
    if not TASKS.exists():
        say("docs/tasks.md が無い")
        return
    rows = re.findall(
        r"^\| *(T-\d+) *\| *(.+?) *\| *(\S+) *\| *(.+?) *\| *(.+?) *\|",
        TASKS.read_text(),
        re.M,
    )
    if not rows:
        say("docs/tasks.md: タスク表の行が1つも読めない（列は id/タスク/状態/依存/完了条件）")
        return
    seen = set()
    for tid, _desc, state, dep, done in rows:
        if tid in seen:
            say(f"tasks.md: {tid} が重複")
        seen.add(tid)
        if state == "完了":
            say(f"tasks.md: {tid} が状態=完了のまま残っている。行と節を消すこと（git が履歴）")
        elif state not in TASK_STATES:
            say(f"tasks.md: {tid} の状態 '{state}' は語彙に無い（{'/'.join(sorted(TASK_STATES))}/完了）")
        for d in re.findall(r"T-\d+", dep):
            if d not in {r[0] for r in rows}:
                say(f"tasks.md: {tid} の依存 {d} が表に無い")
        m = re.fullmatch(r"decision:(D-\d{6})|file:(\S+)|[—\-]", done.strip("` "))
        if not m:
            say(f"tasks.md: {tid} の閉じ方 '{done}' が形式外（decision:D-NNNNNN / file:パス / —）")
        elif m.group(1) and m.group(1) in ids:
            say(f"tasks.md: {tid} の完了条件 {m.group(1)} は既に存在する。終わったなら行を消すこと")
        elif m.group(2) and (ROOT / m.group(2)).exists():
            say(f"tasks.md: {tid} の完了条件 {m.group(2)} は既に存在する。終わったなら行を消すこと")



def check_current_state(ids: set, max_num: int) -> None:
    """「いまどうなっているか」を書いた2つの節を、内容ではなく出所の有無と鮮度で見る。

    この体系の目的は記憶ではなく、**セッションを失っても現在地を再構成できること**。
    再構成の入口はこの2節なので、ここが腐ると起動しても現在地が分からない。
    見るのは2つだけ——①各行が決定番号を持つか（＝出所が辿れるか）
    ②参照している決定が古すぎないか（＝状態が更新されているか）。**内容の正しさは見ない。**
    """
    sections = [
        ("CLAUDE.md「現在の方針」", ROOT / "CLAUDE.md", r"^## 現在の方針.*$", r"^## "),
        ("tasks.md「現在の段階」", TASKS, r"^\*\*現在の段階\*\*", r"^\s*$"),
    ]
    for label, path, start_re, end_re in sections:
        if not path.exists():
            continue
        lines = path.read_text().splitlines()
        body, started = [], False
        for ln in lines:
            if not started:
                if re.match(start_re, ln):
                    started = True
                    # 見出しなら中身ではないが、「**現在の段階**: …」は開始行自体が中身。
                    # ここを外すと最も重要な1行目が検査から抜ける（故障注入で発覚）。
                    if not ln.startswith("#"):
                        body.append(ln)
                continue
            if re.match(end_re, ln):
                break
            body.append(ln)
        body = [ln for ln in body if ln.strip() and not ln.strip().startswith("<!--")]
        if not body:
            say(f"{label} が空。現在地の入口なので、決定番号つきで数行だけ書くこと")
            continue
        for ln in body:
            if not re.search(r"D-\d{6}", ln):
                say(f"{label}: 決定番号の無い行がある——出所が辿れないので写しになる: 「{ln.strip()[:40]}…」")
        refs = [int(m[2:]) for m in re.findall(r"D-\d{6}", "\n".join(body))]
        if refs and max_num - max(refs) > 10:
            say(f"{label}: 参照が D-{max(refs):06d} 止まりで、最新は D-{max_num:06d}（{max_num - max(refs)}件差）。"
                "状態が更新されていない可能性がある")

def check_generated() -> None:
    """生成物が実際に作れるかを、実行して確かめる。

    検査が全部 ok でも生成スクリプトだけが例外で落ちていることがある。
    **測定記録などの層を足したら、その生成もここに足すこと。**
    """
    r = subprocess.run(
        [sys.executable, "scripts/gen_decisions_index.py", "--check"],
        cwd=ROOT, capture_output=True, text=True,
    )
    if r.returncode != 0:
        say(f"decisions/INDEX.md: {(r.stdout + r.stderr).strip()}")


def main() -> int:
    hook = "--hook" in sys.argv
    check_sizes()
    ids, max_num, relations = check_decision_files()
    check_relation_refs(ids, relations)
    check_immutability()
    check_refs(ids, max_num)
    check_tasks(ids)
    check_current_state(ids, max_num)
    check_generated()
    if not problems:
        if not hook:
            print(f"ok（決定 {len(ids)}件・検査9系統）")
        return 0
    out = sys.stderr if hook else sys.stdout
    print(f"問題 {len(problems)}件:", file=out)
    for p in problems:
        print(f"- {p}", file=out)
    return 2 if hook else 1


if __name__ == "__main__":
    sys.exit(main())
