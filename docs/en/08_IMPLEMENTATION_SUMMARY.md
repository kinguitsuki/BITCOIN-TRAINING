🌐 **English** | [日本語](../08_IMPLEMENTATION_SUMMARY.md)

# Implementation Summary (`minibtc/` and `papers/`)

In the same form that machine learning repositories use for model structure, hyperparameters, and experiment results,
this page collects the **structure, parameters, and measured results** of the mini Bitcoin and the paper implementations.
Every number and figure was obtained by running this repository's code with [`scripts/measure_params.py`](../../scripts/measure_params.py)
(raw data: [`docs/data/measurements.json`](../data/measurements.json), measured 2026-12-25).

Only the Python implementation is covered. For the web app (FastAPI / Next.js / Solidity), see [Architecture](03_ARCHITECTURE.md) and [Code Walkthrough](04_HOW_IT_WORKS.md).

**Contents**: [Overall flow](#1-overall-flow) / [Modules](#2-modules) / [Parameters](#3-main-parameters) / [Results](#4-measured-results) / [Design decisions](#5-design-decisions) / [Limitations](#6-known-limitations) / [Papers](#7-mapping-to-papers) / [Reproduction](#8-how-to-reproduce)

---

## 1. Overall flow

![The flow of Bitcoin](../img/btc_flow.en.png)

Step 6 in the figure is a record of an actual run (maturity shortened to 1; A, B, and C are three wallets; amounts in BTC).

| Operation | Height | mempool | A | B | C |
|---|---|---|---|---|---|
| A mines block 1 | 1 | 0 | 50 | 0 | 0 |
| A → B, 12 (fee 0.1), via `submit_tx()` | 1 | 1 | 50 | 0 | 0 |
| C mines block 2a (the payment is confirmed) | 2 | 0 | 37.9 | 12 | 50.1 |
| The same output is spent again → `InvalidBlock` (double spend) | 2 | 0 | 37.9 | 12 | 50.1 |
| Another block 2b on top of block 1 (equal work, so no switch) | 2 | 0 | 37.9 | 12 | 50.1 |
| 3b on top of 2b → **reorg**. The payment is undone and returns to the mempool | 3 | 1 | 50 | **0** | 100 |
| 4b confirms the returned payment again | 4 | 0 | 37.9 | 12 | 150.1 |

The point of this table is that even a payment with "1 confirmation" can be undone. How long to wait is measured in [4.5](#45-confirmations-and-attack-success).

## 2. Modules

The dependency order is `crypto → tx → block → chain` (foundation on the left). `minibtc/` runs on the standard library alone.

| Module | Role | Main input → output | Main functions and classes |
|---|---|---|---|
| [`minibtc/crypto.py`](../../minibtc/crypto.py) | Elliptic curve, signatures, addresses | private key (integer) + 32-byte hash → signature `(r, s)` / public key → address string | `sha256d` `point_mul` `sign` `verify` `pubkey_from_bytes` `address_from_pubkey` `check_address` |
| [`minibtc/wallet.py`](../../minibtc/wallet.py) | Holds the private key | private key → public key, address | `Wallet.new` `.pubkey` `.address` |
| [`minibtc/tx.py`](../../minibtc/tx.py) | Transactions (UTXO model) | outputs to spend + destination → transaction; transaction → `txid` | `TxIn` `TxOut` `Tx.check` `Tx.sign_input` `Tx.verify_input` `coinbase` |
| [`minibtc/block.py`](../../minibtc/block.py) | Header, PoW, Merkle tree | header → a nonce that satisfies the target / list of txids → root, branch | `Header.serialize` (80 bytes) `Header.work` `mine` `bits_to_target` `merkle_root` `merkle_branch` `verify_merkle_branch` |
| [`minibtc/chain.py`](../../minibtc/chain.py) | Validation rules, UTXO set, mempool, chain selection | block → accepted (`True` if the tip changed) or `InvalidBlock` | `Params` `Chain.add_block` `submit_tx` `pay` `mine_block` `expected_bits` `retarget_bits` `median_time_past` `spendable` |
| [`papers/nakamoto_attack.py`](../../papers/nakamoto_attack.py) | Attack probability of whitepaper §11 | attacker share `q`, confirmations `z` → probability | `attacker_success_probability` (whitepaper formula) `attacker_success_probability_exact` `simulate` |
| [`papers/selfish_mining.py`](../../papers/selfish_mining.py) | Selfish Mining | share `alpha`, tie share `gamma` → share of rewards | `analytic_revenue` `threshold` `simulate` |
| [`papers/spv.py`](../../papers/spv.py) | Simplified payment verification | block + txid → proof / headers + proof + genesis ID + `Params` → true or false | `prove` `spv_verify` `verified_header_chain` `MerkleProof` `header_bytes_per_year` |

Order of checks in `Chain.add_block()`: the parent exists → `bits` follows the rule → PoW → time → Merkle root → duplicates in the tree (CVE-2012-2459) → the first transaction is a coinbase → its recorded height → each transaction (existence, maturity, signature, amount) → reward limit.
Checking the PoW takes a single hash while verifying the signatures of each transaction is expensive (see the speeds below), so the cheap checks come first.

## 3. Main parameters

`Params` (`minibtc/chain.py`) is an immutable dataclass; out-of-range values raise `ValueError` on creation.

| Parameter | Default | Basis | What changes if you change it |
|---|---|---|---|
| `subsidy` | 50 BTC | Same initial reward as Bitcoin | Total issuance changes proportionally |
| `halving_interval` | 210,000 | Same as Bitcoin | Smaller: rewards shrink sooner and total issuance drops ([4.7](#47-issuance)) |
| `retarget_interval` | 2016 | Same as Bitcoin. Must be 2 or more (with 1, the interval has zero length) | Smaller: catches up faster, but luck causes larger swings ([4.2](#42-difficulty-adjustment)) |
| `target_spacing` | 600 s | Same as Bitcoin | Changes the target block interval |
| `genesis_bits` | `0x207fffff` | For learning. 2 hashes on average | With the real initial value `0x1d00ffff`, about 4.3 billion hashes on average: roughly 4 hours at the speed below |
| `coinbase_maturity` | 100 | Same as Bitcoin | Smaller: a greater risk that a reward erased by a reorg has already been spent. The demo uses 1 |

Constants in the code:

| Constant | Value | Meaning | What changes if you change it |
|---|---|---|---|
| `MEDIAN_TIME_SPAN` | 11 | Number of recent blocks that set the lower time limit | Larger: harder to manipulate, but the limit lags further behind |
| `MAX_FUTURE_SECONDS` | 7200 | How far past the current time is allowed | Larger: more room to lower the difficulty with future timestamps |
| Difficulty change range | 1/4 to 4x | Limits of a single adjustment (`retarget_bits`) | Wider: catches up faster, but is weaker against extreme timestamps |
| `MAX_MONEY` | 21 million BTC | Limit for one output and for the total | — |

Parameters of the paper implementations:

| Parameter | Meaning | Effect (measured) |
|---|---|---|
| `q` | Attacker's share of hash power | Confirmations needed for a probability below 0.1%: 6 at 10%, 32 at 30%, 133 at 40% |
| `z` | Confirmations | The probability falls almost exponentially, but barely falls when `q` is near 50% |
| `alpha` | Share of the pool doing Selfish Mining | Above the threshold, its share of rewards exceeds its share of hash power |
| `gamma` | In a tie, the share of honest miners who pick the pool's branch | The threshold falls from 33.3% (γ=0) to 25% (0.5) to 0% (1) |

## 4. Measured results

### 4.1 Difficulty and number of hashes

`block.mine()` was run 200 times per difficulty, counting the hashes until a solution was found.

![Difficulty and number of hashes](../img/param_pow.en.png)

| Leading zero bits | `bits` | Theory | Measured mean | Median | Max |
|---|---|---|---|---|---|
| 1 (default genesis) | `0x207fffff` | 2 | 1.85 | 2 | 7 |
| 4 | `0x200fffff` | 16 | 16.0 | 12 | 75 |
| 8 | `0x2000ffff` | 256 | 269.7 | 184 | 1,677 |
| 10 | `0x1f3fffff` | 1,024 | 1,024.4 | 668 | 7,803 |
| 12 | `0x1f0fffff` | 4,096 | 3,943.3 | 2,844.5 | 18,836 |
| 14 | `0x1f03ffff` | 16,384 | 17,325.5 | 10,396 | 100,858 |

- The theory is the same formula as `Header.work()`, 2²⁵⁶/(target+1). The largest gap from the measured mean is 12% (5 bits). One standard deviation of a 200-run mean is about 7%, so this is within luck.
- **The median is below the mean**: more than half of the runs finish earlier than the mean, and a few take very long (right-hand chart).

### 4.2 Difficulty adjustment

The hash power was raised 4x partway through and later restored. To make this easy to see, the adjustment interval is 64 blocks.
The block interval is a **virtual clock**, "hashes actually counted ÷ assumed hash power", not real time.

![Difficulty adjustment](../img/param_retarget.en.png)

- Right after the 4x increase, blocks arrive every 138 s on average (target: 600 s). The next adjustment raised the difficulty by exactly the **4x** limit, and the one after that by another 1.6x.
- Right after the hash power was restored, blocks were too hard and took 2,108 s on average. The next adjustment lowered the difficulty to 0.29x.
- Even with constant hash power, the average ranges from 524 to 765 s, because luck still matters over only 64 blocks.

### 4.3 Maturity and time rules

![Maturity and time rules](../img/param_rules.en.png)

| Rule | How it was checked | Result |
|---|---|---|
| Reward maturity | Try to spend the reward of height 1 at depths 1 to 130 | Rejected up to depth 99, **accepted from 100** |
| Balance vs spendable | Keep mining for 130 blocks | `balance()` is 6,500 BTC while `spendable()` is 1,550 BTC |
| Lower time limit (MTP) | `add_block()` with blocks within 3 s of the median | Exactly the median is rejected, **accepted from +1 s** |
| Upper time limit | Within 3 s of now + 7200 s | Exactly the limit is accepted, **rejected from +1 s** |

Because the median is used, one badly wrong timestamp (height 7 in the figure) hardly moves the limit, and a time slightly older than the previous block is allowed.

### 4.4 Merkle tree and SPV proof size

![Merkle tree](../img/param_merkle.en.png)

![SPV proof size](../img/param_spv.en.png)

| Transactions | Hashes in the branch | Branch (bytes) | Full `MerkleProof` | All txids | Whole block |
|---|---|---|---|---|---|
| 4 | 2 | 64 | 226 | 128 | 880 |
| 16 | 4 | 128 | 354 | 512 | 3,688 |
| 256 | 8 | 256 | 610 | 8,192 | 59,848 |
| 257 | 9 | 288 | 674 | 8,224 | 60,082 |
| 4,096 | 12 | 384 | 866 | 131,072 | 958,408 |

- `MerkleProof` is larger than the branch alone because it also carries the coinbase and its branch, to check the depth of the tree (this blocks proofs that pass off an internal hash as a transaction). With 11 or fewer transactions, sending every txid is smaller.
- How sizes are counted: 32 bytes per hash, without the left/right information. A transaction has 1 input and 2 outputs (234 bytes) in this project's own format, so sizes differ from real Bitcoin.
- For every row, the proof was confirmed to pass `spv_verify()` (since only size is measured, the block itself is passed as genesis; verification over multi-block chains is covered by the tests).

### 4.5 Confirmations and attack success

![Attack success probability](../img/param_nakamoto.en.png)

Confirmations needed to bring the success probability below 0.1%:

| Attacker share q | 5% | 10% | 15% | 20% | 25% | 30% | 35% | 40% |
|---|---|---|---|---|---|---|---|---|
| Whitepaper formula (Poisson approximation) | 4 | 5 | 8 | 11 | 15 | 24 | 41 | 89 |
| Exact solution | 4 | **6** | 9 | 13 | 20 | 32 | 58 | 133 |

Between the simulation (50,000 trials; 9 points with q = 10, 20, 30% and z = 1, 3, 6) and the exact solution, the largest difference was 0.0035.
The whitepaper formula underestimates the confirmations needed (they are equal at 5%).

### 4.6 Selfish Mining revenue

![Selfish Mining revenue](../img/param_selfish.en.png)

Share of rewards R (analytic; within 0.0031 of a 400,000-block simulation at all 15 points):

| γ | Threshold | α=10% | 20% | 30% | 40% | 45% |
|---|---|---|---|---|---|---|
| 0 | 33.3% | 3.6% | 13.0% | 27.3% | **48.4%** | **65.2%** |
| 0.5 | 25.0% | 7.2% | 18.2% | **32.7%** | **52.6%** | **68.1%** |
| 1 | 0% | **10.9%** | **23.5%** | **38.1%** | **56.7%** | **70.9%** |

Bold marks where it beats honest mining (R = α). Below the threshold, this strategy loses.

### 4.7 Issuance

![Issuance](../img/param_supply.en.png)

Summing `Chain.subsidy()` up to height 6,930,000, where the reward becomes 0, gives **20,999,999.9769 BTC** (33 eras).
It is not exactly 21 million because halving drops fractions of a satoshi (a right shift). The total includes the genesis 50 BTC, which nobody can spend.

### 4.8 Speed (for reference)

| Item | Value |
|---|---|
| Hashing (`mine()`, including `Header.meets_target()`) | about 290,000 per second |
| Signing, `Tx.sign_input()` | about 18 ms |
| Verifying a signature, `Tx.verify_input()` | about 18 ms |

These are from the one PC used for measuring (Windows 11, Python 3.14.11), and varied by up to about 2x between runs on that PC. The numbers in the other sections matched exactly across two runs in the same environment.

## 5. Design decisions

| Decision | Reason | What is given up |
|---|---|---|
| `minibtc/` uses only the standard library | Nothing is hidden; reading it explains everything | Speed |
| A full copy of the UTXO set is stored per block | A reorg only swaps the tip; no undo logic is needed | Memory (see limitations) |
| The chain is chosen by **accumulated work**, not length | Many easy blocks cannot win | — |
| With equal work, the first one seen stays | The tip does not flip back and forth | — |
| `txid` excludes signatures | Rewriting a signature does not change the ID | Signatures are not bound to the block ID |
| k follows RFC 6979; only low-s signatures | A bad random number cannot leak the key; third parties cannot rewrite signatures | — |
| `clock` can be replaced | Time rules can be tested without waiting | — |
| Copies on storage (`deepcopy`); `Utxo` is immutable | The ledger does not change if the caller modifies an object afterwards | Time spent copying |
| Attack probabilities are computed with logarithms and without "1 − Σ" | Avoids overflow and rounding error for large z | The formula looks slightly different from the whitepaper |
| Measuring and plotting are separate scripts | Measuring needs no matplotlib, and fixing a figure needs no new measurement | One more file |

## 6. Known limitations

- **Not compatible with real Bitcoin.** No P2P, scripts, Segwit, block size limit, persistence, or fee priority ([list](06_BITCOIN_FROM_SCRATCH.md#what-was-left-out-differences-from-the-real-thing)).
- **Memory**: the UTXO set is copied for every block, so memory grows with blocks × UTXOs. It suits experiments of several hundred blocks, not long chains.
- **`pay()` uses only confirmed outputs.** Change awaiting confirmation cannot be used until the next block.
- **`mine()` raises `RuntimeError` when nonces run out.** Nothing changes the time and continues (very unlikely at learning difficulties).
- **`spv_verify()` looks at a single chain.** It checks the links back to genesis, the difficulty, the PoW, and the inclusion of the transaction, but not the timestamp rules (median, at most 2 hours ahead). Choosing the chain with the most work and counting confirmations are up to the caller. It re-checks from genesis on every call, so it does not suit long chains.
- **Integer arithmetic is not constant-time.** Do not use it with real private keys.
- **Selfish Mining covers only the share of rewards.** Revenue per unit time after difficulty adjustment and multiple attackers are not covered.
- Range of measurement: difficulty up to 14 bits, and difficulty adjustment only at a 64-block interval. The default 2016-block interval was not measured.

## 7. Mapping to papers

| Paper / standard | Content | Implementation | Check |
|---|---|---|---|
| Nakamoto (2008) §4 | Proof of Work | `block.mine` `Header.meets_target` | [4.1](#41-difficulty-and-number-of-hashes) |
| Same, §7 and §8 | Merkle tree, simplified payment verification | `block.merkle_*` `papers/spv.py` | [4.4](#44-merkle-tree-and-spv-proof-size), `tests/test_papers.py` |
| Same, §11 | Probability that an attacker catches up | `papers/nakamoto_attack.py` | [4.5](#45-confirmations-and-attack-success), matches the whitepaper's table (test) |
| Eyal & Sirer (2013) [arXiv:1311.0243](https://arxiv.org/abs/1311.0243) | Selfish Mining state machine, Eq. 8, threshold | `papers/selfish_mining.py` | [4.6](#46-selfish-mining-revenue) |
| RFC 6979 | Deterministic k | `crypto._rfc6979_k` | Matches a public vector (test) |
| BIP 30 / BIP 34 | Prevent txid collisions | `Chain._add_outputs` / `_check_coinbase` | `tests/test_minibtc_review.py` |

For details of the papers and a discussion of the whitepaper's approximation, see [Paper Implementations](07_PAPERS.md).

## 8. How to reproduce

```bash
# 1. Measure (standard library only, about 20-60 s) -> docs/data/measurements.json
python scripts/measure_params.py

# 2. Plot (needs matplotlib; Japanese and English) -> docs/img/btc_flow*.png, param_*.png
pip install matplotlib
python scripts/make_param_figures.py

# 3. Test
pip install -r requirements-dev.txt
pytest tests
```

On Windows, if `python` is not found, use `py` instead. Random seeds and keys (the public values 1, 2, and 3) are fixed.
The Japanese figures use Meiryo or Yu Gothic, so on an OS with neither, characters may appear as □ (not checked outside Windows).
`docs/img/nakamoto_attack.png` and `selfish_mining.png` come from the older `scripts/make_figures.py`.
