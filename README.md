# ⛓ ChainLab — ブロックチェーン学習プラットフォーム

🌐 [English](README.en.md) | **日本語**

Ethereum（ERC-20 / Hardhat）と Bitcoin（UTXO / マイニング）を**視覚的・インタラクティブ**に学べる Web アプリ。

```
[ブロック可視化]  [ERC-20トークン発行]  [UTXOモデル体験]  [マイニング体験]
      ↑                  ↑                   ↑                 ↑
  アニメーション    MetaMask連携で      インタラクティブ   本物のSHA-256で
  リアルタイム更新  自分のコインを作る    UTXO操作        PoWを体感する
```

---

## ビットコインを実際に作る・論文を実装する・チェーンを立てる

学習用アプリに加えて、**仕組みそのものを実装して検証した**部分です。

| 内容 | 場所 | 確認 |
|---|---|---|
| ① Bitcoin をゼロから実装(鍵・署名・UTXO・PoW・マークル木・難易度調整・半減期・リオーグ) | [`minibtc/`](minibtc/)、[解説](docs/06_BITCOIN_FROM_SCRATCH.md) | pytest(既知のテストベクトル、攻撃シナリオ) |
| ② Ethereum チェーンの構築と手順書(Docker + geth、Hardhat) | [手順書](docs/05_ETHEREUM_CHAIN_SETUP.md)、[`docker/ethereum/`](docker/ethereum/) | geth はコンテナで起動し、送金とデプロイを実機確認 |
| ③ 論文実装 3 件(白書 §11 の攻撃確率、SPV、Selfish Mining) | [`papers/`](papers/)、[解説](docs/07_PAPERS.md) | 白書の数値表と小数第 6 位まで一致 / 解析解と ±0.01 |

**図で見る**: 取引ができてから承認・リオルグまでの流れを、実際の関数名つきで 1 枚にしました。
難易度・成熟・承認数・攻撃者の割合などのパラメータの効き方は、コードを動かして測り、[実装まとめ](docs/08_IMPLEMENTATION_SUMMARY.md)に図と表で載せています。

![ビットコインの流れ](docs/img/btc_flow.png)

| 難易度とハッシュ回数 | 承認数と攻撃の成功確率 |
|---|---|
| ![難易度とハッシュ回数](docs/img/param_pow.png) | ![攻撃の成功確率](docs/img/param_nakamoto.png) |
| **Selfish Mining の取り分** | **成熟と時刻の規則** |
| ![Selfish Mining](docs/img/param_selfish.png) | ![成熟と時刻の規則](docs/img/param_rules.png) |

```bash
python scripts/demo_minibtc.py     # 採掘 → 送金 → 二重支払いの拒否 → 半減期
pip install -r requirements-dev.txt
pytest tests                       # 121 件(fastapi が無いと backend の 7 件はスキップ。matplotlib は図の再生成のみ)
python scripts/measure_params.py       # パラメータの効き方を測り直す(標準ライブラリだけ)
python scripts/make_param_figures.py   # 測定結果を図にする(matplotlib が必要)
```

**見つかった不具合(修正済み)**: `TokenFactory.createToken` で、発行したトークンの初期発行分が作成者ではなく Factory に残り、動かせなくなっていました。geth 上で再現し、修正後に確認しています([詳細](docs/05_ETHEREUM_CHAIN_SETUP.md#手順書づくりで見つかった不具合修正済み))。

### 制限事項と未検証のこと

**ミニ Bitcoin(`minibtc/`、`papers/`)**
- 本物のネットワークと互換性がありません。P2P、スクリプト言語、ブロックサイズの上限、署名のブロックへの結び付け(witness commitment)、手数料による取引の置き換え(RBF)、永続化は省略しています([省略したこと](docs/06_BITCOIN_FROM_SCRATCH.md#省略したこと本物との違い))。
- 報酬の成熟(100 ブロック)と時刻の規則(直近 11 ブロックの中央値、2 時間先まで)は実装しています。
- SPV の検証(`spv_verify()`)は、ジェネシスまでのヘッダの連鎖・難易度・PoW と、取引の包含を確かめます。時刻の規則と、複数の鎖から最も仕事量の多いものを選ぶことは含みません(呼び出し側の役目)。

**フロントエンドの既知の脆弱性(未解消)**
- Next.js は 15 系(15.5.31)に更新しました(React 19)。以前の 14.2.35 にあった critical(認証なしのリモートコード実行を含む)は解消しています。2026-12-26 の `npm audit` は、間接的な依存も含めて 31 件(critical 0、high 19、moderate 12)です。残りの大半は、ウォレット接続ライブラリ(wagmi・RainbowKit・WalletConnect 系)の間接依存で、Next.js 自体は moderate が残っています。更新後に確認したのは `tsc --noEmit` と `next build` の成功までで、画面の実機操作は確認していません。
- 残る脆弱性は、ウォレット側の依存の更新待ちです。`npm run dev` と `npm start` は `127.0.0.1` だけで待ち受けます。自分の PC での学習用に限り、外部に公開しないでください。

**確認した環境の範囲**
- Hardhat のテスト(`blockchain/test/`)は **GitHub Actions(Ubuntu、Node 22)でだけ**実行して通ることを確認しています。作者の PC(Windows)ではネイティブモジュールがブロックされ、動かせていません。
- フロントエンドの CI は型検査とビルドだけで、画面の自動テストはありません。

## ドキュメント

| ドキュメント | 対象 | 内容 |
|---|---|---|
| [⚡ クイックスタート](docs/01_QUICKSTART.md) | **全員が最初に読む** | 5分で動かす手順（インストールから起動まで） |
| [🔰 素人のための完全ガイド](docs/02_BEGINNER_GUIDE.md) | ブロックチェーン初心者 | 概念の説明・機能の使い方・用語集・FAQ |
| [🏗 アーキテクチャ](docs/03_ARCHITECTURE.md) | 構成を理解したい人 | システム全体図・コンポーネント説明・技術選定理由 |
| [🧠 ロジック・コード解説](docs/04_HOW_IT_WORKS.md) | コードを読みたい人 | 機能別のコード解説・データフロー・Solidity解説 |
| [⛓ Ethereum チェーン構築手順書](docs/05_ETHEREUM_CHAIN_SETUP.md) | チェーンを自分で立てたい人 | geth(Docker)と Hardhat の手順、実機で踏んだ問題 |
| [₿ Bitcoin をゼロから作る](docs/06_BITCOIN_FROM_SCRATCH.md) | 仕組みを実装で理解したい人 | `minibtc/` の構成、確かめたこと、本物との違い |
| [📄 論文実装](docs/07_PAPERS.md) | 論文を読む人 | 白書 §11・SPV・Selfish Mining の再現結果 |
| [📊 実装まとめ](docs/08_IMPLEMENTATION_SUMMARY.md) | 全体をまとめて見たい人 | モジュール構成・パラメータ表・実測結果の図と表・設計判断・再現手順 |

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

## クイック起動（前提: Node.js 22+ と Python 3.10〜3.14 がインストール済み）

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
├── frontend/                ← Next.js 15（UIすべて）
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
Frontend:  Next.js 15 + wagmi v2 + RainbowKit + Framer Motion
Backend:   FastAPI + web3.py + WebSocket
Chain:     Hardhat (local) / Sepolia (testnet)
Contracts: Solidity 0.8.24 + OpenZeppelin v5
```
