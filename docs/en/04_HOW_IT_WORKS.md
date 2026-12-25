🌐 **English** | [日本語](../04_HOW_IT_WORKS.md)

# 🧠 Logic and Code Walkthrough

> **Purpose of this document**  
> To explain carefully, feature by feature, "what this code is doing". Use it as a map before reading the code.

---

## Table of Contents

1. [Basic Blockchain Concepts and How They Map to the Code](#1-basic-blockchain-concepts-and-how-they-map-to-the-code)
2. [Smart Contracts (Solidity) Explained](#2-smart-contracts-solidity-explained)
3. [Backend Logic](#3-backend-logic)
4. [Main Frontend Logic](#4-main-frontend-logic)
5. [SHA-256 Mining Code Explained](#5-sha-256-mining-code-explained)
6. [UTXO Model Code Explained](#6-utxo-model-code-explained)
7. [Working with Contracts in wagmi](#7-working-with-contracts-in-wagmi)

---

## 1. Basic Blockchain Concepts and How They Map to the Code

### What is a hash function?

```
A one-way function: if the input changes even slightly → the output becomes a completely different value

Example:
  SHA-256("hello") = "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
  SHA-256("hello!") = "ce06092fb948d9ffac7d1a376e404b26b7575bcc11ee05a4615fef4fec3a308b"
                        ↑ one character differs, and the value is totally different

Properties:
  1. Same input → always the same output
  2. The input cannot be worked back from the output (one-wayness)
  3. A slight difference in input changes the output completely (avalanche effect)
```

### Why hashes prevent tampering

```
[Block #1]             [Block #2]                [Block #3]
data: "A→B 5BTC"      data: "C→D 3BTC"          data: "E→F 1BTC"
hash: 0000a1b2        hash: 0000c3d4              hash: 0000e5f6
parent: genesis       parent: 0000a1b2  ←linked   parent: 0000c3d4  ←linked

If you rewrite #1's data:
  data: "A→B 500BTC"  ← rewritten!
  hash: 9999xxxx      ← the hash changes!

Then it no longer matches #2's parentHash → the fraud is detected
Furthermore, the hashes of #2 and every block after it must all be recomputed → practically impossible
```

**Where this logic appears in the code:**

The Block interface in [`BlockVisualizer.tsx`](../../frontend/src/components/BlockVisualizer.tsx):

```typescript
interface Block {
  number: number;
  hash: string;       // This block's hash (its fingerprint)
  parentHash: string; // The previous block's hash ← this forms the chain
  timestamp: number;
  txCount: number;
  gasUsed: number;
}
```

Clicking a block displays its `hash` and `parentHash`.  
You can confirm that `hash of block #n` == `parentHash of block #(n+1)`.

---

## 2. Smart Contracts (Solidity) Explained

### Structure of LearningToken.sol

**File:** [`blockchain/contracts/LearningToken.sol`](../../blockchain/contracts/LearningToken.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;                    // Specifies the Solidity version

import "@openzeppelin/contracts/token/ERC20/ERC20.sol";        // Inherit the ERC-20 implementation
import "@openzeppelin/contracts/access/Ownable.sol";           // Inherit ownership management
import "@openzeppelin/contracts/token/ERC20/extensions/ERC20Burnable.sol"; // Burn feature

contract LearningToken is ERC20, ERC20Burnable, Ownable {
    // ← "is ERC20" = inherits all of ERC-20's features (transfer, balanceOf, approve...)

    uint8 private _customDecimals;   // Number of decimal places (the ETH standard is 18)

    constructor(
        string memory name_,         // Token name (e.g. "My Coin")
        string memory symbol_,       // Symbol (e.g. "MYC")
        uint256 initialSupply_,      // Initial supply (e.g. 1,000,000)
        uint8 decimals_              // Number of decimal places (e.g. 18)
    ) ERC20(name_, symbol_) Ownable(msg.sender) {
        // ↑ Constructor: runs exactly once, at deployment
        // msg.sender = the address that created this contract
        //   Deployed directly → your address
        //   Via TokenFactory  → the Factory's address (handed to the creator afterwards)

        _customDecimals = decimals_;

        _mint(msg.sender, initialSupply_ * 10 ** decimals_);
        // ↑ Mints initialSupply_ * 10^18 tokens to msg.sender
        //   The 18 decimal places bridge the gap between the "displayed amount" and the "internal integer"
        //   Same mechanism as 1 ETH = 1,000,000,000,000,000,000 Wei (18 digits)
    }

    // Only the owner can mint additional supply
    function mint(address to, uint256 amount) external onlyOwner {
        _mint(to, amount);  // The onlyOwner modifier blocks everyone except the owner
    }
}
```

**Inheritance structure (how ERC-20 works):**

```
LearningToken
  ├── ERC20 (OpenZeppelin)
  │     transfer(to, amount)      ← Send tokens
  │     balanceOf(address)        ← Check a balance
  │     approve(spender, amount)  ← Grant permission to send on your behalf
  │     allowance(owner, spender) ← Check the remaining allowance
  │     totalSupply()             ← Total supply
  │
  ├── ERC20Burnable
  │     burn(amount)              ← Burn your own tokens
  │     burnFrom(from, amount)    ← Burn tokens with permission
  │
  └── Ownable
        owner()                   ← Check the owner address
        transferOwnership(newOwner) ← Transfer ownership
        renounceOwnership()       ← Give up ownership
```

---

### Structure of TokenFactory.sol

**File:** [`blockchain/contracts/TokenFactory.sol`](../../blockchain/contracts/TokenFactory.sol)

```solidity
contract TokenFactory {

    // Struct that stores token information
    struct TokenInfo {
        address tokenAddress;  // Address of the deployed contract
        string name;
        string symbol;
        uint256 totalSupply;
        address creator;       // Creator's address
        uint256 createdAt;     // Block timestamp at creation
    }

    TokenInfo[] public tokens;                        // List of all tokens
    mapping(address => address[]) public creatorTokens; // List of tokens per creator

    // Event: a log recorded on the blockchain
    // The frontend can subscribe to this event to detect "creation complete"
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

        // Deploy a new LearningToken contract
        LearningToken token = new LearningToken(name, symbol, initialSupply, decimals_);
        // ↑ A contract can deploy another contract from within

        // Immediately after deployment, this Factory is the owner
        // → Transfer ownership to msg.sender (the user)
        token.transferOwnership(msg.sender);

        // The initial supply is also held by this Factory (= msg.sender in the constructor)
        // → Send it to the creator (otherwise it stays in the Factory and nobody can move it)
        require(token.transfer(msg.sender, token.balanceOf(address(this))), "initial supply transfer failed");

        // Store the token information (totalSupply is in internal units, multiplied by decimals)
        tokens.push(TokenInfo({...}));
        creatorTokens[msg.sender].push(address(token));

        // Emit the event (engraved in the blockchain's logs)
        emit TokenCreated(address(token), name, symbol, ...);

        return address(token);  // Return the address of the created contract
    }
}
```

**Deployment flow:**

```
The user calls TokenFactory.createToken()
  │
  ↓ Executed by the EVM (Ethereum Virtual Machine)
  LearningToken `new` (constructor runs)
  │   → Address determined: keccak256(factory.address + nonce)
  │   → Storage initialized
  │   → Tokens issued via _mint() (received by the Factory)
  │
  ↓
  transferOwnership(msg.sender)
  │   → Ownership moves from the Factory to the user
  │
  ↓
  transfer(msg.sender, the Factory's balance)
  │   → The initial supply moves from the Factory to the user
  │
  ↓
  emit TokenCreated event
  │   → Recorded in the transaction receipt's logs
  │   → Detected by wagmi's useWaitForTransactionReceipt
  │
  ↓
  Returns the new contract address
```

---

## 3. Backend Logic

**File:** [`backend/main.py`](../../backend/main.py)

### Real-time notifications via WebSocket

```python
class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []   # List of connected browsers

    async def connect(self, ws: WebSocket):
        await ws.accept()                   # Accept the WebSocket connection
        self.active.append(ws)              # Add to the list

    async def broadcast(self, msg: dict):
        # Send the message to all connected browsers
        for ws in self.active:
            await ws.send_json(msg)
```

### Block polling (detecting new blocks)

```python
async def poll_blocks():
    global last_block_num, w3
    while True:                                       # Loop forever
        if not await node_connected():                # If Hardhat is not running, check again in 2 seconds
            await asyncio.sleep(2)
            continue
        current = w3.eth.block_number                 # Get the current block number
        if current > last_block_num:                  # If there are new blocks
            for num in range(last_block_num + 1, current + 1):
                blk = w3.eth.get_block(num)           # Fetch the block data
                await manager.broadcast({
                    "type": "new_block",
                    "data": {
                        "number": blk.number,
                        "hash": w3.to_hex(blk.hash),   # bytes → "0x..." hex string
                        "parentHash": w3.to_hex(blk.parentHash),
                        "timestamp": blk.timestamp,
                        "txCount": len(blk.transactions),
                        "gasUsed": blk.gasUsed,
                    }
                })                                    # Notify all browsers
            last_block_num = current
        await asyncio.sleep(2)                        # Wait 2 seconds
```

**Why polling (periodic checking)?**

Hardhat has no mechanism for pushing block-creation notifications.  
So we check `eth.block_number` every 2 seconds to detect new blocks.  
Polling starts even before Hardhat is running, so new blocks are detected even if you start Hardhat later (the code above is an excerpt of the essentials).  
By using FastAPI's `asyncio`, other requests can still be handled during this wait (non-blocking).

---

## 4. Main Frontend Logic

### Setting up Web3Provider

**File:** [`frontend/src/providers/Web3Provider.tsx`](../../frontend/src/providers/Web3Provider.tsx)

```typescript
const config = getDefaultConfig({
  appName: 'ChainLab',
  projectId: 'chainlab-demo',    // WalletConnect project ID
  chains: [hardhat, sepolia],    // Supported networks
  ssr: true,                     // Support for Next.js server-side rendering
});

// Wrap the whole app in three layers of Provider
// wagmi: contract and wallet operations
// react-query: caching of async data
// rainbowkit: provides the MetaMask connection UI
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

### BlockVisualizer's WebSocket connection

**File:** [`frontend/src/components/BlockVisualizer.tsx`](../../frontend/src/components/BlockVisualizer.tsx)

```typescript
useEffect(() => {
  // 0. Create the initial mock blocks (they use random numbers, so this is done in the browser, not on the server)
  setBlocks(prev => prev.length ? prev : mockChain(6));

  // 1. Try to connect a WebSocket (succeeds if the backend is running)
  try {
    const ws = new WebSocket('ws://localhost:8000/ws');
    ws.onopen = () => setConnected(true);
    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data);
      if (msg.type === 'new_block') {
        // Add the new block to the head of the list, keeping at most 10 (mocks are removed)
        setBlocks(prev => [msg.data, ...prev.filter(b => !b.isMock).slice(0, 9)]);
      }
    };
  } catch {
    /* Ignore if the backend is not running */
  }

  // 2. Mock mode: add a fake block every 5 seconds (no backend needed)
  const mockInterval = setInterval(() => {
    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      setBlocks(prev => {
        // parentHash is set to the previous block's hash
        const next = mockBlock((prev[0]?.number ?? 0) + 1, prev[0]?.hash ?? randHex());
        return [next, ...prev.slice(0, 9)];
      });
    }
  }, 5000);

  return () => {
    wsRef.current?.close();      // Close the WebSocket when the component is removed
    clearInterval(mockInterval); // Stop the timer too
  };
}, []);
```

**How the animation works (Framer Motion):**

```typescript
<AnimatePresence initial={false} mode="popLayout">
  {blocks.map((blk) => (
    <motion.div
      key={blk.hash}              // ← when the key changes, it is treated as a new element
      initial={{ opacity: 0, x: -50, scale: 0.85 }}  // Starting state
      animate={{ opacity: 1, x: 0, scale: 1 }}        // End state (what it animates to)
      exit={{ opacity: 0, scale: 0.8 }}               // Animation on removal
      transition={{ duration: 0.35, ease: 'easeOut' }}
    >
      ...
    </motion.div>
  ))}
</AnimatePresence>
```

---

## 5. SHA-256 Mining Code Explained

**File:** [`frontend/src/components/MiningSimulator.tsx`](../../frontend/src/components/MiningSimulator.tsx)

### Real SHA-256 using the Web Crypto API

```typescript
// The browser's built-in crypto API (no external library needed)
async function sha256(data: string): Promise<string> {
  const buf = new TextEncoder().encode(data);  // string → Uint8Array (byte sequence)
  const digest = await crypto.subtle.digest('SHA-256', buf);  // Compute SHA-256
  // HashBuffer → byte array → hex string
  return Array.from(new Uint8Array(digest))
    .map(b => b.toString(16).padStart(2, '0'))
    .join('');
}
```

### The mining loop explained

```typescript
async function mine(blockData: string, difficulty: number, ...) {
  const target = '0'.repeat(difficulty);  // e.g. difficulty=3 → target="000"
  let nonce = 0;

  while (true) {
    // Concatenate the block header data + nonce and compute the hash
    const hash = await sha256(`${blockData}:${nonce}`);

    if (hash.startsWith(target)) {
      // If the hash starts with target (n leading zeros): "Block found!"
      return { nonce, hash };
    }

    nonce++;  // Otherwise, increase nonce by 1 and try again
    //           nonce has at most 2^32 = 4.3 billion possibilities
  }
}
```

The actual code has an upper limit. If nothing is found after 8 times the average number of attempts (16^difficulty), it stops and says so on the screen (the probability of this is about 0.03%).

### Relationship between difficulty and amount of computation

```
difficulty=1: Probability that the hash starts with "0" = 1/16
              Average number of attempts = 16^1 = 16

difficulty=2: Probability that the hash starts with "00" = 1/256
              Average number of attempts = 16^2 = 256

difficulty=3: Probability that the hash starts with "000" = 1/4096
              Average number of attempts = 16^3 = 4,096

Real Bitcoin (around 2024):
              About the first 20 digits of the hash (64 hex digits) must be zero
              Average number of attempts ≈ several × 10^23 (≒ 16^20)
              Machines around the world cooperate to find one on average every 10 minutes
```

---

## 6. UTXO Model Code Explained

**File:** [`frontend/src/components/UTXOVisualizer.tsx`](../../frontend/src/components/UTXOVisualizer.tsx)

### Structure of a UTXO

```typescript
interface UTXO {
  id: string;      // ID that uniquely identifies this UTXO
  amount: number;  // Amount of BTC (displayed here in BTC units, not satoshi units)
  color: string;   // Visual color (to make it easy to see which wallet it came from)
}

interface WalletData {
  name: string;
  utxos: UTXO[];   // List of UTXOs owned by this wallet
}
```

### Coin selection (choosing UTXOs when sending)

```typescript
const send = () => {
  const amount = parseFloat(sendAmount);

  // Sort UTXOs by amount, smallest first (Smallest-First strategy)
  const sorted = [...fromWallet.utxos].sort((a, b) => a.amount - b.amount);

  // Accumulate UTXOs until the send amount is reached
  const selected: UTXO[] = [];
  let total = 0;
  for (const u of sorted) {
    selected.push(u);
    total += u.amount;
    if (total >= amount) break;  // Selection is done once the send amount is exceeded
  }

  const change = total - amount;  // Change

  // Update state
  setWallets(prev => prev.map((w, i) => {
    if (i === fromIdx) {
      // Sender: consume the selected UTXOs and add a change UTXO
      const remaining = w.utxos.filter(u => !selected.find(s => s.id === u.id));
      if (change > 0) remaining.push(mkUtxo(change, 3));
      return { ...w, utxos: remaining };
    }
    if (i === toIdx) {
      // Recipient: add a new UTXO for the received amount
      return { ...w, utxos: [...w.utxos, mkUtxo(amount, toIdx + 1)] };
    }
    return w;
  }));
};
```

**Key points:**
- UTXOs chosen into `selected` simply disappear (they are consumed)
- The leftover amount becomes a new UTXO as "change"
- The original UTXOs are never split (always spent in full)

---

## 7. Working with Contracts in wagmi

**File:** [`frontend/src/components/TokenFactory.tsx`](../../frontend/src/components/TokenFactory.tsx)

### Writing to a contract (sending a transaction)

```typescript
// useWriteContract: a hook that calls a contract's write function
const { writeContract, data: txHash, isPending, error } = useWriteContract();

// useWaitForTransactionReceipt: a hook that waits until txHash is confirmed
const { isLoading: isConfirming, isSuccess } = useWaitForTransactionReceipt({ hash: txHash });

const deploy = () => {
  if (!form.name || !form.symbol || invalidSupply) return;  // The supply has been validated as a positive integer
  writeContract({
    address: FACTORY_ADDRESS,        // Address of the contract to call
    abi: FACTORY_ABI,               // The contract's interface definition
    functionName: 'createToken',    // Name of the function to call
    args: [                          // The function's arguments
      form.name,                     // string: token name
      form.symbol,                   // string: symbol
      BigInt(form.supply),           // uint256: supply (must be converted to BigInt)
      Number(form.decimals),         // uint8: number of decimal places
    ],
  });
  // The MetaMask popup opens → the user approves → txHash is returned
};
```

### State transitions

```
Button pressed
  │
  ├─ isPending = true    ← Waiting for MetaMask approval
  │
  ↓ The user approves
  ├─ isPending = false
  ├─ isConfirming = true ← Waiting until it is included in a block
  ├─ txHash is returned
  │
  ↓ The block is mined (up to 5 seconds)
  ├─ isConfirming = false
  └─ isSuccess = true   ← "Deployment succeeded!" is displayed
```

### Structure of the ABI (Application Binary Interface)

```typescript
export const FACTORY_ABI = [
  {
    name: 'createToken',           // Function name
    type: 'function',
    stateMutability: 'nonpayable', // Does not receive ETH (not payable)
    inputs: [                       // Type definitions of the arguments
      { name: 'name',          type: 'string'  },
      { name: 'symbol',        type: 'string'  },
      { name: 'initialSupply', type: 'uint256' },
      { name: 'decimals_',     type: 'uint8'   },
    ],
    outputs: [{ type: 'address' }], // Return value (the address of the created contract)
  },
  // ...also includes event definitions
] as const;
```

**What is an ABI?**

The contract's "instruction manual". By consulting the ABI, the frontend can understand:
- What functions exist
- What the argument types are
- How to encode them so the EVM understands

`deploy.js` saves it to `frontend/src/contracts/deployments.json` at deployment time.

---

## Summary: The Overall Data Flow (recap)

```
[Full flow of ERC-20 deployment]

User input
  ↓ (React state)
deploy() in TokenFactory.tsx
  ↓ (wagmi writeContract)
MetaMask popup (signing)
  ↓ (signed TX)
Hardhat node (JSON-RPC)
  ↓ (EVM execution)
TokenFactory.createToken() → new LearningToken() → transferOwnership() → transfer()
  ↓ (included in a block)
useWaitForTransactionReceipt becomes isSuccess=true
  ↓ (React state update)
"Deployment succeeded!" card shown + Framer Motion animation

[Full flow of block visualization]

Hardhat auto-mining (5-second interval)
  ↓ (new block generated)
FastAPI poll_blocks() (2-second polling)
  ↓ (WebSocket broadcast)
BlockVisualizer ws.onmessage
  ↓ (React state: setBlocks)
Framer Motion AnimatePresence
  ↓ (slide-in animation)
Block card shown in the browser
```
