# ShellArc 2027 への貢献

**ShellArc 2027** へのご協力ありがとうございます。このガイドでは、ローカルの開発環境の構築、コードベースの規約、UI と i18n の手順、パッケージとワークフローの作り方、避けるべき既知の落とし穴を説明します。

---

## 1. 開発環境のセットアップ

### 前提条件
- **Python 3.13 以上**（`.python-version` を参照）
- **`uv`**: 依存関係の解決と実行に使います。
- 任意: **`direnv`**（`.envrc` が `bin/` を `PATH` に追加します）、**Podman**（仮想化した CLI パッケージ用）、**Node.js と Wrangler**（`cloudflare/` 用）

### ローカルでのインストールと実行
```bash
# 実行時と開発用の依存関係をインストール（mypy を含む）
uv sync

# ターミナル 1: RPyC エンジンサーバーを起動
./bin/sser

# ターミナル 2: GUI クライアントを起動（終了時のバックアップ確認を省くため -O を付ける）
uv run python -O src/shellarc_client/main.py

# または CLI を実行
uv run python -m shellarc_cli status
```

### 型チェックとデバッグのツール
- **静的型チェック**:
  ```bash
  uv run mypy src/
  ```
- **単体で動く MSK デバッガー**（インプロセスの Tkinter エディター。書き込む前に `shellarc_server` を停止してください）:
  ```bash
  uv run python dev/debugger.py --root <MSK_ROOT> --field <FieldName>
  ```
- **バイナリ `.msk_*` インスペクター**:
  ```bash
  ./bin/sarc -i
  ```
- **自動テスト**: 現在、リポジトリに自動テストのスイートはありません。特に `shellarc_msk` のバイナリ形式、`mskdf` の差分・マージ、`tables/` について、`pytest` による単体テストと結合テストを追加することを強くお勧めします。

---

## 2. コードベースの規約

### パッケージとインポートの規則
1. **PEP 420 のサブパッケージ**: `src/shellarc_msk/` と `src/shellarc_engine/` の下のサブパッケージには、意図的に `__init__.py` がありません。具体的なモジュールは、必ずフルパスでインポートしてください。
   ```python
   from shellarc_msk.mskob.adress_obj import MSK_Address
   from shellarc_engine.mskio import read_msk
   ```
2. **クライアントと CLI における RPyC フックの順序**: `shellarc_client.engine_hook.install_shellarc_engine()` は、`shellarc_engine` や `shellarc_msk` のモジュールをインポートする**前に**必ず実行しなければなりません。`shellarc_cli` では、エンジンと MSK のインポートを関数の中に遅延させてください。`shellarc_client/main.py` では、UI のモジュールをインポートする前に `install_shellarc_engine()` を先頭に置いてください。
3. **RPyC プロキシの剥がし**: `engine_hook` を越えて返されるオブジェクトは、RPyC の netref プロキシです。`json.dumps`、Qt のデータ保存、ローカルの `pathlib` / `shutil` の操作に渡す前に、明示的に変換してください（`str()`、`list()`、`dict()`、`Path(str(...))`）。
4. **ワークスペースのルートのプロパティの規約**: `MSKUT_PathSolver` に新しいディレクトリのプロパティを追加するときは、次のようにしてください。
   - 接頭辞に `mskfs_` を付けます。
   - ワークスペースのリセット時にバックアップ・削除されるべき、永続的なユーザーデータを保持する場合は、末尾の `_` を付けません（例: `mskfs_msk`、`mskfs_dcc`）。
   - リセットをまたいで残すべき、一時的な実行時のフォルダの場合は、末尾に `_` を付けます（例: `mskfs_tmp_`、`mskfs_logs_`）。

