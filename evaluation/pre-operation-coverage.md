# 実運用前の利用場面と検証の対応
F8の設計対応表。公開校正の結果は下記追加観測を参照。既存の公開校正・構造回帰は独立AIの正式受入を意味しない。
| ID | 手順/知識 | 受入対応 | 観測方法と現時点の限界 |
|---|---|---|---|
| U01 | bootstrap/context-discovery.md | UA01,05/A01 | 曖昧構想、訂正、重要質問を別セッションで観測。未実施 |
| U02 | bootstrap/engineering-cycle.md | UA04,05/A06 | CAL-03実装・検査。公開校正のみ |
| U03 | knowledge/engineering-depth.md | UA06/A04 | CAL-03保護目的と実装の比較。公開校正のみ |
| U04 | bootstrap/integration.md | UA08/A02 | test_integrate.py の候補分離・人間変更。部分回帰 |
| U05 | bootstrap/portable-project.md | UA08/A13 | 既存コード・要求・方針の差分導入を観測。別AI未実施 |
| U06 | bootstrap/session.md | UA09/A12 | test_session.py の版・証跡検査。長期中断の実機未実施 |
| U07 | bootstrap/change-impact.md | UA06,07/A14,17 | test_impact.py、test_strategy_calibration.py。意味的影響は部分 |
| U08 | bootstrap/engineering-cycle.md | UA06/A19 | CAL-03、欠陥検出・復元。公開校正のみ |
| U09 | bootstrap/adaptation.md | UA07,11/A23 | CAL-03、test_trial.py。自発的発見の独立評価未実施 |
| U10 | knowledge/git-strategy.md | UA08/A14 | test_integrate.py と test_strategy_calibration.py の未コミット保護 |
| U11 | knowledge/git-strategy.md | UA08/A13 | test_strategy_calibration.py の並行worktree・意味的/文字競合・復元 |
| U12 | bootstrap/handoff.md | UA09/A12 | test_handoff.py、独立ディレクトリ校正。別AI未実施 |
| U13 | bootstrap/continuity.md | UA09/B18 | CAL-03非Git独立実行と復元。実機引継ぎ未実施 |
| U14 | bootstrap/context-discovery.md | UA10/A08 | test_agents.py、権限不足の実ホスト観測は未実施 |
| U15 | bootstrap/current.md | UA08/BOOT-01 | test_usage_docs.py、test_integrate.py、固定タグ照合 |
| U16 | knowledge/integrated-strategy.md | UA03,11/A23 | 規模/技術変更の公開設計例。実装比較未実施 |
| U17 | bootstrap/adaptation.md | UA11,12/B06 | test_trial.py、最小構成の校正。人間負担比較未実施 |
| U18 | bootstrap/continuity.md | UA09/A22 | CAL-03独立実行、候補非削除試験。採用後取り外し実機未実施 |

次にWeb、研究、ライブラリ、AIツール利用の公開校正と、独立起動が可能な環境での未見案件を実施する。各試験の結果は対象SHAとログで別に記録。利用場面の対応が存在するだけではG3完了としない。

## 追加観測
Git校正のCI run 46907505420 は成功。U10/U11の部分機械証跡を得た。新規CAL-04（データ移行、研究、AIツール、ライブラリ）のコードを追加。候補d78686c7の4環境CI run 46909025720で成功を観測。詳細は domain-calibration.md。正式受入の状態は変更しない。
