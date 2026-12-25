🌐 **English** | [日本語](../02_BEGINNER_GUIDE.md)

# 🔰 A Complete Guide for Absolute Beginners

> **Purpose of this document**  
> To help someone at the "what even is a blockchain?" level understand what is going on in this learning site.

---

## Chapter 1: What Is a Blockchain, Anyway?

### In one sentence

> **"A ledger shared by everyone that cannot be tampered with"**

### How it differs from an ordinary database

```
[Ordinary database (a bank, etc.)]
  You ──send→── The bank's server (just one) ──→ Recipient
                      ↑
               The bank controls it
               If the bank lies, it's over

[Blockchain]
  You ──send→── Node 1 ──→ Node 2 ──→ Node 3
                 ↓          ↓          ↓
                All hold exactly the same data
                Tamper with one and the others are still correct
                There is no administrator
```

### What is a "block"?

A package that bundles together the transaction data for a certain period is a "block". They are linked together like a chain, hence "blockchain".

```
[Block #1]──→[Block #2]──→[Block #3]──→[Block #4] (latest)
  TX: A→B       TX: C→D       TX: E→F       TX: G→H
  Hash: 0000    Hash: 1a2b    Hash: 3c4d    Hash: 5e6f
  Parent: genesis Parent:0000 Parent:1a2b   Parent:3c4d
```

`Parent Hash` = the hash of the previous block. Because of this, rewriting the past gets exposed everywhere.

---

### Why can't it be tampered with? (3 reasons)

There is not just one reason a blockchain is said to be "tamper-proof"; **three layers of defense** stack on top of each other.

---

#### Reason ①: The avalanche effect of hashes (change one character and everything changes)

With a hash function, even a tiny change to the input produces a completely different output.

```
SHA-256("Alice→Bob: 5BTC") = "0000a1b2c3d4..."
SHA-256("Alice→Bob: 6BTC") = "f9e8d7c6b5a4..."  ← one character differs, and the value is completely different
```

If you rewrite a block's data → that block's hash changes.  
If the hash changes → it no longer matches the next block's `parentHash`.  
If it no longer matches → that block has to be rewritten too.  
If you rewrite it → then the block after that…

```
[Before tampering]
[Block #1]──────────[Block #2]──────────[Block #3]
Hash: 0000a1b2      Hash: 0000c3d4      Hash: 0000e5f6
                    Parent: 0000a1b2    Parent: 0000c3d4
                         ↑ match ✓           ↑ match ✓

[If you try to tamper with Block #1's data]
[Block #1 (altered)]──×──[Block #2]────────[Block #3]
Hash: 9999xxxx      Hash: 0000c3d4      Hash: 0000e5f6
   ↑ changed!       Parent: 0000a1b2    Parent: 0000c3d4
                         ↑ mismatch ✗
                         → Block #2 must be rewritten too
                                          ↑ mismatch again ✗
                                          → Block #3 must be rewritten too
                                          → and everything after that…
```

**In other words: to tamper with a single block in the past, you have to recompute every block after it.**

---

#### Reason ②: The cost of Proof of Work (recomputing is practically impossible)

To create a single block, you have to find a `Nonce` that yields a valid hash (mining).  
This takes an enormous amount of computation; in the real Bitcoin network it requires **an average of 10 minutes and tens of quadrillions of attempts**.

```
[What an honest miner does]
  Stacks a new block on top of the latest block
  → One block gets added every 10 minutes

[If an attacker tries to tamper with the past]
  Wants to rewrite Block #100
  → Re-mine Block #100 (10 minutes)
  → Re-mine Block #101 too (10 minutes)
  → Re-mine Block #102 too (10 minutes)
  → …all the way up to the current Block #1000 (900 blocks = about 6 days)

  Meanwhile, the honest miners keep stacking new blocks
  → The attacker can never catch up
```

**In other words: to tamper with it, you would need to exceed the combined computing power of all the miners in the world.**

The computing power (hash rate) of the entire current Bitcoin network is  
**millions of times** that of the world's fastest supercomputer, or more.

---

#### Reason ③: Majority rule in a distributed network (rewriting one machine is meaningless)

A blockchain is held, as identical data, by **tens of thousands of nodes (computers)** around the world.

