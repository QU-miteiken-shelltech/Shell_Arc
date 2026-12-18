[English version: README.md](README.md)

# ShellArc 2027

**ShellArc 2027** は、制作パイプライン、アセット・タスク管理、ハイパーグラフ型スプレッドシート、DCC ランチャーを備えたプラットフォームです。Python 3.13 以上で書かれており、クラウド同期バックエンドに Cloudflare Workers を使います。

---

## 主な機能

- **独自のバイナリ実体・ハイパーグラフストア（`shellarc_msk`）**: 型付きプロパティ、インターン化された文字列値（ページ単位のオープンアドレス法ハッシュテーブル）、フィールドスキーマ、48 バイトのメモリマップド・コンテナレコードを保存します。ID は決定的な 128 ビットです。メモリ内キャッシュ（`xxhash`）、ハイパーグラフの導出（`MSKDN_Hypergraph`）、バイナリの差分とマージを備えます。
- **ローカルのヘッドレス・エンジンデーモン（`shellarc_engine`）**: 認証付きの RPyC サーバー（`shellarc_server.py`）を動かします。トレイ常駐コントローラー（`pystray`）、ログ取得、ワークスペースとプロファイルの管理、Podman の VM ライフサイクルの自動化を備えます。
- **PySide6 デスクトップクライアント（`shellarc_client`）**: 起動中のエンジンサーバーへ RPyC で透過的に接続します（`shellarc_link/engine_hook.py`）。次のタブを提供します。
  - **Task**: ローカルの作業フォルダ（"mount" フォルダ）をスキャンし、ファイルとコンテナの 1 対 1 の対応を追跡し、mtime による編集を検出し、式で駆動するカスタムタグを管理し、ワークフローのアクションを実行します。
  - **Chat**: `shellarc-chatops` を組み込み、チャンネルごとに同期したノードグラフと、タスクのフィルタ付きチップを表示します。
  - **Table**: MSK のプロパティをヘッダーとし、ハイパーグラフのセル導出で埋まる 2 次元スプレッドシートを作ります。JSON テンプレートとして保存できます。
  - **Graph**: コンテナのメタノードから作る、ノード・ポート・ワイヤーのインタラクティブなシーンです。
  - **Package**: ローカルのプラグイン（`cli`、`cli_wgui`、`qt_standalone`、`webbased`）を起動します。任意で Podman のコンテナ化に対応し、`pywebview` による独立したウィンドウを開けます。タブのボタンから公式パッケージの取得と更新ができます。
  - **Launcher**: 49 種類のクリエイティブ・DCC アプリケーション（Blender、Maya、Houdini、CLIP STUDIO PAINT、Unreal Engine、Unity、Adobe CC、Nuke など）を自動検出して起動します。バージョンの照合とカスタム起動プランに対応します。
  - **Clean（`-c`）と Inspector（`-i`）モード**: スキーマと設定を初期化するタブ、および生のバイナリ `.msk_*` を調べるタブを提供します。
- **スクリプトから使える CLI（`shellarc_cli`）**: 完全なコマンドラインインターフェースです（`python -m shellarc_cli`）。フィールド、型、プロパティ、コンテナ、管理ファイルの出力に `--json` を使えます。
- **クラウド同期と分散ロック（`cloudflare/` と `transfer/`）**: R2 の署名付き URL を発行する Cloudflare Worker と、SQLite ベースの Durable Object（`LockDO`）を使います。複数ユーザーでのバイナリ同期と、ステージファイルの転送を調整します。

---

## 必要なもの

