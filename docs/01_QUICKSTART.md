🌐 [English](en/01_QUICKSTART.md) | **日本語**

# ⚡ クイックスタート — 5分で動かす

> **このドキュメントの目的**  
> パソコンに何もインストールしていない状態から、ブラウザでブロックチェーンを操作できるところまで最短で到達する。

---

## ✅ まず確認：必要なもの

| 必要なもの | 確認方法 | なければ |
|---|---|---|
| Node.js 22以上（Hardhat の要件） | `node -v` とコマンド入力 | 次の章を参照 |
| Python 3.10〜3.14 | `python --version` とコマンド入力 | 次の章を参照 |
| MetaMask（ブラウザ拡張機能） | Chromeに入ってるか確認 | 下記リンクからインストール |

---

## STEP 1 — Node.js をインストール

**まだ入っていない場合のみ実施**

1. https://nodejs.org にアクセス
2. 「LTS（推奨版）」と書かれたボタンをクリックしてダウンロード
3. ダウンロードしたファイルをダブルクリックしてインストール（全部「次へ」で OK）
4. コマンドプロンプトを開き直して `node -v` を実行 → `v20.x.x` のように表示されれば成功

---

## STEP 2 — Python をインストール

**まだ入っていない場合のみ実施**

1. https://www.python.org/downloads/ にアクセス
2. 「Download Python 3.x.x」をクリック
3. インストーラーを起動 → **「Add Python to PATH」にチェックを入れてから** インストール
4. コマンドプロンプトを開き直して `python --version` を実行 → `Python 3.x.x` と表示されれば成功

---

## STEP 3 — MetaMask をインストール

**まだ入っていない場合のみ実施**

1. Chrome ブラウザで https://metamask.io にアクセス
2. 「Download」→「Install MetaMask for Chrome」をクリック
3. 拡張機能をインストールし、新しいウォレットを作成（パスワードを設定）
4. シードフレーズ（12単語）は必ずメモしておく（学習用なので実際の資産は入れない）

---

## STEP 4 — Pythonライブラリをインストール

コマンドプロンプトで以下を実行：

```bash
cd C:\project\practice\BITCOIN-TRAINING\backend
pip install -r requirements.txt
```

✔ 完了の目安：`Successfully installed fastapi uvicorn web3...` と表示される

---

## STEP 5 — 起動！

```bash
cd C:\project\practice\BITCOIN-TRAINING
python launcher.py
```

**これだけで以下が自動で起動します：**

```
   ⛓  ChainLab Launcher
   ─────────────────────
[START] Hardhat ローカルノード起動    ← Ethereumのテスト環境
[START] コントラクトをデプロイ        ← ERC-20コントラクトをチェーンに登録
[START] FastAPI バックエンド起動      ← リアルタイム通信サーバー
[START] Next.js フロントエンド起動    ← Webサイト
✅  ブラウザで http://localhost:3000 を開きます
```

---

## STEP 6 — MetaMask をローカルチェーンに接続

ブラウザでサイトが開いたら、MetaMask を Hardhat ローカルネットワークに接続します。

1. MetaMask のアイコンをクリック
2. 上部のネットワーク名（「Ethereum Mainnet」など）をクリック
3. 「カスタムネットワークを追加」を選択
4. 以下を入力：

   | 項目 | 値 |
   |---|---|
   | ネットワーク名 | Hardhat Local |
   | 新しい RPC URL | http://127.0.0.1:8545 |
   | チェーン ID | 31337 |
   | 通貨シンボル | ETH |

5. 「保存」をクリック

---

## STEP 7 — テスト用アカウントをインポート

MetaMask にテスト用ETH（偽物）が入ったアカウントを追加します。

1. MetaMask 右上のアカウントアイコンをクリック
2. 「アカウントまたはハードウェアウォレットを追加」
3. 「秘密鍵をインポート」を選択
4. 以下の秘密鍵を貼り付け：

   ```
   0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80
   ```

5. 「インポート」をクリック → 10,000 ETH が入ったアカウントが追加される

---

## ✅ 完了！何ができるか

| ページ | できること |
|---|---|
| ホーム | ブロックが5秒ごとに自動追加されるのをリアルタイムで見る |
| Ethereum → ブロック可視化 | ブロックをクリックして Hash・parentHash・TX数を確認 |
| Ethereum → ERC-20発行 | MetaMask接続後、フォームに入力して自分のコインを作る |
| Bitcoin → UTXOモデル | 3つのウォレット間でBTCを送金してUTXOの増減を体験 |
| Bitcoin → マイニング | SHA-256で本物のPoWを体験（難易度変更可能） |
| Bitcoin → ブロック構造 | ビットコインの80バイトヘッダーを解剖 |

---

## うまくいかないとき

| 症状 | 原因と対処 |
|---|---|
| `python` が見つからない | `python3` で試す。それでもダメなら Python をインストールし直す |
| `node` が見つからない | Node.js をインストールし直す。インストーラーで「Add to PATH」を確認 |
| ブラウザが真っ白 | 1〜2分待ってからリロード（初回ビルドに時間がかかる） |
| MetaMask が Hardhat に接続できない | Hardhat が起動しているか確認。`launcher.py` を再起動 |
| ERC-20 のデプロイが失敗する | MetaMask が「Hardhat Local (31337)」になっているか確認 |
| コントラクトを再デプロイしたい | `launcher.py` を起動し直す。Hardhat のチェーンはメモリ上にあり、再起動で消えるので、毎回デプロイされる |
| サービスが起動しない | `.launcher-logs/` にサービスごとのログがある |

---

## 停止するとき

```
Ctrl + C
```

コマンドプロンプトで `Ctrl + C` を押すと、全サービスが安全に停止します。
