# アーキテクチャ

このドキュメントでは **ShellArc 2027** のシステムアーキテクチャを説明します。対象は、プロセスモデル、プロセス間通信、ワークスペースのレイアウト、独自のバイナリデータストア（`shellarc_msk`）、バックエンドエンジン（`shellarc_engine`）、クラウド同期プロトコル（`cloudflare/`）、PySide6 デスクトップクライアント（`shellarc_client`）です。

---

## 1. システム全体の概要

ShellArc 2027 は、状態を持つ保存処理とパイプラインのロジックを、長時間動くローカルのサーバープロセス（`shellarc_server.py`）に任せます。フロントエンド（`shellarc_client` と `shellarc_cli`）は薄く作られており、認証付きの RPyC ループバック接続を通して Python モジュールのインポートを透過的に中継します。

```mermaid
flowchart LR
    subgraph Frontends["フロントエンド"]
        GUI["shellarc_client（PySide6 GUI）"]
        CLI["shellarc_cli（CLI）"]
        WEB["web_window（pywebview サブプロセス）"]
    end

    subgraph IPC["ローカルループバック RPC"]
        HOOK["shellarc_link/engine_hook.py（sys.meta_path + RPyC Classic）"]
        DISC["server.json（0o600、host/port/token）"]
    end

    subgraph Daemon["shellarc_server.py（pystray + RPyC ThreadedServer）"]
        ENG["shellarc_engine（mskio、config、mount、tables、transfer）"]
        MSK["shellarc_msk（mskob、mskdn、mskcc、mskdf、mskut）"]
    end

    subgraph LocalFS["MSK_ROOT（ローカルファイルシステム）"]
        BIN[".msk_* バイナリストア（mmap）"]
        CFG["client_config.json / profile_config.json / table_*.json / dcc_config.json"]
        MNT["mount/ 作業フォルダ"]
        PKG["packages/（CLI / Podman / Qt / Web）"]
    end

    subgraph Cloud["Cloudflare バックエンド"]
        WRK["Worker（shellarc2027-communicate）"]
        R2["R2 バケット（署名付き PUT/GET）"]
        DO["LockDO（SQLite Durable Object）"]
    end

    GUI --> HOOK
    CLI --> HOOK
    GUI -.->|"subprocess.Popen"| WEB
    HOOK -.->|"検出と認証"| DISC
    HOOK <-->|"TCP 127.0.0.1:0"| ENG
    ENG --> MSK
    MSK <--> BIN
    ENG <--> CFG
    ENG <--> MNT
    GUI --> PKG
    ENG <-->|"HTTPS + Bearer"| WRK
    WRK --> R2
    WRK --> DO
```

---

## 2. プロセスと通信のモデル

### ローカルエンジンサーバー（`src/shellarc_engine/shellarc_server.py`）
- **トランスポートとサービス**: `rpyc.utils.server.ThreadedServer` を動かし、`rpyc.core.service.ClassicService` を提供します。`127.0.0.1` の、OS が割り当てる空きポート（`port=0`）にバインドされます。接続ごとに専用のスレッドで処理されます。
- **ソケットの認証**: RPyC のフレーミングが始まる前に、`_token_authenticator` がちょうど 64 バイトの ASCII 文字列（実行ごとに生成される 256 ビットの `secrets.token_hex(32)` トークン）を読みます。タイムアウトは 5 秒です。トークンは定数時間比較（`hmac.compare_digest`）で検証されます。
- **サービス検出（`_InfoPublisher`）**: `{"host", "port", "token"}` をアトミックに書き出します。パーミッションは `0o600` で、ディレクトリは `0o700` です。書き出し先は次の 2 か所です。
  1. `<MSK_ROOT>/tmp/server.json`（主な場所。`MSK_ROOT` が既存のディレクトリを指している場合）
  2. `<tempdir>/shellarc-<user>/server.json`（ルートが設定される前のフォールバック）
  - `_InfoPublisher` は `MSKUT_PathSolver.set_root` にモンキーパッチを当てています。そのため、実行中にルートを切り替えると、新しいルートの下で `server.json` が直ちに再公開され、ログの出力先もそこへ切り替わります。
  - 終了時には、保存されているトークンが停止するインスタンスのものと一致する場合にのみ `server.json` を削除します。
