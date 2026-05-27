/**
 * contracts.ts — コントラクトのアドレスと ABI を一元管理するファイル
 *
 * アドレスについて:
 *   Hardhat でデプロイするたびにアドレスは変わりうるが、
 *   「同じ deployer + nonce=0 から作られた最初のコントラクト」は
 *   常に同じアドレスになる（決定論的）。
 *
 *   `npm run deploy:local` を実行すると
 *   frontend/src/contracts/deployments.json が自動更新される。
 *   本番 or テストネット用はそちらのファイルを参照すること。
 *
 * ABI（Application Binary Interface）とは:
 *   Solidity コントラクトの「取扱説明書」。
 *   - どんな関数があるか
 *   - 引数と返り値の型は何か
 *   wagmi はこれを使って呼び出しデータを正しくエンコードする。
 */

// ── コントラクトアドレス ──────────────────────────────────────────────────────
// `0x${string}` 型: wagmi が要求する型（ただの string ではなく 0x始まりであることを型で保証）

// Hardhat の 1 回目デプロイで決定論的に生成されるアドレス
export const FACTORY_ADDRESS      = '0x5FbDB2315678afecb367f032d93F642f64180aa3' as `0x${string}`;
export const SAMPLE_TOKEN_ADDRESS = '0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512' as `0x${string}`;


// ── TokenFactory ABI ──────────────────────────────────────────────────────────
// Solidity の TokenFactory.sol に対応する関数・イベントの定義。
// `as const` をつけることで TypeScript が型を厳密に推論できるようになる
// （wagmi の型安全なフックに必要）。
export const FACTORY_ABI = [

  // ── 関数: createToken ───────────────────────────────────────────────────────
  // 新しい ERC-20 トークンをデプロイする主要機能。
  // useWriteContract フックからこの関数を呼び出す。
  {
    name:            'createToken',
    type:            'function',
    stateMutability: 'nonpayable',  // ETH を受け取らない（payable でない）
    inputs: [
      { name: 'name',          type: 'string'  },  // トークン名
      { name: 'symbol',        type: 'string'  },  // シンボル
      { name: 'initialSupply', type: 'uint256' },  // 発行枚数（BigInt で渡す）
      { name: 'decimals_',     type: 'uint8'   },  // 小数桁数（0〜18）
    ],
    outputs: [
      { type: 'address' },  // 作成されたコントラクトのアドレスを返す
    ],
  },

  // ── 関数: getAllTokens ──────────────────────────────────────────────────────
  // これまでに作成された全トークン情報を配列で返す。
  // view = 書き込まない読み取り専用関数 → ガス代なし・MetaMask 不要
  {
    name:            'getAllTokens',
    type:            'function',
    stateMutability: 'view',
    inputs:  [],
    outputs: [
      {
        type: 'tuple[]',  // 構造体の配列
        components: [
          { name: 'tokenAddress', type: 'address' },
          { name: 'name',         type: 'string'  },
          { name: 'symbol',       type: 'string'  },
          { name: 'totalSupply',  type: 'uint256' },
          { name: 'creator',      type: 'address' },
          { name: 'createdAt',    type: 'uint256' }, // Unix タイムスタンプ
        ],
      },
    ],
  },

  // ── イベント: TokenCreated ─────────────────────────────────────────────────
  // createToken が成功したとき、トランザクションのレシートにこのログが書き込まれる。
  // useWaitForTransactionReceipt がレシートを受け取り isSuccess=true になる。
  // indexed = true の引数はフィルタリング検索が可能（例: creator で絞り込み）
  {
    name: 'TokenCreated',
    type: 'event',
    inputs: [
      { name: 'tokenAddress', type: 'address', indexed: true  },
      { name: 'name',         type: 'string',  indexed: false },
      { name: 'symbol',       type: 'string',  indexed: false },
      { name: 'totalSupply',  type: 'uint256', indexed: false },
      { name: 'creator',      type: 'address', indexed: true  },
    ],
  },

] as const;
