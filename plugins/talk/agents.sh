# 会話の相手 (codex / grok) ごとの違いを、このファイルだけに置く。bin/ のスクリプトが source する。
# 相手を足すときは、ここに case の枝を 1 つ足す (bin/start.sh は agent_vars で名前を確かめる)。
#
# agent_vars AGENT で次の変数を決める。どれも tmux の画面 (capture-pane) に当てる正規表現:
#   AGENT_TRUST_RE    フォルダの信頼の確認で止まっている (信頼を保存していない)
#   AGENT_TRUST_KEY   その確認で「信頼する」を選ぶキー (tmux send-keys に渡す名前)
#   AGENT_INPUT_RE    入力欄の行。send.sh が、送った文がここに残っていないかで送信を確かめる
#   AGENT_BLOCKED_RE  応答が安全チェックで止められた。空なら見ない
# agent_exec AGENT DIR PROMPT は、DIR を cwd にし、書ける範囲を DIR (と /tmp など) に絞って相手を起動する。

agent_vars() {
  case "$1" in
    codex)
      AGENT_TRUST_RE='Trust this folder'
      # 選択肢の 1 番目が「Trust and continue」で、最初からそこにカーソルがある
      AGENT_TRUST_KEY=Enter
      AGENT_INPUT_RE='^›'
      AGENT_BLOCKED_RE='^ⓘ This content can’t be shown'
      ;;
    grok)
      AGENT_TRUST_RE='Do you trust the contents of this directory'
      AGENT_TRUST_KEY=y
      # 入力欄は枠の中の「❯」の行。送った文は枠の外に「❯」付きで履歴として出るので、枠の中だけを見る
      AGENT_INPUT_RE='^ *│ ❯'
      AGENT_BLOCKED_RE=''
      ;;
    *) echo "会話の相手は codex か grok: '$1'" >&2; return 2 ;;
  esac
}

agent_exec() {
  local agent="$1" dir="$2" prompt="$3"
  case "$agent" in
    codex)
      # --search が無いと web 検索の tool が使えない。検索は OpenAI 側で走るので sandbox のネットワーク制限を受けない
      codex -C "$dir" -s workspace-write -a never --search \
        -c check_for_update_on_startup=false \
        "${CODEX_ARGS[@]}" "$prompt"
      ;;
    grok)
      # workspace の sandbox は cwd と ~/.grok と /tmp にだけ書ける。web 検索・X 検索のためネットワークは通す。
      # フォルダの信頼は sandbox の中では保存されないので、起動のたびに確認が出る (AUTO_TRUST なら post.sh が答える)
      grok --sandbox workspace --cwd "$dir" --always-approve "${GROK_ARGS[@]}" "$prompt"
      ;;
  esac
}