```
[Attempting to tamper]

  Honest node #1:  [#1]→[#2]→[#3]→[#4]  ← correct chain
  Honest node #2:  [#1]→[#2]→[#3]→[#4]  ← correct chain
  Honest node #3:  [#1]→[#2]→[#3]→[#4]  ← correct chain
  Attacker's node: [#1 (altered)]→[#2]→[#3]  ← tampered chain (shorter)

  The network's rule: "The longest chain is the correct one"
  → The attacker's chain is in the minority → it is rejected
```

**In other words: even if you rewrite one node, tens of thousands of other nodes reject it as "wrong".**

---

#### Summary: it is only "tamper-proof" when all three overlap

```
┌─────────────────────────────────────────────────────┐
│                                                     │
│  Reason ① Hash avalanche                            │
│    → Change one block and you must change all       │
│      the following ones                             │
│                         ×                           │
│  Reason ② PoW cost                                  │
│    → Recomputing everything takes world-class       │
│      computing power                                │
│                         ×                           │
│  Reason ③ Distributed network                       │
│    → Even if you could compute it, the majority     │
│      of nodes would reject it                       │
│                                                     │
│  Tampering succeeds only if you break all three     │
│  → Practically impossible                           │
│                                                     │
└─────────────────────────────────────────────────────┘
```

> **Note: about the 51% attack**  
> Strictly speaking, if a single party holds 51% or more of the network's  
> total computing power, it is theoretically possible to rewrite the chain (a "51% attack").  
> However, doing so on Bitcoin would require equipment worth several trillion yen,  
> so the fact that it is "not economically worthwhile" acts as the practical deterrent.

---

## Chapter 2: The Difference Between Ethereum and Bitcoin

| | Bitcoin | Ethereum |
|---|---|---|
| Year launched | 2009 | 2015 |
| Main use | Sending and receiving money | Running programs |
| Characteristics | Simple and robust | General-purpose (can do anything) |
| Currency | BTC | ETH |
| Programs | Not possible | Possible (smart contracts) |

### What is a smart contract?

> **A program that runs on a blockchain**

Once deployed (published), nobody can stop it or rewrite it.

```
[Ordinary service (e.g. before Uniswap)]
  User → Exchange's server → Trade executed
             ↑
         If the exchange shuts down, it's over

[Smart contract (Uniswap)]
  User → Code on the Ethereum chain → Executes automatically
             ↑
         The code persists. Nobody can stop it
```

---

## Chapter 3: What You Can Learn in This App

### ⟠ Ethereum

#### Feature 1: Block visualization

```
What is happening:
  Hardhat (a local Ethereum node) generates a block automatically every 5 seconds
  → The FastAPI backend detects the new block
  → It notifies the browser via WebSocket (real-time communication)
  → The block is added to the screen with an animation

What you can learn:
  ✓ Each block has a unique hash (a fingerprint)
  ✓ Each block records the hash of the previous block (the chain)
  ✓ The relationship between the number of transactions and gas used
```

#### Feature 2: ERC-20 token issuance

```
What is happening:
  Enter "coin name, symbol, and amount" in the form
  → MetaMask asks you to sign (approve)
  → A transaction is sent to the Ethereum network
  → The TokenFactory contract creates a new ERC-20 contract
  → All of the tokens are granted to your address

What you can learn:
  ✓ ERC-20 = the standard specification for tokens on Ethereum
  ✓ MetaMask = a wallet (manages your private keys)
  ✓ Gas fee = the transaction fee (free on a local chain)
  ✓ Contract address = the address of the deployed program
```

#### Feature 3: Hardhat accounts

```
What is happening:
  FastAPI queries the Hardhat node
  → Fetches the balances of the 20 test accounts
  → Displays them on screen

What you can learn:
  ✓ EOA (Externally Owned Account) = an account a human controls with a private key
  ✓ Wallet address = something like a bank account number
  ✓ Private key = the password for the account (never show it to anyone)
```

---

### ₿ Bitcoin

#### Feature 1: The UTXO model

```
[A bank's balance management]
  Alice's account: ¥50,000
  When she sends money → Alice: ¥40,000, Bob: ¥10,000

[Bitcoin's balance management (UTXO)]
  Alice's UTXOs: [3 BTC] [1.5 BTC]
  To send 2 BTC to Bob:
    → Spend both [3 BTC] and [1.5 BTC] (use them up completely)
    → Create a new UTXO of 2 BTC for Bob
    → Create a 2.5 BTC change UTXO for Alice
    (The original [3 BTC] and [1.5 BTC] no longer exist)

What you can learn:
  ✓ There is no concept of a "balance" in Bitcoin
  ✓ The set of UTXOs is "your bitcoin"
  ✓ Why Bitcoin is easy to trace (all UTXOs are public)
```

