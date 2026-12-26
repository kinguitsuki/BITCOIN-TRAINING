🌐 **English** | [日本語](README.md)

# ⛓ ChainLab — A Blockchain Learning Platform

A web app for learning Ethereum (ERC-20 / Hardhat) and Bitcoin (UTXO / mining) **visually and interactively**.

```
[Block visualization]  [ERC-20 token issuance]  [UTXO model experience]  [Mining experience]
      ↑                        ↑                        ↑                        ↑
  Animated,             Create your own coin     Interactive UTXO         Feel PoW with
  real-time updates     via MetaMask             operations               real SHA-256
```

---

## Building Bitcoin for real, implementing papers, standing up a chain

In addition to the learning app, this is the part where **the mechanisms themselves were implemented and verified**.

| Content | Location | Verification |
|---|---|---|
| ① Bitcoin from scratch (keys, signatures, UTXO, PoW, Merkle tree, difficulty adjustment, halving, reorg) | [`minibtc/`](minibtc/), [guide](docs/en/06_BITCOIN_FROM_SCRATCH.md) | pytest (known test vectors, attack scenarios) |
| ② Building an Ethereum chain and a setup guide (Docker + geth, Hardhat) | [guide](docs/en/05_ETHEREUM_CHAIN_SETUP.md), [`docker/ethereum/`](docker/ethereum/) | geth started in a container; transfer and deployment verified on real hardware |
| ③ Three paper implementations (whitepaper §11 attack probability, SPV, Selfish Mining) | [`papers/`](papers/), [guide](docs/en/07_PAPERS.md) | Matches the whitepaper's numerical table to the 6th decimal place / matches the analytic solution within ±0.01 |

**In pictures**: the path from creating a transaction to confirmation and reorg, on one page with the actual function names.
How the parameters behave (difficulty, maturity, confirmations, attacker share, and so on) was measured by running the code; the figures and tables are in the [Implementation Summary](docs/en/08_IMPLEMENTATION_SUMMARY.md).

![The flow of Bitcoin](docs/img/btc_flow.en.png)

| Difficulty and number of hashes | Confirmations and attack success |
|---|---|
| ![Difficulty and number of hashes](docs/img/param_pow.en.png) | ![Attack success probability](docs/img/param_nakamoto.en.png) |
| **Selfish Mining revenue** | **Maturity and time rules** |
| ![Selfish Mining](docs/img/param_selfish.en.png) | ![Maturity and time rules](docs/img/param_rules.en.png) |

```bash
python scripts/demo_minibtc.py     # Mine → send → reject a double spend → halving
pip install -r requirements-dev.txt
pytest tests                       # 121 tests (without fastapi, the 7 backend tests are skipped; matplotlib is only for regenerating figures)
python scripts/measure_params.py       # Re-measure how the parameters behave (standard library only)
python scripts/make_param_figures.py   # Turn the measurements into figures (needs matplotlib)
```

