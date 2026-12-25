🌐 [English](en/03_ARCHITECTURE.md) | **日本語**

# 🏗 システムアーキテクチャ

> **このドキュメントの目的**  
> システム全体の構成・各コンポーネントの役割・データの流れを理解する。

---

## 全体像（1枚で把握）

```
┌─────────────────────────────────────────────────────────────────────┐
│                          ユーザー（ブラウザ）                          │
│                     http://localhost:3000                           │
│                                                                     │
│   ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐   │
│   │  ホームページ  │  │ Ethereumページ │  │   Bitcoinページ      │   │
│   │  (ブロック    │  │(ブロック可視化 │  │ (UTXO / Mining /    │   │
│   │   アニメ)     │  │ / ERC-20発行) │  │  ブロック構造)       │   │
│   └──────────────┘  └──────┬───────┘  └──────────────────────┘   │
│                             │                                       │
│           MetaMask（ウォレット）が署名・送信を仲介                    │
└─────────────────────────────┼───────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         │                    │                    │
         ▼                    ▼                    ▼
  ┌─────────────┐    ┌────────────────┐    ┌──────────────┐
  │   WebSocket  │    │   HTTP REST    │    │  wagmi/viem  │
  │   (新ブロック │    │   API呼び出し  │    │  (コントラクト│
  │   リアルタイム│    │   残高・ブロック│    │   直接呼び出し│
  │   通知)      │    │   一覧)        │    │   ERC-20デプロイ)│
  └──────┬──────┘    └───────┬────────┘    └──────┬───────┘
         │                   │                    │
         └────────────┬──────┘                    │
                      ▼                           │
           ┌──────────────────────┐               │
           │   FastAPI バックエンド │               │
           │   Python / port:8000 │               │
           │                      │               │
           │  ┌────────────────┐  │               │
           │  │  web3.py       │  │               │
           │  │  (ETHノードと  │  │               │
           │  │   通信する)    │  │               │
           │  └───────┬────────┘  │               │
           └──────────┼───────────┘               │
                      │                           │
                      └─────────────┬─────────────┘
                                    ▼
                    ┌───────────────────────────────┐
                    │    Hardhat ローカルノード        │
                    │    http://127.0.0.1:8545       │
                    │    Chain ID: 31337             │
                    │                               │
                    │  ┌─────────────────────────┐  │
                    │  │  デプロイ済みコントラクト  │  │
                    │  │  TokenFactory            │  │
                    │  │  LearningToken (sample)  │  │
                    │  └─────────────────────────┘  │
                    │                               │
                    │  テストアカウント #0〜#19       │
                    │  各 10,000 ETH               │
                    │  5秒ごとに自動マイニング        │
                    └───────────────────────────────┘
```

---

## コンポーネント詳細

### 1. フロントエンド（`frontend/`）

| 属性 | 値 |
|---|---|
| フレームワーク | Next.js 14 (App Router) |
| 言語 | TypeScript |
| 起動ポート | 3000 |
| 役割 | UI表示・ユーザー操作の受付・コントラクト呼び出し |

**主要ライブラリとその役割:**

```
wagmi v2          → Ethereumウォレット接続・コントラクト読み書き
viem              → Ethereumのデータ型・エンコード（wagmiの内部で使用）
RainbowKit        → MetaMask接続UIを自動生成
Framer Motion     → ブロック追加アニメーション
TanStack Query    → APIキャッシュ・非同期状態管理
lucide-react      → アイコン
Tailwind CSS      → スタイリング（クラス名でデザイン）
```

**ページ構成:**

```
src/app/
├── page.tsx              → / (ホーム：概要 + ライブブロックチェーン)
├── ethereum/page.tsx     → /ethereum (タブ: ブロック / ERC-20 / アカウント)
└── bitcoin/page.tsx      → /bitcoin (タブ: UTXO / マイニング / 構造)
```

---

### 2. バックエンド（`backend/`）

| 属性 | 値 |
|---|---|
| フレームワーク | FastAPI (Python) |
| 起動ポート | 8000 |
| 役割 | Hardhatノードのプロキシ・WebSocket通知 |

**APIエンドポイント:**

```
GET  /api/status       → Hardhatノードへの接続状態確認
GET  /api/blocks       → 最新ブロック一覧（?limit=10、1〜100）
GET  /api/accounts     → Hardhatテストアカウント一覧（残高付き）

WS   /ws               → WebSocket接続口（新ブロック通知を配信）
```