#### Feature 2: Mining simulator

```
What is happening:
  Compute SHA-256 of the block header data + a random Nonce
  → Check whether the hash value starts with "000..."
  → If not, increase the Nonce by 1 and recompute
  → Repeat relentlessly
  → When found: "Block found!"

Why do this computation?:
  Finding the right Nonce requires a huge amount of computation
  → Only blocks with proof of that computation (Proof of Work) are valid
  → To tamper with a block you must redo all the computation
  → That is why tampering is practically impossible

What you can learn:
  ✓ SHA-256 = a function that converts any data into a fixed 256-bit length
  ✓ PoW (Proof of Work) = a mechanism that makes computation the proof
  ✓ Difficulty = the number of leading zeros
  ✓ Nonce = the trial number the miner varies
```

#### Feature 3: Block structure

```
A Bitcoin block's 80-byte header:

Version       (4B): format number of this block
Previous Hash (32B): fingerprint of the previous block
Merkle Root   (32B): a digest of all the transaction data (tamper detection)
Timestamp     (4B): the time mining started
Bits          (4B): compact representation of the difficulty
Nonce         (4B): the answer the miner found

Total: 80 bytes

What you can learn:
  ✓ Why 80 bytes is enough (how a Merkle tree works)
  ✓ Why SPV (light nodes) can verify with only the headers
```

---

## Chapter 4: Glossary

| Term | Meaning |
|---|---|
| Wallet | A tool that manages private keys (e.g. MetaMask). Think of it as a "key ring" rather than a purse |
| Private key | A number used to "sign" when sending bitcoin/ETH. It must never be made public |
| Public key | What the receiving address is derived from; generated from the private key |
| Address | The "account number" of the destination. Fine to make public |
| TX (transaction) | A record of a transaction. The smallest unit recorded on the blockchain |
| Gas fee | The fee on Ethereum. Paid according to the amount of computation |
| GWei | A unit of gas price (1 ETH = 1,000,000,000 GWei) |
| Node | A computer that stores and verifies blockchain data |
| Miner | A person or machine that computes and produces blocks |
| Deploy | To publish a smart contract to the chain |
| ABI | The list of a contract's functions (needed by the frontend to call the contract) |
| Hardhat | A local Ethereum test environment (the same code as production runs on it) |
| Sepolia | An Ethereum testnet (you get a production-like experience with fake ETH) |
| UTXO | Unspent Transaction Output = a bitcoin "coin" |
| PoW | Proof of Work (a mechanism that makes computation the proof) = Bitcoin's consensus |
| PoS | Proof of Stake (a mechanism that uses assets as collateral) = Ethereum's consensus |
| ERC-20 | The token standard on Ethereum. A common interface with transfer/approve, etc. |
| faucet | A service that hands out fake ETH for testnets |

---

## Chapter 5: Frequently Asked Questions

**Q: Are the tokens created here real?**  
A: Hardhat is a local environment, so they are completely fake. It isn't even connected to the internet. If you deploy to the Sepolia testnet, the same code as production runs, but that is fake ETH too.

**Q: Is it OK to put real money in MetaMask?**  
A: While it is set to Hardhat Local (Chain ID: 31337), it never touches any real ETH. If you switch to Ethereum mainnet you can use real ETH, but never switch to it while learning.

**Q: Is the account I pasted the private key into safe?**  
A: The private key introduced in the guide (`0xac0974...`) is a test key published by Hardhat and is widely known on the internet. Never put real assets in this account.

**Q: Does the blockchain data disappear when I turn off the power?**  
A: Hardhat's local data is held in memory, so it disappears when you stop it. The next time you start it, it begins from the initial state (block 0). Data on Sepolia does not disappear.

**Q: It says gas will be charged but I can't pay it**  
A: Check that MetaMask is on the "Hardhat Local" network. The Hardhat accounts hold 10,000 ETH, so gas is not a problem.

**Q: What is Solidity?**  
A: A programming language for writing Ethereum smart contracts. In this project, those are the `.sol` files in `blockchain/contracts/`. Its syntax is similar to Python.
