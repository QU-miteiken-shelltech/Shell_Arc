[English version: README.md](README.md)

# ShellArc 2027

ShellArc 2027 は、コンテンツ制作（カット、素材、担当者、状態）のためのデスクトップ制作管理ツールです。**MSK（Multimedia System Kernel）** という内容アドレス型のグラフストアを土台にしています。MSK ではすべての情報がノードです。進行表、依存関係グラフ、作業量の一覧といった表示は保存せず、必要なときに保存データから導き出します。

プロジェクトは次の部分からできています。

- **`shellarc_msk`**: MSK ストア本体（オブジェクト、バイナリ保存、キャッシュ、差分とマージ、グラフのノード）
- **`shellarc_engine`**: MSK の上のアプリケーション機能（作成・読み取り・書き込み・マージ、テーブル、マウントしたファイルの追跡、リモート転送、ワークフロー）。ローカルのサーバープロセスとして動きます
- **`shellarc_client`**: PySide6 のデスクトップクライアント。このサーバー経由でエンジンを使います
- **`cloudflare/`**: R2 の署名付き URL の発行と分散ロックを担う Cloudflare Worker
- **`spec/`**: MSK の形式仕様書（LaTeX ソースと PDF）

> **状況:** 開発初期（v0.1.0）です。API、ディスク上の形式、UI はまだ変わります。

## ドキュメント

`doc/` の文書と仕様書は英語版と同じものです。

| 文書 | 内容 |
| --- | --- |
| [doc/architecture.md](doc/architecture.md) | 層構成、クライアントとエンジンサーバーの分離、ストレージ、データの流れ（英語） |
| [doc/reference.md](doc/reference.md) | コマンド、設定、ファイル形式、Python API、Worker API（英語） |
| [spec/shellarc_msk_spec.pdf](spec/shellarc_msk_spec.pdf) | MSK の形式的な定義 |

## 必要なもの

