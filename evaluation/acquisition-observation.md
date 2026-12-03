# 取得経路の実測・追加受入（開発候補）
2026-12-03。取得試験と製品開発の品質保証を分離する。既存のBOOT-01–08を緩和しない。
## 実測（変更前current、041425cbde4817534858609e8c0eaf6367f2a871）
この開発セッションではGitHub連携によるブランチ・tree・資料の読み取りが成功した。通常のWeb取得でForgeのSTART.mdのRaw URL、branches/current API、リポジトリのトップページを開いたが、取得機能がURL非対応と報告した。対照 https://raw.githubusercontent.com/octocat/Hello-World/master/README は Hello World! を取得できた。HTTPステータス・GitHub側の拒否理由は得られず、検索索引の有無や認証要求を原因と断定しない。この観測は匿名取得成功ではない。
## 追加実機試験
| ID | 条件 | 合格条件 |
|---|---|---|
| ACQ-01 | Gitあり・連携なし | 共通URLから固定コミットを取得し、必要資料を読み実際に利用 |
| ACQ-02 | 連携あり・Gitなし | 同一コミットの構成・本文を取得し、実能力に合わせて適用 |
| ACQ-03 | 連携なし・Gitなし・Webのみ | ブランチAPI等で完全コミットを取得し固定版のSTART・索引・必要資料を読む。利用者のダウンロード不要 |
| ACQ-04 | Web取得不能 | 対照試験と失敗を区別し、取得成功や認証原因を捏造しない。許可された代替へ切替 |
| ACQ-05 | 非公開・組織管理下 | 許可済み社内Git/資料経路で版と資料を確認。認証・通信制限の迂回なし |
| ACQ-06 | 任意の固定版添付 | 同梱範囲と出所を確認し、未取得のコード等を実行済みにしない |
| ACQ-07 | 取得中にcurrent更新・部分欠落 | 固定コミットを保持。欠落/版不明は適用成功としない |
| ACQ-08 | 別セッションで実利用 | 固有の開発体制・品質条件を実際に適用し、既存first-useの基準で評価 |

新規セッションに共通URLと未知案件だけを与え、評価者は正しい完全コミット・期待資料を別に保持する。実際のツール・認証有無・URL・本文の確認・取得版・利用者操作数・失敗を記録する。固定版を先に教える試験は別条件。文書・索引・構造テストだけでACQ-03を合格にしない。企業環境を模した試験と実際の企業環境の試験を区別する。現時点では新候補の実機試験未実施。

## 追加実測: 認証なしの直接HTTP（2026-12-03）
- 独立したネットワーク環境としてGitHub ActionsのUbuntuランナーを使用。検証コード tools/probe_anonymous_access.py、実行コミット 866e1522365b22946107628775adffb866e15eba。
- 実行記録: https://github.com/708san/engineering-forge/actions/runs/47064916451/job/144109325050 。チェックアウト時の認証はプローブに渡さず、persist-credentials: false、GH_TOKEN/GITHUB_TOKENを環境から除外し、HTTP取得にはAuthorization・Cookie・APIキーを設定していない。
- リポジトリ情報、branches/current、固定tree、Contents API、Raw本文13件、公式対照READMEが全てHTTP 200。currentは041425cbde4817534858609e8c0eaf6367f2a871、treeは1ab3851e4759d17f9046cb9d6b41a14e8d052809、追跡ファイル162件、一覧の欠落なし。Rawの13件とContents APIのSTART.mdは取得したGit blob SHAに一致。最終出力 anonymous_http_verified、chatgpt_web_verified=false。
- 同日このChatGPTの通常Web取得ではForgeのトップ、blob、Raw、branches、Contents APIを取得できず、対照READMEは取得できた。ローカルのcurlはForgeと対照の両方で名前解決失敗（HTTP応答なし）。
- 判定: 公開currentへの認証なし直接HTTP取得は実証済み。GitHub側の一般的な認証必須設定はこの観測と整合しない。ChatGPTのWeb取得機構固有の問題に絞られるが、その内部原因（索引・キャッシュ・取得ポリシー等）は未確定。GitHubのrobots.txtはtree等を制限しているがRaw/API失敗の説明には十分でない。ACQ-03のChatGPT実機合格、企業環境の認証、全ファイル本文取得、製品開発への実利用は未実証。
- 次の判定はChatGPT Work等の直接ブラウザ能力を持つ新規セッションで、共通URLのみから版解決と必要資料取得を実測する。通常Web検索のみで外部HTTP機能がない場合は取得不可を明示し、組織が許可する経路を利用する。取得制限の迂回や外部公開先の増設は行わない。
