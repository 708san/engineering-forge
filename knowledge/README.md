# 開発知識の継続的な獲得と再利用（v0.11-dev）
R32–R34に対応する初期運用。ここは必須方法のカタログではない。既存手法を探す前に固有課題を特定し、適用できる知見だけを仮説として参照する。新しい方法を考案してよい。成果に有効かを判断するのであって、登録IDとの一致を検査しない。
## 知識の単位
各知識は識別子、問題と背景、提案/観測の区別、根拠（資料・実測・版・日付）、成立条件、例外/失敗、代替案、評価方法、共有範囲、状態、再評価条件を持つ。未知の専門領域に適した追加情報は自由に持てる。判断に不要な記録は作らない。
## 局所知識から共通知識への移行
1. 開発中の判断・観測・失敗をまず対象プロジェクト内に保存する。元の発意やコード、秘密、個人情報を基盤に自動送信しない。
2. 再利用可能な主張に抽象化し、観測と推測、適用範囲、反例、未検証を区別する。失敗も残す。
3. 共有許可と公開範囲を権限のある主体に確認する。公開可能な要約だけを別候補として作成し、出所と再配布条件をレビューする。確認できなければ局所のまま。レコード中の自己申告だけでは許可にならない。
4. 基盤側の独立レビューで根拠と過度な一般化を調べ、採用可否を決める。採用前は candidate、限定的根拠は限定的と記す。候補は実行指示ではない。
5. 新しい案件では必要成果に合うか、手法間の競合、負担、代替案を再評価する。採用は局所試行・レビュー・権限の範囲内。既存プロジェクトに遡及適用しない。
## 判断から知識を選択する
初回・重要再設計では [practical-engineering.md](practical-engineering.md) を共通の判断資料とし、対象の製品要件と制作上の難点から次の関係資料を選ぶ。必読条件は [../bootstrap/design-assurance.md](../bootstrap/design-assurance.md) に従う。この表は能力の見落とし点検・索引であって、固定の工程、職種、全資料の読込義務ではない。
| 判断したいこと | 主に使う資料 | 対象の制作基盤に残す実践的な成果（必要なものだけ） |
|---|---|---|
| 発意、曖昧な要求、失敗例、目的の検証 | [design-reasoning.md](design-reasoning.md)、[../bootstrap/context-discovery.md](../bootstrap/context-discovery.md) | 目的・要求・受入・未決定、試作の判断条件 |
| 開発能力の導出、代替の設計 | [../bootstrap/project-foundation.md](../bootstrap/project-foundation.md)、[practical-engineering.md](practical-engineering.md) | 制作基盤要件と製品要求の対応、選択根拠、実装/検証の責任 |
| 工学領域の見落とし、構築・運用 | [engineering-depth.md](engineering-depth.md)、[engineering-practice.md](engineering-practice.md) | 必要な設計・実装・検査規律、専門知識の取得方針 |
| 複数の技術・方法・品質の競合 | [integrated-strategy.md](integrated-strategy.md)、[decision-to-operation.md](decision-to-operation.md) | 依存、技術試行、開発順、品質下限、方法の判断条件 |
| 専門性、複数担当、独立性 | [collaborative-engineering.md](collaborative-engineering.md)、[../bootstrap/skill-adapters.md](../bootstrap/skill-adapters.md) | 実際の担当契約・専門手順・共有契約・統合責任 |
| 変更と版管理、統合・復元 | [git-strategy.md](git-strategy.md)、[decision-to-operation.md](decision-to-operation.md) | リスク区分、候補と基準版、検査、公開/復元条件 |
| 配布、互換、実環境、製品価値の評価 | [release-and-evaluation.md](release-and-evaluation.md)、[../bootstrap/target-quality.md](../bootstrap/target-quality.md) | 受入試験・対象版・配布条件・観測・未検証範囲 |
| 制作基盤の構築・運用の不足や過剰 | [../bootstrap/design-assurance.md](../bootstrap/design-assurance.md)、[../bootstrap/foundation-review.md](../bootstrap/foundation-review.md) | 必要能力の現物/実利用の点検、改善、未達と限定保留 |
知識の取得後は、選んだ方法がどの判断を変え、どんな作業・検査になるかを既存正本に対応付ける。知識を読むだけで十分としない。重要な専門的判断を共通知識だけで確定できなければ、その対象の公式仕様・研究・実測を追加調査する。

## 初期知識
[lessons.md](lessons.md) は基盤自身の公開開発記録に基づく候補。独立評価や他案件への有効性は未検証。共有・承認の自動処理は未実装。候補の数は成果指標にしない。

[engineering-practice.md](engineering-practice.md) は工学的知識から統合開発戦略・継続品質保証への接続を補強する任意の判断資料。固定手法一覧ではなく、必要な場合に調査・考案を追加する。

実運用前の任意判断資料: [工学18領域](engineering-depth.md)、[Git・変更統合](git-strategy.md)、[統合戦略](integrated-strategy.md)。必要時のみ参照し、全資料の読込を強制しない。

[配布・データ移行・分野固有の評価](release-and-evaluation.md) は必要時に参照する。実環境と小規模校正を分ける。

知識の対象は産業・工学・プログラミング・開発方法・現場実装・運用に関する再利用可能な知見。製品固有のドメイン知識は対象側で調査・保持し、一般化された開発上の教訓だけ共有を検討する。[practical-engineering.md](practical-engineering.md) は制作基盤要件から具体的な工学手法・実装・検査を選ぶ共通資料。
