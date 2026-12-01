# Pythonを用いたメタデータスキーマ確認(YAML/Python)



## Python環境構築

Python 3.10〜3.13 で動きます。condaを利用した場合、以下の手順で行います。

```
> conda create -n xafs-schema python=3.12
> conda activate xafs-schema
(xafs-schema)> pip install -e .
```

`pip install -e .` で、必要なパッケージ（`jsonschema`・`PyYAML`・`openpyxl`）と `xafs-schema` コマンドが入ります。
テストも動かすときは `pip install -e ".[test]"` のあと `pytest` です。

前に `pip install -r requirements.txt` で作った環境（`PyYAML==6.0` などに固定）は、`pip install -e .` で新しい版に上がります。



## 利用方法

`xafs-schema check` に、確かめるメタデータのファイル（YAML または JSON）を渡します。いくつでも、`*` を使っても渡せます。

```
(xafs-schema)> xafs-schema check example/jxs-xafsDB-wg.yml
... schema: ...\xafs_schema\schemas\xafs-schema.json  (XAFS metadata schema (XAFS.20230203, loose))
... check example/jxs-xafsDB-wg.yml: NG
     line 350  [reference.identifier.local_identifier] [{'local_identifier': 'V-00100'}] is not of type 'string', 'number', 'null'
```

1 行が 1 つの問題です。行番号、項目のパス（配列の何番目かは `[0]`）、理由の順です。

| オプション | 意味 |
| --- | --- |
| （なし） | 緩いスキーマ（`xafs-schema.json`）。数値と文字列を区別せず、空欄もOK |
| `--strict` | 厳しいスキーマ（`xafs-schema-strict.json`）。型も確かめ、空欄は誤り。標準試料データなど信頼度の高いデータに対してはこちらを推奨します |
| `--schema <ファイル or URL>` | ほかの JSON Schema を使う。Excel（`.xlsx`）を渡すと、その場で JSON Schema を作って使う（`--strict` も効く） |
| `--json <ファイル>` | 結果を JSON にも書き出す |

何も指定しないときは、パッケージに入っている最新のリリース（今は XAFS.20230203）のスキーマを使います。

```
(xafs-schema)> xafs-schema check --strict example/jxs-xafsDB-wg.yml
... check example/jxs-xafsDB-wg.yml: NG
      line 56  [files[0].format] 9809 is not of type 'string'
      line 93  [instrument.monochromator.detail.crystal_plane] 111 is not of type 'string'
      line 98  [instrument.monochromator.detail.groove_density] None is not of type 'number'
...
```

終了コードは、0＝問題なし、1＝問題あり、2＝読めないファイルがある、です。バッチや CI でそのまま使えます。

`python -m xafs_schema check ...` でも同じです。



## 何を確かめるか

JSON Schema（Draft 2020-12、`jsonschema` パッケージ）で確かめるもの：

- スキーマに無いキー（独自の項目はトップの `local:` の下に書けば自由）
- 必須（Option が `required`）の欠け
- 型（strict のとき）：`string`・`text`・`keyword` は文字列、`double` は数値、`integer` は整数、`date` は日付の文字列
- 選択肢（Enum）に無い値
- 日付の形：`2023-02-03`、`2023-02-03 10:30`、`2023-02-03 10:30:00`、`2023-02-03T10:30:00+09:00` など

JSON Schema では書けないので、コードで確かめるもの：

- 重なったキー（YAML を読むと後のほうだけが残って、前のほうが黙って消える）
- 形は合っているが存在しない日付（`2023-02-30`）

YAML は VS Code の YAML 拡張と同じ YAML 1.2 の読み方で読みます。そのため、コマンドと VS Code で結果がそろいます。

| 書き方 | 読んだ値 | 前（PyYAML の YAML 1.1）|
| --- | --- | --- |
| `create_time: 2023-02-03` | 文字列 `"2023-02-03"` | 日付の値（型の誤りになるので `"..."` で囲む必要があった） |
| `energy: 1e6` | 数値 1000000.0 | 文字列 `"1e6"`（前の `check_schema.py` は独自に直していた） |
| `access_rights: yes` | 文字列 `"yes"` | 真偽値 `True` |
| `crystal_plane: 011` | 数値 11 | 数値 9（8 進数） |



## 前の使い方（check_schema.py）

前と同じく `python check_schema.py <ファイル>` も使えます。`config.yml` の `schema_path` のスキーマで確かめます。

```yaml
schema_path: ./release/20230203/2020-12/xafs-schema.json
#schema_path: ./release/20230203/2020-12/xafs-schema-strict.json
#schema_path: https://raw.githubusercontent.com/xafs-db/xafs-schema/main/release/20230203/2020-12/xafs-schema.json
```

古い形のスキーマ（`./release/20230203/xafs-schema.json` など）も指定できます。ただし古い形のスキーマは、Excel で `string` の項目の型を確かめません。



## Python から使う

```python
from xafs_schema import check

for p in check.check_file("example/jxs-xafsDB-wg.yml", strict=True):
    print(p.line, p.path, p.message)
```
