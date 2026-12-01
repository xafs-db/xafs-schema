# メタデータスキーマ作成方法



## Python環境の準備

Python 3.10〜3.13 で動きます。condaを利用する場合は、以下の手順でPython環境を構築します。

```
> conda create -n xafs-schema python=3.12
> conda activate xafs-schema
(xafs-schema)> pip install -e ".[test]"
```



## メタデータスキーマの作成手順

まず、Excel の定義そのものに気になるところが無いかを見ます（知らないデータ型、型に合わない例、Enum に無い例、重なった Key name）。

```
(xafs-schema)> xafs-schema lint release/20230203/metadata_schema-xafs.xlsx
... metadata_schema-xafs.xlsx: XAFS.20230203, 254 items (required 9)
    warning: measurement!A76 @measurement@detectors.hardware@retarding_voltage_unit: 例 'V' が型 double に合わない
    warning: measurement!A91 @measurement@detectors.processing_lines.processors.spatial_resolution_unit: 例 'um' が型 double に合わない
```

以下のコマンドで、指定したメタデータ管理用のエクセルファイルからメタデータスキーマファイル（JSON Schema Draft 2020-12）を生成します。

```
(xafs-schema)> xafs-schema export-jsonschema release/20230203/metadata_schema-xafs.xlsx -o schema
... output schema\xafs-schema.json
... output schema\xafs-schema-strict.json
```

前と同じく `python gen_schema.py release/20230203/metadata_schema-xafs.xlsx` でも `./schema/` に作られます。

* **xafs-schema.json**（緩い）
  * データ型のチェックは緩くなっています（数値・文字列の区別なし、空欄もOK）。
* **xafs-schema-strict.json**（厳しい）
  * データ型の厳格なチェックが行われ、空欄は誤りです。
  * 信頼性の高いデータ（例: 標準試料データ）にはこちらのスキーマの使用を推奨します。

どちらも、スキーマに無いキー（トップの `local:` の下は自由）・必須の欠け・Enum に無い値・日付の形は誤りにします。

バージョン（`XAFS.20230203`）は Excel の README シートの日付から取ります。



## リリースするとき

1. `release/YYYYMMDD/` に Excel を置く
2. 公開する URL を `$id` に入れて作る

   ```
   xafs-schema export-jsonschema release/YYYYMMDD/metadata_schema-xafs.xlsx -o release/YYYYMMDD/2020-12 --base-url https://raw.githubusercontent.com/xafs-db/xafs-schema/main/release/YYYYMMDD/2020-12
   ```

3. パッケージに入れる最新版を差しかえる：`release/YYYYMMDD/2020-12/*.json` を `src/xafs_schema/schemas/` にコピー
4. `tests/test_schema.py` の `XLSX`・`PUBLISHED`・`BASE_URL` を新しいリリースに合わせて、`pytest` を通す（Excel・公開用・パッケージ用の 3 つが食い違っていると落ちる）



## JSON Schema の形

* `$schema` は `https://json-schema.org/draft/2020-12/schema`。
* `$ref` を使わず、メタデータと同じ入れ子の形で書いています。VS Code でキーにカーソルを合わせると、日本語の説明（`title`）、英語の説明と Key name・必須かどうか・型（`description`）、例（`examples`）が出ます。
* 使うキーワードは `type`・`properties`・`required`・`additionalProperties`・`items`・`enum`・`pattern`・`anyOf` だけです。どれも Draft 7 と 2020-12 で意味が同じなので、Draft 7 までしか知らないエディタでも同じに確かめられます（`tests/test_schema.py` で確かめている）。

前の形（`gen_schema.py` 〜2023）との違い：

| | 前 | 今 |
| --- | --- | --- |
| 形 | `definitions` に全項目を並べ、`$ref` でつなぐ。各所に `"$id": "#/key/..."` | 入れ子のまま。`$ref`・`$id`（トップ以外）なし |
| `$schema` | `http://json-schema.org/draft/2020-12/schema`（誤った URL） | `https://json-schema.org/draft/2020-12/schema` |
| `string` の項目 | 型の対応表に `string` が無く、型が付いていなかった | strict は `"type": "string"`、緩いほうは `["string", "number", "null"]` |
| `date` の項目 | `pattern`（時刻が必須）か `format: date` / `date-time` の `anyOf` | 日付だけ・時刻付き・タイムゾーン付きを 1 つの `pattern` で |
| 緩いほうの配列・辞書 | 空欄は誤り | 空欄を許す（中に必須の項目がある辞書は除く） |
| `jsonschema` 4.18 以上 | `$ref` が引けずに落ちる | 読める |

Key name の読み方は前と同じです。`@` は辞書、`.` は配列の要素。データ型が `array` のキーの後ろの `@` も配列の要素です（`@files@file.name` は `files[].file[].name`）。



## XAFSメタデータスキーマのディレクトリ名

* **release/YYYYMMDD/**
  * 公開された正式版のXAFSメタデータスキーマが含まれます。
  * `release/YYYYMMDD/2020-12/`：今の形（JSON Schema Draft 2020-12）
    * `release/20230203/2020-12/xafs-schema.json`
    * `release/20230203/2020-12/xafs-schema-strict.json`
  * `release/YYYYMMDD/*.json`：前の形（そのまま残している）
* **draft/YYYYMMDD/**
  * ドラフト版のXAFSメタデータスキーマが含まれます（前の形のまま）。
