# 管理者向け配布保管・導入設定（開発候補）
配布管理はMCP外で行う。信頼済み管理用Forgeソースを使い、管理者専用の実ディレクトリを用意する。取得した複合配布候補の完全コミットとマニフェストのSHA-256を別の信頼できる経路から取得する。同梱の自己申告だけで信頼しない。候補か公開版か、承認・組織内配布の可否は別途判断する。
## 版ごとの保管
python -B forge.py distribution-store stage --store <既存保管先> --candidate <取得済み配布ディレクトリ> --commit <SHA> --manifest-sha256 <SHA256>
保管先/<完全SHA>/assets と runtime に許可済み配布物だけを新規作成。コピー後に内容照合し、展開済みランタイムをアーカイブと照合してから STAGED.json を作る。同じ版を上書きしない。途中失敗したディレクトリは有効な版とせず、管理者が安全を確認して別の場所で再準備する。保管先は信頼された管理者のみが変更できる設定とする。読み取り専用ファイルシステム・プロセス隔離・同時悪意ある変更への防御は別途必要。
distribution-store verify は指定版の全資産・展開コードを照合。新規案件は管理者が確認した推奨版を選び、既存案件の固定版がある場合は維持する。distribution-store select --recommended <SHA> [--project-pin <SHA>] は選択案の返却だけで、ネット接続・有効化・対象書換は行わない。旧版が利用不能なら明示し、勝手に新版へ切り替えない。
## Codex等への導入
組織が許可する信頼済みPython仮想環境を版別に作り、runtime/requirements-mcp-runtime.txt の依存を導入する。コマンドはインストールを自動実施しない。
python -B forge.py distribution-store config --store <保管先> --commit <SHA> --manifest-sha256 <SHA256> --python <仮想環境Pythonの絶対パス> --format codex
検証済み版に限定したTOML設定案を標準出力に返す。Codex公式の構成リファレンス https://developers.openai.com/docs/config-file/config-reference を参照。完全SHAを含むサーバー名、固定された引数、作業ディレクトリ、7ツールの許可一覧を生成。利用者・管理者が既存設定と衝突や組織ポリシーを確認して登録する。--format json は汎用mcpServers形式の設定案（対応はホスト依存）。両形式とも自動登録・起動・承認・権限付与はしない。複数版の設定を同時に生成できるが、一案件では固定版だけを利用する。新旧の実プロセスの並行試験と実際のCodex/ChatGPT起動は区別する。
最小MCPは保管・展開・導入の管理コードを含まず、Gitや対象案件にアクセスするツールもない。HTTPの外部公開・利用者認証・公開先は別工程。

## 既存案件を一つずつ更新する

固定版をすでに記録している案件は、そのまま使える。管理用コマンドを導入する場合も、初回は案件が今使っている版を登録する。案件内の記録と実際のツールが示す版が違うときは、先に食い違いを調べる。管理ツールは対象案件を読まない。

以下は管理用のソースがある場所で実行する例。保管先を STORE、現在の完全コミットとマニフェストの SHA-256 を OLD と OLD_HASH、新版を NEW と NEW_HASH に設定し、上の stage で両版を保管する。案件名 demo は組織内で重複しない短い名前に変える。英小文字か数字で始め、英小文字・数字・ハイフン・下線で64文字まで。

### 1. 利用中の版を登録する

```sh
python -B forge.py pin init --store "$STORE" --project demo --commit "$OLD" --manifest-sha256 "$OLD_HASH"
```

この段階では保存しない。表示された対象、版、保管先を確認し、出力の token を TOKEN に入れて次を実行する。token は確認した内容と実行時の内容の一致を検査する値。承認者の本人確認や作業許可は別途必要。

```sh
python -B forge.py pin init --store "$STORE" --project demo --commit "$OLD" --manifest-sha256 "$OLD_HASH" --confirm --expect "$TOKEN"
python -B forge.py pin show --store "$STORE" --project demo
```

### 2. 新版を試し、見送るか決める

```sh
python -B forge.py pin update --store "$STORE" --project demo --commit "$NEW" --manifest-sha256 "$NEW_HASH"
```

