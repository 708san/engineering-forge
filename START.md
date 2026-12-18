# Engineering Forge — 利用開始入口（v0.18.0-preview.14 を基にした未公開の開発候補）
利用者がこの基盤を使うよう依頼した範囲でのみ、作業ガイドとして参照する。URL参照や記録上の承認は、実際の操作権限・インストール・実行・採用を意味しない。

Forgeの第一の生成物は対象プロジェクト固有の制作基盤である。製品要件を定義し、必要な制作能力を導き、工学的知見で設計・実構築してその基盤で製品を開発する。製品のドメイン知識は対象側で調査する。

## 短い依頼から始める
共通URLと「開発して」「この機能を追加して」「続けて」等の自然言語だけで開始できる。利用者に長いプロンプト、補助コマンド、固定文書構成を要求しない。初回または明示的な基盤更新なら以下の版固定を実行する。既存案件の通常再開なら対象側の入口・現行正本・権限・検証結果を優先し、基盤を無断更新しない。保存可能な場合は次回に必要な入口・判断・品質条件を対象へ実際に保存する。書込不能なら未保存と明示し、最小の引継ぎを提供する。

## 最初に読む（初回・再設計）
**通常の継続作業はこの導入を繰り返さない。** 対象側の入口・現行要件・関連方法・検証・次作業を使い、不足や重要な変更がある場合だけ関連資料を取得する。

初回の設計判断の優先順は、(1) 版と権限・発意の確認、(2) 製品要件と制作基盤要件の導出、(3) 工学知識を使った実現案の比較・体制審査、(4) 対象内への実構築と最初の有意な作業。順序は依存関係であり、要件が未確定なら暫定基盤で調査・試作を進める。全資料を先に読み切る工程は不要だが、該当する必読資料は依存する判断より前に取得する。
配布・初期化の境界は bootstrap/distribution-contract.md。導入済みのSkillsやMCPは固定版を照合し、異なる版を混在させない。
取得経路は [bootstrap/acquisition.md](bootstrap/acquisition.md)。Gitを優先し、連携なしの場合は認証不要のWeb取得を試す。版の固定と必要資料の取得を別々に確認する。構成は [INDEX.md](INDEX.md) または固定版のtreeから探索する。
1. 共通利用URL https://github.com/708san/engineering-forge/tree/current を渡されたら、currentの完全なコミットを取得し、そのコミットを固定して本書と必要資料を読む。利用者に版指定を要求しない。明示された旧タグ・コミットは尊重する。取得不能なら利用可能な資料を求め、mainや開発中の版に黙って切り替えない。取得した版を対象側に記録する。詳細は bootstrap/current.md。
2. `requirements.md` の目的・不変条件、`architect-v0.5.md`、`.agents/skills/architect-project/SKILL.md` を読む。同梱版の場合は同じ相対位置の references 内を読む。関連Skill・詳細は必要時だけ取得する。
3. 発意（許可範囲の原文と解釈を区別）、既存資産、環境能力、実際の操作権限、未決定事項を確認する。製品の固定分類やエージェント数から始めない。環境名ではなく実際の能力から方法を選ぶ。`bootstrap/context-discovery.md` と `bootstrap/continuity.md` を読み、既知情報・実能力・開発スタイル・委任を調査し、重要な不足だけ質問する。品質水準を維持する永続化・再開を設計する。必読の `bootstrap/adaptive-operations.md` に従い、導入経路と運用環境を独立に扱い、実能力に基づく開発体制を構築・実測する。

### 小規模な作業で時間を使うところ
対象が小さく、単独で検証でき、変更を戻せる場合、引継ぎは既存の入口一つにまとめられる。原依頼、判断の理由、検査と結果、未確認点、再開手順を残し、実装やテストに書いてあることは参照で済ませる。機械検証や外部連携で必要な場合だけ同じ内容を別形式にも保存する。必読資料の取得はまとめてよい。重要な保護条件と、依存する判断に必要な資料は省かない。
その分、具体例だけでは通ってしまう誤実装を探す。入出力で値が変換される箇所を追い、仕様が許す範囲と実装や他の環境の制約がずれる境界を試す。数値なら符号・精度・固定幅の上限をまたぐ値、文字なら正規化や長さ、状態変更なら順序と途中失敗が候補になる。影響の大きい反例を実際の入口から試し、次の担当が再実行できるテストに残す。詳細は [対象側での品質統制](bootstrap/target-quality.md)。

