🌐 **English** | [日本語](../03_ARCHITECTURE.md)

# 🏗 System Architecture

> **Purpose of this document**  
> To understand the overall structure of the system, the role of each component, and how data flows.

---

## The Big Picture (on one page)

```
┌─────────────────────────────────────────────────────────────────────┐
│                          User (browser)                             │
│                     http://localhost:3000                           │
│                                                                     │
│   ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐   │
│   │  Home page   │  │ Ethereum page │  │   Bitcoin page       │   │
│   │  (block      │  │(block visual- │  │ (UTXO / Mining /     │   │
│   │   animation) │  │ ization /     │  │  block structure)    │   │
│   │              │  │ ERC-20 issue) │  │                      │   │
│   └──────────────┘  └──────┬───────┘  └──────────────────────┘   │
│                             │                                       │
│        MetaMask (wallet) mediates signing and sending               │
└─────────────────────────────┼───────────────────────────────────────┘
                              │
         ┌────────────────────┼────────────────────┐
         │                    │                    │
         ▼                    ▼                    ▼
  ┌─────────────┐    ┌────────────────┐    ┌──────────────┐
  │   WebSocket  │    │   HTTP REST    │    │  wagmi/viem  │
  │   (real-time │    │   API calls    │    │  (direct     │
  │   new-block  │    │   (balances,   │    │   contract   │
  │   notices)   │    │   block list)  │    │   calls,     │
  │              │    │                │    │   ERC-20     │
  │              │    │                │    │   deploy)    │
  └──────┬──────┘    └───────┬────────┘    └──────┬───────┘
         │                   │                    │
         └────────────┬──────┘                    │
                      ▼                           │
           ┌──────────────────────┐               │
           │   FastAPI backend    │               │
           │   Python / port:8000 │               │
           │                      │               │
           │  ┌────────────────┐  │               │
           │  │  web3.py       │  │               │
           │  │  (talks to the │  │               │
           │  │   ETH node)    │  │               │
           │  └───────┬────────┘  │               │
           └──────────┼───────────┘               │
                      │                           │
                      └─────────────┬─────────────┘
                                    ▼
                    ┌───────────────────────────────┐
                    │    Hardhat local node          │
                    │    http://127.0.0.1:8545       │
                    │    Chain ID: 31337             │
                    │                               │
                    │  ┌─────────────────────────┐  │
                    │  │  Deployed contracts      │  │
                    │  │  TokenFactory            │  │
                    │  │  LearningToken (sample)  │  │
                    │  └─────────────────────────┘  │
                    │                               │
                    │  Test accounts #0–#19          │
                    │  10,000 ETH each               │
                    │  Auto-mines every 5 seconds    │
                    └───────────────────────────────┘
```

---

## Component Details

### 1. Frontend (`frontend/`)

| Attribute | Value |
|---|---|
| Framework | Next.js 15 (App Router) |
| Language | TypeScript |
| Port | 3000 |
| Role | Rendering the UI, accepting user actions, calling contracts |

**Main libraries and their roles:**

```
wagmi v2          → Ethereum wallet connection, contract reads/writes
viem              → Ethereum data types and encoding (used internally by wagmi)
RainbowKit        → Auto-generates the MetaMask connection UI
Framer Motion     → Block-added animations
TanStack Query    → API caching and async state management
lucide-react      → Icons
Tailwind CSS      → Styling (design via class names)
```

**Page structure:**

```
src/app/
├── page.tsx              → / (Home: overview + live blockchain)
├── ethereum/page.tsx     → /ethereum (tabs: Blocks / ERC-20 / Accounts)
└── bitcoin/page.tsx      → /bitcoin (tabs: UTXO / Mining / Structure)
```

---

### 2. Backend (`backend/`)

| Attribute | Value |
|---|---|
| Framework | FastAPI (Python) |
| Port | 8000 |
| Role | Proxy for the Hardhat node, WebSocket notifications |

**API endpoints:**