### 残してある綴りと API の癖
歴史的な綴りのいくつかは、現在のバイナリスキーマ、JSON 形式、パッケージをまたぐ API の一部になっています。すべてのパッケージと既存のワークスペースを横断する計画的な移行なしに、単独で名前を変えないでください。
- 単一の `d` を使う `adress`: `adress_obj.py`、`.msk_adress`、`.msk_adress_offset`、`adress_index`、`adress_type`、`adress_value`、`request_adress`、`write_entity(..., adress=...)`、`MSKUT_OnRamData.adress_bin`。
- `derivitive`: `MSKDN_AbstEdge.derivitive`、および `tables/` と `table_view.py` にある `arrow_info["derivitive"]`。
- `read_msk.get_entities_by_property` の `eluminate_duplication` と `eluminate_none`。
- `table_capture.set_cell_setters` の `arror_info`。
- `src/shellarc_client/ui/launcher_ops/lancher_ops_ui.py`（`u` が抜けています）。
- `MSK_Field._declear_field`、`FileHyperline`、`ConfigOpsUi._build_worlflow_configs_ui`。

---

## 3. `shellarc_msk` と `shellarc_engine` を安全に扱うために

1. **プロセス全体で共有される可変の状態**: `MSKUT_OnRamData`、`MSKUT_OnRamTmpData`、`MSKUT_OnRamMmap.container_bins`、`MSKCC_CACHE` は、サーバープロセスの中で呼び出しをまたいで残ります。`MSKUT_PathSolver.set_root()` はこれらを**消去しません**。テストを書く場合や、プログラムからルートを切り替える場合は、4 つすべてを明示的にリセットしてください。
2. **書き込み後は新しいコンテナのハンドルを使う**: `.msk_container_<field>` に行を追記すると、`MSKUT_OnRamMmap.container_bins` の `mmap` が置き換わります。そのため、既存の `MSK_ContainerCollection` や `MSK_Container` のインスタンスは、古い `mmap` を指したままになります。書き込みやマージの後は、必ず新しい `MSK_Container` / `MSK_ContainerCollection` を作ってください。
3. **`@mskcc_object_cache` はキーワード引数で呼ぶ**: このデコレーターを付けたメソッドは、`allow_make` と `*_index` のパラメータを**キーワード引数**として渡して呼ばなければなりません。位置引数で呼ぶと、`KeyError` や `MSKObject_CachingError` が発生します。
4. **同期の安全性**: 必ず `merge_msk.pull_container_coll` を使ってください（現在は壊れている `merge_container_coll` は使わないこと）。`MSKUT_OnRamTmpData` のアドレス表は、コンテナのファイルより**前**にアップロードします。`MSKUT_OnRamTmpData.clear_all()` は `finally` ブロックの中で呼んでください。
5. **`ReadClientConfig` の注意点**: `ReadClientConfig.write_config_item()` は、ディスクを読み直さずにキャッシュ済みの `CLIENT_CONFIG` から書き込みます。存在しないキーは `defaultdict` により `{}` を返します。`list` が期待される場所では、`{}` が来ることを考慮してください。

---

## 4. デスクトップ UI、スタイル、国際化

### Qt / PySide6 のガイドライン
- **スタイル（`src/shellarc_client/style/`）**: インラインの `setStyleSheet(...)` で上書きせず、`modern.qss` のトークンと動的プロパティに頼ってください。
  - ラベル: `label.setProperty("role", "title" | "heading" | "muted")`（または `muted_label(text)`）。
  - ボタン: `btn.setProperty("variant", "primary" | "danger")` を設定し、`btn.setAutoDefault(False)` を呼びます。
  - QSS でスタイルを付けるカスタムのコンテナウィジェット: `Qt.WidgetAttribute.WA_StyledBackground` を設定します。
- **メインスレッドの応答性**: Qt のメインスレッドでの RPyC 呼び出しは短く保ってください。長時間かかるサーバー側の処理は、サーバー側のデーモンスレッドで実行し、進捗を表す属性をポーリングしてください（`init_pages.py` の `ProfileInstaller` を参照）。
- **Web ビュー**: `pywebview` を Qt のプロセスに直接埋め込まないでください。HTML のツールは `shellarc_client.ui.web_ops.web_window` を通して起動します。こうすると、`pywebview` が独自のメインスレッドを持ち、`LocalFolderServer` を通してローカルのアセットを配信できます。