- **ログのリダイレクト（`capture_stdouts`）**: ファイルディスクリプタを `os.dup2` で `<MSK_ROOT>/logs/normal_output.log` と `<MSK_ROOT>/logs/error_output.log` に複製します。どちらも行バッファリングで、起動のたびに切り詰められます。サーバー本体と、起動された子プロセスの両方の出力を取り込みます。
- **トレイと Podman のライフサイクル（`ShellarcEngineBoot`）**:
  - `pystray.Icon` をメインスレッドで動かします。生きている間は `resources/icon_tray_green.png`、停止していると `icon_tray_red.png` を表示します（ファイルがなければ、その色の円になります）。メニューには `Restart` と `Quit` があります。2 秒ごとにウォッチドッグスレッドが監視します。macOS では、UI のコールバックは `PyObjCTools.AppHelper.callAfter` 経由で実行され、`SIGINT` は `MachSignals` で処理されます。
  - Linux 以外のホストで `podman` が `PATH` にある場合、バックグラウンドスレッドで `podman machine start`（タイムアウト 180 秒）を実行します。終了時には `podman machine stop` を実行します。競合を防ぐため、停止の前に開始スレッドの終了を待ちます。

### 透過的なインポートプロキシ（`src/shellarc_link/engine_hook.py`）
- `install_shellarc_engine()` を呼ぶと、`server.json` を探します（POSIX では `st_uid == os.getuid()` を確認します）。その後、64 バイトのトークンを送り、`rpyc.classic.connect_stream` で接続します。最後に `_RemotePackagesFinder` を `sys.meta_path[0]` に挿入します。
- `shellarc_engine` または `shellarc_msk` を起点とするインポートは、合成モジュールに解決されます。その `__getattr__` は、属性の参照を `connection.modules[fullname]` に転送します。
- **単一の同期接続**: クライアントは 1 本の RPyC 接続を共有し、接続プールは使いません。Qt のスロットから出るリモート呼び出しは、Qt のメインスレッドで同期的に実行されます。そのため、長時間かかるサーバー側の処理（`ProfileInstaller` など）は、サーバー側のデーモンスレッドで動き、進捗を示す属性（`done`、`percent`、`error`）を公開します。
- **共有ファイルシステムの前提**: 一部の UI モジュール（`init_pages.py`、`config_ops_ui.py`、`launcher_ops_ui.py`、`task_ops_ui.py`、`inspect_ops_ui.py`）は、リモートの `MSKUT_PathSolver` から取得したパスを使ってローカルのファイル I/O を行います。クライアントとサーバーが同じホストのファイルシステムを共有していることを前提としています。

---

## 3. ワークスペースのルートとプロファイルのライフサイクル

`MSKUT_PathSolver`（`src/shellarc_msk/mskut/path_solver.py`）は、有効なワークスペースを解決します。プロセス内で `MSKUT_PathSolver.root` が設定されていればそれを使い、そうでなければ環境変数 `MSK_ROOT` を使います。

### データディレクトリと実行時ディレクトリの規約
`root_profile.py` は、`MSKUT_PathSolver` の `mskfs_*` プロパティを調べて、ディレクトリを動的に分類します。
- **データディレクトリ（末尾に `_` がない）**: `mskfs_msk`（`msk/`）、`mskfs_client`（`client/`）、`mskfs_backup`（`backup/`）、`mskfs_packages`（`packages/`）、`mskfs_stdpackages`（`std_packages/`）、`mskfs_dcc`（`dcc/`）。ワークスペースのリセット時にバックアップされるか、削除されます。
- **実行時ディレクトリ（末尾に `_` がある）**: `mskfs_tmp_`（`tmp/`）、`mskfs_logs_`（`logs/`）。`.DS_Store` や、タイムスタンプ付きの `backup_YYYYMMDDHHMMSS/` ディレクトリと一緒に、リセットをまたいで残ります。

