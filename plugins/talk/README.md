# talk

Claude Code のセッションが、codex や grok を会話の相手にして、レビューや調査をファイルの往復で進めるためのプラグイン。

## 何をするか

1. 相手 (codex / grok) を tmux の新しい窓で、対話モードの CLI として起動する
2. claude と相手が、`001-claude.md`、`002-codex.md` … と番号つきのファイルに交互に発言を書く。claude の発言は、窓へ入力として送って渡す
3. 相手の返答は、背景で動く待ちのスクリプトが拾い、claude のセッションを呼び戻す
4. 続く 2 つの発言が両方 `stance: agree` になるか、往復が上限 (既定 20) に達したら、窓を閉じて終わる

| 目的 | 相手 | 使うとき |
|---|---|---|
| `review` | codex | 設計・コード・文書のレビュー、実装が設計どおりかの確認 |
| `research` | codex | web 検索が要る調査 |
| `research` | grok | X の検索が要る調査 |

相手が書けるのはセッションのディレクトリと `/tmp` だけにしてある (codex は `workspace-write` の sandbox、grok は `workspace` の sandbox)。repo は読むだけ。

セッションは使う側の repo の `.talk/sessions/` に置く。`.talk/` には中身を全部無視する `.gitignore` を置くので、repo の `.gitignore` は書き換えない。

## 必要なもの

- tmux (claude のセッションが tmux の中で動いていれば、その server に窓を作る)
- codex CLI (`codex`) / Grok Build (`grok`)。使う方だけでよい
- 使う repo を、相手が信頼済みにしていること。どちらも初回はフォルダの信頼の確認で止まり、sandbox の中では信頼を保存できない。repo ごとに一度、sandbox なしで相手を起動して信頼を選ぶ (`codex` は「Trust and continue」、`grok` は `y`)

## 使い方

repo から使うように登録する:

```bash
cd <repo>
claude plugin install talk@claude-skills --scope project
```

スキル `talk` の手順に従って claude が使う。「codex にレビューさせて」「codex に調べてもらって」「grok で X を調べて」などで呼ばれる。

## 設定と変え方

| 変えたいもの | 場所 |
|---|---|
| 往復の上限、相手に足す引数 (reasoning effort など) | `config.sh` |
| 終わる条件の判定 | `bin/judge.sh` の `ended_after` |
| 相手ごとの起動のしかたと、画面の読み取りに使う正規表現 | `agents.sh` |
| 相手に渡す手順 | `BRIEF.md` (共通)、`modes/{目的}.md` |

plugin は commit ごとに cache へ写して使われるので、直したら commit し、`claude plugin marketplace update claude-skills` と `claude plugin update talk@claude-skills` で入れ直す。
