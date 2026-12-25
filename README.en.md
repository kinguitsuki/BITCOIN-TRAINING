# ChainLab — learn blockchains by building them (Bitcoin from scratch, an Ethereum chain, three paper re-implementations)

> Japanese documentation is primary: [README.md](README.md). This page is an English summary.

A learning platform for Ethereum (ERC-20 / Hardhat) and Bitcoin (UTXO / mining) with an interactive Next.js UI — plus the part that matters most here: **the mechanisms themselves are implemented and verified**.

| What | Where | Verification |
|---|---|---|
| ① **Bitcoin from scratch** — secp256k1 + ECDSA (RFC 6979), Base58Check, UTXO, transactions, PoW, Merkle tree, difficulty retarget, halving, chain reorganization, a wallet (~530 lines) | [`minibtc/`](minibtc/), [guide](docs/06_BITCOIN_FROM_SCRATCH.md) | 35 pytest tests, including known vectors: 2G x-coordinate; private key 1 → address `1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH`. Double-spends, forged signatures, inflated rewards and tampering are rejected |
| ② **An Ethereum chain and a build procedure** — geth `--dev` in Docker, and Hardhat | [procedure](docs/05_ETHEREUM_CHAIN_SETUP.md), [`docker/ethereum/`](docker/ethereum/) | geth: started in a container, `eth_chainId` 0x539, 1 ETH transfer mined (status 0x1), contract deployment verified. **Hardhat node/tests: not run on the verification machine** (a native module was blocked by an application-control policy; not worked around) |
| ③ **Three paper re-implementations** | [`papers/`](papers/), [guide](docs/07_PAPERS.md) | see below |

## Paper re-implementations

| Code | Paper | Result |
|---|---|---|
| `papers/nakamoto_attack.py` | Nakamoto, *Bitcoin: A Peer-to-Peer Electronic Cash System*, §11 | Reproduces the whitepaper's probability table to 6 decimals (values checked against the PDF itself). Also computes the **exact** negative-binomial solution and a Monte-Carlo simulation |
| `papers/spv.py` | Nakamoto §8 (SPV) | 80-byte headers × 6/hour × 24 × 365 ≈ **4.2 MB/year**, matching the whitepaper's figure; a client holding headers only verifies a payment via a Merkle branch (tested) |
| `papers/selfish_mining.py` | Eyal & Sirer, *Majority is not Enough* (arXiv:1311.0243) | State machine simulation matches the analytic revenue within ±0.01; profit threshold α > (1−γ)/(3−2γ) |

![Nakamoto attack](docs/img/nakamoto_attack.png)
![Selfish mining](docs/img/selfish_mining.png)

**Finding:** the whitepaper's §11 formula (Poisson approximation) **underestimates** the attacker's success probability. For q = 0.3, z = 5 it gives 0.1774 versus 0.1976 exact; for q = 0.1, z = 5: 0.00091 versus 0.00178. The simulation agrees with the exact solution. (The exact solution is the same idea as Rosenfeld, arXiv:1402.2009; equality of formulas was not checked.)

## A real bug found by running it

`TokenFactory.createToken` left the initial supply **in the Factory** (creator balance 0, Factory 500), so the creator could not move their tokens. Reproduced on a live geth chain, fixed by transferring the balance to the creator, re-verified (creator 500 / Factory 0). Also noted: recent geth `--dev` uses higher contract-creation gas, so deployments need `--dev.gaslimit` and an explicit gas limit (documented).

## Honest limits

- `minibtc` is **not compatible with the real Bitcoin network** (omitted features are listed in the guide).
- Hardhat tests in `blockchain/test/` were written but **not executed** here.
- Mermaid/figure rendering on GitHub was not checked by the author.

```bash
python scripts/demo_minibtc.py    # mine → pay → reject a double spend → halving
pytest tests                       # 35 tests
```
