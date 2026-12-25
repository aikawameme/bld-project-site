# BLD Project 公式サイト

キャラクターコンテンツ「BLD Project / BLD: The Battle by Legendary Divers」の公式サイトです。

## 内容

- ストーリーと世界観
- 歴史年表
- A区の7地区
- マフィア7組織
- 水銀の双王と6チーム全24名、あわせて26キャラクター
- チームフィルター、キャラクター検索、詳細プロフィール
- バックボーンは、開くまで隠れるスポイラー表示

## キャラクター設定の書き換え方

キャラクターとチームの設定は **`data/characters.toml`** に分離してあります。
`index.html` を直接編集する必要はありません。

### GitHub上で編集する場合

GitHubで `data/characters.toml` を編集してコミットしたあと、ローカルで
`python3 build.py` を実行して `index.html` もコミットしてください。
Museに「TOMLを更新したので再生成して」と頼んでもらっても大丈夫です。

### ローカルで編集する場合

```sh
# data/characters.toml を編集したあと
python3 build.py
```

`index.html` が再生成されるので、`data/characters.toml` と `index.html` の
両方をコミットしてください。Python 3.11 以降が必要です（追加ライブラリは不要）。

検証だけしたい場合は `python3 build.py --check` を実行してください。

### TOMLの書き方

- `[[teams]]` がチーム、`[[characters]]` がキャラクターです。
- キャラクターの `team` には、所属チームの `id` を書きます。
- `[characters.fields]` の項目は自由に追加できます。追加した項目は
  プロフィール欄にそのまま表示されます。
- 長い文章は `"""` で囲む複数行文字列で書けます。

## ファイル構成

| ファイル | 役割 |
| --- | --- |
| `data/characters.toml` | チーム・キャラクター設定（編集するのはここ） |
| `template.html` | サイトの見た目と文章のテンプレート |
| `build.py` | TOMLとテンプレートから `index.html` を生成 |
| `index.html` | 生成済みサイト（ブラウザで開けます） |

## 使い方

`index.html` をブラウザで開いてください。単一ファイルの静的サイトです。