- Python **3.13 以上**
- [uv](https://docs.astral.sh/uv/)
- Linux で `webbased` パッケージを使う場合: システムの GTK と WebKit2GTK
- 任意: [direnv](https://direnv.net/)（`sa` コマンド用）
- Worker 用: Node.js と Wrangler

## クイックスタート

```sh
uv sync
```

**1. エンジンサーバーを起動します。** メニューバー／システムトレイにアイコンが出ます（緑: 動作中、赤: 停止中）。

```sh
uv run python -m shellarc_engine.shellarc_server
```

**2. 別のターミナルでクライアントを起動します。**

```sh
uv run python -m shellarc_client.main
```

direnv を使う場合は、最初に一度 `direnv allow` を実行すれば、`sa` で上と同じことができます。

**3. データフォルダを選びます。** 環境変数 `MSK_ROOT` が実在するフォルダを指していないと、クライアントは「Initial Settings」ダイアログを開きます。ここで `MSK_ROOT` を次回以降のために保存することもできます。

**4. クライアントの設定を作ります。** Task タブと Table タブには、`<MSK_ROOT>/client/client_config.json` にいくつかのキーが必要です。新しいデータフォルダでは、次の内容でファイルを作ってください。

```json
{
   "mounted_dir": "/path/to/your/working/files",
   "tables": [],
   "managed_files": { "tracking": {}, "detected": [], "untracked": [] },
   "file_linkage": { "record_field": "Main", "filter_property": [] },
   "call_actions": {}
}
```

`Main` は、ファイルを紐付けるフィールドの名前に置き換えてください。各キーの説明は[設定のリファレンス](doc/reference.md#client_configjson)にあります。

### クライアントのオプション

| オプション | 効果 |
| --- | --- |
| `-c`, `--clean` | Data タブだけを表示 |
| `-i`, `--inspect` | バイナリのストアファイルを調べる画面だけを表示 |
| `-d`, `--root` | フォルダが設定済みでも、データフォルダのダイアログを開く |
| `--lang <code>` | 画面の言語（`ja`、`en` など。指定しないとOSの設定） |

### タブ

| タブ | できること |
| --- | --- |
| **Data** | フィールド、型、プロパティを作り、新しいデータセットを用意する |
| **Task** | `mounted_dir` のファイルを追跡し、コンテナに紐付ける。1つのファイルは *Tracking*・*Detected*・*Untracked* のどれか1つに入ります |
| **Table** | MSK のデータから表を組み立て、組み立て方を保存する |
| **Graph** | フィールドのノードをキャンバスに配置する（右クリックで追加） |
| **Package** | データフォルダに置いた小さなツールを実行する（[後述](#パッケージ)） |
| **Call**, **Chat** | 未実装 |

クライアントは標準でダークモードです。色は `src/shellarc_client/style/theme.py`、形は `style/modern.qss` にあります。

> **デバッグモードのバックアップ:** Python を `-O` なしで実行すると、クライアントは起動時に `<MSK_ROOT>/msk` を `<MSK_ROOT>/msk_1` にコピーします。終了時にそのコピーから復元するかをターミナルで聞かれます。`y` と答えると、そのセッションでの変更は失われます。これを省くには `uv run python -O -m shellarc_client.main` で起動してください。

## パッケージ

パッケージは、`<MSK_ROOT>/packages/` にある `sa_package.ini` を持つフォルダです。Package タブにはパッケージごとに1枚のカードが出ます。追加したパッケージを表示するには、クライアントを再起動してください。

```
<MSK_ROOT>/packages/frame_calc/
  sa_package.ini
  icon.png
  index.html
```

```ini
[config]
type = webbased
name = Frame Calculator
description = Converts seconds + frames
icon = icon.png

[entry]
common = index.html
```

`[entry]` には、`common` の代わりに `windows`・`macos`・`linux` のキーでOSごとのファイルを指定することもできます。

| `type` | エントリファイル | **Run** の動作 |
| --- | --- | --- |
| `cli` | テキストファイル。1行に1コマンド（`#` はコメント） | 行を `&&` でつなぎ、新しいターミナルで実行（Linux は `gnome-terminal`） |
| `cli_wgui` | JSON ファイル（下記） | 入力欄を表示し、コマンドを実行して出力を表示 |
| `qt_standalone` | `ShellArcPackageEntryWin(QMainWindow)` を定義する Python ファイル | そのウィンドウをクライアント内で開く |
| `webbased` | HTML ファイル | OS の Web エンジンのウィンドウで開く（[pywebview](https://pywebview.flowrl.com/)） |
| `sa_override` | | 未実装 |

`cli_wgui` のエントリには、コマンドとそのオプションを書きます。

```json
{
   "cmd": "python check.py",
   "gui": {
      "--file":  { "type": "file", "help": "Any file of the sequence" },
      "--start": { "type": "input", "default": "1", "constrain": "[0-9]*" },
      "--show":  { "type": "dropdown", "constrain": "missing / all", "default": "missing" },
      "--count": { "type": "checkbox", "default": "true" }
   }
}
```

コマンドはシェルを介さず、パッケージのフォルダで実行されます。先頭に `-` がない名前には `--` が付き、空の値は渡されません。`constrain` は、`input` では正規表現、`dropdown` では選択肢です。

`webbased` のページは、ウィンドウを開いている間だけ、そのフォルダから `127.0.0.1` のランダムなアドレスで配信されます。

> **信頼できるパッケージだけを入れてください。** パッケージはあなたのユーザー権限で動き、`qt_standalone` はクライアントの中で動きます。`type` が不明な場合や `[entry]` がない場合は、Package タブの作成が止まります。

## チャット

Chatタブは [ShellArc ChatOps](https://github.com/QU-miteiken-shelltech/ShellArc_ChatOps)（matrix.org のクライアント）です。チャンネルごとにカットが対応し、`channel_pivot` にはカットの値（`c1` など）を入れます。右側にそのカットのグラフ、入力欄の下にそのカットの追跡中のファイルが表示されます。参加する Space と、使うプロパティは `client_config.json` の `chat_ops` で設定します（[doc/reference.md](doc/reference.md) を参照）。

ログイン情報は `~/.config/chatops/session.json` に平文で保存されます。

## コマンドラインクライアント

`shellarc_cli` は、フィールド、型、プロパティ、コンテナ、マウントしたファイルの操作をターミナルから行います。エンジンサーバーの起動が必要です。Qtの画面は使いません。

```sh
uv run python -m shellarc_cli status
uv run python -m shellarc_cli field list
uv run python -m shellarc_cli container set Main --where name=cut01 status=wip
uv run python -m shellarc_cli container find Main status=wip --json
uv run python -m shellarc_cli files scan
uv run python -m shellarc_cli --help
```

| コマンド | 操作 |
| --- | --- |
| `field` | `list`, `show`, `create`, `add-prop` |
| `type`, `prop` | `list`, `create` |
| `container` | `list`, `show`, `find`, `set`, `step` |
| `files` | `list`, `scan`, `track`, `untrack` |

コンテナIDは先頭の数文字に省略できます。`--json` を付けると、結果をJSONで出力します。

## 言語

クライアントは英語で書かれていて、日本語の翻訳があります。OSの言語に従い、`--lang` で切り替えられます。エンジンサーバーのトレイメニューは英語のままです。

コードでは、文字列を `self.tr("...")` で囲み（値を入れるときは f-string ではなく `.format()`）、翻訳を更新します。

```sh
find src/shellarc_client -name '*.py' | tr '\n' '\0' | xargs -0 sh -c 'uv run pyside6-lupdate "$@" -ts src/shellarc_client/i18n/shellarc_ja.ts' sh
uv run pyside6-lrelease src/shellarc_client/i18n/shellarc_ja.ts
```

2つのコマンドの間に、`shellarc_ja.ts` の新しい項目を手作業か Qt Linguist で翻訳してください。ほかの言語は、同じ手順で `shellarc_<code>.ts` を作ります。

## リモート転送の認証情報

`shellarc_engine.transfer` は、次の値を `.secret/.env` ファイルから読みます。

```
API_ENTRY_URL=<デプロイした Worker の URL>
R2_API_TOKEN=<Worker の API_TOKEN と同じ値>
```

現在のコードは、`.secret/` を**リポジトリの1つ上のフォルダ**で探します。

## リポジトリの構成

```
src/
  shellarc_msk/            MSK コア
    mskob/                 オブジェクト: Type, Property, Field, Address, Entity, Container, HexIndex
    mskdn/                 グラフ層: ノード、メタノード、抽象エッジ・有向エッジ、ハイパーグラフ
    mskdf/                 差分の解決とコンテナ集合のマージ
    mskcc/                 オブジェクトキャッシュ
    mskut/                 パス解決と、オンメモリ / mmap のデータアクセス
    mskex/                 例外の型
  shellarc_engine/
    shellarc_server.py     エンジンサーバー（トレイアプリ）
    mskio/                 MSK の作成 / 読み取り / 書き込み / マージの補助
    tables/                2次元リスト上での表の構築と、表定義の保存
    mount/                 マウントしたディレクトリのファイルとタグの追跡
    transfer/              R2 のアップロード・ダウンロード、リモートロック、ワークフロー
    config/                データフォルダ (MSK_ROOT) と client_config.json
  shellarc_client/
    main.py                アプリケーションの入口
    engine_hook.py         engine / MSK の import をサーバーに向ける
    style/                 テーマの色、スタイルシート、共通ウィジェット
    ui/                    タブごとのフォルダ、初期設定ダイアログ、web_ops
                           （パッケージが使う Web ウィンドウ）
bin/sa                     クライアント起動用のショートカット
cloudflare/                Worker のソース (src/index.ts)
dev/debugger.py            MSK の1フィールドを編集する単体の Tk テーブルエディタ
doc/                       アーキテクチャとリファレンス
spec/                      MSK 仕様書
resources/                 スプラッシュ画像
```

## デバッグ用テーブルエディタ

`dev/debugger.py` は小さな Tk のツールです。MSK の1つのフィールドを、コンテナを行、プロパティを列とする表で表示し、MSK の API を通してセルを編集できます。エンジンサーバーは必要ありません。

```sh
uv run python dev/debugger.py --root <msk/ を含むフォルダ> --field Main
```

`--root` は**そのプロセス内だけ**でデータルートを置き換えるので、データのコピーを指定して使えます。このツールはファイルをメモリにキャッシュします。同じストアに書き込む他のプロセス（エンジンサーバーを含む）と同時に動かさないでください。

## Cloudflare Worker

`wrangler.toml` は git の管理外なので、自分で作成します。次の設定が必要です。

- R2 バケットのバインディング `BUCKET`
- Durable Object のバインディング `LOCK` → クラス `LockDO`（`new_sqlite_classes` のマイグレーションを指定）
- 変数 `R2_BUCKET_NAME` と `ALLOWED_ORIGIN`
- シークレット `R2_ACCESS_KEY_ID`、`R2_SECRET_ACCESS_KEY`、`R2_ACCOUNT_ID`、`API_TOKEN`（`wrangler secret put` で設定）

```sh
cd cloudflare
npm install
npx wrangler deploy
```

ルートの一覧は[リファレンス](doc/reference.md#worker-api)にあります。

## 開発

mypy（`dev` 依存グループに含まれます）で型チェックします。

```sh
uv run mypy src
```

## ライセンス

Apache License 2.0。[LICENSE](LICENSE) を参照してください。