**A bug that was found (fixed)**: In `TokenFactory.createToken`, the initial supply of the issued token stayed in the Factory instead of going to the creator, and could not be moved. I reproduced it on geth and verified it after the fix ([details](docs/en/05_ETHEREUM_CHAIN_SETUP.md#bug-found-while-writing-the-guide-fixed)).

### Limitations and what is not verified

**Mini Bitcoin (`minibtc/`, `papers/`)**
- It is not compatible with the real network. P2P, the script language, a block size limit, binding signatures to the block (witness commitment), fee-based transaction replacement (RBF), and persistence are left out ([what was left out](docs/en/06_BITCOIN_FROM_SCRATCH.md#what-was-left-out-differences-from-the-real-thing)).
- Reward maturity (100 blocks) and the timestamp rules (median of the last 11 blocks, at most 2 hours ahead) are implemented.
- SPV verification (`spv_verify()`) checks the header links back to genesis, the difficulty, the PoW, and the inclusion of the transaction. It does not check the timestamp rules or choose the chain with the most work among several; that is up to the caller.

**Known frontend vulnerabilities (not resolved)**
- Next.js was upgraded to the 15 line (15.5.31, React 19). The critical advisories on the former 14.2.35 (including unauthenticated remote code execution) are resolved. On 2026-12-26, `npm audit` reported 31 findings including transitive dependencies (0 critical, 19 high, 12 moderate). Most remaining ones come from the wallet-connection stack (wagmi / RainbowKit / WalletConnect) as transitive dependencies; Next.js itself still has a moderate advisory. After the upgrade I only confirmed that `tsc --noEmit` and `next build` succeed; I did not operate the UI in a browser.
- The remaining findings depend on updates to the wallet-side dependencies. `npm run dev` and `npm start` listen only on `127.0.0.1`. Use this only for learning on your own PC, and do not expose it externally.

**Where things were tested**
- The Hardhat tests (`blockchain/test/`) have been run and seen to pass **only on GitHub Actions (Ubuntu, Node 22)**. They cannot run on the author's PC (Windows) because a native module is blocked.
- The frontend CI only type-checks and builds; there are no automated UI tests.

## Documentation

| Document | Audience | Contents |
|---|---|---|
| [⚡ Quick Start](docs/en/01_QUICKSTART.md) | **Everyone reads this first** | Steps to get it running in 5 minutes (from installation to launch) |
| [🔰 A Complete Guide for Absolute Beginners](docs/en/02_BEGINNER_GUIDE.md) | Blockchain beginners | Explanation of concepts, how to use the features, glossary, FAQ |
| [🏗 Architecture](docs/en/03_ARCHITECTURE.md) | Those who want to understand the structure | Overall system diagram, component descriptions, reasons for technology choices |
| [🧠 Logic and Code Walkthrough](docs/en/04_HOW_IT_WORKS.md) | Those who want to read the code | Per-feature code explanations, data flow, Solidity explanation |
| [⛓ Ethereum Chain Setup Guide](docs/en/05_ETHEREUM_CHAIN_SETUP.md) | Those who want to stand up a chain themselves | Steps for geth (Docker) and Hardhat, problems hit on real hardware |
| [₿ Building Bitcoin from Scratch](docs/en/06_BITCOIN_FROM_SCRATCH.md) | Those who want to understand the mechanisms through implementation | Structure of `minibtc/`, what was verified, differences from the real thing |
| [📄 Paper Implementations](docs/en/07_PAPERS.md) | Those who read papers | Reproduction results for whitepaper §11, SPV, and Selfish Mining |
| [📊 Implementation Summary](docs/en/08_IMPLEMENTATION_SUMMARY.md) | Those who want everything in one place | Module structure, parameter tables, measured results in figures and tables, design decisions, reproduction steps |

**→ Start with the [⚡ Quick Start](docs/en/01_QUICKSTART.md)**

---

## Feature Overview (at a glance)

| Page | Feature | What you need |
|---|---|---|
| Home | Live blockchain visualization | Nothing (runs on mocks) |
| Ethereum › Blocks | Real-time block monitoring | Hardhat running (optional) |
| Ethereum › ERC-20 | Create and deploy your own coin | MetaMask + Hardhat |
| Ethereum › Accounts | List of test account balances | Hardhat running (optional) |
| Bitcoin › UTXO | Experience sending BTC among 3 wallets | Nothing |
| Bitcoin › Mining | Experience SHA-256 PoW | Nothing |
| Bitcoin › Block structure | Dissect the 80-byte header | Nothing |

---

## Quick Launch (prerequisites: Node.js 22+ and Python 3.10–3.14 installed)

```bash
# ① Install the backend dependencies (first time only)
cd backend && pip install -r requirements.txt && cd ..

# ② One-click launch
python launcher.py
```

**MetaMask connection settings (first time only):**

```
Network name:    Hardhat Local
RPC URL:         http://127.0.0.1:8545
Chain ID:        31337
Currency symbol: ETH

Test private key (holds 10,000 ETH. This is the default test key that Hardhat publishes from the start. Never use it on an account that holds real assets):
0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80
```

---

## Directory Structure

```
BITCOIN-TRAINING/
├── docs/                    ← Documentation set (see the table above)
├── blockchain/              ← Hardhat + Solidity contracts
│   ├── contracts/
│   │   ├── LearningToken.sol   ERC-20 implementation
│   │   └── TokenFactory.sol    Token-creating factory
│   └── scripts/deploy.js
├── backend/                 ← FastAPI (Hardhat proxy + WebSocket)
├── frontend/                ← Next.js 15 (all of the UI)
│   └── src/
│       ├── components/      ← BlockVisualizer / TokenFactory / Mining / UTXO
│       ├── app/             ← Pages (/ / /ethereum / /bitcoin)
│       └── providers/       ← Web3Provider (wagmi + RainbowKit)
├── launcher.py              ← Launches all services with one click
└── README.md                ← This file (Japanese; the English version is README.en.md)
```

---

## Tech Stack

```
Frontend:  Next.js 15 + wagmi v2 + RainbowKit + Framer Motion
Backend:   FastAPI + web3.py + WebSocket
Chain:     Hardhat (local) / Sepolia (testnet)
Contracts: Solidity 0.8.24 + OpenZeppelin v5
```
