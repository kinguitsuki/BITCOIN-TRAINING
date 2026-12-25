🌐 **English** | [日本語](../05_ETHEREUM_CHAIN_SETUP.md)

# Ethereum Chain Setup Guide

Steps for standing up an Ethereum chain (a network that produces blocks and processes transactions) on your own PC
and deploying a contract to it. There are two ways.

| Method | Suited for | Real client? | Verification in this guide |
|---|---|---|---|
| **A. geth dev chain (Docker)** | Seeing how a real Ethereum client behaves; calling RPC directly | Yes (Go Ethereum) | **Verified on real hardware** (2026-12-25, geth 1.17.12) |
| **B. Hardhat node** | Contract development and testing (fast, easy to debug) | No (a simulator made by Hardhat) | Steps follow the official documentation. **On this PC a native module was blocked, so startup is unverified** (compilation was verified) |

Both are "your own private chain". They have nothing to do with mainnet (real ETH), and no money moves.

```mermaid
flowchart LR
    subgraph PC[Your PC]
      D[Docker: geth --dev<br/>chain ID 1337] -- JSON-RPC :8545 --> S[scripts/ ethers.js]
      H[Hardhat node<br/>chain ID 31337] -- JSON-RPC :8545 --> F[frontend / MetaMask]
    end
```

## A. geth dev chain (Docker)

### Prerequisites
- Docker Desktop is running (`docker version` works)
- Node.js 18 or later (for the deployment-verification script)

### Steps

```bash
# 1. Start the chain (the first time takes a few minutes to pull the image)
docker compose -f docker/ethereum/docker-compose.yml up -d

# 2. Check that it is running (success if the chain ID comes back as 0x539 = 1337)
curl -s -X POST -H "Content-Type: application/json" \
  --data '{"jsonrpc":"2.0","method":"eth_chainId","params":[],"id":1}' http://127.0.0.1:8545

# 3. Look at the funded dev account and its balance
docker compose -f docker/ethereum/docker-compose.yml exec geth geth attach --exec "eth.accounts[0]" http://127.0.0.1:8545
docker compose -f docker/ethereum/docker-compose.yml exec geth geth attach --exec "eth.getBalance(eth.accounts[0])" http://127.0.0.1:8545

# 4. Try sending 1 ETH (a block is created only when a transaction arrives)
docker compose -f docker/ethereum/docker-compose.yml exec geth geth attach \
  --exec 'eth.sendTransaction({from: eth.accounts[0], to: "0x000000000000000000000000000000000000dEaD", value: "0xde0b6b3a7640000"})' http://127.0.0.1:8545
docker compose -f docker/ethereum/docker-compose.yml exec geth geth attach --exec "eth.blockNumber" http://127.0.0.1:8545     # becomes 1

# 5. Deploy the contract and verify it
cd blockchain && npm install && npx hardhat compile && cd ..
node scripts/verify_factory_on_geth.js
```

### Results verified on real hardware (2026-12-25)

| Item checked | Result |
|---|---|
| Client | `Geth/v1.17.12-stable` (`web3_clientVersion`) |
| Chain ID | `0x539` (1337) |
| 1 ETH transfer | Block number 0 → 1. The recipient's balance is `1000000000000000000` wei. The receipt's status is `0x1` (success) |
| Deploying `TokenFactory` and `createToken` | Succeeded. The creator receives 500 tokens and also becomes the owner (after fixing the bug described below) |

### Pitfalls (ones actually hit)

1. **Contract deployment fails with `out of gas` / `execution reverted`.**
   The latest geth's dev mode runs under the rules of the latest fork (in this version, Amsterdam is enabled from the start).
   In this fork the gas for creating a contract is greatly increased; deploying a single `LearningToken` took about 4.69 million gas.
   With the default block gas limit (about 11.5 million), `TokenFactory` (which also creates a token inside) does not fit,
   so the limit is raised with `--dev.gaslimit=30000000` and a sufficient `gasLimit` is also specified on the transactions (`docker-compose.yml`, `verify_factory_on_geth.js`).
   These differ from mainnet's values, so do not use the gas figures as-is for production estimates.
2. **`eth_estimateGas` returns "contract creation code storage out of gas".**
   Same cause as above. The estimation itself hits the limit.
3. **Do not expose the port externally.** It is bound only to `127.0.0.1:8545`. If you expose it on `0.0.0.0`, anyone on the LAN can use the unlocked accounts.

### Stopping and resetting

```bash
docker compose -f docker/ethereum/docker-compose.yml down        # Stop (the chain's contents remain)
docker compose -f docker/ethereum/docker-compose.yml down -v     # Stop + also delete the chain's contents
```

## B. Hardhat node

```bash
cd blockchain
npm install
npx hardhat node                  # Chain ID 31337, 20 test accounts (10,000 ETH each)
# In another terminal
npm run deploy:local              # Deploy TokenFactory etc. → saved to frontend/src/contracts/deployments.json
npm test                          # Run test/LearningToken.test.js
```

- The test private keys are the defaults that Hardhat publishes. **Never use them on an account that holds real assets.**
- The tests run by `npm test` include a regression test that guards against the `TokenFactory` bug (below).
  On this PC, starting Hardhat's built-in network was blocked and the tests could not be run, so **the tests were not run locally** (they run and pass on GitHub Actions, Node 22).
  The same bug was confirmed, and the fix verified, on the geth chain in A.

## Bug found while writing the guide (fixed)

In `TokenFactory.createToken`, when a `LearningToken` was created, its constructor handed the minted supply to **msg.sender (= the Factory itself)**.
Ownership was transferred to the creator, but the tokens themselves stayed in the Factory, so **the creator's balance stayed at 0 and nobody could move them**.

| | Creator's balance | Factory's balance |
|---|---|---|
| Before the fix (geth, real hardware) | 0 | 500 |
| After the fix (geth, real hardware) | 500 | 0 |

The fix: after transferring ownership, `transfer` the minted supply held by the Factory to the creator (`blockchain/contracts/TokenFactory.sol`).

## Next steps (not yet done)

- A private multi-node network (a bootnode + 2 or more nodes, checking synchronization)
- Deploying to a testnet (Sepolia) (there is a configuration slot in `hardhat.config.js`; an RPC URL and a key are required)
