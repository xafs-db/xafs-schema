# xafs-schema：XAFS メタデータのスキーマと確認ツール

XAFS（X線吸収微細構造）データベースのメタデータを、JSON Schema で定義し、YAML で書いたメタデータを確かめる Python ツールです。

*JSON Schema and a Python validator for XAFS (X-ray absorption fine structure) metadata written in YAML, following the metadata items discussed in the Japanese XAFS Society.*


## 概要

日本XAFS研究会においてXAFSデータベースのメタデータの策定が進められています。

参考URL:  <https://www.jxafs.org/xafs-database/>

上記に沿ってメタデータ記述を行っていくためには、メタデータ更新やバージョン管理、メタデータスキーマに沿ってメタデータが記述されているのかの確認、および、間違いがあった際の修正が柔軟にできること、がとても重要になります。

本プロジェクトではXAFSメタデータ管理、メタデータスキーマ作成、およびメタデータスキーマを用いたメタデータ確認についての資料をまとめています。



コメントなどありましたらmatumot@spring8.or.jpまでご連絡ください。



## すぐに使う

Python 3.10〜3.13 で動きます。

```
> pip install -e .
> xafs-schema check example/jxs-xafsDB-wg.yml            # 緩いスキーマで確かめる
> xafs-schema check --strict example/jxs-xafsDB-wg.yml   # 型まで確かめる
```

VS Code では、書いている途中に同じスキーマで確かめられます（[README_vscode.md](./README_vscode.md)）。

| スキーマ（JSON Schema Draft 2020-12） | 確かめ方 |
| --- | --- |
| [release/20230203/2020-12/xafs-schema.json](./release/20230203/2020-12/xafs-schema.json) | 緩い。数値と文字列を区別せず、空欄も許す |
| [release/20230203/2020-12/xafs-schema-strict.json](./release/20230203/2020-12/xafs-schema-strict.json) | 型も確かめ、空欄は誤り。標準試料など信頼度の高いデータ向け |

どちらも、スキーマに無いキー（`local:` の下は自由）・必須の欠け・選択肢（Enum）に無い値・日付の形は誤りにします。



## メタデータ管理

さまざまなXAFSメタデータの追加・修正などを簡易に管理できるよう、エクセルファイルを用います。

XAFS.20230203でのエクセルファイルは[こちら](./release/20230203/metadata_schema-xafs.xlsx)よりアクセスできます。(右側にある**download**ボタンよりダウンロード)

仕様はREADMEシートをご参照ください。各カテゴリのメタデータがそれぞれ定義され、簡易に管理できるようになっています。



## メタデータスキーマ作成

上記のメタデータ管理エクセルファイルよりメタデータスキーマ生成に用いるjsonschemaを作成します。

ユーザーはjsonschemaを利用するのみなので、下記情報は不要です。

* [メタデータスキーマ作成方法  (管理者向け)](./README_schema.md)



## メタデータスキーマ確認

メタデータスキーマ確認についてですが、以下に方法をそれぞれご紹介します。

- [Visual Studio Codeを用いた方法 (YAML)](./README_vscode.md)
- [Pythonを用いた方法 (YAML/Python)](./README_python.md)



## 2026年12月の更新：新しい Python と新しいスキーマの確かめ

### 何を変えたか