resources は参照資料の追加、削除、変更の一覧。実行コード、依存ライブラリや指示の意味までの互換性は判定しない。試験用の別環境で新版の distribution-store config を使い、いつもの依頼、既存設定の読み書き、失敗後の再開を複製データで確認する。結果に不安があれば、ここで終了すれば旧版を使い続けられる。

### 3. 選択を記録し、新しいセッションで切り替える

承認を得た案件だけ、手順2の token を TOKEN に設定する。PYTHON は新版用の仮想環境の Python の絶対パス。

```sh
python -B forge.py pin update --store "$STORE" --project demo --commit "$NEW" --manifest-sha256 "$NEW_HASH" --confirm --expect "$TOKEN"
python -B forge.py pin config --store "$STORE" --project demo --python "$PYTHON" --format codex
```

変更されるのは保管先の案件別履歴だけ。既存セッション、接続設定、生成済みファイルは変わらない。旧設定を退避し、対象ホストの案件別設定に出力を適用した新規セッションで get_version の source_commit と get_start の内容を確認する。案件別に分離できないホストでは別プロファイルを使うか切替を見送る。確認できた版と世代、復旧手順を案件に記録する。

Skill や Plugin を ZIP で導入した場合も、旧アーカイブと設定を残して別環境で試す。同じ名前の拡張を同時に有効にしない。Git で生成済みのファイルを更新する場合は [既存案件への統合](integration.md) で利用者の編集を照合する。

### 4. 直前の版に戻す

```sh
python -B forge.py pin rollback --store "$STORE" --project demo
```

戻り先の版を確認し、この操作の token で同じコマンドに `--confirm --expect "$TOKEN"` を追加する。新版の資産が壊れていても直前の資産を検査できれば戻せる。旧環境の Python と設定で再起動し、再度動作を確認する。rollback を連続して行うと直前の操作を取り消して新版に戻る。さらに古い版へは update で戻り先を指定する。設定ファイルや業務データの移行は別途バックアップと復元手順を用意する。

### 運用上の境界

- preview.12〜14 の各公開コミットには当時のファイル一覧を使う。それ以前の版や独自の構成は未検証。検査で拒否された場合は旧環境を維持し、検査を緩めずに管理者が対応する。
- ハードリンクによる新規作成に対応した管理者専用のローカル領域で使う。競合や失敗があれば show で版と世代を再確認する。cleanup_warning は記録後の一時ファイル削除失敗を示すため、操作を繰り返さない。
- 保管資産と pin-案件名 の全履歴を一緒にバックアップする。履歴の中間欠落や内容の不一致は検出するが、末尾削除や保管先全体の巻き戻しは履歴だけでは検出できない。別に残した案件記録と照合する。電源断や管理者による改変を想定した耐久性の保証はない。

## 再開するときに古い保管先を見分ける

例として、金曜日に第2世代へ更新した後、月曜日に木曜日のバックアップを開くと、第1世代のファイルはすべて正常でも、使う版は古くなる。この取り違えを防ぐには、動作確認後の `pin show` の出力を案件側の別の保管先に残す。版や世代が期待どおりかを確認してから採用する。

```sh
python -B forge.py pin show --store "$STORE" --project demo
```

確認した JSON を案件側の forge-pin.json として保存した場合、次回の確認と設定生成に同じファイルを指定できる。

```sh
python -B forge.py pin show --store "$STORE" --project demo --checkpoint forge-pin.json
python -B forge.py pin config --store "$STORE" --project demo --checkpoint forge-pin.json --python "$PYTHON"
```

案件名、世代、選択中と直前の版（完全コミットとマニフェストの照合値）を比較する。記録が読めない場合や値が異なる場合は設定を出力しない。正当な更新や切り戻しでも世代は変わる。変更履歴と実際の選択を確認してから、旧記録を履歴に残して更新する。エラー解消のために確認前の出力で上書きしない。

この照合はオプションで、従来のコマンドも使用できる。両方の記録が同時に巻き戻された場合や、その後のホスト側の設定変更は検出できない。照合時のアクセス権や承認の判断に記録内の状態表示を使わない。
