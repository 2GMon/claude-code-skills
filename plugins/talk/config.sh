# 会話の設定。bin/ のスクリプトが source する。
# 終わる条件の判定そのものは bin/judge.sh の ended_after にある。相手ごとの起動のしかたは agents.sh。

# 往復の上限。1 往復 = claude の発言 1 つ + 相手の返答 1 つ。
# 発言の番号は 3 桁 (999 まで) なので、追認の 1 発言を足しても収まる 499 までにする
MAX_ROUND_TRIPS="${MAX_ROUND_TRIPS:-20}"
if [[ ! "$MAX_ROUND_TRIPS" =~ ^[1-9][0-9]{0,2}$ ]] || (( MAX_ROUND_TRIPS > 499 )); then
  echo "MAX_ROUND_TRIPS は 1〜499 の 10 進整数 (先頭に 0 を付けない): '$MAX_ROUND_TRIPS'" >&2
  exit 2
fi

# 相手の画面がこの秒数変わらなければ、止まっているとみなして wait.sh が stalled を出す
STALL_SEC=1800

# 相手がフォルダの信頼の確認で止まったら、post.sh が「信頼する」を選んで先へ進める (1) か、止めて人間に任せる (0)。
# 信頼すると、相手はその repo の AGENTS.md・hook・MCP などの設定を読んで実行する。他人の repo で使うなら 0 にする。
# codex は選んだ信頼が ~/.codex/config.toml に残るので repo ごとに 1 回、grok は sandbox の中では残らないので起動のたびに答える
AUTO_TRUST="${AUTO_TRUST:-1}"

# codex に足す引数。~/.codex/config.toml の既定 (reasoning effort low) はレビューにも調査にも浅いので上げる
CODEX_ARGS=(-c 'model_reasoning_effort="high"')
# grok に足す引数。~/.grok/config.toml の既定で reasoning effort は high
GROK_ARGS=()
