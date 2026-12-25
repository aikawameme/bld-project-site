# キャラクター設定データ

BLD Projectのチームとキャラクターの設定は、すべてこのディレクトリで管理します。
書き換えたら、リポジトリのルートで `python3 build.py` を実行してください。

## ファイル構成

| ファイル | 内容 |
| --- | --- |
| `teams.toml` | チーム7つの名前・色・紹介文 |
| `characters/NN-名前.toml` | キャラクター1人分の設定（26ファイル） |
| `characters/_template.toml` | 新規キャラクターの雛形 |

## キャラクター一覧

### 水銀の双王

| # | キャラクター | 二つ名 | ファイル |
| --- | --- | --- | --- |
| 1 | ザック・ゼニス（Zac Zenith） | 雷神 | `characters/01-zac-zenith.toml` |
| 2 | ユーリ・ヨーク（Yuri York） | 風神 | `characters/02-yuri-york.toml` |
### RED MAD LAAADS//

| # | キャラクター | 二つ名 | ファイル |
| --- | --- | --- | --- |
| 3 | マクスウェル・ミラー（Maxwell Miller） | 狂犬 | `characters/03-maxwell-miller.toml` |
| 4 | ニコラス・ノーマン（Nicholas Norman） | 番犬 | `characters/04-nicholas-norman.toml` |
| 5 | パブロ・パイパー（Pablo Piper） | 猛犬 | `characters/05-pablo-piper.toml` |
| 6 | オリバー・オズボーン（Oliver Osborne） | 忠犬 | `characters/06-oliver-osborne.toml` |
### BLUE JUICE = blues

| # | キャラクター | 二つ名 | ファイル |
| --- | --- | --- | --- |
| 7 | クウェイド・クイン（Quaid Quinn） | 花魁 | `characters/07-quaid-quinn.toml` |
| 8 | ラドミール・ロマノフ（Radomir Romanov） | 用心棒 | `characters/08-radomir-romanov.toml` |
| 9 | ティモシー・トレヴァー（Timothy Trevor） | ポン引き | `characters/09-timothy-trevor.toml` |
| 10 | サミュエル・スティール（Samuel Steele） | 支配人 | `characters/10-samuel-steele.toml` |
### #Orange_coMeet_MonSTARs!

| # | キャラクター | 二つ名 | ファイル |
| --- | --- | --- | --- |
| 11 | エズラ・エマーソン（Ezra Emerson） | ラム | `characters/11-ezra-emerson.toml` |
| 12 | フィン・フィードラー（Finn Fiedler） | ピーコック | `characters/12-finn-fiedler.toml` |
| 13 | ファン・ヒョンウ（Hwang Hyun-woo） | ディア | `characters/13-hwang-hyun-woo.toml` |
| 14 | ギデオン・ガロ（Gideon Gallo） | ホーネット | `characters/14-gideon-gallo.toml` |
### Mossy Quad PaWWns.

| # | キャラクター | 二つ名 | ファイル |
| --- | --- | --- | --- |
| 15 | イアン・アイアンズ（Ian Irons） | 金将 | `characters/15-ian-irons.toml` |
| 16 | ジェームズ・ジョーンズ（James Jones） | 香車 | `characters/16-james-jones.toml` |
| 17 | ルカ・レオナルディ（Luca Leonardi） | 飛車 | `characters/17-luca-leonardi.toml` |
| 18 | ケイイチ・カトー（Keiichi Kato） | 桂馬 | `characters/18-keiichi-kato.toml` |
### Au de Nobles

| # | キャラクター | 二つ名 | ファイル |
| --- | --- | --- | --- |
| 19 | ユリシーズ・アンダーウッド（Ulysses Underwood） | 皇帝 | `characters/19-ulysses-underwood.toml` |
| 20 | ヴィンセント・ヴァンス（Vincent Vance） | 節制 | `characters/20-vincent-vance.toml` |
| 21 | シェ・シャオユー（Xie Xiaoyu） | 愚者 | `characters/21-xie-xiaoyu.toml` |
| 22 | ウィリアム・ウォーカー（William Walker） | 魔術師 | `characters/22-william-walker.toml` |
### ”Halo, Ivory World.”

| # | キャラクター | 二つ名 | ファイル |
| --- | --- | --- | --- |
| 23 | エイブラハム・アステル（Abraham Astell） | チェシャ猫 | `characters/23-abraham-astell.toml` |
| 24 | ベンジャミン・ブルックス（Benjamin Brooks） | 打出の小槌 | `characters/24-benjamin-brooks.toml` |
| 25 | デヴィッド・ドイル（David Doyle） | 笑う男 | `characters/25-david-doyle.toml` |
| 26 | チャールズ・クロフォード（Charles Crawford） | 笛吹き男 | `characters/26-charles-crawford.toml` |

## 書き換え方

- キャラクターの設定は、その人のファイルだけを編集してください。
- `[fields]` の項目は自由に追加できます。追加した項目はプロフィール欄に表示されます。
- 長い文章は `"""` で囲む複数行文字列で書けます。
- 表示順はファイル名の番号順です。新しいキャラクターは `_template.toml` をコピーしてください。
- バックボーンは、サイトではスポイラーを開くまで隠れた状態で表示されます。
