# ローカルMCPの利用（開発候補）
MCP = Model Context Protocol（AIと外部データ・ツールを接続する共通規格）。必須ではない。
信頼済みのForgeソースを別作業領域に取得し、固定版を確認する。Python 3.11以上とGitが必要。依存は専用仮想環境に requirements-mcp.txt から導入（外部パッケージ取得は組織の許可に従う）。SDK 1.x の公式資料: https://py.sdk.modelcontextprotocol.io/v1/ 。
対応するホストのローカル標準入出力（stdio）MCP設定に、仮想環境のPythonの絶対パスをcommand、argsを ["-B", "/信頼済みForge/forge_mcp.py", "--ref", "固定コミット"] として登録する。パスは実環境に置換。勝手にインストール・登録・更新しない。ChatGPTの全プランでローカルMCPが使えるとは仮定しない。
サーバーは起動時にローカルGitのコミットを一度だけ解決する。以降は同一版の資料だけを返す。リモートcurrentとの一致は未検証。接続後、get_version → get_start → 必要資料のread_resourceを行う。list_resourcesは取得可能な一覧、search_knowledgeは文字列検索であり意味検索ではない。get_capabilitiesで実装済み機能を確認。
版不一致・対象外パスは拒否。対象プロジェクトへの読み書き、ネットワーク呼出、任意コード実行は提供しない。起動時に固定コミットと検証器関連の実行ファイルの内容一致を観測できる場合のみ、validate_blueprint（設計JSONの構造・基準比較）とget_progress（提供された進捗台帳の検査）を追加する。対象ファイルのパスは受け付けず、入力JSONは128 KiBまで、基準比較の有無を明示する。構造合格は承認・実機検証ではなく、進捗の対象版は提供値であり観測済みではない。検証器の内容一致は実行の真正性・権限・隔離を保証しない。検証・更新・ホスト実利用は別途。標準入出力のクライアント通信試験は tests/mcp_stdio_smoke.py。

## 統合・引き継ぎ（開発候補）
compare_skills_manifest は同梱 SOURCE.json とサーバー側の全期待ハッシュを照合する。実際のインストール済みバイトを検査しないので、必要なら既存 check-package による別検査を行う。版違い・欠落・余分・内容ハッシュ不一致を区別する。
verify_handoff と check_change_impact は既存の引き継ぎ・影響検査の純粋処理部分を再利用。対象環境で許可済みのローカル手段で採取した SHA-256 の対応表を入力する。対象ファイルの実読取や真偽確認はMCPでは行わず、権限・変更の網羅性・正式承認は証明しない。検証機能は固定版のコード一致を起動時に観測できる場合のみ提供。

検査済みSkills ZIPを参照する --package / --commit / --sha256 起動方式も利用可能。ソース参照時のGit取得は不要だが、信頼済みサーバーコード・依存の導入は必要。この方式は資料・検索・出所照合のみ（検査ツールなし）。[delivery-update.md](delivery-update.md) を参照。
