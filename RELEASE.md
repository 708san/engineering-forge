# Engineering Forge v0.18.0-preview.15 — 個人実運用評価版

[この版で始める](https://github.com/708san/engineering-forge/blob/v0.18.0-preview.15/START.md) ｜ [導入と使い方](https://github.com/708san/engineering-forge/blob/v0.18.0-preview.15/USAGE.md) ｜ [更新・復旧の手順](https://github.com/708san/engineering-forge/blob/v0.18.0-preview.15/bootstrap/distribution-store.md)

## 今回の変更点

- 対話で要件を決めるとき、返事の中で決まったことと、質問したまま答えが残っていることを区別します。作業の前提が変わった場合は、関係する作業の受入条件を再確認します。
- 開発担当と検証担当の分担を、引き渡す成果と検査方法から決めます。再開時には担当の重複、変更前の試験結果の流用、保護する要件の漏れを確認します。
- 管理ツールに案件別の版選択、変更資料の一覧、直前の版への復帰、再開時の記録照合を追加しました。preview.12〜14 の公開コミットも当時のファイル構成で検査します。

## 配布物の選び方

通常は案件のチャットに共通入口 https://github.com/708san/engineering-forge/tree/current と作りたいものを伝えます。この版を固定するには冒頭の「この版で始める」を使ってください。

| ファイル | 使う場面 |
|---|---|
| engineering-forge-skills.zip | 資料を添付・展開して読む場合、または対応環境に Skill を登録する場合 |
| engineering-forge-mcp-runtime.zip | 資料を検索・取得するローカルサーバーを使う場合。同版の Skills ZIP と Python 環境が必要 |
| engineering-forge-local-plugin.zip | Skill と MCP を対応するホストにまとめて登録する場合。Python 環境は別途準備 |
| DELIVERY.json、RELEASE-CANDIDATE.json、SHA256SUMS.txt | 配布内容、対象コミット、ファイルの照合に使用 |
| Source code | 管理コマンドや開発用のソースが必要な場合 |

## 既存案件を継続する方へ

通常の再開では案件に記録した版を維持できます。更新する場合は複製で試し、旧版と設定を保管してください。版の復帰操作が戻すのは選択した Forge の版です。個別のデータやホストの設定は復元しません。

## 検証範囲

公開前に Linux・macOS の Python 3.11 と 3.13 で回帰試験、MCP 通信、依存関係、配布候補を検査し、公開工程で配布物を再取得して照合します。配布マニフェストの candidate 表記は生成時の状態です。公開状況はリリースページとタグで確認してください。

実際の ChatGPT・Codex への自動登録、すべてのホストでの動作、長期運用は保証していません。一般向けのリモート MCP サービスは提供していません。正式安定版への移行、main への統合、マーケットプレイスへの掲載、新たなライセンスの付与は含みません。
