# NoCompiler Cloud

[English](README.md) | 日本語

[NoCompiler](https://github.com/nocompiler-dev/NoCompiler) と Lean 4 を使って、最適化前後のコードが等価であることをクラウドで証明できます。手元の環境に Lean 4 をインストールしたり、AWS の認証情報を用意したりする必要はありません。

クラウドでの検証は**招待制ベータ**です。[招待を申し込む](https://docs.google.com/forms/d/e/1FAIpQLSftSrhXvY3lzZ2hYrx-p7Scq48PYGBibm9-HzCuOInuZdlbSQ/viewform?usp=dialog)

サンプルの生成はトークンなしでオフラインでも試せます。

## 1. インストール

Python 3.10 以上の環境で、[PyPI](https://pypi.org/project/nocompiler-cloud/) から CLI をインストールし、RISC-V（RV64）のサンプルを生成します。

```bash
python -m pip install nocompiler-cloud
nocompiler-cloud example riscv64-toy
```

このサンプルでは、整数を 8 倍する処理を、乗算（`original.s`）から 3 ビットの左シフト（`candidate.s`）に置き換えています。

AArch64 のサンプルは `nocompiler-cloud example aarch64-toy` で生成できます。`nocompiler-cloud example` を実行すると、利用できるサンプルの一覧が表示されます。

## 2. サンプルを検証する

`INVITATION_ONLY` を招待時に受け取った API トークンに置き換えて、次のコマンドを実行します。

```bash
export NOCOMPILER_API_TOKEN='INVITATION_ONLY'
cd riscv64-toy
nocompiler-cloud equiv prove original.s candidate.s --target riscv64 --keep proof.zip
```

Bash の履歴にトークンを残したくない場合は、最初の行の代わりに次のコマンドでトークンを入力してください。

```bash
read -rs -p 'API token ' NOCOMPILER_API_TOKEN && export NOCOMPILER_API_TOKEN
```

CLI は結果を JSON で表示し、検証レポートと生成された証明ファイルを `proof.zip` に保存します。証明が成立したかどうかは `status`、証明の対象範囲は `scope` で確認できます。

既定の接続先は `https://api.nocompiler.dev` です。`NOCOMPILER_API_URL` を設定すると、その接続先にトークンが送信されます。変更する場合は信頼できる API のみを指定してください。

## 3. 検証環境を先に起動する（任意）

初回の検証には数分かかることがあります。トークンを設定したら、最適化候補を作り始めるときに `session warmup` を実行しておくと、作業中に検証環境の準備が進みます。

```bash
nocompiler-cloud session warmup
nocompiler-cloud session status
```

準備はバックグラウンドで進み、新しく開始した場合はジョブ枠を 1 件消費します。準備中でも通常どおり検証を依頼できます。準備が終わるまで待つ場合は `nocompiler-cloud session warmup --wait` を使ってください。

## 4. 関連ドキュメント

[API とジョブ管理（英語）](docs/api.md) · [開発への参加方法（英語）](CONTRIBUTING.md)
