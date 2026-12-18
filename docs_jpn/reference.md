# 技術リファレンス

ShellArc 2027 の実行ファイル、CLI コマンド、環境変数、設定ファイルのスキーマ、パッケージのマニフェスト、バイナリ形式、Python API、インライン式、Cloudflare Worker の HTTP エンドポイントについての完全なリファレンスです。

---

## 1. 実行ファイルと起動フラグ

### エンジンサーバー（`bin/sser`）
```bash
./bin/sser
# 同等のコマンド: uv run src/shellarc_engine/shellarc_server.py
```
ローカルの RPyC `ClassicService` デーモンと、`pystray` のシステムトレイアイコンを起動します。

### デスクトップクライアント（`bin/sarc`）
```bash
./bin/sarc [OPTIONS]
# 同等のコマンド: uv run src/shellarc_client/main.py [OPTIONS]
```

| フラグ | 説明 |
|---|---|
| `-c`, `--clean` | Clean モードで開きます（`Data` と `Config` タブのみ） |
| `-i`, `--inspect` | Inspector モードで開きます（`.msk_*` のバイナリインスペクターのみ） |
| `-d`, `--root` | ルートがすでに設定されていても、`MSK_ROOT` の初期化ウィザードを強制的に表示します |
| `--lang <locale>` | UI のロケールを指定します（例: `en`、`ja`。既定値は OS のロケール） |

> Python の `-O` フラグ（`uv run python -O src/shellarc_client/main.py ...`）を付けると、終了時のバックアップ・復元フック（`msk` → `msk_1`）が無効になります。このフックは `__debug__` が有効なときにだけ動きます。

### 単体で動く埋め込み Web ウィンドウ
```bash
uv run python -m shellarc_client.ui.web_ops.web_window <path/to/index.html> [--title "ウィンドウのタイトル"]
```

### 単体で動く Tkinter 製 MSK デバッガー（インプロセス）
```bash
uv run python dev/debugger.py [--root <MSK_ROOT>] [--pkg-parent <dir>] [--field <Field>]
```
> 同じ `MSK_ROOT` を変更している `shellarc_server` と同時に実行しないでください。

---

## 2. CLI リファレンス（`shellarc_cli`）

呼び出し方:
```bash
uv run python -m shellarc_cli <command> [subcommand] [args...] [--json]
```

末端のサブコマンドはすべて **`--json`** を受け付けます。指定すると、人が読むテキストの代わりに、機械で読める JSON（`ensure_ascii=False, indent=2`）を出力します。`shellarc_server` が起動している必要があります。

### ステータス
| コマンド | 引数・フラグ | 説明 |
|---|---|---|
| `status` | `--json` | サーバーの接続状態と、有効な `MSK_ROOT` のパスを表示します。 |

### フィールド
| コマンド | 引数・フラグ | 説明 |
|---|---|---|
| `field list` | `--json` | 宣言済みのフィールド名をすべて一覧表示します。 |
| `field show` | `<field>` `--json` | 既存のフィールドの `(property, type)` の定義を表示します。 |
| `field create` | `<field>` `--json` | 新しいフィールドを宣言します（重複は拒否されます）。 |
| `field add-prop` | `<field> <prop>` `--json` | 既存のプロパティ（`NAME` または `NAME:TYPE`）を、フィールドの定義に追加します。 |

### 型
| コマンド | 引数・フラグ | 説明 |
|---|---|---|
| `type list` | `--json` | すべての型と、その解決済みのリテラル文字列を一覧表示します。 |
| `type create` | `<name>` `[--literal VAL ...]` `--json` | 新しい型を作ります。`--literal` は繰り返し指定でき、列挙値を任意で与えられます。 |

### プロパティ
| コマンド | 引数・フラグ | 説明 |
|---|---|---|
| `prop list` | `--json` | 登録されているすべてのプロパティ（`NAME:TYPE`）を一覧表示します。 |
| `prop create` | `<name> <type>` `--json` | 既存の型に結び付いたプロパティを作ります。 |