### ルートの初期化とリモートプロファイルのインストール（`config/root_profile.py`、`ui/init_ops/`）
1. クライアントの起動時に、`ensure_msk_root()` が使用可能なルートの設定済みかどうかを確認します。設定済みであれば、ウィザードを飛ばします（`-d` / `--root` が指定された場合を除きます）。
2. 設定されていなければ、4 段階のウィザード（`RootPage` → `MountSettingPage` → 任意の `ExistingFilesPage` → `ProfilePage`）が `MSK_ROOT` を設定します。この値は、必要に応じて `~/.zshenv`、`~/.bash_profile`、`~/.profile`、または Windows の `setx` に保存できます。mount フォルダも検証します。`Path.home()`、`MSK_ROOT`、またはそれらの親フォルダは拒否されます。既存のファイルは、`Keep`（残す）、`Backup`（バックアップ）、`Clear`（削除）のいずれかで扱います。
3. ワークスペースの作成は 2 通りです。`resources/init_config/` のツリーをコピーする（`use_default_init_profile`）か、`ProfileInstaller` で HTTPS の `.zip` アーカイブをダウンロードします。
   - 初回の URL とリダイレクト後の URL の両方で、HTTPS を必須とします。
   - 256 KiB ずつストリーミングして、`<MSK_ROOT>/tmp/profile_*/profile.zip` に保存します。
   - アーカイブの各メンバーを Zip-Slip（`..`、絶対パス、ドライブレター）について検証し、シンボリックリンクは拒否します。展開後のサイズが空きディスク容量に収まるかを確認します。有効なデータディレクトリが少なくとも 1 つあることを確かめ、既存のトップレベル項目は上書きしません。

---

## 4. `shellarc_msk` のデータモデルとバイナリストレージ

`shellarc_msk` は、独自のスキーマに従ったキーバリュー型・エンティティ型のデータベースを実装しています。固定幅のメモリマップドスキャンと、ハイパーグラフのクエリに最適化されています。

### 概念モデル（`mskob/`）

```mermaid
classDiagram
    class MSK_HexIndex {
        +128 ビットの 16 進数（"0x" + 32 桁）
        +to_bytes() bytes
        +from_bytes(raw) MSK_HexIndex
    }
    class MSK_Type {
        +type_index: MSK_HexIndex
        +type_name: str
        +type_literals: list[MSK_HexIndex] | None
    }
    class MSK_Property {
        +prop_index: MSK_HexIndex
        +prop_type: MSK_Type
        +prop_name: str
    }
    class MSK_Address {
        +address_index: MSK_HexIndex
        +type: MSK_Type
        +value: str
    }
    class MSK_Field {
        +field_name: str
        +field_ls: list[(MSK_Property, MSK_Type)]
    }
    class MSK_Entity {
        +container_index: MSK_HexIndex
        +prop: MSK_Property
        +address: MSK_Address
    }
    class MSK_ContainerCollection {
        +field_name: str
        +container_bin: mmap
    }
    class MSK_Container
    class MSKDN_Hypergraph

    MSK_Property --> MSK_Type
    MSK_Address --> MSK_Type
    MSK_Field --> MSK_Property
    MSK_Entity --> MSK_Property
    MSK_Entity --> MSK_Address
    MSK_ContainerCollection <|-- MSK_Container
    MSK_ContainerCollection <|-- MSKDN_Hypergraph
    MSK_Container "1" *-- "*" MSK_Entity
```

