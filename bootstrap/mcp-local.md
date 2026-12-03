# ローカルMCPの利用（開発候補）
MCP = Model Context Protocol（AIと外部データ・ツールを接続する共通規格）。必須ではない。
信頼済みのForgeソースを別作業領域に取得し、固定版を確認する。Python 3.11以上とGitが必要。依存は専用仮想環境に requirements-mcp.txt から導入（外部パッケージ取得は組織の許可に従う）。SDK 1.x の公式資料: https://py.sdk.modelcontextprotocol.io/v1/ 。
対応するホストのローカル標準入出力（stdio）MCP設定に、仮想環境のPythonの絶対パスをcommand、argsを ["-B", "/信頼済みForge/forge_mcp.py", "--ref", "固定コミット"] として登録する。パスは実環境に置換。勝手にインストール・登録・更新しない。ChatGPTの全プランでローカルMCPが使えるとは仮定しない。
サーバーは起動時にローカルGitのコミットを一度だけ解決する。以降は同一版の資料だけを返す。リモートcurrentとの一致は未検証。接続後、get_version → get_start → 必要資料のread_resourceを行う。list_resourcesは取得可能な一覧、search_knowledgeは文字列検索であり意味検索ではない。get_capabilitiesで実装済み機能を確認。
版不一致・対象外パスは拒否。対象プロジェクトへの読み書き、ネットワーク呼出、任意コード実行は提供しない。起動時に固定コミットと検証器関連の実行ファイルの内容一致を観測できる場合のみ、validate_blueprint（設計JSONの構造・基準比較）とget_progress（提供された進捗台帳の検査）を追加する。対象ファイルのパスは受け付けず、入力JSONは128 KiBまで、基準比較の有無を明示する。構造合格は承認・実機検証ではなく、進捗の対象版は提供値であり観測済みではない。検証器の内容一致は実行の真正性・権限・隔離を保証しない。検証・更新・ホスト実利用は別途。標準入出力のクライアント通信試験は tests/mcp_stdio_smoke.py。