### コンテナ
| コマンド | 引数・フラグ | 説明 |
|---|---|---|
| `container list` | `<field>` `--json` | `<field>` 内のすべてのコンテナと、そのプロパティを一覧表示します。 |
| `container show` | `<field> <id>` `--json` | 16 進数の接頭辞（`0x` の有無は問いません）で一致する 1 つのコンテナを表示します。 |
| `container find` | `<field> <PROP=VALUE>...` `--json` | すべての `PROP=VALUE` の条件に一致するコンテナを探します。新しいアドレスは作りません。 |
| `container set` | `<field> <PROP=VALUE>...` `[--id ID \| --where PROP=VALUE ...]` `[--override]` `--json` | コンテナを更新、または作成します。`--id` も `--where` もない場合は、新しいコンテナを作ります。`--where` を指定すると、ただ 1 つ一致するものを更新します。一致しない場合は、両方の条件と値を入れた新しいコンテナを作ります（一致が 2 つ以上あるとエラーになります）。`--override` を付けると、フィールドの定義の外側にあるプロパティを書き込めます。 |
| `container step` | `<field> <id> <prop> <step:int>` `[--absolute]` `--json` | リテラル型のプロパティを、相対的に `<step>` だけ移動します（`--absolute` を付けると、0 始まりのインデックス `<step>` に移します）。 |

### 管理ファイル（`mount`）
| コマンド | 引数・フラグ | 説明 |
|---|---|---|
| `files list` | `--json` | `tracking`（コンテナ ID 付き）、`detected`、`untracked` のファイルを一覧表示します。 |
| `files scan` | `--json` | `mounted_dir` をスキャンして `detected`、`edited`、`missing` のファイルを見つけ、`detected` を保存します。編集があった場合は、スキャン時刻を更新します。 |
| `files track` | `<path> --container <full_id>` `--json` | 既存のファイルを追跡し、`<full_id>` と 1 対 1 で結び付けます。 |
| `files untrack` | `<path>` `--json` | `tracking` または `detected` のファイルを `untracked` に移します。 |

---

## 3. 環境変数と既定のパス

| 変数 | 使用する場所 | 説明 |
|---|---|---|
| `MSK_ROOT` | `MSKUT_PathSolver`、`shellarc_server`、`engine_hook` | ワークスペースのルートディレクトリのパス。 |
| `API_ENTRY_URL` | `shellarc_engine.transfer.transfer_base.TransferBase` | デプロイされた Cloudflare Worker のベース HTTPS URL。 |

### 既定の `MSK_ROOT` の場所（`msk_root.default_msk_root()`）
- **Windows**: `%APPDATA%\ShellArc2027`
- **macOS**: `~/Library/Application Support/ShellArc2027`
- **Linux**: `$XDG_DATA_HOME/ShellArc2027`（省略時は `~/.local/share/ShellArc2027`）

### サーバーの検出（`server.json`）
`shellarc_link/engine_hook.py` が使う探索順:
1. `$MSK_ROOT/tmp/server.json`（`MSK_ROOT` が設定されている場合）
2. `<tempdir>/shellarc-<user>/server.json`

スキーマ:
```json
{
  "host": "127.0.0.1",
  "port": 54321,
  "token": "<64 文字の 16 進文字列>"
}
```

---

## 4. 設定ファイルのスキーマ

### `<MSK_ROOT>/client/client_config.json`
`shellarc_engine.config.read_config.ReadClientConfig` が管理します。読み込み時に設定ファイルがない場合は、不足しているファイルを `resources/init_config/client/` からコピーします（ワークフローは `workflows/` フォルダがない場合のみ）。

```json
{
  "mounted_dir": "/path/to/workspace/mount",
  "user_name": "artist_name",
  "managed_files": {
    "tracking": {
      "/path/to/file.clip": {
        "affiliation": "0x0123456789abcdef0123456789abcdef",
        "last_scanned": "1734170000.0",
        "custom_tags": {
          "Status": {
            "expression": "set_text(status)",
            "base_color": "#ff16a085"
          }
        }
      }
    },
    "detected": [],
    "untracked": []
  },
  "msk_merge": {
    "Main": {
      "last_merged_at": "2026-12-14T11:00:00+00:00",
      "checked_length": 4800
    }
  }
}
```

### `<MSK_ROOT>/client/profile_config.json`
`shellarc_engine.config.read_config.ReadProfileConfig` が管理します。チームで共通の設定です。

```json
{
  "file_linkage": {
    "filter_property": [["cut", "Str"], ["work", "Str"]],
    "store_property": [["file", "Str"]],
    "record_field": "Main"
  },
  "tables": ["schedule"],
  "indicators_settings": {},
  "chat_ops": {
    "space": "!room_or_space_id",
    "pivot_property": ["cut", "Str"]
  }
}
```

