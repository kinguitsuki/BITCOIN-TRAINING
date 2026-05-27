// Hardhat の 1回目デプロイ時の決定論的アドレス
// deploy.js 実行後は src/contracts/deployments.json が自動上書きされる
export const FACTORY_ADDRESS = '0x5FbDB2315678afecb367f032d93F642f64180aa3' as `0x${string}`;
export const SAMPLE_TOKEN_ADDRESS = '0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512' as `0x${string}`;

export const FACTORY_ABI = [
  {
    name: 'createToken',
    type: 'function',
    stateMutability: 'nonpayable',
    inputs: [
      { name: 'name',          type: 'string'  },
      { name: 'symbol',        type: 'string'  },
      { name: 'initialSupply', type: 'uint256' },
      { name: 'decimals_',     type: 'uint8'   },
    ],
    outputs: [{ type: 'address' }],
  },
  {
    name: 'getAllTokens',
    type: 'function',
    stateMutability: 'view',
    inputs: [],
    outputs: [
      {
        type: 'tuple[]',
        components: [
          { name: 'tokenAddress', type: 'address' },
          { name: 'name',         type: 'string'  },
          { name: 'symbol',       type: 'string'  },
          { name: 'totalSupply',  type: 'uint256' },
          { name: 'creator',      type: 'address' },
          { name: 'createdAt',    type: 'uint256' },
        ],
      },
    ],
  },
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