**なぜバックエンドが必要？**

フロントエンド（ブラウザ）から直接 Hardhat の `http://127.0.0.1:8545` を叩けばいいのでは？ と思うかもしれないが：

- **CORS制限**: ブラウザのセキュリティポリシーでブロックされる場合がある
- **WebSocket変換**: Hardhatはブロック通知をHTTPポーリングで提供するが、バックエンドがWebSocketに変換することでリアルタイム性が向上する
- **データ加工**: 生のブロックデータを整形してフロントに渡す

---

### 3. ブロックチェーン層（`blockchain/`）

| 属性 | 値 |
|---|---|
| フレームワーク | Hardhat |
| ネットワーク | localhost:8545 (Chain ID: 31337) |
| 自動マイニング | 5秒間隔 |
| 役割 | Ethereumのシミュレーション環境 |

**デプロイされるコントラクト:**

```
TokenFactory.sol
  └── createToken(name, symbol, supply, decimals)
        → 新しい LearningToken.sol をデプロイ
        → 所有権をcaller（フロントのユーザー）に移転
        └── LearningToken.sol（ERC-20準拠）
              → OpenZeppelinのERC20を継承
              → mint()でオーナーのみ追加発行可能
              → burn()で焼却可能
```

**デプロイアドレス（決定論的）:**

```
Hardhatの最初のデプロイアドレスは常に同じになる理由：
  デプロイアドレス = Hash(deployer.address + nonce)
  deployer = 常に同じアドレス (0xf39Fd6...)
  nonce    = 0から始まる

→ 1番目のコントラクト: 0x5FbDB2315678afecb367f032d93F642f64180aa3
→ 2番目のコントラクト: 0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512
```

---

### 4. ランチャー（`launcher.py`）

| 属性 | 値 |
|---|---|
| 言語 | Python（標準ライブラリのみ） |
| 役割 | 全コンポーネントをワンクリックで起動 |

**起動シーケンス:**

```
launcher.py 実行
    │
    ├─ 1. blockchain/ の node_modules 確認 → npm install（必要時）
    │
    ├─ 2. hardhat node を subprocess でバックグラウンド起動
    │      → ポート8545の RPC が応答するまで待つ
    │
    ├─ 3. チェーン上に TokenFactory がなければ（eth_getCode が空なら）deploy.js を実行
    │      → ABI・アドレスを frontend/src/contracts/deployments.json に保存
    │
    ├─ 4. FastAPI を subprocess でバックグラウンド起動
    │      → ポート8000で待機
    │
    ├─ 5. frontend/ の node_modules 確認 → npm install（必要時）
    │
    ├─ 6. next dev を subprocess でバックグラウンド起動
    │      → ポート3000で待機
    │
    ├─ 7. 8秒後にブラウザを自動オープン
    │
    └─ 8. Ctrl+C まで監視ループ（プロセス死活監視）
```

各サービスの出力は `.launcher-logs/` に保存される。どのサービスも `127.0.0.1`（自分の PC）だけで待ち受け、LAN には公開しない。

---

## データフロー詳細

### フロー1: ブロックリアルタイム表示

```
[Hardhat] 5秒ごとにブロック自動生成
    │
    ↓ 新ブロック検知（2秒間隔でポーリング）
[FastAPI] poll_blocks() が eth.block_number を確認
    │
    ↓ WebSocket.broadcast() で全接続クライアントに配信
[Next.js] BlockVisualizer の WebSocket.onmessage が受信
    │
    ↓ Framer Motion でアニメーション付きでブロック追加
[ブラウザ] 新しいブロックカードがスライドインで表示
```

### フロー2: ERC-20 トークンデプロイ

```
[ユーザー] フォーム入力 → 「デプロイ」ボタン押下
    │
    ↓ wagmi の writeContract() 呼び出し
[MetaMask] ポップアップ表示 → ユーザーが署名・承認
    │
    ↓ 署名済みトランザクションを Hardhat に送信
[Hardhat] トランザクション受理 → 次のブロックに含める → マイニング実行
    │
    ↓ TokenFactory.createToken() が実行される
[EVM] 新しい LearningToken コントラクトが作成される
    │
    ↓ useWaitForTransactionReceipt() がレシートを検知
[Next.js] isSuccess=true → 「デプロイ成功！」カードを表示
```