### `<MSK_ROOT>/client/workflows/*.py`
各スクリプトはアクションをモジュール直下のリテラルで宣言します。`available_workflows()` はスクリプトを実行せずに読み取ります。

```python
SHELLARC_WORKFLOW_CONFIG = [{"display_name": "Upload", "action_func": "run", "order": 0}]
```

`display_name` はボタンの表示名、`action_func` は同じスクリプト内の関数名です。`order` は省略できる整数です（小さい順。指定がないものはファイル名順で後ろに並びます）。`_` で始まるファイルは読み込みません。

### `<MSK_ROOT>/client/table_<name>.json`
`shellarc_engine.tables.table_capture.write_to_disk()` が書き出し、`TableBuilder` が読み込みます。

```json
{
  "field_name": "Main",
  "headers": {
    "vertical": [
      {
        "header_prop": ["work", "Str"],
        "header_pos": 0,
        "start_pos": 2,
        "max_count": 20,
        "step": 1,
        "repetition": 1,
        "sort_flag": 1
      }
    ],
    "horizontal": []
  },
  "cell_setters": [
    {
      "arrow_info": {
        "upstreams": [[1, 0], [0, 1]],
        "derivative": [[1, 1]]
      },
      "target_prop": ["status", "Status"],
      "max_metanode_num": "10",
      "item_display": "VAL",
      "nodes_display": "0"
    }
  ],
  "cell_expanders": [
    {
      "arrow_info": {
        "upstreams": [[1, 1]],
        "derivative": [[5, 10]]
      }
    }
  ]
}
```
- `start_pos` は **1 始まり** です（内部では `int(start_pos) - 1` になります）。
- `arrow_info` の座標は **`[col, row]`** の組です（`TableGrid` を添字で引くときは `(row, col)` に入れ替えます）。
- `headers.vertical` は **行にまたがって** 書き込みます（`is_vertical=True`、列ヘッダー）。`headers.horizontal` は **列にそって下に** 書き込みます（`is_vertical=False`、行ヘッダー）。

### `<MSK_ROOT>/dcc/dcc_config.json`
`shellarc_engine.config.dcc_spec.resolve_tools()` が解析します。

```json
{
  "tools": {
    "Blender": null,
    "Maya": "2025",
    "Houdini": {
      "version": "20.5",
      "strict": true,
      "paths": {
        "Darwin": ["/Applications/Houdini/Houdini20.5.*/Houdini*.app"],
        "Windows": ["C:/Program Files/Side Effects Software/Houdini 20.5.*/bin/houdini.exe"],
        "Linux": ["/opt/hfs20.5.*/bin/houdini"]
      },
      "launch": {
        "args": ["{exe}", "--flag"],
        "env": {
          "HOUDINI_PATH": "./otls{pathsep}{HOUDINI_PATH}"
        },
        "cwd": "./work"
      }
    }
  }
}
```
- **ツール定義の省略形**: `null` は最新版（厳密でない一致）です。スカラー値（`"2025"`、`2025`、`4.2`）は、厳密なバージョン一致です。`dict` は完全な設定です（`version`、`strict`、`paths`（全 OS で共通のリスト、または OS ごとの dict）、`launch`）。
- **起動時のプレースホルダー**: `{exe}`（解決された実行ファイル。macOS の `.app` の中では `Contents/MacOS/<CFBundleExecutable>`）、`{app}`（検出された生のパスやバンドル）、`{version}`、`{pathsep}`（`os.pathsep`）、`{<ENV_VAR>}`（既存の環境変数の値）。`./` と `../` で始まる相対パスは、`dcc_config.json` のあるディレクトリを基準に解決されます。
- **組み込みのツール登録（`dcc_def.py`）**: 49 種類のツールがあります。Maya、3ds Max、Blender、Houdini、ZBrush、Adobe CC の各アプリ、Substance 3D のスイート、Unreal Engine（Epic の `LauncherInstalled.dat` を読みます）、Unity（Unity Hub の `secondaryInstallPath.json` を読みます）、Nuke、Cinema 4D、KATANA、CLIP STUDIO PAINT、DaVinci Resolve、Toon Boom、TVPaint、OpenToonz、Live2D、Krita、GIMP、Godot、REAPER、Audacity、OBS Studio など。

