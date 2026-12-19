# Git不要の選択的な開発資産スナップショット（任意補助）
対象側の正本・起動入口・専門手順・実装・テスト等を、利用者が許可したファイルだけで保存・照合・復元する。Git、ネットワーク、外部サービス不要。Python 3.11以上、標準ライブラリと同版の forge_workspace.py、forge_handoff.py、forge_preview.py、forge_json.py を使用。ローカルの補助であり資料専用MCPには入れない。

## 保存仕様
対象の外に次のJSONを用意する（値は例）。entrypointはcontext_pathsの一つ。artifact_pathsは製品のコード、試験、実行に関わる設定など版の識別に必要なファイル。context_pathsは開発用資料・進捗・証跡等。重複せず必要範囲を選択。外部依存・秘密情報・巨大ファイル・リンク・Gitメタデータは対象にしない。
```json
{
  "project": "example-project",
  "forge_commit": null,
  "entrypoint": "DEVELOP.md",
  "context_paths": ["DEVELOP.md", "requirements.md", "status.md"],
  "artifact_paths": ["app.py", "test_app.py"],
  "next_actions": ["次の必要な変更"],
  "blockers": [],
  "parent_sha256": null
}
```
forge_commitは実取得した完全コミット、未確認ならnull。parent_sha256は初回null、次版では保持している旧ZIPのSHA-256。
```text
python -B forge.py workspace capture TARGET SPEC.json NEW.zip
python -B forge.py workspace verify NEW.zip --sha256 EXPECTED
python -B forge.py workspace restore NEW.zip NEW_DIRECTORY --sha256 EXPECTED
python -B forge.py workspace compare OLD.zip NEW.zip --old-sha256 OLD --new-sha256 NEW
```
captureは明示したファイルを取得し、既存ZIPを上書きしない。全体SHA-256、選択した製品資産の内容指紋を報告する。verify/restore/compareは別途保持した信頼済み全体ハッシュが必須。自己申告の出所・ハッシュは署名ではない。復元は新規ディレクトリだけ。compareは同じ案件、親ハッシュの一致、追加・削除・変更、製品資産指紋の変化を調べる。親子が一致しても変更の承認・保護要求の維持を証明しない。旧版と新版を並べて意味・変更影響・競合を確認。新規対象側で入口を読み、権限と実行環境を再確認し、必要な試験を実施する。

## 保存や復元が途中で止まったら
保存時はZIPを読み戻した後、選択した元ファイルももう一度照合する。途中で変更を観測した場合は失敗として扱う。作業を止められる時間帯に実行し、変更が落ち着いてから再試行する。

書込みや照合で例外が起きた場合は、その処理で新しく作ったファイルと空のディレクトリだけを片付ける。既存の出力は上書きしない。別のファイルに置き換わった場合や、書込み後の編集を観測した場合は残して通知する。出力が残っていなければ同じ場所に再試行できる。残った場合は内容を確認し、別の新しい場所でやり直す。プロセスの強制終了、電源断、同時編集、片付け中の入出力障害からの自動復旧は保証しない。

## 安全性と限界
静止した信頼済み作業領域・明示した許可ファイルのみ。最大500ファイル、1ファイル8MiB、計32MiB。固定形式の非圧縮ZIP、パス・重複・別名・リンク・余分なファイル・ハッシュを検査。実行権限やOS属性の復元、全ツリー・外部依存・意味的品質・版の承認・自動マージ・ホスト保存・独立評価は保証しない。並行する悪意ある変更に対する隔離ではない。復元後のコードは自動実行しない。失敗した出力は利用せず管理者が確認。元の環境で検査済みでも新環境の検証を省略しない。
コマンドが使えないAIは必要な資産を既存の保存手段でまとめ、現行版と旧版を区別し、差分・復元・再取得の手順を具体化する。ハッシュ計算を実行していない場合は未検証。会話上の記述を永続保存済みとしない。固定的なプロジェクト形式にしない。

verify/restoreは参照した版、入口、選択パス、次の作業、保留も返す。元ZIPと信頼済みハッシュは再開資料として保持する。compareのmetadata_changedは親識別子以外の仕様項目の変化を示す。ファイル内容が同じでも役割や次作業などの情報が変わる可能性を無視しない。Gitへの移行は復元した別領域から明示的に行い、Git廃止時も必要なファイルを明示選択する。Git履歴・権限・統合条件そのものは移植しない。

## 再取得・再開の点検
`python -B forge.py workspace check OLD.zip TARGET --sha256 EXPECTED` は独立保持した版に対し、再取得した対象の選択ファイルを読み取り専用で照合する。match/changed/missing/unavailableを区別し、差異・欠落・リンク・読取不能があれば終了2。人間の変更を消さない。選択範囲の照合であり、対象の全情報、現行版の選択、ホストの永続化は別確認。`python -B forge.py workspace resume OLD.zip --sha256 EXPECTED` は同じ版の入口・必要資料・次作業・保留と、短い再開指示候補を返す。実際の次セッションへの登録・読込・検証を行わない。コマンド不能なら保存資料の取得、旧版との比較、再開入口の明示を同じ成果基準で行う。