- **Python**: `>= 3.13`
- **パッケージマネージャー**: [`uv`](https://docs.astral.sh/uv/)
- **任意**:
  - **Podman**: コンテナ内で動かす仮想化パッケージ（`cli` / `cli_wgui`）に必要です。
  - **Node.js と Wrangler**: `cloudflare/` の Worker をデプロイ、または実行する場合にのみ必要です。

---

## クイックスタート

### 1. 依存関係をインストールする

```bash
uv sync
```

任意で `.envrc` を有効にすると、`bin/` が `PATH` に追加されます。

```bash
direnv allow
```

### 2. エンジンサーバーを起動する

デスクトップクライアントと CLI は、どちらもローカルで `shellarc_server` が動いている必要があります。

```bash
./bin/sser
# または
uv run src/shellarc_engine/shellarc_server.py
```

トレイにアイコンが出ます（動作中は緑、停止中は赤）。接続情報は `server.json` に書き出されます。

### 3. デスクトップクライアントを起動する

```bash
./bin/sarc
# または
uv run src/shellarc_client/main.py
```

初回起動時（`MSK_ROOT` がまだ設定されていない場合）、セットアップウィザードが表示されます。ワークスペースのルートフォルダ、ローカルの mount フォルダを選び、既定のプロファイルか、リモートの HTTPS `.zip` プロファイルで初期化します。

起動時によく使うフラグは次のとおりです。

| フラグ | 説明 |
|---|---|
| `-c`, `--clean` | Clean モードで起動します（`Data` と `Config` タブのみ） |
| `-i`, `--inspect` | Inspector モードで起動します（バイナリ `.msk_*` ビューアーのみ） |
| `-d`, `--root` | `MSK_ROOT` のセットアップウィザードを強制的に表示します |
| `--lang <code>` | UI の言語を指定します（例: `en`、`ja`） |

> **注意:** `-O` を付けずに Python を実行すると、`shellarc_client/main.py` のデバッグ用バックアップフックが有効になります。このフックは `<MSK_ROOT>/msk` を `<MSK_ROOT>/msk_1` にコピーし、終了時に標準入力で復元するかどうかを尋ねます。バックアップの確認を省くには `-O` を付けてください（`uv run python -O src/shellarc_client/main.py`）。

### 4. CLI を使う

`shellarc_server` が起動している状態で次を実行します。

```bash
uv run python -m shellarc_cli status
uv run python -m shellarc_cli field list --json
uv run python -m shellarc_cli container list Main
uv run python -m shellarc_cli files scan
```

---

## ワークスペースのレイアウト（`MSK_ROOT`）

ShellArc は、すべてのワークスペースデータを環境変数 `MSK_ROOT` が指すディレクトリに保存します（既定値は OS のアプリケーションデータの場所です）。

```text
<MSK_ROOT>/
├── msk/          # バイナリ .msk_* データベースファイル（型、プロパティ、アドレス、フィールド、コンテナ）
├── client/       # client_config.json、profile_config.json、table_<name>.json、workflows/
├── dcc/          # dcc_config.json（ツールの定義と実行ファイルの上書き）
├── packages/     # プラグインパッケージ（各サブフォルダに sa_package.ini がある）
├── std_packages/ # 公式パッケージ（Package タブから取得）
├── backup/       # マージ前の自動バイナリバックアップ
├── mount/        # TaskOps が追跡するローカル作業フォルダの既定値
├── tmp/          # 実行時の server.json と一時的なプロファイルのダウンロード
└── logs/         # サーバーの normal_output.log と error_output.log
```

---

## リポジトリの構成

```text
src/
├── shellarc_msk/      # バイナリストレージのコア、オブジェクトモデル、ハイパーグラフ、キャッシュ、差分・マージ
├── shellarc_engine/   # RPyC デーモン、mskio、設定と DCC、マウント管理、テーブル、クラウド転送
├── shellarc_client/   # PySide6 GUI、スタイル、i18n、埋め込み Web ホスト
├── shellarc_link/     # エンジンサーバーへの RPyC ブリッジ（engine_hook、Qt 非依存）
├── shellarc_cli/      # コマンドラインインターフェース
└── shellarc_devkit/   # 開発者向けユーティリティ（プレースホルダー）
cloudflare/            # Cloudflare Worker（R2 署名付き転送 + LockDO）
resources/init_config/ # 既定のワークスペーステンプレートと同梱パッケージ（ai_ops、paint）
dev/debugger.py        # 単独起動する Tkinter 製のインプロセス MSK フィールドエディター
bin/                   # 起動スクリプト（sser、sarc）
```

---

## ドキュメント

- **[アーキテクチャガイド（英語）](docs/architecture.md)** / **[日本語版](docs_jpn/architecture.md)** — プロセスモデル、RPyC ブリッジ、MSK のバイナリ形式、ハイパーグラフとテーブルエンジン、クラウド同期の手順、UI の構造。
- **[技術リファレンス（英語）](docs/reference.md)** / **[日本語版](docs_jpn/reference.md)** — CLI コマンド、設定ファイルのスキーマ、パッケージのマニフェスト仕様、Python API、Cloudflare Worker のエンドポイント。
- **[コントリビューションガイド（英語）](docs/contribution.md)** / **[日本語版](docs_jpn/contribution.md)** — 開発の流れ、コーディングと命名の規約、i18n、パッケージとワークフローの作り方、既知の注意点。
- **[AGENT.md](AGENT.md)** — AI コーディングエージェント向けの要約版エンジニアリングガイド（英語）。

---

## ライセンス

[Apache License 2.0](LICENSE) のもとで提供されています。