- **決定的な ID**:
  - `MSK_Type`: `MD5(type_name)`
  - `MSK_Property`: `MD5(f"{type_name}::{prop_name}")`
  - `MSK_Address`: `MD5(f"{type_name}::{address_value}")`
  - `MSK_Container`: ランダムな `UUIDv4`（`MSK_HexIndex(do_make=True)` で生成）
  - 空を表す値（null センチネル）: `"0x" + "0" * 32`
- **アドレスのインターン化**: すべての文字列値は、型ごとに `.msk_address` へインターン化されます。`MSK_Address(address_type=..., address_value=...)` を作ると、値がまだ無い場合に自動で保存されます。`allow_make` によるガードはありません。
- **コンテナとフィールド**: *フィールド* は、期待される `(MSK_Property, MSK_Type)` の組の集合を定義します。*コンテナ* は論理的なレコードで、`container_index` で識別されます。ディスク上では、`.msk_container_<field_name>` の中の 48 バイトの `MSK_Entity` 行の集合として表されます。`do_override=True` を付けて書き込むと、`field_ls` の外側に追加のプロパティを付けられます（ただしフィールド自体は存在している必要があります）。

### ディスク上のバイナリ形式（`<MSK_ROOT>/msk/`）
すべての整数のオフセットと長さは、リトルエンディアンの符号なし 64 ビット（`<Q`、8 バイト）です。すべてのインデックスは 16 バイトの生データです。文字列は UTF-8 です。

1. **型（`.msk_type`、`.msk_type_offset`）**: 追記専用の可変長レコード（`type_index[16] | name_len[8] | name | literal_indices[16 * k]`）です。8 バイトのオフセット表で索引されます。
2. **プロパティ（`.msk_property`、`.msk_property_offset`）**: 追記専用のレコード（`prop_index[16] | type_index[16] | prop_name`）です。8 バイトのオフセット表で索引されます。
3. **フィールド（`.msk_field`、`.msk_field_offset`）**: レコード（`name_len[8] | field_name | (prop_index[16] | type_index[16]) * n`）です。プロパティを追加すると、そのフィールドの区間の末尾に 32 バイトが挿入され、後続のオフセットは `+32` ずらされ、両方のファイルが書き直されます。
4. **アドレス（`.msk_address`、`.msk_address_offset`）**:
   - `.msk_address` は追記専用です: `address_index[16] | type_index[16] | value_len[8] | value`。
   - `.msk_address_offset` は **ページ単位のオープンアドレス法ハッシュテーブル** です。
     - 各ページには `120,000` 個の `<Q` スロットがあります（1 ページ `960,000` バイト）。
     - スロット `0` にはそのページの `filled_count` を格納します。
     - スロット `1..119,999` には `record_offset + 1` を格納します（`0` は空き）。
     - 第一候補のスロットは `int(address_index, 0) % 119999` です。すべてのページを順に調べ、そのあと線形に進みます。
     - `min(filled_counts) >= 80,000` になるたびに、ゼロ初期化された新しいページを追加します。
5. **コンテナ（`.msk_container_<field_name>`）**: ヘッダーのない平らな配列で、48 バイトの行（`container_index[16] | prop_index[16] | address_index[16]`）が並びます。`MSKUT_OnRamMmap` でメモリマップされます。既存の `(container, prop)` の更新は、その場で上書きされ、`mmap` がフラッシュされます。新しい行はディスクの末尾に追記され、新しい `mmap` を登録し直します。

### RAM 上のテーブル、キャッシュ、ハイパーグラフ
- **プロセス全体の RAM 状態（`mskut/on_ram_data.py`）**:
  - `MSKUT_OnRamData` は、バイナリテーブルと `container_index_table`（`container_index -> list[row_idx]` の対応）をサーバープロセス全体で保持します。
  - `MSKUT_OnRamTmpData`（`on_memory_only=True`）は、分離されたメモリ内のアドレスストアです。同期や pull の際に、リモート（"theirs"）のバイナリを調べるために使われ、ローカルのアドレスファイルには触れません。
  - `MSKUT_OnRamMmap` は、フィールドごとの `mmap` オブジェクトを保持します（空のファイルでは `b""`）。プロセス終了時に `atexit` で閉じられます。
