# Visual Studio Codeを用いたメタデータスキーマ確認 (YAML)

VS Code の YAML 拡張に JSON Schema を読ませると、メタデータの YAML を書いている途中に確かめられます。
`xafs-schema check`（[README_python.md](./README_python.md)）と同じスキーマなので、結果もそろいます。

- キーにカーソルを合わせると、説明（日本語・英語）・Key name・必須かどうか・型が出る
- 型の違い・選択肢に無い値・スキーマに無いキー・必須の欠け・日付の形に波線が出る
- `Ctrl+Space` でキーや選択肢（`access_rights` の open / close など）を補える



## 事前準備

### YAMLプラグインのインストール

Visual Studio Codeを起動し、左の拡張機能（Extensions、`Ctrl+Shift+X`）を開き、検索窓で yaml を入力し、検索します。そこで現れた Red Hat の YAMLプラグイン（`redhat.vscode-yaml`）の **Install** を押します。

![拡張機能の検索で出た Red Hat の YAML。右の詳細に Install のボタンがある](./fig/vscode-install.png)

2.0.0 以降の版は、JSON Schema の draft-04・draft-07・2019-09・2020-12 に対応し、YAML を YAML 1.2 として読みます（拡張の説明より）。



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

* `Ctrl+Shift+P`（または `F1`）でコマンドパレットを開き、**Preferences: Open User Settings (JSON)** を選びます。
* 開いた settings.json では以下のようにyaml.schemasの設定を入力します。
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

図は `example/jxs-xafsDB-wg.yml` を、このリポジトリの `.vscode/settings.json`（緩いスキーマ）で開いたところです。
エディタの上（1 行目の上）に、使っているスキーマの名前（`XAFS metadata schema (XAFS.20230203, loose)`）が出ます。下の帯にも出ます。

### 説明を見る

メタデータのキーにマウスを乗せると、説明が出ます。見出しが日本語の説明、その下に英語の説明・Key name・必須かどうか・型、補足（Supplement）、選べる値（Enum）、例です。

![access_rights にマウスを乗せたところ。アクセス権限、@data_info@access_rights (optional · string)、選べる値 open / close](./fig/vscode-hover.png)

### 誤りを見る

スキーマに合わないところに赤い波線が出ます。下の図では、3 か所をわざと間違えています。

- `access_rights: opne`（選べる値に無い）
- `colour: blue`（スキーマに無いキー）
- `create_time: "2022/12/04"`（日付の形でない。`2022-12-04` と書く）

![赤い波線が出た YAML](./fig/vscode-errors.png)

下の帯の ⊗ の数を押すと、「問題」（Problems）の一覧が開きます。メッセージ・項目の説明・行と列が並び、押すとその行に飛びます。
4 つ目の `[reference] サンプル識別子 (ローカル)` は、例のファイルにもともとある食い違いです（スキーマでは文字列なのに、配列で書いている）。

![問題の一覧。Value is not accepted、Property colour is not allowed、String does not match the pattern、Incorrect type が並ぶ](./fig/vscode-problems.png)

日付の形の誤りは、VS Code では `String does not match the pattern of "^\d{4}-..."` のように決まりの式がそのまま出ます。
`xafs-schema check` では「日付の形（2023-02-03 / 2023-02-03 10:30:00 など）でない」と出ます。

### 補完する

値を消して `Ctrl+Space` を押すと、選べる値が出ます（`access_rights` なら close / open。緩いスキーマでは空欄の null も）。キーの位置で押すと、その階に書けるキーが出ます。

![access_rights の値の候補に close・null・open が出たところ](./fig/vscode-completion.png)



## 前の形のスキーマとの違い

前の設定（`.../release/20230203/xafs-schema.json` など）もそのまま動きますが、次の点で今のスキーマ（`.../release/20230203/2020-12/...`）をおすすめします。

* Excel で `string` の項目（161 項目）の型を確かめる（前は何も確かめていなかった）
* 日付だけ（`2023-02-03`）と時刻付き（`2023-02-03 10:30:00`）の両方を、同じ決まりで確かめる
* `xafs-schema check` と同じ結果になる（前のスキーマは新しい `jsonschema` で読めなかった）

VS Code の YAML 拡張は YAML 1.2 で読むので、`create_time: 2023-02-03` は文字列のままです（`"..."` で囲まなくてよい）。

JSON Schema では書けない次の 2 つは、VS Code では出ないことがあります。`xafs-schema check` で確かめてください。

* 存在しない日付（`2023-02-30`）
* 重なったキー（YAML 拡張も多くの版で指摘しますが、スキーマとは別の働きです）

スキーマは Draft 7 と 2020-12 で意味の同じキーワードだけで書いているので、Draft 7 までしか知らない古い版の YAML 拡張でも同じに確かめられます。