| | 前（〜2023） | 今 |
| --- | --- | --- |
| Python | 3.10 前提。`requirements.txt` が `PyYAML==6.0`・`jsonschema==4.17.3` に固定で、Python 3.12・3.13 では `PyYAML==6.0` のビルドが失敗して入らない | Python 3.10〜3.13。`pyproject.toml` で `pip install -e .` |
| コード | `gen_schema.py`・`check_schema.py` の 2 本のスクリプト | `src/xafs_schema/`（パッケージ）と `xafs-schema` コマンド。2 本のスクリプトは同じ使い方のまま残し、中で新しいコードを呼ぶ |
| スキーマの形 | `definitions` と `$ref`、各所に `"$id": "#/key/..."`。`$schema` の URL も誤り（`http://json-schema.org/draft/2020-12/schema`） | 入れ子のまま書いた JSON Schema Draft 2020-12（`$ref` なし）。Draft 7 と意味の同じキーワードだけを使うので、Draft 7 までしか知らないエディタでも読める |
| 公開中の古いスキーマ | `jsonschema` 4.18 以上では `$ref` が引けずに落ちる（`"$id": "#..."` が `$ref` の基準を変えるため） | 新しいスキーマは `release/20230203/2020-12/` に。古い `release/20230203/*.json` はそのまま残し、`xafs-schema check --schema` で読むときは `#` の `$id` を外して読めるようにした |
| テスト・CI | なし | `pytest`（31 件）と GitHub Actions（Python 3.10〜3.13） |

### 確かめ方がどう変わったか

前のやり方で見逃していたものを、今は見つけます。そのため、前は OK だったファイルが NG になることがあります。

| | 前 | 今 |
| --- | --- | --- |
| Excel で `string` の項目（161 項目） | 型の対応表に `string` が無く、**型を何も確かめていなかった**（strict でも数値・配列・空欄が通る） | strict では文字列だけを許す（`crystal_plane: 111` は `"111"` と書く）。緩いほうは文字列・数値・空欄を許し、配列や辞書は誤り |
| トップの階の誤り | パスの無いエラーを捨てていたので、`data_info` などの必須の欠けや、トップの知らないキーが**出なかった** | 出す |
| 日付 | strict の `anyOf` の中の `format` は Python では確かめておらず、どんな文字列も通った。日付だけ（`2023-02-03`）は時刻付きの `pattern` に合わない | 1 つの `pattern` で `2023-02-03`・`2023-02-03 10:30:00`・`2023-02-03T10:30:00+09:00` などを許し、ほかは誤り。`2023-02-30` のような無い日付もコードで確かめる |
| YAML の読み方 | PyYAML の YAML 1.1。`create_time: 2023-02-03` が日付の値になって型の誤りになるので、`"..."` で囲む必要があった。`yes`/`no` は真偽値、`011` は 8 進数 | VS Code と同じ YAML 1.2 の読み方。日付は文字列のまま（囲まなくてよい）、`1e6` は数値、`yes` は文字列、`011` は 11 |
| 重なったキー | 後のほうだけが残り、黙って通る | 行番号付きで誤りにする（JSON Schema では書けないので、コードで確かめる） |
| 結果の出し方 | 誤りの JSON を表示。終了コードはいつも 0 | 行番号・パス・理由を 1 行ずつ。終了コード 0＝問題なし、1＝問題あり、2＝読めない。`--json` で結果をファイルにも |
| 緩いスキーマの空欄 | 配列・辞書の空欄（`gases:` だけ）は誤り | 空欄を許す（ただし中に必須の項目がある辞書は除く） |

JSON Schema にできない決まりは、コードで確かめています。

- 重なったキー（YAML を読むと消えてしまう）
- 形は合っているが存在しない日付（`2023-02-30`）
- Excel の定義そのもの（`xafs-schema lint`）：知らないデータ型、型に合わない例、Enum に無い例、重なった Key name

### Excel の定義で気になるところ（今回は直していない）

`xafs-schema lint release/20230203/metadata_schema-xafs.xlsx` で次が出ます。strict で確かめると、ここに単位を書いたデータは誤りになります。

- `@measurement@detectors.hardware@retarding_voltage_unit` の型が `double`（例は `V`）
- `@measurement@detectors.processing_lines.processors.spatial_resolution_unit` の型が `double`（例は `um`）

また、`sample` は `@sample@identifier@local_identifiers`（配列）なのに、`reference` は `@reference@identifier@local_identifier`（文字列）で、`example/jxs-xafsDB-wg.yml` はそこに配列を書いています。前は型を確かめていなかったので通っていました。



## License

Apache License 2.0

## Author

Copyright (C) 2022 Takahiro Matsumoto (matumot@spring8.or.jp)
