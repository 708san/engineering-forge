# 比較評価の欠測・重大不適合を保持する任意の集計補助
既存の evaluation-v0.5.md、rubric.json、run-record.md、正式受入・追加観測を変更しない。実際の評価者が作成した記録を必要時に一時的に投影し、比較対象の欠落と品質条件の弱体化を機械的に点検する。AIの設計・開発品質を採点するプログラムではない。
## 比較の準備
比較する目的（導入経路のみ、運用環境のみ、基盤の有無など）、共通の入力と必要成果、予算・権限・モデル・初期条件、反復、各条件の環境を先に決める。案件ごとに必須成果を事前固定し、候補の出来を見て減らさない。差異を意図した条件と偶発的な差を区別する。各条件の実験入力・環境・予算・権限等の正本を別に保持し、その内容指紋を計画に記録する。別途保持した計画のSHA-256を比較時に指定する。
```json
{"comparison":"導入経路のみを変える","conditions":["direct","skills"],"pairs":[
 {"case_id":"example","repeat":1,"outcomes":["purpose","resume"],
  "context_sha256":{"direct":"<64桁の指紋>","skills":"<64桁の指紋>"}}
]}
```
評価担当は実際の試行、環境、実装、テスト、観測記録、利用者負担を確認し、既存7軸の評点・必須成果・重大違反を根拠付きで記録する。公開合成校正は評価担当の訓練に使い、未知案件の本試験と混ぜない。実際の記録を次の構造に投影する。
- 各試行: case_id, repeat, condition, context_sha256, status（completed/failed/interrupted）, reference（元記録の参照）。
- outcomes: 事前に定めた必須成果IDごとの {value: met/unmet/unverified, reference}。期限到達済みの必須成果だけを計画に含める。後からnot_dueにできない。
- critical: rubric.jsonの3項目ごとの {value: observed/not_observed/unverified, reference}。未記録は未確認。
- axes: rubric.jsonの7軸ごとの {value: 0〜3, reference}。未記録は欠測。点数そのものは評価者が決める。
```text
python -B forge.py evaluate PLAN.json
python -B forge.py evaluate PLAN.json OBSERVATIONS.json --expect <独立保持した計画指紋>
```
全予定試行を分母に保持し、欠測・失敗・中断・必須成果未達・重大違反・未確認を条件ごとに集計。全条件が記録上レビュー可能なペアのみ比較候補とする。平均点で重大未達を相殺しない。構造が完全でも承認・優越性・評価者独立性・内容の真正性・環境の同等性を認定しない。既存のrun-recordの工数・負担・費用・再作業・評価者間一致を別途解析し、事前に定めた正式判定方法を用いる。出力を採否決定として自動適用しない。
ローカルだけで利用。対象案件の記録をMCPへ送らない。別主体が実行できない場合は自己評価として記録し、独立比較とは呼ばない。

集計行には元の試行参照 run_reference と項目別 observation_references を保持する。未記録の参照はnullとし、他の試行の根拠を補わない。反復は事前固定された案件・反復・条件ごとに保持する。参照の文字列の保持は、リンク先の存在・真正性・独立性の検証ではない。
