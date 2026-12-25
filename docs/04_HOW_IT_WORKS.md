🌐 [English](en/04_HOW_IT_WORKS.md) | **日本語**

# 🧠 ロジック・コード解説

> **このドキュメントの目的**  
> 「このコードは何をしているのか」を機能ごとに丁寧に解説する。コードを読む前の地図として使う。

---

## 目次

1. [ブロックチェーンの基本概念とコードの対応](#1-ブロックチェーンの基本概念とコードの対応)
2. [スマートコントラクト（Solidity）の解説](#2-スマートコントラクトsolidityの解説)
3. [バックエンドのロジック](#3-バックエンドのロジック)
4. [フロントエンドの主要ロジック](#4-フロントエンドの主要ロジック)
5. [SHA-256マイニングのコード解説](#5-sha-256マイニングのコード解説)
6. [UTXOモデルのコード解説](#6-utxoモデルのコード解説)
7. [wagmiでのコントラクト操作](#7-wagmiでのコントラクト操作)

---

## 1. ブロックチェーンの基本概念とコードの対応

### ハッシュ関数とは

```
入力が少しでも変わると → 出力が全く別の値になる一方向関数

例:
  SHA-256("hello") = "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
  SHA-256("hello!") = "ce06092fb948d9ffac7d1a376e404b26b7575bcc11ee05a4615fef4fec3a308b"
                        ↑ 1文字違うだけで全然違う値

特性:
  1. 同じ入力 → 必ず同じ出力
  2. 出力から入力を逆算できない（一方向性）
  3. 入力が少し違うだけで出力が全く変わる（雪崩効果）
```

### なぜハッシュで改ざんを防げるか

```
[ブロック#1]           [ブロック#2]              [ブロック#3]
data: "A→B 5BTC"      data: "C→D 3BTC"          data: "E→F 1BTC"
hash: 0000a1b2        hash: 0000c3d4              hash: 0000e5f6
parent: genesis       parent: 0000a1b2  ←連鎖    parent: 0000c3d4  ←連鎖

もし#1のデータを書き換えると：
  data: "A→B 500BTC"  ← 書き換え！
  hash: 9999xxxx      ← ハッシュが変わる！

すると#2のparentHashと一致しなくなる → 不正を検知
さらに#2以降のハッシュも全部再計算が必要 → 現実的に不可能
```

**このロジックがコードのどこに現れるか：**

[`BlockVisualizer.tsx`](../frontend/src/components/BlockVisualizer.tsx) の Block インターフェース:

```typescript
interface Block {
  number: number;
  hash: string;       // このブロックのハッシュ（指紋）
  parentHash: string; // 前のブロックのハッシュ ← これがチェーンを形成
  timestamp: number;
  txCount: number;
  gasUsed: number;
}
```

ブロックをクリックすると `hash` と `parentHash` が表示される。  
`ブロック#nのhash` == `ブロック#(n+1)のparentHash` になっていることを確認できる。

---

## 2. スマートコントラクト（Solidity）の解説

### LearningToken.sol の構造

**ファイル:** [`blockchain/contracts/LearningToken.sol`](../blockchain/contracts/LearningToken.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;                    // Solidityのバージョン指定

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";        // ERC-20の実装を継承
import "@openzeppelin/contracts/access/Ownable.sol";           // 所有者管理を継承
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol"; // 焼却機能

contract LearningToken is ERC20, ERC20Burnable, Ownable {
    // ← "is ERC20" = ERC-20の全機能を継承（transfer, balanceOf, approve...）

    uint8 private _customDecimals;   // 小数桁数（ETH標準は18）

    constructor(
        string memory name_,         // トークン名（例："My Coin"）
        string memory symbol_,       // シンボル（例："MYC"）
        uint256 initialSupply_,      // 初期発行枚数（例：1,000,000）
        uint8 decimals_              // 小数桁数（例：18）
    ) ERC20(name_, symbol_) Ownable(msg.sender) {
        // ↑ コンストラクター：デプロイ時に1回だけ実行される
        // msg.sender = このコントラクトを作った側のアドレス
        //   直接デプロイした場合 → あなたのアドレス
        //   TokenFactory 経由の場合 → Factory のアドレス（あとで作成者へ渡す）

        _customDecimals = decimals_;

        _mint(msg.sender, initialSupply_ * 10 ** decimals_);
        // ↑ initialSupply_ * 10^18 個のトークンを msg.sender に発行
        //   18桁の小数は「実際の表示枚数」と「内部整数」のギャップを埋めるため
        //   1 ETH = 1,000,000,000,000,000,000 Wei（18桁）と同じ仕組み
    }

    // オーナーだけが追加発行できる
    function mint(address to, uint256 amount) external onlyOwner {
        _mint(to, amount);  // onlyOwner modifier がオーナー以外をブロック
    }
}
```

**継承の構造（ERC-20の仕組み）:**

```
LearningToken
  ├── ERC20（OpenZeppelin）
  │     transfer(to, amount)      ← トークンを送る
  │     balanceOf(address)        ← 残高確認
  │     approve(spender, amount)  ← 代わりに送れる許可を与える
  │     allowance(owner, spender) ← 許可残高確認
  │     totalSupply()             ← 総発行量
  │
  ├── ERC20Burnable
  │     burn(amount)              ← 自分のトークンを焼却
  │     burnFrom(from, amount)    ← 許可を得てトークンを焼却
  │
  └── Ownable
        owner()                   ← オーナーアドレス確認
        transferOwnership(newOwner) ← オーナー権限を移転
        renounceOwnership()       ← オーナー権限を放棄
```

---

### TokenFactory.sol の構造

**ファイル:** [`blockchain/contracts/TokenFactory.sol`](../blockchain/contracts/TokenFactory.sol)

```solidity
contract TokenFactory {

    // トークン情報を保存する構造体
    struct TokenInfo {
        address tokenAddress;  // デプロイされたコントラクトのアドレス
        string name;
        string symbol;
        uint256 totalSupply;
        address creator;       // 作成者のアドレス
        uint256 createdAt;     // 作成時のブロックタイムスタンプ
    }

    TokenInfo[] public tokens;                        // 全トークン一覧
    mapping(address => address[]) public creatorTokens; // 作成者ごとのトークン一覧

    // イベント：ブロックチェーンに記録されるログ
    // フロントエンドはこのイベントを購読して「作成完了」を検知できる
    event TokenCreated(
        address indexed tokenAddress,
        string name,
        string symbol,
        uint256 totalSupply,
        address indexed creator
    );

    function createToken(
        string memory name,
        string memory symbol,
        uint256 initialSupply,
        uint8 decimals_
    ) external returns (address) {

        // 新しい LearningToken コントラクトをデプロイ
        LearningToken token = new LearningToken(name, symbol, initialSupply, decimals_);
        // ↑ コントラクト内から別のコントラクトをデプロイできる

        // デプロイ直後はこのFactory がオーナー
        // → msg.sender（ユーザー）にオーナーを移転
        token.transferOwnership(msg.sender);

        // 初期発行分も、コンストラクターの msg.sender = この Factory に入っている
        // → 作成者へ送る（送らないと Factory に残り、誰も動かせなくなる）
        require(token.transfer(msg.sender, token.balanceOf(address(this))), "initial supply transfer failed");

        // トークン情報を保存（totalSupply は decimals を掛けた内部単位）
        tokens.push(TokenInfo({...}));
        creatorTokens[msg.sender].push(address(token));

        // イベントを発火（ブロックチェーンのログに刻まれる）
        emit TokenCreated(address(token), name, symbol, ...);

        return address(token);  // 作成されたコントラクトのアドレスを返す
    }
}
```

**デプロイの流れ:**

```
ユーザーが TokenFactory.createToken() を呼ぶ
  │
  ↓ EVM（Ethereum Virtual Machine）が実行
  LearningToken の new（コンストラクター実行）
  │   → アドレス決定: keccak256(factory.address + nonce)
  │   → ストレージ初期化
  │   → _mint() でトークン発行（受け取るのは Factory）
  │
  ↓
  transferOwnership(msg.sender)
  │   → オーナーがFactoryからユーザーに移転
  │
  ↓
  transfer(msg.sender, Factory の残高)
  │   → 初期発行分がFactoryからユーザーに移る
  │
  ↓
  emit TokenCreated イベント
  │   → トランザクションレシートのlogsに記録
  │   → wagmi の useWaitForTransactionReceipt が検知
  │
  ↓
  新しいコントラクトアドレスを返す
```

---

## 3. バックエンドのロジック

**ファイル:** [`backend/main.py`](../backend/main.py)

### WebSocket によるリアルタイム通知

```python
class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []   # 接続中のブラウザ一覧

    async def connect(self, ws: WebSocket):
        await ws.accept()                   # WebSocket接続を受け入れ
        self.active.append(ws)              # リストに追加

    async def broadcast(self, msg: dict):
        # 全接続中ブラウザにメッセージ送信
        for ws in self.active:
            await ws.send_json(msg)
```

### ブロックポーリング（新ブロック検知）

```python
async def poll_blocks():
    global last_block_num, w3
    while True:                                       # 永遠にループ
        if not await node_connected():                # Hardhat が未起動なら、2秒後にまた確認
            await asyncio.sleep(2)
            continue
        current = w3.eth.block_number                 # 現在のブロック番号を取得
        if current > last_block_num:                  # 新しいブロックがあれば
            for num in range(last_block_num + 1, current + 1):
                blk = w3.eth.get_block(num)           # ブロックデータを取得
                await manager.broadcast({
                    "type": "new_block",
                    "data": {
                        "number": blk.number,
                        "hash": w3.to_hex(blk.hash),   # bytes → "0x..." の16進数文字列
                        "parentHash": w3.to_hex(blk.parentHash),
                        "timestamp": blk.timestamp,
                        "txCount": len(blk.transactions),
                        "gasUsed": blk.gasUsed,
                    }
                })                                    # 全ブラウザに通知
            last_block_num = current
        await asyncio.sleep(2)                        # 2秒待つ
```

**なぜポーリング（定期確認）なのか？**

Hardhat はブロック生成を push で通知する仕組みを持っていない。  
そのため2秒ごとに `eth.block_number` を確認して新ブロックを検知する。  
ポーリングは Hardhat の起動前でも始めるので、後から Hardhat を起動しても検知できる（上のコードは要点だけの抜粋）。
FastAPI の `asyncio` を使うことで、この待機中も他のリクエストを処理できる（ノンブロッキング）。

---

## 4. フロントエンドの主要ロジック

### Web3Provider のセットアップ

**ファイル:** [`frontend/src/providers/Web3Provider.tsx`](../frontend/src/providers/Web3Provider.tsx)

```typescript
const config = getDefaultConfig({
  appName: 'ChainLab',
  projectId: 'chainlab-demo',    // WalletConnect のプロジェクトID
  chains: [hardhat, sepolia],    // サポートするネットワーク
  ssr: true,                     // Next.js のサーバーサイドレンダリング対応
});

// 3層のProvider で全体をラップする
// wagmi: コントラクト・ウォレット操作
// react-query: 非同期データのキャッシュ
// rainbowkit: MetaMask接続UIの提供
return (
  <WagmiProvider config={config}>
    <QueryClientProvider client={queryClient}>
      <RainbowKitProvider theme={darkTheme(...)}>
        {children}
      </RainbowKitProvider>
    </QueryClientProvider>
  </WagmiProvider>
);
```

---

### BlockVisualizer の WebSocket 接続

**ファイル:** [`frontend/src/components/BlockVisualizer.tsx`](../frontend/src/components/BlockVisualizer.tsx)

```typescript
useEffect(() => {
  // 0. 最初のモックブロックを作る（乱数を使うので、サーバーではなくブラウザ側で作る）
  setBlocks(prev => prev.length ? prev : mockChain(6));

  // 1. WebSocket接続を試みる（バックエンドが動いていれば成功）
  try {
    const ws = new WebSocket('ws://localhost:8000/ws');
    ws.onopen = () => setConnected(true);
    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data);
      if (msg.type === 'new_block') {
        // 新ブロックをリストの先頭に追加、最大10件を維持（モックは取り除く）
        setBlocks(prev => [msg.data, ...prev.filter(b => !b.isMock).slice(0, 9)]);
      }
    };
  } catch {
    /* バックエンドが動いていない場合は無視 */
  }

  // 2. モックモード：5秒ごとに偽ブロックを追加（バックエンド不要）
  const mockInterval = setInterval(() => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      setBlocks(prev => {
        // parentHash には前ブロックの hash を入れる
        const next = mockBlock((prev[0]?.number ?? 0) + 1, prev[0]?.hash ?? randHex());
        return [next, ...prev.slice(0, 9)];
      });
    }
  }, 5000);

  return () => {
    wsRef.current?.close();      // コンポーネントが消える時にWebSocketを閉じる
    clearInterval(mockInterval); // タイマーも停止
  };
}, []);
```

**アニメーションの仕組み（Framer Motion）:**

```typescript
<AnimatePresence initial={false} mode="popLayout">
  {blocks.map((blk) => (
    <motion.div
      key={blk.hash}              // ← keyが変わると新要素として扱われる
      initial={{ opacity: 0, x: -50, scale: 0.85 }}  // 開始状態
      animate={{ opacity: 1, x: 0, scale: 1 }}        // 終了状態（アニメーション先）
      exit={{ opacity: 0, scale: 0.8 }}               // 削除時のアニメーション
      transition={{ duration: 0.35, ease: 'easeOut' }}
    >
      ...
    </motion.div>
  ))}
</AnimatePresence>
```

---

## 5. SHA-256マイニングのコード解説

**ファイル:** [`frontend/src/components/MiningSimulator.tsx`](../frontend/src/components/MiningSimulator.tsx)

### Web Crypto API を使った本物のSHA-256

```typescript
// ブラウザ内蔵の暗号API（外部ライブラリ不要）
async function sha256(data: string): Promise<string> {
  const buf = new TextEncoder().encode(data);  // 文字列 → Uint8Array（バイト列）
  const digest = await crypto.subtle.digest('SHA-256', buf);  // SHA-256計算
  // HashBuffer → バイト配列 → 16進数文字列
  return Array.from(new Uint8Array(digest))
    .map(b => b.toString(16).padStart(2, '0'))
    .join('');
}
```

### マイニングループの解説

```typescript
async function mine(blockData: string, difficulty: number, ...) {
  const target = '0'.repeat(difficulty);  // 例：difficulty=3 → target="000"
  let nonce = 0;

  while (true) {
    // ブロックヘッダーデータ + nonce を結合してハッシュ計算
    const hash = await sha256(`${blockData}:${nonce}`);

    if (hash.startsWith(target)) {
      // ハッシュが target（先頭n個のゼロ）で始まれば「ブロック発見！」
      return { nonce, hash };
    }

    nonce++;  // 違えば nonce を1増やして再挑戦
    //           nonce は最大 2^32 = 43億通り
  }
}
```

実際のコードには上限がある。平均試行回数（16^難易度）の 8 倍まで試して見つからなければ、打ち切ったことを画面に表示する（その確率は約 0.03%）。

### 難易度と計算量の関係

```
difficulty=1: ハッシュの先頭が "0" から始まる確率 = 1/16
              平均試行回数 = 16^1 = 16回

difficulty=2: ハッシュの先頭が "00" から始まる確率 = 1/256
              平均試行回数 = 16^2 = 256回

difficulty=3: ハッシュの先頭が "000" から始まる確率 = 1/4096
              平均試行回数 = 16^3 = 4,096回

本番Bitcoin（2024年ごろ）:
              ハッシュ（16進64桁）の先頭 約20桁 がゼロになる必要がある
              平均試行回数 ≈ 数 × 10^23 回（≒ 16^20）
              世界中のマシンが協力して平均10分で1回発見
```

---

## 6. UTXOモデルのコード解説

**ファイル:** [`frontend/src/components/UTXOVisualizer.tsx`](../frontend/src/components/UTXOVisualizer.tsx)

### UTXO の構造

```typescript
interface UTXO {
  id: string;      // このUTXOを一意に識別するID
  amount: number;  // BTCの量（ここではsatoshi単位ではなくBTC単位で表示）
  color: string;   // 視覚的な色（どのウォレット由来か分かりやすくするため）
}

interface WalletData {
  name: string;
  utxos: UTXO[];   // このウォレットが所有するUTXOのリスト
}
```

### コインセレクション（送金時のUTXO選択）

```typescript
const send = () => {
  const amount = parseFloat(sendAmount);

  // UTXOを金額の小さい順に並べる（Smallest-First戦略）
  const sorted = [...fromWallet.utxos].sort((a, b) => a.amount - b.amount);

  // 送金額に達するまでUTXOを積み上げる
  const selected: UTXO[] = [];
  let total = 0;
  for (const u of sorted) {
    selected.push(u);
    total += u.amount;
    if (total >= amount) break;  // 送金額を超えたら選択完了
  }

  const change = total - amount;  // おつり

  // 状態更新
  setWallets(prev => prev.map((w, i) => {
    if (i === fromIdx) {
      // 送信者: 選択したUTXOを消費し、おつりのUTXOを追加
      const remaining = w.utxos.filter(u => !selected.find(s => s.id === u.id));
      if (change > 0) remaining.push(mkUtxo(change, 3));
      return { ...w, utxos: remaining };
    }
    if (i === toIdx) {
      // 受信者: 受け取り額の新UTXOを追加
      return { ...w, utxos: [...w.utxos, mkUtxo(amount, toIdx + 1)] };
    }
    return w;
  }));
};
```

**ポイント:**
- `selected` に選ばれたUTXOはそのまま消える（消費される）
- 残った金額は「おつり」として新しいUTXOになる
- 元のUTXOは分割されない（常に全額消費）

---

## 7. wagmiでのコントラクト操作

**ファイル:** [`frontend/src/components/TokenFactory.tsx`](../frontend/src/components/TokenFactory.tsx)

### コントラクトへの書き込み（トランザクション送信）

```typescript
// useWriteContract: コントラクトの write 関数を呼び出すhook
const { writeContract, data: txHash, isPending, error } = useWriteContract();

// useWaitForTransactionReceipt: txHashが確定するまで待つhook
const { isLoading: isConfirming, isSuccess } = useWaitForTransactionReceipt({ hash: txHash });

const deploy = () => {
  if (!form.name || !form.symbol || invalidSupply) return;  // 発行枚数は「正の整数」か検証済み
  writeContract({
    address: FACTORY_ADDRESS,        // 呼び出し先のコントラクトアドレス
    abi: FACTORY_ABI,               // コントラクトのインターフェース定義
    functionName: 'createToken',    // 呼び出す関数名
    args: [                          // 関数の引数
      form.name,                     // string: トークン名
      form.symbol,                   // string: シンボル
      BigInt(form.supply),           // uint256: 発行枚数（BigIntに変換必須）
      Number(form.decimals),         // uint8: 小数桁数
    ],
  });
  // MetaMaskのポップアップが開く → ユーザーが承認 → txHashが返ってくる
};
```

### 状態遷移の流れ

```
ボタン押下
  │
  ├─ isPending = true    ← MetaMask 承認待ち
  │
  ↓ ユーザーが承認
  ├─ isPending = false
  ├─ isConfirming = true ← ブロックに含まれるまで待機
  ├─ txHash が返ってくる
  │
  ↓ ブロックがマイニングされる（最大5秒）
  ├─ isConfirming = false
  └─ isSuccess = true   ← 「デプロイ成功！」表示
```

### ABI（Application Binary Interface）の構造

```typescript
export const FACTORY_ABI = [
  {
    name: 'createToken',           // 関数名
    type: 'function',
    stateMutability: 'nonpayable', // ETHを受け取らない（payableでない）
    inputs: [                       // 引数の型定義
      { name: 'name',          type: 'string'  },
      { name: 'symbol',        type: 'string'  },
      { name: 'initialSupply', type: 'uint256' },
      { name: 'decimals_',     type: 'uint8'   },
    ],
    outputs: [{ type: 'address' }], // 返り値（作成されたコントラクトのアドレス）
  },
  // ...イベント定義も含む
] as const;
```

**ABIとは？**

コントラクトの「取扱説明書」。フロントエンドはABIを参照することで：
- どんな関数があるか
- 引数の型は何か
- どうエンコードすれば EVM に伝わるか

を理解できる。`deploy.js` がデプロイ時に `frontend/src/contracts/deployments.json` に保存する。

---

## まとめ：全体のデータの流れ（再掲）

```
【ERC-20デプロイの全フロー】

ユーザー入力
  ↓ (React state)
TokenFactory.tsx の deploy()
  ↓ (wagmi writeContract)
MetaMask ポップアップ（署名）
  ↓ (署名済みTX)
Hardhat ノード（JSON-RPC）
  ↓ (EVM実行)
TokenFactory.createToken() → new LearningToken() → transferOwnership() → transfer()
  ↓ (ブロックに含まれる)
useWaitForTransactionReceipt が isSuccess=true
  ↓ (React state更新)
「デプロイ成功！」カード表示 + Framer Motionアニメーション

【ブロック可視化の全フロー】

Hardhat 自動マイニング（5秒間隔）
  ↓ (新ブロック生成)
FastAPI poll_blocks()（2秒ポーリング）
  ↓ (WebSocket broadcast)
BlockVisualizer ws.onmessage
  ↓ (React state: setBlocks)
Framer Motion AnimatePresence
  ↓ (スライドインアニメーション)
ブラウザにブロックカード表示
```