### `<MSK_ROOT>/packages/<package_dir>/sa_package.ini`
`shellarc_client.ui.package_ops.package_chip.PackageChip` が解析します。`<MSK_ROOT>/std_packages/<package_dir>/` も同じ構成です。こちらは公式パッケージ用で、Package タブのボタンが Git でクローン・更新するため、自分のパッケージは `packages/` に置いてください。

```ini
[config]
type = qt_standalone        ; 必須: cli | cli_wgui | qt_standalone | sa_override | webbased
name = My Tool              ; 表示名（既定値: "unspecified"）
description = Tool summary  ; 説明（既定値: "unspecified"）
icon = icon.png             ; 任意。アイコンへの相対パス（100x100 に縮小）
mount = work                ; 任意。Podman で /work:rw にマウントする相対ディレクトリ
docker = ubuntu:latest      ; 仮想化したときのコンテナイメージ（既定値: ubuntu:latest）
virtualize = false          ; ホストで実行する場合は明示的に "false" を指定します。それ以外の場合の既定値は Podman です。

[entry]
common = entry.py           ; OS 別のキー（windows / macos / linux）を指定することもできます
```

**パッケージの種類ごとの約束事:**
1. **`cli`**: エントリーファイルにシェルのコマンドを書きます。空行と `#` のコメントは取り除かれ、` && ` で連結されます。`virtualize = false` でない限り（その場合は確認したうえで OS のターミナルを起動します）、`podman run -it --rm` の中で実行されます。
2. **`cli_wgui`**: エントリーファイルは、コマンドのテンプレートと GUI のフォームを定義する JSON です。
   ```json
   {
     "cmd": "mytool",
     "gui": {
       "input": { "type": "file", "help": "入力ファイル" },
       "mode":  { "type": "dropdown", "constrain": "fast/accurate", "default": "fast" },
       "count": { "type": "input", "constrain": "^[0-9]+$", "default": "1" },
       "force": { "type": "checkbox" }
     }
   }
   ```
3. **`qt_standalone`**: エントリーの `.py` ファイルを動的に読み込みます。`parent=None` を受け取る `class ShellArcPackageEntryWin(QMainWindow)` を定義する必要があります。
4. **`webbased`**: エントリーの `.html` ファイルを `web_ops.web_window`（`LocalFolderServer` と `pywebview`）で配信します。
5. **`sa_override`**: 予約されています。現在は未実装です。

---

## 5. バイナリファイル形式のリファレンス（`<MSK_ROOT>/msk/`）

すべての整数は、リトルエンディアンの符号なし 64 ビット（`<Q`、8 バイト）です。すべてのインデックスは 16 バイトの生データ（`MSK_HexIndex.to_bytes()`）です。すべてのテキストは UTF-8 です。

| ファイル | レイアウト |
|---|---|
| `.msk_type` | `[type_index: 16B][name_len: 8B <Q][type_name: name_len B][literal_0: 16B]...[literal_k: 16B]` の繰り返し |
| `.msk_type_offset` | `[record_offset: 8B <Q]` の繰り返し |
| `.msk_property` | `[prop_index: 16B][type_index: 16B][prop_name: 次のオフセットまでの可変長 UTF-8]` の繰り返し |
| `.msk_property_offset` | `[record_offset: 8B <Q]` の繰り返し |
| `.msk_field` | `[name_len: 8B <Q][field_name: name_len B]([prop_index: 16B][type_index: 16B]) * N` の繰り返し |
| `.msk_field_offset` | `[record_offset: 8B <Q]` の繰り返し |
| `.msk_address` | `[address_index: 16B][type_index: 16B][value_len: 8B <Q][value: value_len B]` の繰り返し |
| `.msk_address_offset` | ページ単位のオープンアドレス法ハッシュテーブル: `P` ページ × `120,000` 個の `<Q` スロット（1 ページ `960,000` バイト）。スロット `0` = `filled_count`、スロット `1..119,999` = `record_offset + 1`（`0` = 空）。第一候補のスロット = `int(address_index, 0) % 119999`。`min(filled_count) >= 80,000` になると新しいページを追加します。 |
| `.msk_container_<field>` | 48 バイトのレコードの平らな並び: `[container_index: 16B][prop_index: 16B][address_index: 16B]` |

---

## 6. コア Python API リファレンス