- **オブジェクトキャッシュ（`mskcc/`）**: `MSKCC_CACHE` は、`(callable, *_index)` をキーとして、デコード済みの検索結果をキャッシュします。`xxhash.xxh3_64_hexdigest(source_bin)` が変わると無効になります。
- **ハイパーグラフ（`mskdn/`）**:
  - `MSKDN_VNode` は `MSK_Entity` をラップします。
  - `MSKDN_Metanode` は、型付きの `MSKDN_VNode` のリストです。主要なインデックス `prim_node`（既定値は `0`）を持ちます。
  - `MSKDN_Hypergraph(MSK_ContainerCollection).get_abstract_edge(upstream_metanodes, target_prop, max_count)` は、上流の各メタノードの主要な `(prop, address)` に一致するコンテナを AND 条件で絞り込みます。一致した各コンテナから `target_prop` を取り出し、`MSKDN_AbstEdge(upstream, derivative, deriving_property)` を返します。

### バイナリの差分と原子的なコンテナ pull（`mskdf/`）
- `MSKDF_DiffSolver` は次の処理を行います。
  1. `identity_diff()`: バイト単位の完全な一致を確認します。
  2. `parallel_diff()`: `[0 : previous_checked]` の `memoryview` のスライスに対して、分割統治の二分探索を行います。疎な差分では対数的な分割で、異なる 48 バイトのチャンクを特定します。
  3. `excessive_diff()`: `previous_checked` より後ろに新しく追記された 48 バイトのチャンクを取り出します。両側に追記された末尾は `conflict_solver` に渡します。
- `pull_container_coll` は、`.msk_container_<field>`、`.msk_address`、`.msk_address_offset` を `backup/` にバックアップします。受け取ったコンテナのバイト列を `.msk_container_<field>.merging` に書き込み、`os.replace()` でアトミックに入れ替えます（これにより、使用中の `mmap` での `SIGBUS` を防ぎます）。その後 `container_index_table` を消去し、再度 mmap します。競合する 32 バイトの `(container_index + prop_index)` の接頭辞は、**theirs-wins**（相手側を優先）で解決します。ローカルにしかない末尾の行を追記し、`MSKUT_OnRamTmpData` に「相手側 + ローカルのみ」のアドレスを残して、アップロードに使えるようにします。

---

## 5. `shellarc_engine` のサブシステム

| サブシステム | 役割と構造 |
|---|---|
| **`mskio/`** | 高レベルの CRUD（`create_msk`、`read_msk`、`write_msk`）と、チェックポイント付きの同期（`merge_msk`）。チェックポイントは `client_config.json["msk_merge"][field_name]` に保存されます（`last_merged_at`、`checked_length`）。 |
| **`config/`** | `msk_root.py`（OS ごとのルートの保存）、`read_config.py`（`client_config.json` を扱う `ReadClientConfig`）、`root_profile.py`（ワークスペースの初期化、リセット、バックアップと `ProfileInstaller`）、`dcc_def.py`（組み込みの 49 種類のツール定義）、`dcc_spec.py`（実行ファイルの検出、Epic と Unity のランチャーの解析、バージョンの解決、起動プラン、`dcc_config.json` による上書きの保存）。 |
| **`mount/`** | `mount_file_manager.py` は、設定された `mounted_dir`（非再帰的、先頭が `.` でないトップレベルのファイル）をスキャンします。ファイルの状態は `client_config.json["managed_files"]` で管理されます。優先順位は `tracking > untracked > detected` です。コンテナとファイルの 1 対 1 の対応という不変条件を守ります。編集は `mtime > last_scanned` で検出します。 |
| **`tables/`** | Qt に依存しないスプレッドシートのモデル（`TableGrid`、`TableCell`、`BuildHeader`、`SetCells`、`table_capture`、`TableBuilder`）。ヘッダーの行と列は、あるプロパティの異なる値を列挙します。本体のセルは、上流のヘッダーのセルから `MSKDN_Hypergraph` の抽象エッジを解き、解の雛形を長方形のグリッド全体に展開します。取り込んだ定義は `<MSK_ROOT>/client/table_<name>.json` にシリアライズされます。 |
| **`transfer/`** | `TransferBase`（Cloudflare Access で認証する HTTPS クライアント）、`access_auth`（`cloudflared` によるログイン）、`DurableLock` / `LockRemote`（Cloudflare Durable Object のロック `"MSK_submission"`、有効期限 65 秒）、`file_transfer`（署名付き R2 の PUT/GET）、`transfer_utils`（接続確認）、`workflows.py`（`<MSK_ROOT>/client/workflows/*.py` の動的な `importlib` 実行）。 |