## 設計から開発へ
- 初回・重要再設計では必読 `bootstrap/project-foundation.md` と `knowledge/practical-engineering.md` を読み、製品要件→制作基盤要件→方法・専門能力・設定・試験→実構築/実利用の対応を設計・審査する。製品の完成と制作基盤の完成を区別する。
- 初回体制設計・重要変更では必読 `bootstrap/design-assurance.md` の条件付き参照を実行し、必要な専門資料を実際に取得する。最小構成は必要能力を満たした中で選び、代替案と中心価値の受入・実際の統合条件を設計し、体制の不足をレビューしてから依存する実装・採用を進める。小変更は既存の方針を再利用。
- 必読 `bootstrap/activation.md` に従い、対象固有の専門性を有意な初回作業の判断・検証に結び付ける。候補生成・実構築・実利用・再開・統制を区別する。
- `bootstrap/operational-cycle.md` と `bootstrap/engineering-cycle.md` を読み、開発体制の実構築・開始/終了・継続改善を対象側の入口に具体化する。製品の実行手順を開発体制と混同しない。暫定体制を要件定義に活用しながら、方法・組織・アーキテクチャ・変更管理・配布・品質・情報管理を一体設計する。必要な設定・コード・テストを許可範囲で構築し実利用する。必読 `bootstrap/target-quality.md` に従い、対象側で実際の品質条件・検証・保護基準を運用する。
- 固有の課題と必要成果から、実現方法・技術・品質基準・必要な役割と協調を考案する。最小構成と実質的な代替案を比較し、調査不足・重要判断を明示する。人間の発意や保護要求は無断変更しない。
- `bootstrap/contract.md` と `bootstrap/portable-project.md` に従い、対象内で完結する入口・正本・次の作業を必要な範囲だけ生成する。候補と正式採用を分ける。既存資産への差分と権限を確認する。
- 委任範囲で独立作業を継続し、実装・実測・失敗・対象版・残課題を記録する。重要な未決定の依存範囲だけ保留する。読み取り専用環境では候補を渡し、実際の書込・実行済みとは報告しない。
- 許可範囲で必要な資産を保存・再取得し、別セッションで実際に利用できたかを区別して報告する。保存や再開検証ができない場合は最小限の手動操作と引き継ぎを示し、未検証とする。通常の継続開発に基盤の常時参照を要求しない。対象側の関連する方法・専門知識・品質基準を実際の作業に用い、ユーザーの変更やAIが観測した問題を起点に委任内の修正・検証・体制改善を行う。

## 必要になったときの参照
| 目的 | 資料 |
|---|---|
| 利用者・環境の理解と質問 | bootstrap/context-discovery.md |
| 実構築・継続品質・自律改善・引継ぎ | bootstrap/engineering-cycle.md |
| 工学知識の選択・深掘り（判断別の案内） | knowledge/README.md / knowledge/practical-engineering.md |
| 工学的判断・統合開発戦略（必要時） | knowledge/engineering-practice.md |
| 能力に基づく永続化・継続開発 | bootstrap/continuity.md |
| 共通URL・参照版・更新方針 | bootstrap/current.md |
| 設計判断の具体化（必要時） | knowledge/design-reasoning.md |
| 工学18領域・方法論（必要時） | knowledge/engineering-depth.md |
| Git・並行変更・非Git統合（必要時） | knowledge/git-strategy.md |
| 技術・組織・品質の相互作用（必要時） | knowledge/integrated-strategy.md |
| 配布・移行・分野固有評価（必要時） | knowledge/release-and-evaluation.md |
| 利用者向けマニュアル・4つの利用場面 | USAGE.md |
| 日常運用・引き継ぎ・フィードバック | OPERATE.md / bootstrap/feedback.md |
| 利用者向け開始手順・環境確認 | bootstrap/quickstart.md |
| 導入差分・安全な統合候補 | bootstrap/integration.md |
| エージェント・専門手順・配布 | bootstrap/agent-adapters.md / bootstrap/skill-adapters.md / bootstrap/distribution.md |
| 協働・統合の専門設計 | knowledge/collaborative-engineering.md |
| 制作基盤の要件と現物の対応点検 | bootstrap/foundation-review.md |
| 引き継ぎ・変更影響・進捗 | bootstrap/handoff.md / bootstrap/change-impact.md / bootstrap/progress.md |
| 共通レコード・保護比較・作業契約 | bootstrap/records.md / bootstrap/session.md |
| 改善試行・知識の再利用 | bootstrap/adaptation.md / knowledge/README.md |
| 正式受入・実機試験 | evaluation/acceptance-index.md / evaluation/first-use.md |

すべての補助ツール・文書・役割を使う必要はない。自己適用計画と公開例は他案件の規範ではない。中核設計は環境非依存。現行の重点試用対象はChatGPT・Codex。他環境の対応認証は未実施。正式受入前の先行試用版。実効的権限強制、独立評価、ホスト実機の読み込みを成功と仮定しない。