```
GET  /api/status       → Check the connection status to the Hardhat node
GET  /api/blocks       → Latest block list (?limit=10, 1–100)
GET  /api/accounts     → Hardhat test account list (with balances)

WS   /ws               → WebSocket endpoint (broadcasts new-block notifications)
```

**Why is a backend needed?**

You might wonder: why not hit Hardhat's `http://127.0.0.1:8545` directly from the frontend (the browser)? Because:

- **CORS restrictions**: it may be blocked by the browser's security policy
- **WebSocket conversion**: Hardhat provides block notifications via HTTP polling, but having the backend convert them to WebSocket improves responsiveness
- **Data shaping**: raw block data is formatted before being handed to the frontend

---

### 3. Blockchain layer (`blockchain/`)

| Attribute | Value |
|---|---|
| Framework | Hardhat |
| Network | localhost:8545 (Chain ID: 31337) |
| Auto-mining | 5-second interval |
| Role | Ethereum simulation environment |

**Deployed contracts:**

```
TokenFactory.sol
  └── createToken(name, symbol, supply, decimals)
        → Deploys a new LearningToken.sol
        → Transfers ownership to the caller (the frontend user)
        └── LearningToken.sol (ERC-20 compliant)
              → Inherits OpenZeppelin's ERC20
              → Only the owner can mint additional supply via mint()
              → Can be burned via burn()
```

**Deployment addresses (deterministic):**

```
Why Hardhat's first deployment address is always the same:
  Deployment address = Hash(deployer.address + nonce)
  deployer = always the same address (0xf39Fd6...)
  nonce    = starts from 0

→ 1st contract: 0x5FbDB2315678afecb367f032d93F642f64180aa3
→ 2nd contract: 0xe7f1725E7734CE288F8367e1Bb143E90bb3F0512
```

---

### 4. Launcher (`launcher.py`)

| Attribute | Value |
|---|---|
| Language | Python (standard library only) |
| Role | Starts all components with one click |

**Startup sequence:**

```
Run launcher.py
    │
    ├─ 1. Check node_modules in blockchain/ → npm install (if needed)
    │
    ├─ 2. Start hardhat node in the background via subprocess
    │      → Waits until the RPC on port 8545 responds
    │
    ├─ 3. If TokenFactory is not on the chain (eth_getCode is empty), run deploy.js
    │      → Saves ABIs and addresses to frontend/src/contracts/deployments.json
    │
    ├─ 4. Start FastAPI in the background via subprocess
    │      → Waits on port 8000
    │
    ├─ 5. Check node_modules in frontend/ → npm install (if needed)
    │
    ├─ 6. Start next dev in the background via subprocess
    │      → Waits on port 3000
    │
    ├─ 7. Open the browser automatically after 8 seconds
    │
    └─ 8. Monitoring loop until Ctrl+C (process liveness monitoring)
```

Each service's output is saved in `.launcher-logs/`. Every service listens only on `127.0.0.1` (your own PC) and is not exposed to the LAN.

---

## Data Flow Details

### Flow 1: Real-time block display

```
[Hardhat] Generates a block automatically every 5 seconds
    │
    ↓ New block detected (polling at 2-second intervals)
[FastAPI] poll_blocks() checks eth.block_number
    │
    ↓ Delivered to all connected clients via WebSocket.broadcast()
[Next.js] BlockVisualizer's WebSocket.onmessage receives it
    │
    ↓ Block added with an animation by Framer Motion
[Browser] A new block card slides in
```

### Flow 2: ERC-20 token deployment

```
[User] Fills in the form → presses the "Deploy" button
    │
    ↓ wagmi's writeContract() is called
[MetaMask] Popup appears → the user signs and approves
    │
    ↓ The signed transaction is sent to Hardhat
[Hardhat] Accepts the transaction → includes it in the next block → mines
    │
    ↓ TokenFactory.createToken() is executed
[EVM] A new LearningToken contract is created
    │
    ↓ useWaitForTransactionReceipt() detects the receipt
[Next.js] isSuccess=true → shows a "Deployment succeeded!" card
```

