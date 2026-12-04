# 配布方法（v0.11-dev）
## URL参照（既存の標準）
取得手順は [acquisition.md](acquisition.md)。GitHub連携・ダウンロードを必須とせず、許可済み社内資料にも対応する。配布用ZIPは任意でソース全体ではない。
ChatGPT、Codexにリポジトリと START.md を示す。書込・コマンド・ネイティブSkillの利用能力は環境ごとに確認する。これが基本であり、プラグインは必須ではない。
## 任意の配布用プラグイン
OpenAIの公開仕様にある portable Agent Plugins の skill-only 構造を採用する（公式資料 https://developers.openai.com/plugins/build/plugins 、https://developers.openai.com/plugins/concepts/skills ）。インストール可否・審査・利用可能な画面は未検証。
信頼できる基盤のGitチェックアウトから次を実行する（Python 3.11以上、Git）。
    python3 -B forge.py pack --ref HEAD --output engineering-forge.zip
対象の固定コミットを指定することもできる。生成物は新規ZIPのみ。コミットから明示した基盤文書・Skillsを選んで同梱し、未コミット編集、対象プロジェクト、履歴、認証情報、実行スクリプトを含めない。選択された文書に機密がないことは別途レビューする。既存ファイルを上書きしない。
ZIPのrootに plugin.json と skills/engineering-forge/SKILL.md があり、同梱文書は skills/engineering-forge/references/ にある。SOURCE.json は取得元コミットと内容ハッシュを記録する（署名ではない）。複数の元Skillを参照資料として同梱し、ネイティブに有効なのは単一入口を想定する。プロジェクトごとの専用Skillやエージェントを一律生成しない。
ホストのローカル/リポジトリマーケットプレイス等の利用可能な導入方式に従い、必要なら展開して試用する。公開提出、マーケットプレイス登録、インストール、権限変更はこのツールでは行わない。ネイティブ読込と実際の開発は別途実機試験。ホストが対応しない場合はURL参照を使う。

## 共通契約とローカルMCP（開発候補）
[distribution-contract.md](distribution-contract.md) を参照。任意の読み取り専用ローカルMCPは [mcp-local.md](mcp-local.md)。ホスト実機・統合配布・リモート提供は未検証。

## 統合プラグイン（preview.12試用候補）
共通の複合配布候補には Skills単独ZIP、最小MCPランタイムZIP、ローカル統合ZIPを含む。統合版は portable Agent Plugins の root plugin.json / mcp.json / skills/ 形式を使用。OpenAI公式: https://developers.openai.com/plugins/build/plugins および https://developers.openai.com/plugins/deploy/desktop-only （2026-12-04確認）。Skills単独と統合版は別のプラグイン識別子とし、同梱のSkill本文・参照資料・元SOURCE.jsonは変更しない。SOURCE.jsonは元Skills ZIPを指し、統合版の上書きしたplugin.jsonを指さない。統合版の全体ハッシュは複合配布マニフェストで照合する。
ローカル統合版は管理者が信頼済みPython3.11以上と requirements-mcp-runtime.txt の依存を準備した環境で使用。mcp.jsonの python3 がその実行環境を選ぶことを確認する。未確認の自動インストールやPATH変更を行わない。ローカルサーバーは同梱の元Skills ZIPと完全SHA・ハッシュに固定され、対象案件アクセス・更新ツールを提供しない。対応ホストでの実際の登録・起動は未検証。公開ディレクトリへのローカルMCP提出は承認済み組織に制限される。
リモート統合版は、管理者が別途運用・承認済みのHTTPS/OAuth（委任認可）エンドポイントを用意した場合のみ python -B forge.py remote-plugin <複合配布ディレクトリ> --commit <SHA> --manifest-sha256 <SHA256> --remote-url <URL> --output <新規ZIP> で生成可能。接続先の検証・公開・認可は行わない。秘密を同梱しない。共有秘密による既存のローカルHTTPサーバーはOAuthサービスではないため、そのままリモート統合版の接続先にしない。接続後は同梱版との照合が必要。外部サービスのプラン・権限・審査に従い、使えない場合は他経路を選ぶ。品質基準は同じ。

### 実際のホスト登録・更新
ChatGPTデスクトップ/Codexの対応するローカルマーケットプレイス機能を使う場合は、検査済み配布物を管理者専用の版別領域に展開し、実際のホストの案内に従って登録する。公式手順 https://developers.openai.com/plugins/build/plugins 。ローカル登録は公開ディレクトリ登録と別。ホストがキャッシュしたコピーから起動することがあるため、元ファイルの差し替えだけを更新済みとみなさない。再登録/更新後に実際に利用するSOURCE.json、MCPのget_versionと必要資料を照合。既存案件は固定版を維持できる別設定または保存された対象側資産を使う。Skills単独の公開プラグイン更新は同じ識別子と更新した版番号を使う。公開提出・審査・公開操作は別工程（https://developers.openai.com/plugins/deploy/submission）。通常のChatGPTでの接続権限はプラン・組織設定に依存し、利用不可なら別経路で同じ基準を適用する。