### フロー3: マイニングシミュレーター

```
[ユーザー] 「マイニング開始」ボタン押下
    │
    ↓ 完全にブラウザ内で処理（バックエンド不要）
[ブラウザ] sha256() を async ループで実行
    │  ブロックヘッダー文字列 + nonce → SHA-256 計算
    │  hash.startsWith("000...") を確認
    │  条件不満足 → nonce++ → 再計算
    │
    ↓ 条件満足（先頭がn個のゼロ）
[Next.js] setState({ status: 'found' }) → 成功アニメーション表示
```

---

## ポート番号一覧

| サービス | ポート | プロトコル | URL |
|---|---|---|---|
| Next.js フロントエンド | 3000 | HTTP | http://localhost:3000 |
| FastAPI バックエンド | 8000 | HTTP / WebSocket | http://localhost:8000 |
| Hardhat ローカルノード | 8545 | HTTP (JSON-RPC) | http://127.0.0.1:8545 |

---

## 技術選定の理由

| 技術 | 選定理由 |
|---|---|
| **Next.js 14** | App Router でサーバー/クライアントを明確に分離。最新のReact機能が使える |
| **wagmi v2** | Ethereumウォレット接続の業界標準ライブラリ。TypeScript型安全 |
| **RainbowKit** | MetaMask接続UIを数行で実装できる。WalletConnect対応で多ウォレット対応 |
| **FastAPI** | Python製で高速・非同期対応・自動APIドキュメント生成 |
| **web3.py** | Python版Ethereum操作ライブラリ。学習目的でPythonが使えるメリット |
| **Hardhat** | ローカルEthereumの事実上標準。デバッグ・fork機能が充実 |
| **Framer Motion** | Reactネイティブのアニメーションライブラリ。少ないコードで高品質アニメ |
| **OpenZeppelin** | スマートコントラクトの業界標準ライブラリ。監査済みで安全 |

---

## 環境構成一覧

```
本番相当（学習用テストネット）
  ├── Ethereum: Sepolia Testnet (Chain ID: 11155111)
  │   └── faucet で偽ETH入手可能
  └── Bitcoin: Testnet3 (本番と同じPoWで動作)

ローカル開発（このプロジェクトのデフォルト）
  ├── Ethereum: Hardhat Node (Chain ID: 31337)
  │   └── 自動マイニング・テスト資金充実
  └── Bitcoin: regtest モード (Bitcoin Core 使用)
```

---

## ファイル構成マップ

```
BITCOIN-TRAINING/
│
├── launcher.py                   ← 起動スクリプト
├── README.md                     ← プロジェクト概要
│
├── docs/                         ← このドキュメント群
│   ├── 01_QUICKSTART.md
│   ├── 02_BEGINNER_GUIDE.md
│   ├── 03_ARCHITECTURE.md        ← 今ここ
│   └── 04_HOW_IT_WORKS.md
│
├── blockchain/                   ← スマートコントラクト
│   ├── hardhat.config.js         ← Hardhat設定
│   ├── package.json
│   ├── contracts/
│   │   ├── LearningToken.sol     ← ERC-20実装
│   │   └── TokenFactory.sol      ← トークン生成工場
│   └── scripts/
│       └── deploy.js             ← デプロイスクリプト
│
├── backend/                      ← APIサーバー
│   ├── main.py                   ← FastAPI + WebSocket
│   └── requirements.txt
│
└── frontend/                     ← Webサイト
    ├── next.config.mjs
    ├── tailwind.config.ts
    └── src/
        ├── app/                  ← ページ（ルーティング）
        │   ├── layout.tsx        ← 共通レイアウト（NavBar）
        │   ├── page.tsx          ← ホーム
        │   ├── ethereum/         ← Ethereumページ
        │   └── bitcoin/          ← Bitcoinページ
        ├── components/           ← UIパーツ
        │   ├── NavBar.tsx
        │   ├── BlockVisualizer.tsx
        │   ├── TokenFactory.tsx
        │   ├── MiningSimulator.tsx
        │   ├── UTXOVisualizer.tsx
        │   ├── BlockStructure.tsx
        │   └── AccountBalances.tsx
        ├── providers/
        │   └── Web3Provider.tsx  ← wagmi + RainbowKit 設定
        └── config/
            └── contracts.ts      ← コントラクトアドレス・ABI
```
