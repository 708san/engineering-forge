# 管理者向け配布保管・導入設定（開発候補）
配布管理はMCP外で行う。信頼済み管理用Forgeソースを使い、管理者専用の実ディレクトリを用意する。取得した複合配布候補の完全コミットとマニフェストのSHA-256を別の信頼できる経路から取得する。同梱の自己申告だけで信頼しない。候補か公開版か、承認・組織内配布の可否は別途判断する。
## 版ごとの保管
python -B forge.py distribution-store stage --store <既存保管先> --candidate <取得済み配布ディレクトリ> --commit <SHA> --manifest-sha256 <SHA256>
保管先/<完全SHA>/assets と runtime に許可済み配布物だけを新規作成。コピー後に内容照合し、展開済みランタイムをアーカイブと照合してから STAGED.json を作る。同じ版を上書きしない。途中失敗したディレクトリは有効な版とせず、管理者が安全を確認して別の場所で再準備する。保管先は信頼された管理者のみが変更できる設定とする。読み取り専用ファイルシステム・プロセス隔離・同時悪意ある変更への防御は別途必要。
distribution-store verify は指定版の全資産・展開コードを照合。新規案件は管理者が確認した推奨版を選び、既存案件の固定版がある場合は維持する。distribution-store select --recommended <SHA> [--project-pin <SHA>] は選択案の返却だけで、ネット接続・有効化・対象書換は行わない。旧版が利用不能なら明示し、勝手に新版へ切り替えない。
## Codex等への導入
組織が許可する信頼済みPython仮想環境を版別に作り、runtime/requirements-mcp-runtime.txt の依存を導入する。コマンドはインストールを自動実施しない。
python -B forge.py distribution-store config --store <保管先> --commit <SHA> --manifest-sha256 <SHA256> --python <仮想環境Pythonの絶対パス> --format codex
検証済み版に限定したTOML設定案を標準出力に返す。Codex公式の構成リファレンス https://developers.openai.com/docs/config-file/config-reference を参照。完全SHAを含むサーバー名、固定された引数、作業ディレクトリ、7ツールの許可一覧を生成。利用者・管理者が既存設定と衝突や組織ポリシーを確認して登録する。--format json は汎用mcpServers形式の設定案（対応はホスト依存）。両形式とも自動登録・起動・承認・権限付与はしない。複数版の設定を同時に生成できるが、一案件では固定版だけを利用する。新旧の実プロセスの並行試験と実際のCodex/ChatGPT起動は区別する。
最小MCPは保管・展開・導入の管理コードを含まず、Gitや対象案件にアクセスするツールもない。HTTPの外部公開・利用者認証・公開先は別工程。
