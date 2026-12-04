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