### 国際化（`src/shellarc_client/i18n/`）
- UI のソース文字列はすべて**英語**で書き、`self.tr("...")` または `QCoreApplication.translate("Context", "...")` を使います。
- 内部の辞書のキーとシグナルのペイロードは英語のままにします。表示される定数は `QT_TRANSLATE_NOOP("Context", "...")` で印を付けます。
- UI の文字列を追加・編集したら、日本語の翻訳ファイルを更新してコンパイルします。
  ```bash
  uv run pyside6-lupdate src/shellarc_client/main.py src/shellarc_client/ui/... -ts src/shellarc_client/i18n/shellarc_ja.ts
  # shellarc_ja.ts の翻訳を編集してから、コンパイルします:
  uv run pyside6-lrelease src/shellarc_client/i18n/shellarc_ja.ts
  ```

---

## 5. パッケージとワークフローの作成

### パッケージの追加（`<MSK_ROOT>/packages/<my_package>/`）
1. `sa_package.ini` とエントリーファイルを含むフォルダを作ります（動作する例は `resources/init_config/packages/{ai_ops,paint}/` を参照してください）。
2. `type = qt_standalone` の場合は、`parent=None` を受け取る `class ShellArcPackageEntryWin(QMainWindow)` を定義します。スタンドアロンのパッケージは自己完結させ、`shellarc_client` の内部をインポートしないようにしてください。
3. `type = cli` または `cli_wgui` の場合は、`virtualize` の既定値が `True`（Podman）であることに注意してください。ツールをホストの OS で動かす必要がある場合は、`virtualize = false` を明示的に設定します。

### 同期ワークフローの作成（`<MSK_ROOT>/client/workflows/`）
- アクションを `client_config.json["call_actions"]` に登録します（`{"Action Name": {"filepath": "my_workflow.py", "function": "run"}}`）。
- [アーキテクチャ](architecture.md)の「6. クラウド同期と分散ロックのアーキテクチャ」に書かれた手順に従ってください。大きなステージファイルはロックの外でアップロードし、`LockRemote` を取得し、`merge_msk.pull_container_coll` で pull し、新しいコンテナのハンドルに書き込み、新しいアドレスを `MSKUT_OnRamTmpData` にステージし、トークンと残りの TTL（`> 20_000` ms）を確認し、コンテナより先にアドレスをアップロードし、`finally` で `MSKUT_OnRamTmpData` を消去します。

---

## 6. セキュリティとリポジトリの衛生管理

- **シークレットや、ローカルの環境ファイルを決してコミットしないでください**: `.env`、`.secret/`、`cloudflare/wrangler.toml` は gitignore されています。`R2_API_TOKEN`、`API_ENTRY_URL`、Cloudflare の認証情報はソース管理に含めないでください。
- **動的なコードの実行**: 既存のコードでは `eval` / `exec`（`data_ops_ui.py`、`table_cell.py`、`expr_editor.py`）と、動的な `importlib` の実行（`config_ops_ui.py`、`workflows.py`）を使っています。新たに `eval` / `exec` を呼ばないでください。この部分をリファクタリングする場合は、構造化されたパーサーや安全な評価器を使うことを優先してください。
- **アーカイブとパスの安全性**: `root_profile.py` の Zip-Slip、シンボリックリンク、`Path.home()` のガードと、ダウンロードのワークフローにあるパストラバーサルの検査を残してください。

---

## 7. プルリクエストのチェックリスト

プルリクエストを開く前に、次を確認してください。
- [ ] `uv run mypy src/` を実行し、新しい型エラーが入っていないことを確認する。
- [ ] `shellarc_server`（`./bin/sser`）と、`shellarc_client`（`./bin/sarc`）または `shellarc_cli` の両方で変更を確認する。
- [ ] UI の文字列を変更した場合は、`src/shellarc_client/i18n/shellarc_ja.ts` を更新し、`shellarc_ja.qm` を再コンパイルする。
- [ ] シークレット、ローカルのワークスペースのファイル、デバッグ用の成果物（`test*.txt`、`.secret/`、`wrangler.toml`）がステージされていないことを確認する。
- [ ] スキーマ、コマンド、プロトコルを変更した場合は、関連するドキュメント（`docs/architecture.md`、`docs/reference.md`、`AGENT.md`）を更新する。
- [ ] 貢献は、リポジトリの [Apache License 2.0](../LICENSE) のもとで受け入れられます。
