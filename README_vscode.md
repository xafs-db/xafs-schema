# Visual Studio Codeを用いたメタデータスキーマ確認 (YAML)

VS Code の YAML 拡張に JSON Schema を読ませると、メタデータの YAML を書いている途中に確かめられます。
`xafs-schema check`（[README_python.md](./README_python.md)）と同じスキーマなので、結果もそろいます。

- キーにカーソルを合わせると、説明（日本語・英語）・Key name・必須かどうか・型が出る
- 型の違い・選択肢に無い値・スキーマに無いキー・必須の欠け・日付の形に波線が出る
- `Ctrl+Space` でキーや選択肢（`access_rights` の open / close など）を補える



## 事前準備

### YAMLプラグインのインストール

Visual Studio Codeを起動し、左下の Extensionsをクリックし、左上の検索窓で yaml を入力し、検索します。そこで現れた Red Hat の YAMLプラグイン（`redhat.vscode-yaml`）をインストールします。

![](./fig/vscode-0.PNG)



## スキーマとYAMLファイルを結びつける

使うスキーマは次の 2 つです（JSON Schema Draft 2020-12）。

| スキーマファイル | 説明 |
| --- | --- |
| `https://raw.githubusercontent.com/xafs-db/xafs-schema/main/release/20230203/2020-12/xafs-schema.json` | データ型のチェックは緩くなっています（数値・文字列の区別なし、空欄もOK） |
| `https://raw.githubusercontent.com/xafs-db/xafs-schema/main/release/20230203/2020-12/xafs-schema-strict.json` | データ型のチェックも行い、空欄は誤りです。標準試料データなど信頼度の高いデータに対してはこちらのスキーマ利用を推奨します |

結びつけ方は 3 通りあります。どれか 1 つで足ります。

| 結びつけ方 | 書く場所 | 向いているとき |
| --- | --- | --- |
| ファイルごと | YAML の 1 行目 | 1 つのファイルだけ・人に渡すファイル |
| フォルダごと | 作業フォルダの `.vscode/settings.json` | 1 つのフォルダでまとめて書く・直す |
| 自分の PC 全体 | ユーザーの `settings.json` | いつも同じスキーマを使う |

### ファイルごと（YAML の 1 行目）

```yaml
# yaml-language-server: $schema=https://raw.githubusercontent.com/xafs-db/xafs-schema/main/release/20230203/2020-12/xafs-schema-strict.json
data_info:
  ...
```

### フォルダごと（.vscode/settings.json）

作業フォルダに `.vscode/settings.json` を作ります。このリポジトリにも、`example/` の YAML を手元の緩いスキーマで確かめる設定を入れてあります。

```json
{
  "yaml.schemas": {
    "https://raw.githubusercontent.com/xafs-db/xafs-schema/main/release/20230203/2020-12/xafs-schema.json": ["*xafs*.yml", "metadata*.yml"]
  }
}
```

VS Code は、信頼していないフォルダ（左下に **Restricted Mode** と出る）では `.vscode/settings.json` を読みません。そのときは左下の Restricted Mode を押して **Trust** を選びます。

### 自分の PC 全体（ユーザーの settings.json）

* 左下の1で Settingsを選択します。
* 2の上部の検索窓で settings と入力します。
* その結果表示される 3 の Edit in settings.json をクリックします。

![img](./fig/vscode-1.png)

* settings.json では以下のようにyaml.schemasの設定を入力します。
  * **下記ではスキーマチェックを対象ファイルを \*xafs\*.yml としていますが、metadata\*.yml など、利用状況に応じて適宜スキーマチェック対象ファイルを変更してください。**

```json
{
    "yaml.schemas": {
        "https://raw.githubusercontent.com/xafs-db/xafs-schema/main/release/20230203/2020-12/xafs-schema-strict.json": [
            "*xafs*.yml"
        ]
    }
}
```

インターネットにつながらない PC では、スキーマのファイルを手元に置いて、URL の代わりにフルパス（`C:/Users/<名前>/schemas/xafs-schema-strict.json`）を書きます。



## スキーマチェックの利用例

* メタデータ語彙の上にカーソルを移動させると説明が表示されます。

![](./fig/vscode-2.png)



* メタデータに整合性が取れていない場合にはエラーメッセージが表示されます。
  * 下記の場合では "10^6" から "10.0e+6"に変更するとエラーは消えます。


![](./fig/vscode-3.png)

（図は前の形のスキーマのときのものです。今のスキーマでは、説明の見出しに日本語の説明が出ます。）



## 前の形のスキーマとの違い

前の設定（`.../release/20230203/xafs-schema.json` など）もそのまま動きますが、次の点で今のスキーマ（`.../release/20230203/2020-12/...`）をおすすめします。

* Excel で `string` の項目（161 項目）の型を確かめる（前は何も確かめていなかった）
* 日付だけ（`2023-02-03`）と時刻付き（`2023-02-03 10:30:00`）の両方を、同じ決まりで確かめる
* `xafs-schema check` と同じ結果になる（前のスキーマは新しい `jsonschema` で読めなかった）

VS Code の YAML 拡張は YAML 1.2 で読むので、`create_time: 2023-02-03` は文字列のままです（`"..."` で囲まなくてよい）。

JSON Schema では書けない次の 2 つは、VS Code では出ないことがあります。`xafs-schema check` で確かめてください。

* 存在しない日付（`2023-02-30`）
* 重なったキー（YAML 拡張も多くの版で指摘しますが、スキーマとは別の働きです）

スキーマは Draft 7 と 2020-12 で意味の同じキーワードだけで書いているので、YAML 拡張の版が Draft 7 までしか知らなくても同じに確かめられます。
