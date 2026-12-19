# 任意の制作基盤要件の対応レビュー
既存の製品要件、blueprint、役割、方法、成果物、作業契約、証跡を正本として使用する。新しい必須台帳ではない。複雑な案件や監査時に必要な部分だけ一時的に投影し、製品要件から導いた制作基盤要件が候補の中で消えないかを点検する。

計画は候補から独立保持し、対象の要求や重要リスクを評価者が先に確認する。各要求にはid、expectation、acceptance。各制作基盤要件にはid、requirements（対応する要求ID）、capability、criterion（制作能力の検査条件）、due（必要時期）、level（設計designed、実構築constructed、実利用used、強制enforcedのうちこの審査時点で必要な水準）を記録。横断的な開発要求は製品の保守・制約等の正式要求に関連付け、必要なら別に明示する。重要な未決定は保留し、必須成果を勝手に削らない。評価対象の時点に到達した要求を含める。今後の要求は正本から消さない。
計画の例:
```json
{"project":"example","requirements":[{"id":"R1","expectation":"異常終了後も確定済み結果を失わない","acceptance":"中断と再起動で結果を照合"}],"needs":[{"id":"N1","requirements":["R1"],"capability":"故障復元を設計・評価できる","criterion":"復元手順と故障注入を実際に利用","due":"復元機能の統合前","level":"used"}]}
```
観測の例:
```json
{"project":"example","foundation_revision":"rev2","responses":[{"id":"N1","method":"故障注入・復元試験","basis":"実装境界と永続化契約","asset":"対象側METHOD.md、復元試験","owner":"担当AI","state":"constructed","revision":"rev2","evidence":"保存済み試験の参照","blocker":"まだ故障試験未実行"}]}
```
`python -B forge.py foundation-review PLAN.json` で計画の指紋を得る。別主体で保持した計画指紋を指定し `python -B forge.py foundation-review PLAN.json OBSERVATION.json --expect EXPECTED` で照合する。要求との未対応、能力の欠落、必要水準不足、古い版、証跡・根拠・担当/資産の欠落、保留を検出する。実際の資料・試験結果に参照を付ける。単一の実装者の申告は独立評価としない。
状態は強制を含むが、この補助は記述の完全性だけを検査する。内容の意味・真正性、要求の網羅性、実際の強制・承認・製品受入を確認しない。強制の必要性と水準を事前の独立レビューで判断。固定の実現方法はない。出力はレビュー候補または要確認であり、採用の自動決定ではない。CLIを使えない場合は同じ観点で正本を点検する。対象データをMCPへ送らない。

## 任意の現物照合（実行可能な環境）
上の記録点検と既存の target-quality.md の検査をつなげる。自己申告した版や「ファイルがある」という記述だけでは足りない場合に用いる。評価者が事前に品質計画、必要能力と検査・資産の対応を保持する。対象の品質計画は既存の形式と同じ。対応データ（BINDING.json）は次の形式:
```json
{"plan_sha256":"<制作基盤計画の正規化JSON指紋>","quality_plan_sha256":"<品質計画の正規化JSON指紋>","mappings":[{"id":"N1","assets":["DEVELOP.md","test_recovery.py"],"checks":["recovery"]}]}
```
指紋は `forge.py foundation-review FILE.json` の出力を使える（正規化JSONのSHA-256、品質検査CLIが要求するファイルバイトの指紋とは区別）。対象の全ての期限到達済み能力を対応させ、選択入力に必要な資産、used/enforcedには関連検査を含める。既存の正本から必要時に投影するだけでよい。指紋を候補作成者の都合で更新しない。
```text
python -B forge.py foundation-review PLAN.json OBSERVATION.json --expect PLAN_DIGEST --target TARGET --quality-plan QUALITY.json --binding BINDING.json --expect-binding BINDING_DIGEST
```
実際の選択入力を読み取り、現行指紋と申告版、保護基準を照合する。実行可能な信頼済み隔離領域と別途承認済みのコマンドに限り `--execute` を付けると既存の品質検査を実行する。新鮮な実行がない場合は要確認。失敗・欠落・検査の改変・古い申告版は合格としない。最初に観測した local_input_revision を照合し、実際の結果に基づいて記録を更新してから再点検できる。
local_review_candidate は選択資産・記録と関連検査が照合されたレビュー候補。専門方法の実際の利用・意味的十分性・実行環境の同一性・全ファイル・承認・独立性は証明しない。enforced が必要な場合はこのローカル検査だけでは成立せず、別の実環境での拒否観測が必要。候補が任意コードを実行することに注意し、検査の許可・隔離・信頼境界は target-quality.md と同じ。ファイルを上書き・公開しない。CLIを使えない環境でも現物、実行、版の照合を同じ意味で行う。

現物照合では、constructed / used / enforced と記録した各回答の asset に、対応する mappings.assets の中から主な資産の相対パスを一つ指定する。無関係な試験の成功が、照合していない資産の根拠になることを防ぐ。パスの一致だけで内容の適切さは判断できない。

必要な水準を超える申告も照合する。例えば計画が設計まででも、実利用したと記録するなら対応する検査を紐付ける。別の試験が成功しても、その能力を使った証拠にはならない。強制したと記録する場合は、計画の最低水準にかかわらず現物照合の判定を要確認に留める。実際に失敗した変更が対象環境で拒否されるところを別途確認する。