---

## 6. クラウド同期と分散ロックのアーキテクチャ（`cloudflare/` と `workflows/`）

Cloudflare Worker（`cloudflare/src/index.ts`）は、R2 バケット（`BUCKET`）と SQLite の Durable Object の名前空間（`LOCK` → `LockDO`）に接続しています。

- **署名付き R2 転送**: `aws4fetch`（`service: "s3"`、`region: "auto"`）を使って、300 秒有効な SigV4 の `PUT` と `GET` の URL を生成します。クライアントは、大きなバイナリを Worker を経由させずに、R2 に直接アップロード・ダウンロードします。`/upload/complete` は `BUCKET.head(key)` でオブジェクトの存在を確認します。
- **分散ロック（`LockDO`）**: 各ロック名は、決定的に 1 つの Durable Object インスタンスに対応します（`idFromName(name)`）。`acquire` は `{token, owner, acquiredAt, expiresAt, metadata}` を保存し、Durable Object の `alarm(expiresAt)` を設定します。そのため、クラッシュしたクライアントが TTL を超えてロックを保持することはありません（TTL は `1..3600` 秒に制限されます）。`release` には、一致するトークンが必要です。

### 同期された書き込みトランザクション（`workflows/{up,dl,appr}_workflow.py`）

```mermaid
sequenceDiagram
    participant W as ワークフロー（エンジン）
    participant DO as Cloudflare LockDO
    participant R2 as Cloudflare R2
    participant L as ローカルの MSK ストア

    opt ステージファイルのアップロード（up_workflow）
        W->>R2: 署名付き PUT production/stage/<encoded_name>（ロックの外）
    end
    W->>DO: POST /lock/acquire（"MSK_submission"、ttl=65s）
    DO-->>W: token
    W->>R2: .msk_container_<field>、.msk_address、.msk_address_offset をダウンロード
    W->>L: merge_msk.pull_container_coll()（MSKUT_OnRamTmpData を埋める）
    W->>L: 新しい MSK_Container に書き込みを適用し、新しいアドレスを MSKUT_OnRamTmpData にコピー
    W->>DO: token_match と remainingMs > 20,000ms を確認
    W->>R2: MSKUT_OnRamTmpData の .msk_address と .msk_address_offset をアップロード
    W->>R2: ローカルの .msk_container_<field> をアップロード（アドレスの後）
    W->>L: MSKUT_OnRamTmpData.clear_all()
    W->>DO: POST /lock/release（token）
```

このトランザクションの重要な設計上の不変条件は次のとおりです。
1. **大きなプロジェクトファイルは、ロックの前にアップロードします**。こうすると、65 秒のロックが覆うのは、速いメタデータの同期だけになります。
2. **ローカルの `.msk_address` を直接アップロードしてはいけません**: ローカルのアドレスファイルには、無関係なフィールドで他のユーザーが作ったアドレスが欠けています。代わりに、`MSKUT_OnRamTmpData`（リモートのアドレスと、新しく書き込んだローカルのアドレスをマージしたもの）をアップロードします。
3. **アドレスをコンテナより先にアップロードします**: まだ R2 に存在しないアドレスのインデックスを参照するコンテナを、他のユーザーが pull することを防ぎます。
4. **失敗時のロールバック**: 書き込みやアップロードの途中で例外が起きた場合、書き込み前のスナップショットからローカルのファイルを復元し、RAM と mmap のキャッシュを読み直します。