### `shellarc_msk`
- `shellarc_msk.mskob.hexindex_obj.MSK_HexIndex(value=None, do_make=False)` — `.to_bytes()`、`.from_bytes(raw)`
- `shellarc_msk.mskob.type_obj.MSK_Type(type_index=None, type_name=None, type_literals=None, allow_make=False)` — `.list_types()`
- `shellarc_msk.mskob.property_obj.MSK_Property(prop_index=None, prop_type=None, prop_name=None, allow_make=False)` — `.list_properties()`
- `shellarc_msk.mskob.address_obj.MSK_Address(address_index=None, address_type=None, address_value=None, on_ram_data_cls=MSKUT_OnRamData)`
- `shellarc_msk.mskob.field_obj.MSK_Field(field_name, allow_make=False)` — `.field_names()`、`.def_field(prop, type)`
- `shellarc_msk.mskob.entity_obj.MSK_Entity(entity_chunk, on_ram_data_cls=MSKUT_OnRamData)` — `.container_index`、`.prop`、`.address`、`.general_eq(other)`
- `shellarc_msk.mskob.containercoll_obj.MSK_ContainerCollection(field_name)` — `.entities_iter()`、`.container_iter()`、`.filter_container(conditions, max_count=1, do_make=False)`、`.request_container(container_index)`、`.write_entity(container_index, prop, address=None, proceed_step=None, is_absolute_step=False, do_override=False)`
- `shellarc_msk.mskob.container_obj.MSK_Container(field_name, container_index=None, container_offset_counts=None)` — `.request_address(prop)`、`.request_entity(prop)`、`.request_entity_from_str(prop_name, type_name)`、`.get_existing_properties(get_name=False)`、`.write_entity(...)`
- `shellarc_msk.mskdn.hypergraph.MSKDN_Hypergraph(field_name)` — `.get_abstract_edge(upstream_metanodes, target_prop, max_count=1)`
- `shellarc_msk.mskut.path_solver.MSKUT_PathSolver` — `.set_root(root)`、`.mskfs_msk`、`.mskfs_client`、`.mskfs_backup`、`.mskfs_packages`、`.mskfs_stdpackages`、`.mskfs_dcc`、`.mskfs_tmp_`、`.mskfs_logs_`
- `shellarc_msk.mskdf.diff_solver.MSKDF_DiffSolver(ours, theirs, previous_checked, chunk_size=None)` — `.identity_diff()`、`.parallel_diff(ignore_exceeding=None)`、`.excessive_diff(exceeding="ours", conflict_solver=None)`
- `shellarc_msk.mskdf.msk_merge` — `pull_container_coll(...)`、`merge_container_coll(...)`
- 例外（`shellarc_msk.mskex`）: `MSKObjectError`（`MSKObject_NoneCreationError`、`MSKObject_FormatError`、`MSKObject_ValidationError`、`MSKObject_ExistenceError`、`MSKObject_CachingError`、`MSKObject_QueryLogicError`）、`MSKDiffError`（`MSKDiff_NonComparableError`、`MSKDiff_SettingsContradictionError`、`MSKDiff_InsufficientConfigError`、`MSKDiff_DataCorruptionError`）、および `MSKUT_RootNotSetError`。

### `shellarc_engine`
- `mskio.create_msk`: `create_field`、`add_field_def`、`create_type`、`create_property`、`create_entity`、`create_by_filter`
- `mskio.read_msk`: `get_entities_by_property(target_field_name, requested_property, eliminate_duplication=True, eliminate_none=True, sort_flag=1)`、`filter_container_by_entity`、`solve_abst_edge`、`filter_container`
- `mskio.write_msk`: `update_info`、`proceed_info`
- `mskio.merge_msk`: `resolve_previous_checked`、`pull_container_coll`、`merge_container_coll`
- `config.msk_root`: `default_msk_root`、`env_msk_root`、`usable_msk_root`、`apply_msk_root`、`persist_msk_root`、`forget_msk_root`
- `config.read_config.ReadClientConfig`: `get_config_item(*keys)`、`write_config_item(val, *keys)`、`get_mounted_dir()`; `config.read_config.ReadProfileConfig`: `get_config_item(*keys)`、`write_config_item(val, *keys)`
- `config.root_profile`: `data_dirs`、`existing_items`、`clear_msk_root`、`backup_root`、`use_default_init_profile`、`write_mount_dir`、`ProfileInstaller`
- `config.dcc_spec`: `resolve_tools`、`build_launch_plan`、`set_override_path`、`launch_tool`
- `mount.mount_file_manager`: `get_mount_file_info`、`scan_mounted_dir`、`write_file_status`、`update_scanned_time`、`check_container_duplication`、`get_tag_info`、`write_tag_info`、`delete_tag_info`、`copy_to_mount`
- `transfer.transfer_base`: `RemoteKeyPrefix`（`PROJECT_FILE = "production/stage/"`、`DATA_BINARY = "production/data/"`、`DELIVERIES = "production/delivery/"`、`NOTIFICATIONS = "production/notice/"`）、`TransferBase`
- `transfer.access_auth`: `start_login`、`get_token`、`current_user`、`logout`、`NotLoggedInError`
- `transfer.durable_lock`: `DurableLock`、`LockRemote`
- `transfer.file_transfer`: `upload_file`、`download_file`
- `transfer.workflows`: `available_workflows`、`run_workflow`

