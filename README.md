# Engineering Forge

利用者の意向・開発スタイル・プロダクト・実能力から固有の開発体制を設計・構築し、実際のソフトウェア開発で利用・検証・改善する開発基盤。従来の設計名は Development Harness。

**[新しい案件を始める](https://github.com/708san/engineering-forge/tree/current) ｜ [v0.18.0-preview.15 の配布物](https://github.com/708san/engineering-forge/releases/tag/v0.18.0-preview.15)**　個人実運用評価版。すでに導入済みの案件は、その案件に記録した版で再開できます。

既存案件の移行時は [証跡の版と受入条件](bootstrap/session.md#監査後の移行手順) を確認してください。

**[利用マニュアル（まずはこちら）](USAGE.md)** ｜ [実運用ガイド](OPERATE.md) ｜ [リリース説明](RELEASE.md) ｜ [利用開始](START.md)

## 初めて使う方へ
開発したい案件のチャットで、次の依頼の末尾にやりたいことを一つ書いて送ります。まずは追加インストールなしで始められるか、AIに確認してもらいます。

## 利用開始

```text
今の環境で利用できる方法を確認し、START.md と必要な資料を読めたか教えてください。
https://github.com/708san/engineering-forge/tree/current
開発したい内容：
```

**通常はURLと構想だけでよい。補助コマンドや共通レコードの採用は任意。** Gitや特定AIの保存機能は必須でない。実際の能力から保存・再開方法を設計する。 通常は [共通利用URL](https://github.com/708san/engineering-forge/tree/current) を渡すだけでよい。AIが取得したcurrentの完全コミットを記録する。mainは独立レビュー前のため未統合。

[初めて使う（ChatGPT・Codex共通）](bootstrap/quickstart.md) ｜ [実機試験手順](evaluation/first-use.md)

[START.md](START.md) を AI に読ませ、自由記述の構想または既存リポジトリを伝える。AI が必要な方法、役割、品質基準、技術・開発環境を考案する。既存分類や固定カタログへの一致を要求しない。

対象側に生成するファイルは自己完結させる。リポジトリ参照のみで Skills のインストールや権限の付与が行われるわけではない。

## 最初の実装
プレビューは Python 3.11 以上、標準ライブラリのみ。別々の既存ディレクトリを指定する。

    python3 forge_preview.py CANDIDATE TARGET

候補ファイルと対象の内容を比較し、add / unchanged / conflict を JSON で標準出力する。終了コードは 0=競合なし、2=競合あり、1=検査不能。対象へ書き込まない。未指定の対象ファイルは削除しない。ローカルの信頼できる静止した作業領域を想定し、同時編集や敵対的なファイルシステムに対する保証はない。適用・承認・内容の安全性・意味的妥当性を証明しない。

## 設計資産
- requirements.md: 12上位要求・48詳細要求・10不変条件の改訂仕様
- detail.md / generative-architecture.md / architect-v0.5.md: 詳細設計
- .agents/skills/: 初期の8能力
- bootstrap/contract.md: 導入契約
- evaluation-v0.5.md / evaluation.md: 受入・比較評価仕様（未実施）

この初期登録は v0.6 の主要文書と Skills を移行したもの。共通レコードスキーマと一部fixtureはv0.13で復元済み。旧版履歴・設計試験一式などは未移行。正式な仕様ベースラインとしての承認、独立監査、Codex 実機の Skills 読み込み、自動生成・適用の実証は未完了。公開リポジトリに秘密情報や私的な会話原文を含めない。ライセンス未決定。

## 任意の利用環境からの利用（ChatGPT・Codexの例を含む）
[共通の立ち上げ・継続開発手順](bootstrap/portable-project.md) を参照。AIが候補を生成する方式で、固定分類のジェネレーターや自動適用エンジンではない。

## 候補の構造検証（任意）
Python 3.11以上の環境で、仮想環境内に依存を導入する。

    python3 -m pip install -r requirements-validator.txt
    python3 forge_validate.py examples/portable-candidate/blueprint.json --baseline examples/portable-candidate/baseline.example.json
    python3 -m unittest discover -s tests -v

初回提案には --new-proposal を使う。正式基準がある場合は候補とは別に管理した --baseline を指定する。比較元の真正性は検証しない。構造・参照・必須成果の検査のみで、意味・品質・権限・承認・実環境の検証を代替しない。終了コードは 0=構造検査成功、2=不適合、1=検査不能（依存未導入も失敗）。公開例は校正用データであり、新規AI生成実験ではない。

## 継続開発の引き継ぎ
[引き継ぎ検査](bootstrap/handoff.md) は任意のプロジェクト内ファイルの内容変化を検出する。対象の運用には必須ではない。`examples/uncertain-order/` に独立動作する試作例を収録。独立AIへの引き継ぎは未検証。

## 新規導入・更新と変更影響
[Git統合ブランチへの導入](bootstrap/integration.md) と [変更影響検査](bootstrap/change-impact.md) を追加。ローカルでの任意補助機能であり、GitHubへの自動Pushや自動マージ、保護要求の承認を行わない。基盤本体の試験は Git と Python 3.11以上、requirements-validator.txt の依存を準備して `python3 -B -m unittest discover -s tests -v`。ChatGPTが実行できない場合は候補・計画・未実施事項を渡す。

## 共通コマンド（任意）
`python3 forge.py doctor` でローカル環境の観測結果を取得し、`python3 forge.py --help` で補助コマンドを確認できる。実行可能ファイルが見つかったことと、実際の利用権限・Skills読込・準備完了は別であり、doctorは後者を未検証と表示する。GitHub ActionsはLinux/macOS・Python 3.11/3.13の自動試験設定。

## 配布・知識の再利用
[任意の共通プラグイン配布](bootstrap/distribution.md)（`python3 -B forge.py pack --ref HEAD --output engineering-forge.zip`）と[知識の再利用](knowledge/README.md)を追加。パッケージ生成はインストールや公開を意味しない。既存のURL参照も利用可能。v0.11初期の差集合演算の回帰は修正済み。v0.10のコードとCIの矛盾という以前の記述はコードの読み違いであり訂正した（audit/implementation-v0.11.md）。

[実行環境別エージェント候補](bootstrap/agent-adapters.md) を追加。`forge.py agents BLUEPRINT.json AGENT-SPEC.json` はAIが考案した役割をCodex用TOMLとChatGPT向け作業契約へ変換する（任意）。生成のみで起動・権限付与は行わない。

## タスクと証跡の整合性・評価
[進捗・証跡検査](bootstrap/progress.md)（forge.py progress）は宣言した依存関係と版別の観測記録を照合する。承認や実行の証明ではない。比較評価用の[公開校正ケース](evaluation/calibration-v0.12.md)と[試行記録契約](evaluation/run-record.md)を追加（正式比較未実施）。

## 共通記録とプロジェクト固有形式
[共通情報モデル](bootstrap/records.md)（forge.py records）は復元した29種の旧仕様と任意の名前空間付き拡張を検査する。既存の形式を無理に置き換えず必要な場合だけ利用する。未知拡張は保持し未検証とする。

共通レコードの保護条件・Roleの権限範囲を独立した旧基準と比較する任意機能 `forge.py guard` を追加。承認の真正性や実効的権限制御を保証しない。

## 正本に基づく開発の再開
[作業契約・セッション検査](bootstrap/session.md)（forge.py session）は共通レコードから候補と作業契約を導出し、依存・版・証跡・宣言上の操作範囲を照合する。実行・承認はしない。既存の課題管理を利用してもよい。

`forge.py baseline PROJECT_ROOT MANIFEST` は基準の固定レコード集合の内容指紋を計算する。`session --target CODE_WORKTREE` は記録保存先とは別のコード作業領域のHEADを観測できる。

[開発体制の改善試行](bootstrap/adaptation.md)を追加。任意の trial コマンドは事前定義の指標と観測を比較する。採用・承認は別工程。

## 完成判定
[正式受入索引](evaluation/acceptance-index.md) は従来56条件と導入専用8条件を区別する。単体試験と正式受入、実機検証、独立比較を別扱いにする。未実施の条件は合格としない。

[正式版への残作業・独立監査の入口](evaluation/release-readiness.md)。

[複合案件の公開校正試作 CAL-02](https://github.com/708san/engineering-forge/blob/524a15cd82c1ca1a876acbe4a4b4c32983cdd74c/examples/calibration-hearing/AGENTS.md) と [自己適用記録](https://github.com/708san/engineering-forge/blob/524a15cd82c1ca1a876acbe4a4b4c32983cdd74c/evaluation/calibration-hearing-observation.md)。実認証・ネットワーク・個人情報処理を備えた製品ではない。

[開発方法を考案するための判断資料](knowledge/design-reasoning.md) と [公開設計校正例](evaluation/design-worked-example.md) を追加。8 Skillsを具体化した。方法・技術・役割の固定は行わない。AIの性能改善はまだ比較実験で実証していない。

## 共通利用URL（推奨）
https://github.com/708san/engineering-forge/tree/current
利用者はバージョン指定不要。currentの更新条件と版の記録は [bootstrap/current.md](bootstrap/current.md) を参照。mainは独立レビュー前のため利用入口ではない。

[環境非依存の永続化・継続開発](bootstrap/continuity.md)。重点試用対象はChatGPT・Codex。他環境の対応・ネイティブ起動は未検証。品質に必要な検証を省略して完成扱いしない。

[利用者・環境の理解](bootstrap/context-discovery.md) ｜ [開発体制の実構築・継続品質・改善](bootstrap/engineering-cycle.md) ｜ [工学的判断の参考資料](knowledge/engineering-practice.md)

## 実運用校正の追加
[一括予約の公開校正 CAL-03](evaluation/calibration-allocation-observation.md)：正常テストだけでは検出できない目的逸脱、独立ディレクトリでの実行、復元を検査。独立AIの比較評価ではない。

## 実運用前強化
[工学的判断](knowledge/engineering-depth.md)、[Git・変更戦略](knowledge/git-strategy.md)、[統合開発戦略](knowledge/integrated-strategy.md)、[配布・分野固有評価](knowledge/release-and-evaluation.md) を必要時に利用。 [実運用の範囲と検証記録](evaluation/operational-readiness.md) を参照。独立評価は未完。

## 環境適応・実利用の強化（preview.13）
[環境適応](bootstrap/adaptive-operations.md)・[初回導入と実利用](bootstrap/activation.md)・[対象側の品質統制](bootstrap/target-quality.md) を共通化。任意の非Git保存・照合・復元、環境調査、対象側検査、比較記録の集計を追加。通常利用は共通URLと自然言語で開始し、既存案件は無断更新しない。[同一会話の実作業自己試行](evaluation/activation-sales-observation.md) は独立比較や別会話再開の実証ではない。

## 要求起点の工学・実効性強化（preview.14）
工学知識から対象固有の方法・責任・実際の検査を導き、要求の変更時には開発体制も再評価する。安全な配布ファイル読込、HTTP受信制限、既知脆弱性検査、開始契約の独立指紋照合、評価根拠の保持、設計候補の任意関係抽出を強化。個人実運用評価版の公開条件は [評価記録](evaluation/operational-readiness.md) と [更新方針](bootstrap/current.md) を参照。正式受入・独立AI比較・ネイティブ実機の未達は維持する。