### Flow 3: Mining simulator

```
[User] Presses the "Start mining" button
    │
    ↓ Handled entirely in the browser (no backend needed)
[Browser] Runs sha256() in an async loop
    │  Block header string + nonce → compute SHA-256
    │  Check hash.startsWith("000...")
    │  Condition not met → nonce++ → recompute
    │
    ↓ Condition met (n leading zeros)
[Next.js] setState({ status: 'found' }) → shows the success animation
```

---

## Port List

| Service | Port | Protocol | URL |
|---|---|---|---|
| Next.js frontend | 3000 | HTTP | http://localhost:3000 |
| FastAPI backend | 8000 | HTTP / WebSocket | http://localhost:8000 |
| Hardhat local node | 8545 | HTTP (JSON-RPC) | http://127.0.0.1:8545 |

---

## Technology Choices

| Technology | Reason for choosing it |
|---|---|
| **Next.js 15** | The App Router cleanly separates server and client. Latest React features are available |
| **wagmi v2** | The industry-standard library for Ethereum wallet connection. TypeScript type-safe |
| **RainbowKit** | The MetaMask connection UI takes a few lines. WalletConnect support covers many wallets |
| **FastAPI** | Python-based, fast, async-capable, auto-generates API docs |
| **web3.py** | The Python library for working with Ethereum. The benefit of being able to use Python for learning |
| **Hardhat** | The de facto standard for local Ethereum. Rich debugging and fork features |
| **Framer Motion** | An animation library native to React. High-quality animation with little code |
| **OpenZeppelin** | The industry-standard library for smart contracts. Audited and safe |

---

## Environment Overview

```
Production-like (learning testnets)
  ├── Ethereum: Sepolia Testnet (Chain ID: 11155111)
  │   └── Fake ETH available from a faucet
  └── Bitcoin: Testnet3 (runs with the same PoW as production)

Local development (this project's default)
  ├── Ethereum: Hardhat Node (Chain ID: 31337)
  │   └── Auto-mining, plenty of test funds
  └── Bitcoin: regtest mode (using Bitcoin Core)
```

---

## File Structure Map

```
BITCOIN-TRAINING/
│
├── launcher.py                   ← Startup script
├── README.md                     ← Project overview
│
├── docs/                         ← This set of documents
│   ├── 01_QUICKSTART.md
│   ├── 02_BEGINNER_GUIDE.md
│   ├── 03_ARCHITECTURE.md        ← You are here
│   └── 04_HOW_IT_WORKS.md
│
├── blockchain/                   ← Smart contracts
│   ├── hardhat.config.js         ← Hardhat configuration
│   ├── package.json
│   ├── contracts/
│   │   ├── LearningToken.sol     ← ERC-20 implementation
│   │   └── TokenFactory.sol      ← Token-creating factory
│   └── scripts/
│       └── deploy.js             ← Deployment script
│
├── backend/                      ← API server
│   ├── main.py                   ← FastAPI + WebSocket
│   └── requirements.txt
│
└── frontend/                     ← Website
    ├── next.config.mjs
    ├── tailwind.config.ts
    └── src/
        ├── app/                  ← Pages (routing)
        │   ├── layout.tsx        ← Shared layout (NavBar)
        │   ├── page.tsx          ← Home
        │   ├── ethereum/         ← Ethereum pages
        │   └── bitcoin/          ← Bitcoin pages
        ├── components/           ← UI parts
        │   ├── NavBar.tsx
        │   ├── BlockVisualizer.tsx
        │   ├── TokenFactory.tsx
        │   ├── MiningSimulator.tsx
        │   ├── UTXOVisualizer.tsx
        │   ├── BlockStructure.tsx
        │   └── AccountBalances.tsx
        ├── providers/
        │   └── Web3Provider.tsx  ← wagmi + RainbowKit configuration
        └── config/
            └── contracts.ts      ← Contract addresses and ABIs
```
