[English version: doc/reference.md](../doc/reference.md)

# リファレンス

各部分の関係は [architecture.md](architecture.md) を参照してください。

- [コマンド](#コマンド)
- [コマンドラインクライアント](#コマンドラインクライアント)
- [環境変数](#環境変数)
- [データフォルダ](#データフォルダ)
- [client_config.json](#client_configjson)
- [dcc_config.json](#dcc_configjson)
- [表の定義ファイル](#表の定義ファイル)
- [パッケージ](#パッケージ)
- [テーマ](#テーマ)
- [ストアのファイル形式](#ストアのファイル形式)
- [Python API](#python-api)
- [Worker API](#worker-api)

## コマンド

| コマンド | 用途 |
| --- | --- |
| `uv run python -m shellarc_engine.shellarc_server` | エンジンサーバーを起動（トレイメニュー: 状態、Restart、Quit） |
| `uv run python -m shellarc_client.main [-c] [-i] [-d] [--lang CODE]` | クライアントを起動。サーバーが動いている必要があります |
| `sser` | サーバーを起動（direnv を使い、リポジトリのフォルダで実行） |
| `sarc [-c] [-i] [-d] [--lang CODE]` | クライアントを起動（direnv を使い、リポジトリのフォルダで実行） |
| `uv run python -m shellarc_cli COMMAND ...` | [コマンドラインクライアント](#コマンドラインクライアント)。サーバーが動いている必要があります |
| `uv run python dev/debugger.py [--root DIR] [--field NAME] [--pkg-parent DIR]` | Tk のテーブルエディタ。サーバーは不要 |
| `uv run python -m shellarc_client.ui.web_ops.web_window FILE [--title TEXT]` | HTML ファイル1つを OS の Web エンジンのウィンドウで表示。サーバーは不要 |
| `uv run mypy src` | 型チェック |

クライアントのオプション: `-c/--clean`（Data タブだけ）、`-i/--inspect`（ストアを調べる画面だけ）、`-d/--root`（データフォルダを選び直す）、`--lang`（画面の言語。`ja`、`en` など。既定は OS の設定）。Python を `-O` 付きで実行すると、デバッグ用のバックアップは行われません。

macOS と Windows で Podman が入っている場合、サーバーは起動時に `podman machine start`、終了時に `podman machine stop` を実行します。失敗してもメッセージを出力するだけです。

## コマンドラインクライアント

`uv run python -m shellarc_cli COMMAND ...` の形で使います。操作の対象は、サーバーのデータフォルダです。すべてのコマンドで `--json` が使えます。エラーは標準エラー出力に出て、終了コードは1になります。

| コマンド | 動作 |
| --- | --- |
| `status` | 接続を確認し、データフォルダを表示 |
| `field list` | フィールドの一覧 |
| `field show FIELD` | フィールドのプロパティ |
| `field create FIELD` | フィールドを作成 |
| `field add-prop FIELD PROP` | 既存のプロパティをフィールドに追加 |
| `type list` | 型とそのリテラル |
| `type create NAME [--literal VALUE]...` | 型を作成。使える値の数だけ、順番に `--literal` を繰り返します |
| `prop list` | プロパティの一覧 |
| `prop create NAME TYPE` | 既存の型のプロパティを作成 |
| `container list FIELD` | すべてのコンテナとその値 |
| `container show FIELD ID` | 1つのコンテナの値 |
| `container find FIELD PROP=VALUE...` | すべての条件に一致するコンテナ |
| `container set FIELD PROP=VALUE... [--id ID \| --where PROP=VALUE]... [--override]` | 値を書き込む（下記） |
| `container step FIELD ID PROP STEP [--absolute]` | 型のリテラルに沿って値を動かす。移動量か位置で指定 |
| `files list` | 状態ごとのファイル |
| `files scan` | 新しいファイルを *detected* として記録し、新規・編集済み・見つからないファイルを表示 |
| `files track PATH --container ID` | ファイルを追跡し、コンテナに紐付ける |
| `files untrack PATH` | tracking か detected のファイルを *untracked* に移す |

- `PROP` はプロパティ名です。同じ名前のプロパティが複数ある場合は `NAME:TYPE` と書きます。
- `ID` は先頭の数文字に省略でき、`0x` はあってもなくてもかまいません。ただし `files track` には完全な ID が必要です。
- `container set` は、`--id` のコンテナか、すべての `--where` に一致するコンテナに書き込みます（一致するものがなければ作成し、複数あればエラー）。どちらも指定しなければ、新しいコンテナを作ります。`--override` を付けると、フィールドに定義されていないプロパティも書き込めます。

## 環境変数

| 変数 | 使う場所 | 意味 |
| --- | --- | --- |
| `MSK_ROOT` | サーバー、クライアント、デバッガ | データフォルダ（`msk/` を含むフォルダ） |
| `API_ENTRY_URL` | `transfer` | Worker の URL。`.secret/.env` から読み込み |
| `R2_API_TOKEN` | `transfer` | Worker の Bearer トークン。`.secret/.env` から読み込み |

クライアントが `MSK_ROOT` を保存するときの書き込み先:

| システム | 場所 |
| --- | --- |
| Windows | ユーザー環境変数（`setx`） |
| zsh | `~/.zshenv` |
| bash | `~/.bash_profile` |
| その他のシェル | `~/.profile` |

既定で提案されるフォルダは、`%APPDATA%`（Windows）、`~/Library/Application Support`（macOS）、`$XDG_DATA_HOME`（Linux。なければ `~/.local/share`）の中の `ShellArc2027` です。

## データフォルダ

```
<MSK_ROOT>/
  msk/                          ストア
    .msk_type, .msk_type_offset
    .msk_property, .msk_property_offset
    .msk_field, .msk_field_offset
    .msk_adress, .msk_adress_offset
    .msk_container_<field>      フィールドごとに1ファイル
  client/
    client_config.json
    table_<name>.json
    workflows/                  call_actions から参照されるスクリプト
  dcc/
    dcc_config.json             Launcher タブに出るツール
  packages/<name>/              Package タブに出るツール
  tmp/
    server.json                 サーバーの動作中だけ存在
  backup/                       マージ前に作られるコピー
  msk_1/                        デバッグモードでの msk/ のバックアップ
```

足りないフォルダとストアのファイルは、最初にアクセスしたときに作られます。

## client_config.json

| キー | 型 | 意味 |
| --- | --- | --- |
| `mounted_dir` | 文字列 | 作業ファイルのフォルダ。Task タブに**必須** |
| `tables` | 文字列のリスト | 保存した表の名前。表を保存する前に、このキーが必要です |
| `managed_files.tracking` | オブジェクト | `path → { affiliation, last_scanned, custom_tags }` |
| `managed_files.detected` | リスト | 見つかったが、まだ登録していないファイル |
| `managed_files.untracked` | リスト | ユーザーが無視することにしたファイル |
| `file_linkage.record_field` | 文字列 | ファイルを紐付けるコンテナのフィールド |
| `file_linkage.filter_property` | リスト | `[[プロパティ名, 型名], ...]`。ファイルのコンテナを選ぶときに表示されます |
| `call_actions` | オブジェクト | `アクション名 → { filepath, function }` |
| `chat_ops.space` | 文字列 | Chat タブの Matrix Space。`#alias:server` か `!id`。ないときはログイン画面で尋ねます |
| `chat_ops.pivot_property` | リスト | `[プロパティ名, 型名]`。このプロパティの値がチャンネルの `channel_pivot` になります（例: `["カット", "cut_num"]`）。Chat タブのグラフとファイルに**必須** |
| `msk_merge` | オブジェクト | `field → { last_merged_at, checked_length }`。マージ処理が書き込みます |

`affiliation` はコンテナのインデックスです。`custom_tags` は `title → { expression, base_color }` です。

### ワークフロースクリプト

```json
"call_actions": {
   "Submit": { "filepath": "submit.py", "function": "run" }
}
```

`filepath` は `<MSK_ROOT>/client/workflows/` からの相対パスです。関数はサーバープロセスで動き、ファイルのコンテナとパスを受け取ります。

```python
def run(container, file_path):
    print(container.container_index, file_path)
```

## dcc_config.json

`<MSK_ROOT>/dcc/dcc_config.json` には、Launcher タブに出すツールを書きます。このファイルがないと、タブは空になります。

```json
{
   "tools": {
      "Blender": null,
      "Maya": "2026",
      "My Tool": {
         "version": "1.2",
         "strict": false,
         "paths": { "Darwin": ["./tools/mytool-*"] },
         "launch": {
            "args": ["{exe}", "--script", "./scripts/startup.py"],
            "env": { "MYTOOL_PATH": "./scripts{pathsep}{MYTOOL_PATH}" },
            "cwd": "."
         }
      }
   }
}
```

`tools` の各項目は `名前 → 指定` です。指定には、`null`（どのバージョンでもよい）、バージョン、またはオブジェクトを書きます。

| キー | 意味 |
| --- | --- |
| `version` | 使いたいバージョン。先頭から比較するので、`"2026"` は `2026.1` にも一致します |
| `strict` | `true`: そのバージョンだけを使う。`false`: なければ他のバージョンを使う。`version` があるときの既定値は `true` |
| `paths` | 組み込みの場所の代わりに探す場所。リストか、`Windows`・`Darwin`（macOS）・`Linux` をキーにしたオブジェクト。オブジェクトにない OS では、組み込みの場所を探します |
| `launch.args` | コマンド全体（リストか文字列）。`{exe}` も自分で書く必要があります。既定値は実行ファイルだけ |
| `launch.env` | 追加する環境変数 |
| `launch.cwd` | 作業フォルダ |

- `paths` は glob パターンです。`~` と環境変数は展開され、相対パスは `dcc` フォルダが基準です。
- `args` と `env` では、`./` か `../` で始まる値だけが `dcc` フォルダからの相対パスになります。`cwd` は、絶対パスでない限り常に `dcc` フォルダからの相対パスです。
- `{exe}` は実行ファイル、`{app}` は見つかったパス（macOS では `.app`）、`{version}` はそのバージョンです。`env` では、`{pathsep}` がパスの並びの区切りになり、変数自身の名前を波括弧で囲むと現在の値になります。
- バージョンはパスから読み取り、読み取れなければアプリケーション自体から読みます（macOS と Windows）。条件に合うものが複数ある場合は、パスを文字順に並べたときの最後のものを使います。
- ツールはサーバープロセスが起動し、サーバーの環境変数を受け継ぎます。

組み込みのツールは次のとおりです。大文字と小文字は区別しません。すべてのツールがすべての OS の検索場所を持つわけではありません。

> 3DCoat, 3ds Max, After Effects, Animate, Arnold, Audacity, Audition, Blender, CINEMA 4D, CLIP STUDIO PAINT, DaVinci Resolve, Fusion Studio, GIMP, Godot, Houdini, Illustrator, InDesign, Inkscape, KATANA, KeyShot, Krita, Live2D Cubism, Mari, Marmoset Toolbag, Marvelous Designer, Maya, Media Encoder, Modo, Moho, MotionBuilder, Mudbox, Nuke, OBS Studio, OpenToonz, Photoshop, Premiere, REAPER, Redshift, SpeedTree, Storyboard Pro, Substance 3D Designer, Substance 3D Painter, Substance 3D Sampler, Substance 3D Stager, Toon Boom Harmony, TVPaint, Unity, Unreal Engine, V-Ray, VRoid Studio, ZBrush

## 表の定義ファイル

`<MSK_ROOT>/client/table_<name>.json`:

```json
{
   "field": "Main",
   "headers": {
      "vertical":   { "0": { "repetition": "1", "start_pos": "2", "max_count": "", "step": "1",
                             "key_property": "cut", "do_sort_by_num": true } },
      "horizontal": {}
   },
   "cell_setters": [
      { "arrow_info": { "upstreams": [[0, 1], [1, 0]], "derivitive": [[1, 1]] },
        "max_metanode_num": "1", "target_property": "assignee",
        "item_display": "VAL", "nodes_display": "0" }
   ],
   "cell_expanders": [
      { "arrow_info": { "upstreams": [[1, 1]], "derivitive": [[3, 4]] } }
   ]
}
```

- `headers` の下のキーは、見出しの行番号（`vertical`）か列番号（`horizontal`）で、0から数えます。`start_pos` は1から数えます。
- `arrow_info` のセルの位置は `[列, 行]` です。
- `cell_setters` は複数のセルから1つのセルを導きます。`cell_expanders` は1つのセルの規則を `derivitive` までの範囲にコピーします。

クライアントは、見出し、セルの設定（Cell Setter）、セルの展開（Cell Expander）を適用するたびに記録し、表の下に「記録中: …」（英語表示では *Captured: Header → Cell Setter → …*）と表示します。**Capture table to disk** は記録した手順を保存し、記録を空にします。**Clear All** とフィールドの切り替えでも空になります。**Build table from file** で読み込んだ手順は記録されないので、同じ名前で保存すると、最後に空になってから行った操作だけが保存されます。

### セルの表示

- `item_display` は、それぞれの値に適用される Python の式です。値は `VAL` で参照します。例: `VAL.upper()`
- `nodes_display` はテンプレートで、数字はセルのメタノードのその位置の値に置き換わります。数字そのものを書くには `N!` とします。例: `0 / 1`

`item_display` は `eval` で評価されるので、信頼できる表ファイルだけを開いてください。

現在の制限: `item_display` と `nodes_display` は保存されますが、表を読み込むときには適用されません。

## パッケージ

`<MSK_ROOT>/packages/` の中で `sa_package.ini` を持つフォルダが、それぞれ1つのパッケージです。

| セクションとキー | 意味 |
| --- | --- |
| `[config] type` | `cli`、`cli_wgui`、`qt_standalone`、`webbased`、`sa_override` のどれか |
| `[config] name`、`description` | カードに表示 |
| `[config] icon` | パッケージのフォルダにある画像ファイル |
| `[config] virtualize` | `cli`・`cli_wgui` 用。`true`（既定）はコンテナで、`false` はシステム上で実行。無効になるのは、正確に `false` と書いたときだけです |
| `[config] docker` | コンテナイメージ。既定は `ubuntu:latest` |
| `[config] mount` | `/work` に読み書き可能でマウントするフォルダ（パッケージからの相対パス）。`/work` は作業フォルダにもなります。既定はなし |
| `[entry] common` | すべての OS で使うエントリファイル |
| `[entry] windows`、`macos`、`linux` | `common` がないときに使用 |

`[entry]` は必須です。種類が不明な場合や、今の OS 用のエントリがない場合はエラーになり、Package タブの作成が止まります。

### エントリファイル

**`cli`**: テキストファイルです。空行と `#` で始まる行は無視され、残りは `&&` でつながれて[新しいターミナルで実行](#コマンドが動く場所)されます。

**`cli_wgui`**: JSON ファイルです。

```json
{
   "cmd": "python check.py",
   "gui": {
      "--file": { "type": "file", "help": "Any file of the sequence" }
   }
}
```

| パラメータの `type` | ウィジェット | 他のキー |
| --- | --- | --- |
| `input` | テキスト欄 | `default`、`constrain`（正規表現）、`help` |
| `file` | ファイル選択付きのテキスト欄 | `default`、`help` |
| `dropdown` | リスト | `constrain`（`/` で区切った選択肢）、`default`、`help` |
| `checkbox` | チェックすると付くフラグ | `default`（`"true"` / `"false"`）、`help` |

先頭に `-` がないパラメータ名には `--` が付きます。空の値は渡されません。できあがったコマンドは[新しいターミナルで実行](#コマンドが動く場所)されます。クライアントは終了を待たず、出力も読みません。

**`qt_standalone`**: `QMainWindow` のサブクラス `ShellArcPackageEntryWin` を定義する Python ファイルです。`parent=None` で生成されます。

**`webbased`**: HTML ファイルです。隣にあるファイルを相対パスで読み込めます。

**`sa_override`**: 未実装です。

### コマンドが動く場所

| | コンテナ（既定） | システム（`virtualize = false`） |
| --- | --- | --- |
| コマンド | `podman run -it --rm [-v <mount>:/work:rw -w /work] <docker> <command>` | 確認のあと、コマンドをそのまま実行 |
| フォルダ | `mount` があれば `/work`、なければイメージの既定 | パッケージのフォルダ |
| ターミナル（Windows / macOS） | `cmd` / ターミナル.app | `cmd` / ターミナル.app |
| ターミナル（Linux） | `gnome-terminal`、`konsole`、`xfce4-terminal`、`xterm` のうち最初に見つかったもの | `gnome-terminal` |

Podman がない場合や、Podman マシンが動いていない場合は、対処方法を示すメッセージが出ます。

コンテナでの現在の制限:

- シェルは起動しないので、コンテナ内で `&&`、パイプ、変数は使えません。`cli` ファイルにはコマンドを1つだけ書いてください。複数を実行するには `sh -c "a && b"` と書きます。
- ホストのパスはそのまま渡されます。`file` パラメータは、コンテナ内にも同じパスが存在する場合にだけ使えます。

## テーマ

| 名前 | 説明 |
| --- | --- |
| `style.theme.apply_theme(app, dark=True)` | スタイル、パレット、スタイルシートを適用 |
| `style.widgets.EmptyState(title, message, action=None)` | 中央に表示する、内容がないときの案内 |
| `style.widgets.muted_label(text)` | 補足情報用のラベル |

`style/modern.qss` が対応するセレクタ:

| ウィジェットに設定するもの | 値 |
| --- | --- |
| `QLabel` の `setProperty("role", ...)` | `title`、`heading`、`muted` |
| `QPushButton` の `setProperty("variant", ...)` | `primary`、`danger` |
| `setObjectName(...)` | `card`（ファイルのカード）、`tagButton`、`PackageChip`、`separator` |

## ストアのファイル形式

整数はすべて符号なし64ビットのリトルエンディアン（`u64`）です。インデックスはすべて16バイトで、すべて0のインデックスは null を表します。

| ファイル | レコードの構成 | 対になる `_offset` ファイル |
| --- | --- | --- |
| `.msk_type` | インデックス · 名前の長さ (u64) · 名前 · リテラルのアドレスインデックス… | 各レコードの開始位置 (u64) |
| `.msk_property` | プロパティのインデックス · 型のインデックス · 名前 | 各レコードの開始位置 |
| `.msk_field` | 名前の長さ (u64) · 名前 · （プロパティのインデックス · 型のインデックス）… | 各レコードの開始位置 |
| `.msk_adress` | アドレスのインデックス · 型のインデックス · 値の長さ (u64) · 値 | ハッシュテーブル（下記） |
| `.msk_container_<field>` | コンテナ ID · プロパティのインデックス · アドレスのインデックス（48バイト） | なし |

文字列は UTF-8 です。

`.msk_adress_offset` は、120,000個の `u64` スロットを1ページとするハッシュテーブルです。各ページのスロット0は、埋まっているスロットの数です。アドレスはスロット `(index mod 119999) + 1` に置かれ、衝突した場合は後ろへ順に空きを探します。スロットの値は*レコードの位置 + 1* で、0は空を表します。すべてのページの項目が80,000以上になると、新しいページが追加されます。

クライアントの `--inspect` モードでは、これらのファイルを読める形で表示します。

## Python API

クライアントでは、これらの import はエンジンサーバーが処理します。単独のスクリプトではローカルで動くので、import の**前に** `MSK_ROOT` を設定してください。

### 例

```python
from shellarc_msk.mskob.hexindex_obj import MSK_HexIndex
from shellarc_msk.mskob.adress_obj import MSK_Address
from shellarc_engine.mskio import create_msk, read_msk, write_msk

cut = create_msk.create_type("cut_no")
person = create_msk.create_type("person")
p_cut = create_msk.create_property(cut, "cut")
p_who = create_msk.create_property(person, "assignee")

create_msk.create_field("Main")
create_msk.add_field_def("Main", cut, p_cut)
create_msk.add_field_def("Main", person, p_who)

record = MSK_HexIndex(do_make=True)          # 新しいコンテナ ID
for prop, value in [(p_cut, "12"), (p_who, "Aoi")]:
    create_msk.create_entity(
        "Main", record, prop,
        MSK_Address(adress_type=prop.prop_type, adress_value=value),
        is_override=False,
    )

write_msk.update_info(p_who, "Ren", field_name="Main", container_index=record)

found = read_msk.filter_container(
    "Main", [(p_cut, MSK_Address(adress_type=cut, adress_value="12"))]
)
print(found[0].request_entity(p_who).address.value)   # Ren
```

### `shellarc_engine.mskio`

**`create_msk`**

| 関数 | 説明 |
| --- | --- |
| `create_type(type_name, type_literals=None)` | 型を作成（既にあれば取得） |
| `create_property(prop_type, prop_name)` | プロパティを作成（既にあれば取得） |
| `create_field(new_field_name)` | フィールドを作成 |
| `add_field_def(field_name, new_type, new_property)` | フィールドにプロパティを追加 |
| `create_entity(field_name, container_index, prop, adress, is_override)` | 値を1つ書き込む |
| `create_by_filter(field_name, conditions, is_override)` | `conditions` に一致する唯一のコンテナを探し、なければ作って、条件の値を書き込む。複数が一致すると `ValueError` |

**`read_msk`**

| 関数 | 説明 |
| --- | --- |
| `get_entities_by_property(target_field_name, requested_property, eluminate_duplication=True, eluminate_none=True, sort_flag=1)` | フィールド全体から1つのプロパティの値を取得。`sort_flag`: 0 並べ替えなし、1 文字順、2 数値順 |
| `filter_container(field_name, conditions, max_count=1)` | すべての `(property, address)` 条件に一致するコンテナ |
| `filter_container_by_entity(target_field_name, filter_property, filter_entity)` | プロパティの値が、渡したエンティティの値と等しいコンテナ |
| `solve_abst_edge(field_name, upstream_metanodes, target_prop, max_count=10)` | 抽象エッジを解決 |

**`write_msk`**

| 関数 | 説明 |
| --- | --- |
| `update_info(prop, new_value, container=None, field_name=None, container_index=None)` | 値を設定。`container` か、`field_name` と `container_index` の組を渡します |
| `proceed_info(prop, proceed_step, is_absolute_step=False, container=None, field_name=None, container_index=None)` | 型のリテラルに沿って値を動かす。移動量か位置で指定 |

**`merge_msk`**

| 関数 | 説明 |
| --- | --- |
| `merge_container_coll(field_name, incoming_container_bin, incoming_address_bin, incoming_address_offset_bin)` | マージ。ローカルの行を優先。同一なら1、それ以外は0を返します |
| `pull_container_coll(...)`（引数は同じ） | プル。受け取った行を優先。実行後、`MSKUT_OnRamTmpData` にアップロード用のアドレス表が入ります。使い終わったら `clear_all()` を呼びます |

### `shellarc_engine.tables`

| 名前 | 説明 |
| --- | --- |
| `TableGrid()` | 2次元リスト `grid[row][col]`。`get_item`、`set_item`、`row_count`、`column_count`、`set_row_count`、`set_column_count`、`reset` |
| `TableCell(field_name=None, metanode=None, upstream_cells=None, derived_property=None, max_metanode_num=10, item_display=None, nodes_display=None)` | 1つのセル。`.text` が表示される内容 |
| `BuildHeader(field_name, table, header_pos, is_vertical)` | `solve_header(key_property, max_count, do_sort_by_num)`、`write_header(header_pos, start_pos, step, iterator)` |
| `SetCells(arrow_info, table, header_pos, field_name)` | `resolve_cell(target_prop, max_metanode_num)`、`expand_cell_solution()` |
| `TableBuilder(table_name, table=None, header_pos=None)` | `build_table_from_file()` が `TableGrid` を返します |
| `table_capture`（モジュール） | `set_field`、`set_header`、`set_cell_setters`、`set_cell_expanders`、`clear_captures`、`write_to_disk(table_name)` |

`header_pos` は `{"rows": [...], "cols": [...]}` で、見出しの行と列の位置です。

### `shellarc_engine.mount.mount_file_manager`

このモジュールを import するには、`mounted_dir` の設定が必要です。

| 関数 | 説明 |
| --- | --- |
| `scan_mounted_dir()` | `{detected, edited, missing}` を返す |
| `get_mount_file_info()` | `{tracking, detected, untracked}`。各ファイルはどれか1つだけに入ります |
| `write_file_status(info)` | ファイルの状態を変える。キーは `tracked`、`untracked`、`detected`、`remove` |
| `remove_missing_files()` | なくなった未登録のファイルを一覧から消し、見つからない追跡中のファイルを返す |
| `copy_to_mount(src_filepath)` | ファイルを `mounted_dir` にコピー |
| `update_scanned_time()` | 追跡中のすべてのファイルを確認済みにする |
| `get_tag_info`、`write_tag_info`、`delete_tag_info` | 追跡中のファイルのカスタムタグ |
| `check_container_duplication(container_index, extra_source=None)` | コンテナに既に紐付いているファイル（あれば） |

### `shellarc_engine.transfer`

| 名前 | 説明 |
| --- | --- |
| `file_transfer.FileTransfer()` | `upload_file(local_file_path, r2_key_prefix, r2_filename)`、`download_file(r2_key_prefix, r2_filename, local_destination_path)` |
| `transfer_base.RemoteKeyPrefix` | `PROJECT_FILE`（`production/stage/`）、`DATA_BINARY`（`production/data/`）、`DELIVERIES`（`production/delivery/`）、`NOTIFICATIONS`（`production/notice/`） |
| `durable_lock.DurableLock()` | `acquire_lock`、`release_lock(token)`、`is_locked`、`query_lock_info`、`match_token(token)` |
| `durable_lock.LockRemote(metadata=None)` | コンテキストマネージャ。ロックを取れなかった場合、`.token` は `None` |
| `workflows` | `available_actions()`、`run_workflow(action, *args, **kwargs)` |
| `transfer_utils.TransferUtils` | `check_url_connection()`: ネットワークに接続できるか |

```python
with LockRemote() as lock:
    if lock.token is not None:
        ...   # 提出する
```

### `shellarc_engine.config`

| 名前 | 説明 |
| --- | --- |
| `read_config.ReadClientConfig` | `get_config_item(*keys)`、`write_config_item(value, *keys)`、`get_mounted_dir()` |
| `dcc_spec` | `resolve_tools(config_path)` は `name → DccInfo` を返します。`launch_tool(launch_plan)`、`set_override_path(config_path, tool_name, exec_path)` |
| `dcc_def.BUILTIN_TOOL_DEFINITIONS` | 組み込みのツールを探す場所 |
| `msk_root` | `default_msk_root`、`env_msk_root`、`usable_msk_root`、`apply_msk_root(path)`、`persist_msk_root(path)` |

### `shellarc_msk`

| クラス | 主なメンバー |
| --- | --- |
| `MSK_HexIndex(value=None, do_make=False)` | `0x` と32桁の16進数からなる `str`。`to_bytes`、`from_bytes` |
| `MSK_Type(type_index=None, type_name=None, type_literals=None, allow_make=False)` | `list_types()` |
| `MSK_Property(prop_index=None, prop_type=None, prop_name=None, allow_make=False)` | `list_properties()` |
| `MSK_Address(adress_index=None, adress_type=None, adress_value=None)` | `.adress_index`、`.type`、`.value` |
| `MSK_Field(field_name, allow_make=False)` | `.field_ls`、`field_names()`、`def_field(prop, type)` |
| `MSK_Entity(entity_chunk)` | `.container_index`、`.prop`、`.address` |
| `MSK_Container(field_name, container_index)` | エンティティのリスト。`request_entity`、`request_adress`、`write_entity`、`get_existing_properties` |
| `MSK_ContainerCollection(field_name)` | `container_iter`、`entities_iter`、`filter_container`、`request_container`、`write_entity` |
| `MSKDN_Metanode(prim_node=0, iterable=None)` | `container_to_metanode`、`get_prim_node`、`request_entity_from_str` |
| `MSKDN_Hypergraph(field_name)` | `get_abstract_edge(upstream_metanodes, target_prop, max_count=1)` |
| `MSKUT_PathSolver()` | `set_root(path)`、`mskfs_space`、`mskfs_client`、`mskfs_tmp`、`mskfs_backup`、`mskfs_packages`、`mskfs_dcc` |

オブジェクトのエラーは `MSKObjectError`（`mskex/msk_objerror.py`）、差分のエラーは `MSKDiffError`（`mskex/msk_differror.py`）を継承します。

## Worker API

すべてのルートは `POST` で、JSON の本文と `Authorization: Bearer <API_TOKEN>` が必要です。

| ルート | 本文 | 応答 |
| --- | --- | --- |
| `/upload/presign` | `key?`、`contentType?`、`ext?` | `key`、`url`、`method`、`headers`、`expiresIn`（300秒） |
| `/upload/complete` | `key` | `ok`、`key`、`size`、`contentType` |
| `/download/presign` | `key`、`filename?` | `key`、`url`、`method`、`expiresIn`（300秒） |
| `/lock/acquire` | `name`、`ttlSec?`（1〜3600、既定60）、`metadata?`（4096バイト以下） | `ok`、`token`、`lock`。既にロックされていれば **409** |
| `/lock/status` | `name` | `locked` |
| `/lock/info` | `name` | `locked`。ロック中なら `owner`、`acquiredAt`、`expiresAt`、`metadata`、`remainingMs` も |
| `/lock/token_match` | `name`、`token` | `matched` |
| `/lock/release` | `name`、`token` | `ok`、`released`。トークンが違えば **403** |

`name` は `[A-Za-z0-9._:-]{1,128}` に一致する必要があります。エンジンが使うロックは `MSK_submission` の1つだけです。

その他のエラー: **401** トークンが不正、**404** ルートかオブジェクトが存在しない、**400** 入力が不正。
