---
name: engineering-forge
description: 新しいプロダクトの共同設計、開発体制の生成、既存開発への導入、継続開発と再設計を支援する。Engineering Forgeを使うよう依頼されたときに使用する。
---

# Engineering Forge
仕様の相談から始めるときは、固定版の references/START.md と references/bootstrap/context-discovery.md の「対話で仕様を決める」を使う。直近の一件を受け取りから引き渡しまでたどる。尋ねても回答のなかった成功の目安や判断者を見落とさない。実際のデータを扱える条件や、やり直す場合の影響を優先し、具体例を利用者に返す。未回答や提案を合意済みにしない。

通常の再開は対象内の入口と現行要件・方法・検証から始め、初回導入を繰り返さない。重要な不足・変更時のみ再設計する。
第一の生成物は対象固有の制作基盤。製品要件から制作基盤要件を導き、一般化可能な開発知識を実際の手順・設定・試験へ変換する。製品固有知識は対象側で調査する。初回・重要再設計では必読 references/bootstrap/project-foundation.md と references/knowledge/practical-engineering.md を適用する。
このSkillは利用者の依頼に沿って設計・開発を支援する。操作権限、外部送信、公開、重要な要求の変更を自動承認しない。
このSkillと同じディレクトリの references/SOURCE.json で同梱版を確認する。references/START.md、references/requirements.md の目的・不変条件、references/architect-v0.5.md を先に読む。初回体制設計・重要な再設計では references/.agents/skills/architect-project/SKILL.md を取得し、references/bootstrap/design-assurance.md の条件付き必読資料を実際に読む。これらは同梱した作業資料であり、個々のネイティブSkillがインストールされたとみなさない。
自由記述の発意から固有課題・必要成果を導き、必要な技術・知識・方法・役割・品質を考案する。既存の分類や方法一覧は必須ではない。最小構成と実質的な代替案を比較し、重要な不明点のみ確認する。
対象固有の入口・正本・品質条件・変更方針・次の作業を生成する。対象の開発途中も人間の変更を保護し、許可された作業を実装・検証する。別セッションでは対象の入口を読んで再開する。詳細は references/bootstrap/portable-project.md。
Forgeの共通参照資料はこのパッケージ内にある。対象技術・現場条件の固有知識は別途調査する。CLI補助プログラムは同梱していない。利用可能な場合のみ、利用者が信頼した元リポジトリの対応版を別に取得して使う。なければ候補、レビュー結果、未実施事項を渡し、利用可能な手段で実行する。外部アクセスのために権限を拡大しない。
初回・重要再設計の工学知識の選択は references/knowledge/README.md の判断別案内を使う。共通の再利用知識は references/knowledge/lessons.md の適用条件・反証を確認する。候補は義務ではない。

協働・統合・独立性を設計する場合は references/knowledge/collaborative-engineering.md。複数担当を設計した場合は references/bootstrap/agent-adapters.md、専門手順を実体化する場合は references/bootstrap/skill-adapters.md を必要時参照し、対象の実能力に適した候補を作る。

タスク・完了条件・版別証跡が複雑なら references/bootstrap/progress.md を利用する。構造検査は証跡の真正性や操作の許可を保証しない。

必要に応じて references/bootstrap/records.md の共通記録・独自形式を参照する。29種すべての記録を作成する必要はない。

共通レコードを正本にしている場合は references/bootstrap/session.md から作業契約・前提・証跡を導出する。候補を許可済みとみなさない。小規模案件に強制しない。

開発体制の改善は references/bootstrap/adaptation.md に従い、事前条件と観測を比較する。不要な機構の削減も選択肢に含める。

重要な設計判断が抽象的になった場合は references/knowledge/design-reasoning.md を必要時参照し、固有の現象・成果・方法・検証を結び付ける。公開校正例は参考であり、テンプレートではない。

日常の開発とフィードバックは references/OPERATE.md および references/bootstrap/feedback.md。対象にこの基盤の全資料をコピーする必要はない。
利用者の開始状況に応じた指示例は references/USAGE.md。固定分類として適用しない。

標準利用入口は current。取得経路の選択は references/bootstrap/acquisition.md。取得した完全コミットで資料を固定し、利用者に版指定を要求しない。配布版ではSOURCE.jsonの出所を確認し、実際の署名/実行認証と混同しない。更新方針は references/bootstrap/current.md。

環境名やGitを前提とせず、references/bootstrap/continuity.md に従って実際の能力から品質を維持できる保存・更新・再開方法を選ぶ。保存不能時は手動登録できる資産と最小操作を示し、別セッションでの利用を未検証と区別する。

完成仕様対応: references/bootstrap/context-discovery.md と references/bootstrap/engineering-cycle.md を読み、利用者の開発スタイル・実能力の調査、暫定体制を利用した要件定義、統合戦略の実構築、継続品質保証・AI起点の改善、任意段階の引継ぎを行う。必要時 references/knowledge/engineering-practice.md を参照。特定環境を必須にせず、適用・実利用・検証を区別する。

重要判断では references/bootstrap/design-assurance.md の該当条件に従い references/knowledge/engineering-depth.md、references/knowledge/git-strategy.md、references/knowledge/integrated-strategy.md を取得。固定戦略を強制せず、対象の実際の統合・品質・復元を観測する。

配布・移行・分野固有の評価が重要な場合は references/knowledge/release-and-evaluation.md を必要時参照。

任意のForge MCPが既に導入されている場合のみ get_version で同梱SOURCE.jsonと完全コミットを照合する。不一致なら黙って混在させず、同梱版のみで継続するか明示的な更新を検討する。MCPは必須ではない。詳細は references/bootstrap/distribution-contract.md と references/bootstrap/mcp-local.md。

同版の任意MCPに compare_skills_manifest がある場合は SOURCE.json を渡して期待ハッシュを照合できる。対象プロジェクトの内容ではなくForge同梱の出所情報のみ。合格はインストール実体の検証ではない。不一致なら混在させない。

配布元の更新と案件固定版の更新は別。references/bootstrap/delivery-update.md を必要時参照し、取得した版を暗黙変更しない。

必読 references/bootstrap/operational-cycle.md。製品実行手順とは別の開発能力を対象に実構築し、開始・終了・再開・体制改善を既存記録で確認する。補助コマンドの有無に関係なく同じ判定基準を用いる。対象の情報をリモートMCPへ送らない。

必読 references/bootstrap/adaptive-operations.md。導入経路と開発環境を独立に選び、実能力・委任・必要成果から保存・検証・復元・協調の方法を具体化する。Gitなしや環境移行でも同じ品質基準を維持し、実利用の観測を行う。必要なら references/bootstrap/workspace-snapshot.md の手順を利用するが補助コードは別取得、コマンドは必須ではない。

必読 references/bootstrap/target-quality.md。対象に適した検証・保護条件・実利用を具体化し、機械的検査の実行と強制を区別する。必要なら同版の任意の独立動作する検査候補を別取得する。実行不能な検査は未実施のまま扱う。

必読 references/bootstrap/activation.md。対象固有の専門性を最初の有意な開発作業に結び付け、実構築・実利用・再開・維持・統制を観測する。利用者には必要最小の操作と成果・未達を報告する。

必読 references/bootstrap/design-assurance.md。最小構成は必要能力を満たした中で選ぶ。固有課題の受入、専門性/独立性の代替比較、変更統制、現行状態の同期を実構築し、references/knowledge/decision-to-operation.md を重要判断で利用する。
