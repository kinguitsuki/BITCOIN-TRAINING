🌐 [English](en/05_ETHEREUM_CHAIN_SETUP.md) | **日本語**

# Ethereum チェーンの構築手順書

手元の PC に Ethereum のチェーン(ブロックを作り、取引を処理するネットワーク)を立てて、
コントラクトをデプロイするまでの手順です。2 通りあります。

| 方法 | 向いている用途 | 本物のクライアントか | この手順書での確認 |
|---|---|---|---|
| **A. geth 開発チェーン(Docker)** | 本物の Ethereum クライアントの動きを見る・RPC を直接叩く | はい(Go Ethereum) | **実機で確認済み**(2026-12-25、geth 1.17.12) |
| **B. Hardhat ノード** | コントラクト開発・テスト(速い、デバッグしやすい) | いいえ(Hardhat 製のシミュレータ) | 手順は公式どおり。**この PC ではネイティブモジュールがブロックされ、起動までは未確認**(コンパイルは確認済み) |

どちらも「自分だけのチェーン」です。メインネット(本物の ETH)とは無関係で、お金は動きません。

```mermaid
flowchart LR
    subgraph PC[あなたの PC]
      D[Docker: geth --dev<br/>チェーン ID 1337] -- JSON-RPC :8545 --> S[scripts/ ethers.js]
      H[Hardhat node<br/>チェーン ID 31337] -- JSON-RPC :8545 --> F[frontend / MetaMask]
    end
```

## A. geth 開発チェーン(Docker)

### 前提
- Docker Desktop が動いていること(`docker version` が通る)
- Node.js 18 以上(デプロイ確認のスクリプト用)

### 手順

```bash
# 1. チェーンを起動する(初回はイメージの取得に数分)
docker compose -f docker/ethereum/docker-compose.yml up -d

# 2. 動いているか確認する(チェーン ID が 0x539 = 1337 で返れば成功)
curl -s -X POST -H "Content-Type: application/json" \
  --data '{"jsonrpc":"2.0","method":"eth_chainId","params":[],"id":1}' http://127.0.0.1:8545

# 3. 資金入りの開発用アカウントと、残高を見る
docker compose -f docker/ethereum/docker-compose.yml exec geth geth attach --exec "eth.accounts[0]" http://127.0.0.1:8545
docker compose -f docker/ethereum/docker-compose.yml exec geth geth attach --exec "eth.getBalance(eth.accounts[0])" http://127.0.0.1:8545

# 4. 1 ETH を送ってみる(取引が来たときだけ、ブロックが 1 つ作られる)
docker compose -f docker/ethereum/docker-compose.yml exec geth geth attach \
  --exec 'eth.sendTransaction({from: eth.accounts[0], to: "0x000000000000000000000000000000000000dEaD", value: "0xde0b6b3a7640000"})' http://127.0.0.1:8545
docker compose -f docker/ethereum/docker-compose.yml exec geth geth attach --exec "eth.blockNumber" http://127.0.0.1:8545     # 1 になる

# 5. コントラクトをデプロイして確かめる
cd blockchain && npm install && npx hardhat compile && cd ..
node scripts/verify_factory_on_geth.js
```

### 実機での確認結果(2026-12-25)

| 確認項目 | 結果 |
|---|---|
| クライアント | `Geth/v1.17.12-stable`(`web3_clientVersion`) |
| チェーン ID | `0x539`(1337) |
| 1 ETH の送金 | ブロック番号 0 → 1。宛先の残高が `1000000000000000000` wei。レシートの status は `0x1`(成功) |
| `TokenFactory` のデプロイと `createToken` | 成功。作成者が 500 トークンを受け取り、所有者にもなる(下記の不具合を直した後) |

### ハマりどころ(実際に踏んだもの)

1. **コントラクトのデプロイが `out of gas` / `execution reverted` で失敗する。**
   最新の geth の開発モードは、最新のフォーク(この版では Amsterdam が最初から有効)の規則で動く。
   このフォークではコントラクトを作るときのガスが大幅に増えていて、`LearningToken` 1 つのデプロイが約 469 万ガス要った。
   デフォルトのブロックのガス上限(約 1150 万)では、`TokenFactory`(中でトークンも作る)が収まらないため、
   `--dev.gaslimit=30000000` で上限を広げ、取引にも十分な `gasLimit` を指定している(`docker-compose.yml`、`verify_factory_on_geth.js`)。
   メインネットの値とは異なるので、ガス量の数字をそのまま本番の見積もりに使わないこと。
2. **`eth_estimateGas` が「contract creation code storage out of gas」を返す。**
   上と同じ原因。見積もり自体が上限に引っかかっている。
3. **ポートを外に公開しない。** `127.0.0.1:8545` にだけバインドしている。`0.0.0.0` で公開すると、LAN の誰でもアンロック済みのアカウントを使える。

### 停止・初期化

```bash
docker compose -f docker/ethereum/docker-compose.yml down        # 停止(チェーンの中身は残る)
docker compose -f docker/ethereum/docker-compose.yml down -v     # 停止 + チェーンの中身も削除
```

## B. Hardhat ノード

```bash
cd blockchain
npm install
npx hardhat node                  # チェーン ID 31337、20 個のテストアカウント(各 10,000 ETH)
# 別のターミナルで
npm run deploy:local              # TokenFactory などをデプロイ → frontend/src/contracts/deployments.json に保存
npm test                          # test/LearningToken.test.js を実行
```

- テスト用の秘密鍵は Hardhat が公開している既定のもの。**実際の資産がある口座には絶対に使わない。**
- `npm test` のテストは、`TokenFactory` の不具合(下記)を防ぐ回帰テストを含む。
  この PC では Hardhat 内蔵ネットワークの起動がブロックされて実行できなかったため、**ローカルではテスト未実行**(GitHub Actions の Node 22 では実行して通過を確認)。
  同じ不具合は、A の geth 上で確認・修正の検証をした。

## 手順書づくりで見つかった不具合(修正済み)

`TokenFactory.createToken` は、`LearningToken` を作ると、コンストラクターが **msg.sender(= Factory 自身)** に発行分を渡していた。
所有者(owner)は作成者に移していたが、トークン本体は Factory に残り、**作成者の残高が 0 のまま、誰も動かせなかった**。

| | 作成者の残高 | Factory の残高 |
|---|---|---|
| 修正前(geth 実機) | 0 | 500 |
| 修正後(geth 実機) | 500 | 0 |

修正: 所有権を移したあと、Factory の持つ発行分を作成者へ `transfer` する(`blockchain/contracts/TokenFactory.sol`)。

## 次にやること(未実施)

- 複数ノードの私設ネットワーク(ブートノード + 2 ノード以上、同期の確認)
- テストネット(Sepolia)へのデプロイ(`hardhat.config.js` に設定の枠はある。RPC URL と鍵が必要)
