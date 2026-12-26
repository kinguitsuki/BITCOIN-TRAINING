🌐 **English** | [日本語](../06_BITCOIN_FROM_SCRATCH.md)

# Building Bitcoin from Scratch (`minibtc/`)

I actually got Bitcoin's mechanisms running in Python using only the standard library (about 750 lines).
**This is for learning. It does not connect to the real network and is not compatible with real Bitcoin** (see "What Was Left Out" below).
The parameter list and measured figures are in the [Implementation Summary](08_IMPLEMENTATION_SUMMARY.md).

```mermaid
flowchart TB
    W[Wallet<br/>private key, signing] --> T[Tx<br/>inputs: UTXOs to spend + signatures<br/>outputs: amount + address]
    T --> M[mempool<br/>waiting area]
    M --> B[Block<br/>80-byte header + transactions + Merkle root]
    B -- search for a nonce --> P{PoW<br/>hash ≤ target?}
    P -- yes --> C[Chain<br/>validation, UTXO set, selecting the chain with the most work]
    C --> U[(UTXO set)]
    U --> T
```

## Files

| File | Contents |
|---|---|
| `minibtc/crypto.py` | The elliptic curve secp256k1, ECDSA (signature k per RFC 6979), addresses (SHA-256 → RIPEMD-160 → Base58Check, both encoding and checking) |
| `minibtc/tx.py` | Transactions (UTXO model). Signing is done over the hash of the whole transaction excluding the signature fields |
| `minibtc/block.py` | Block header, PoW, the compact difficulty representation (bits), Merkle tree and inclusion proofs |
| `minibtc/chain.py` | Validation rules, UTXO set, mempool, reward halving, difficulty adjustment, fork choice (reorg), mining |
| `minibtc/wallet.py` | Keys and addresses |

## Running it

```bash
python scripts/demo_minibtc.py     # Mine → send → reject a double spend → halving
pip install -r requirements-dev.txt
pytest tests                       # 121 tests (minibtc, papers, launcher, backend)
```

## What Was Verified

| Item | Method |
|---|---|
| Correctness of the cryptography | Checked against known values: the x-coordinate of 2G; private key 1 yields the address `1BgGZ9tc…SAMH`; signatures match the public RFC 6979 vector (private key 1, "Satoshi Nakamoto") exactly |
| Signatures | Verification fails when tampered with or with a different key. Same input gives the same signature (RFC 6979). High-s signatures, public keys not on the curve, and out-of-range private keys are rejected |
| Difficulty representation | Round-trip conversion matches Bitcoin's genesis bits (`0x1d00ffff`) |
| Rewards and fees | The miner receives the reward + fees. A block whose coinbase amount is too large is rejected |
| Halving | The reward halves each time the block height crosses the interval |
| Difficulty adjustment | If blocks come too fast, the target goes down (it gets harder) |
| Rejecting attacks | Double spends (within the same block / after confirmation), spending someone else's UTXO with your own key, outputs larger than inputs, out-of-range amounts, empty inputs or outputs, tampered blocks, blocks with the trailing transactions duplicated (CVE-2012-2459), a coinbase whose ID collides with a past reward |
| Timestamps | Rejected if at or before the median of the last 11 blocks (MTP), or more than 2 hours ahead of the current time |
| Reward maturity | A coinbase cannot be spent until it is 100 blocks deep (configurable with `Params.coinbase_maturity`; the demo and most tests use 1) |
| mempool | A transaction that spends the same output as a waiting transaction is rejected. Transactions dropped by a reorg return to the mempool |
| Forks | At equal length, the one seen first stays best; **when a longer chain appears, it switches over**, and the payment on branch A becomes "as if it never happened" |

## What Was Left Out (Differences from the Real Thing)

- **No network (P2P).** There is a single node; there is no block propagation or synchronization
- **No script language.** The spending condition is only "the signature matches the key of that UTXO's owner" (equivalent to P2PKH). There are no multisig, timelocks, etc.
- **Custom serialization.** The transaction byte format is not Bitcoin's wire format, so it is not compatible with real nodes (only the 80-byte block header format is the same)
- **Signatures are not bound to the block ID.** The transaction ID excludes the signatures, but there is no Segwit witness commitment (the mechanism that puts a hash of the signatures in the coinbase) either. If the key's owner signs again, a block with the same ID but different signatures can be made
- **Simplified mempool.** The first transaction to arrive wins; there is no fee-based replacement (RBF), prioritization, or capacity limit
- **Details of difficulty adjustment.** The expected time is computed for "interval length − 1" blocks (the real one computes it for 2016 blocks, a known quirk that makes it slightly off)
- **No block size limit, no Segwit, no persistence.**
- **The genesis difficulty is extremely low** (`0x207fffff`). So that it can be mined in a few milliseconds in Python
- Key generation uses `secrets`, but the integer arithmetic is not constant-time, so **do not use it for real private keys**
