# ⛓ ChainLab — ブロックチェーン学習プラットフォーム

Ethereum（ERC-20 / Hardhat）と Bitcoin（UTXO / マイニング）を**視覚的・インタラクティブ**に学べる Web アプリ。

```
[ブロック可視化]  [ERC-20トークン発行]  [UTXOモデル体験]  [マイニング体験]
      ↑                  ↑                   ↑                 ↑
  アニメーション    MetaMask連携で      インタラクティブ   本物のSHA-256で
  リアルタイム更新  自分のコインを作る    UTXO操作        PoWを体感する
```

---

## ドキュメント

| ドキュメント | 対象 | 内容 |
|---|---|---|
| [⚡ クイックスタート](docs/01_QUICKSTART.md) | **全員が最初に読む** | 5分で動かす手順（インストールから起動まで） |
| [🔰 素人のための完全ガイド](docs/02_BEGINNER_GUIDE.md) | ブロックチェーン初心者 | 概念の説明・機能の使い方・用語集・FAQ |
| [🏗 アーキテクチャ](docs/03_ARCHITECTURE.md) | 構成を理解したい人 | システム全体図・コンポーネント説明・技術選定理由 |
| [🧠 ロジック・コード解説](docs/04_HOW_IT_WORKS.md) | コードを読みたい人 | 機能別のコード解説・データフロー・Solidity解説 |

**→ まずは [⚡ クイックスタート](docs/01_QUICKSTART.md) から始める**

---

## 機能一覧（一目で把握）

| ページ | 機能 | 必要なもの |
|---|---|---|
| ホーム | ライブブロックチェーン可視化 | なし（モックで動く） |
| Ethereum › ブロック | リアルタイムブロック監視 | Hardhat起動（任意） |
| Ethereum › ERC-20 | 自分のコイン作成・デプロイ | MetaMask + Hardhat |
| Ethereum › アカウント | テストアカウント残高一覧 | Hardhat起動（任意） |
| Bitcoin › UTXO | 3ウォレット間BTC送金体験 | なし |
| Bitcoin › マイニング | SHA-256 PoW体験 | なし |
| Bitcoin › ブロック構造 | 80バイトヘッダー解剖 | なし |

---

## クイック起動（前提: Node.js 18+ と Python 3.10+ がインストール済み）

```bash
# ① バックエンドの依存関係をインストール（初回のみ）
cd backend && pip install -r requirements.txt && cd ..

# ② ワンクリック起動
python launcher.py
```

**MetaMask 接続設定（初回のみ）:**

```
ネットワーク名: Hardhat Local
RPC URL:       http://127.0.0.1:8545
チェーン ID:    31337
通貨シンボル:   ETH

テスト秘密鍵（10,000 ETH入り。Hardhat が最初から公開している既定のテスト用鍵です。実際の資産がある口座には絶対に使わないでください）:
0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80
```

---

## ディレクトリ構成

```
BITCOIN-TRAINING/
├── docs/                    ← ドキュメント群（上の表を参照）
├── blockchain/              ← Hardhat + Solidityコントラクト
│   ├── contracts/
│   │   ├── LearningToken.sol   ERC-20実装
│   │   └── TokenFactory.sol    トークン生成ファクトリー
│   └── scripts/deploy.js
├── backend/                 ← FastAPI（Hardhatのプロキシ + WebSocket）
├── frontend/                ← Next.js 14（UIすべて）
│   └── src/
│       ├── components/      ← BlockVisualizer / TokenFactory / Mining / UTXO
│       ├── app/             ← ページ（/ / /ethereum / /bitcoin）
│       └── providers/       ← Web3Provider（wagmi + RainbowKit）
├── launcher.py              ← 全サービスをワンクリック起動
└── README.md                ← このファイル
```

---

## 技術スタック

```
Frontend:  Next.js 14 + wagmi v2 + RainbowKit + Framer Motion
Backend:   FastAPI + web3.py + WebSocket
Chain:     Hardhat (local) / Sepolia (testnet)
Contracts: Solidity 0.8.24 + OpenZeppelin v5
```