---

## 7. デスクトップクライアントのアーキテクチャ（`shellarc_client`）

- **起動（`main.py`）**: まず `engine_hook` をインストールし、CLI フラグを解析します。次に `QApplication` を初期化し、ダークな `Fusion` テーマ（`style/theme.py` とテンプレート化された `modern.qss`）と Qt の翻訳機能（`i18n/`）を設定します。`ensure_msk_root()` を実行し、必要ならデバッグ用の `msk_1` バックアップフックを有効にします。`resources/splash.png` を表示し、`MainWindow` を構築します。
- **ワークスペースのモード（`ui/main_ui.py`）**:
  - 既定（7 つのタブ）: `Call`（プレースホルダー）、`Task`（タブの切り替え時に遅延して更新）、`Chat`（`shellarc_chatops.ChatOpsWidget` の両脇に、ピボットで同期する `ChatGraphPanel` と下部の `ChatTaskChips`）、`Table`（矢印でリンクできる対話型のグリッド）、`Graph`（`QGraphicsScene` のメタノードエディター）、`Package`（プラグインのカード）、`Launcher`（DCC の検出と起動のカード）。
  - Clean（`-c`）: `Data`（スキーマとコンテナの一括初期化）と `Config`（ドラッグ＆ドロップによるリンク設定、チャットのピボット、ワークフローの設定）。
  - Inspect（`-i`）: `.msk_*` ファイルを解析する純粋な Python のデコーダーです。コンテナ向けに、任意で `"Interpret as MSK objects"` モードがあります。
- **埋め込み Web ホスト（`ui/web_ops/`）**: Qt と `pywebview` はどちらも OS のメインスレッドを必要とするため、`webbased` パッケージは `python -m shellarc_client.ui.web_ops.web_window` を別プロセスとして起動します。そのプロセス内では、`LocalFolderServer` が `127.0.0.1:0` で `ThreadingHTTPServer` を動かします。URL のパスにはランダムな 16 バイトのトークン（`/<token>/...`）が必要です。これにより、WebView は相対パスのアセットや `fetch()` のために、有効な HTTP のオリジンを得られます。
- **パッケージの実行（`ui/package_ops/package_chip.py`）**: `sa_package.ini` のマニフェストを読み、次のいずれかの方法でツールを実行します。ホストのターミナル、Podman のコンテナ（`podman run -it --rm`）、動的に生成されるパラメータダイアログ（`cli_wgui`）、インプロセスの `QMainWindow`（`qt_standalone`）、または `web_window` のサブプロセス（`webbased`）です。
- **公式パッケージ（`ui/package_ops/package_ops_ui.py`）**: Package タブは `<MSK_ROOT>/std_packages/`、`<MSK_ROOT>/packages/` の順に一覧を表示します。タブのボタンは、`std_packages/` を `pygit2` で Git リポジトリとして管理します。`std_packages/.git` がなければ[公式リポジトリ](https://github.com/QU-miteiken-shelltech/ShellArc_Official_Packages.git)をクローンし、あれば `origin` を fetch して、デフォルトブランチにハードリセットします（追跡されているファイルへのローカルの変更は破棄されます）。
  - libgit2 は標準ではタイムアウトしないため、このメソッドで `pygit2.settings.server_connect_timeout`（10 秒）と `server_timeout`（30 秒。転送全体ではなく、データを待つ 1 回ごとの時間）を設定します。この設定はプロセス全体に適用されます。`pygit2.GitError` は警告ダイアログに表示します。
  - クローンと fetch は Qt のメインスレッドで実行するため、完了するかタイムアウトするまでウィンドウは応答しません。