---

## 7. Cloudflare Worker の HTTP API（`cloudflare/src/index.ts`）

すべてのエンドポイントは **`POST`** のみ（`ALLOWED_ORIGIN` を使う CORS の `OPTIONS` を除く）で、**Cloudflare Access** で保護されます。クライアントは `cloudflared access login` でログインし、トークンを `cf-access-token` ヘッダーで送ります。Worker は `Cf-Access-Jwt-Assertion` ヘッダーを検証し（Worker の変数 `ACCESS_TEAM_DOMAIN`、`ACCESS_AUD`）、メールアドレスをユーザー ID にします。検証に失敗すると `401` を返します。

| エンドポイント | リクエストの JSON | 成功時のレスポンス | エラーコード |
|---|---|---|---|
| `/upload/presign` | `{ "key"?: str, "contentType"?: str, "ext"?: str }` | `{ "key", "url", "method": "PUT", "headers": {"Content-Type": ...}, "expiresIn": 300 }` | `401` |
| `/upload/complete` | `{ "key": str }` | `{ "ok": true, "key", "size", "contentType" }` | `401`、`404` |
| `/download/presign` | `{ "key": str, "filename"?: str }` | `{ "key", "url", "method": "GET", "expiresIn": 300 }` | `401`、`404` |
| `/lock/acquire` | `{ "name": str, "ttlSec"?: 1..3600, "metadata"?: obj }`（`name` は `/^[A-Za-z0-9._:-]{1,128}$/` に一致する必要があり、metadata は 4096 バイト以下） | `{ "ok": true, "token", "lock": { "owner", "acquiredAt", "expiresAt", "metadata" } }` | `400`、`401`、`409`（`{ "error": "locked", "holder": ... }`） |
| `/lock/status` | `{ "name": str }` | `{ "locked": bool }` | `400`、`401` |
| `/lock/info` | `{ "name": str }` | `{ "locked": false }` または `{ "locked": true, "owner", "acquiredAt", "expiresAt", "metadata", "remainingMs" }` | `400`、`401` |
| `/lock/token_match` | `{ "name": str, "token": str }` | `{ "matched": bool }` | `400`、`401` |
| `/lock/release` | `{ "name": str, "token": str }` | `{ "ok": true, "released": bool }` | `400`、`401`、`403` |

---

## 8. インライン式とテーブルの表示形式のリファレンス

### タグとグラフノードの式（`InlineExpressionExecutorMixin`）
`CustomTag`（TaskOps）と `MSKDN_NodeWidget`（GraphOps）で使われます。対象コンテナのプロパティ名は、その文字列値に置き換えられます。下記の補助関数は `self` に束縛されています。
- `set_base()` — スタイルを基本の色にリセットします。
- `set_color(hex_code)` — 背景色を設定します（`#AARRGGBB` / `#RRGGBB`）。
- `set_fontcolor(hex_code)` — 文字色を設定します。
- `set_text(text)` — 表示するラベルの文字列を設定します。
- `set_fontsize(fontsize)` — フォントサイズを設定します。
- `set_padding(fontsize)` — 余白を設定します。

### テーブルのセルの表示形式（`TableCell`）
- **`item_display`**: ノードごとに評価される Python の式です。変数 `VAL` にはノードの文字列値が入ります（既定値: `"VAL"`）。
- **`nodes_display`**: セルの `MSKDN_Metanode` から整形されたノードを組み合わせるテンプレート文字列です。`<n>`（例: `0`、`1`）というプレースホルダーは、ノード `n` の整形後の出力に展開されます。`<n>!` は、そのまま `<n>` を出力します。既定値: `str(metanode.prim_node)`。
