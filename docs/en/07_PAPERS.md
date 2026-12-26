🌐 **English** | [日本語](../07_PAPERS.md)

# Paper Implementations (`papers/`)

These are paper claims reproduced in code and checked. Titles, authors, and submission dates were confirmed on the arXiv abstract pages (or the whitepaper PDF) (2026-12-25).
Each implementation has **tests that check it against the paper's numbers and properties** (`tests/test_papers.py`).
Figures of what happens when the parameters change (heatmaps, proof sizes, and more) are in the [Implementation Summary](08_IMPLEMENTATION_SUMMARY.md).

| # | Paper | Implementation | What was checked |
|---|---|---|---|
| 1 | Nakamoto, *Bitcoin: A Peer-to-Peer Electronic Cash System* (2008), §11 | `papers/nakamoto_attack.py` | Matches the whitepaper's numerical tables (z=0–10 for q=0.1; z=0, 5, 10 for q=0.3) **to the 6th decimal place**. In addition, the simulation agrees with the exact solution, quantifying that the whitepaper's formula is an approximation (below) |
| 2 | Same, §7–8 (Merkle trees, simplified payment verification) | `minibtc/block.py`, `papers/spv.py` | Header 80 bytes × 6 blocks/hour × 24 × 365 = 4,204,800 bytes (≈ 4.2 MB/year, as stated in the whitepaper). Inclusion of a transaction can be verified with only the headers and the Merkle branch. The headers are used only after checking their links back to genesis, their difficulty (`bits`), and their PoW; tests confirm that forged headers are rejected. To prevent proofs that pass off an intermediate hash in the tree as a transaction, the coinbase's branch is also attached and the tree depth is checked (an addition not in the whitepaper) |
| 3 | Eyal & Sirer, *Majority is not Enough: Bitcoin Mining is Vulnerable* (2013-11, [arXiv:1311.0243](https://arxiv.org/abs/1311.0243)) | `papers/selfish_mining.py` | Simulates the paper's state machine; agrees with the analytic solution (Eq. 8) within ±0.01. Whether it pays or loses flips on either side of the threshold α > (1−γ)/(3−2γ) |

Related paper consulted: Rosenfeld, *Analysis of Hashrate-Based Double Spending* ([arXiv:1402.2009](https://arxiv.org/abs/1402.2009), 2014-02).
It derives the success probability of a double spend without using the Poisson approximation. The "exact solution" in this repository was written by myself using the same idea (while the honest side stacks z blocks, the number of blocks the attacker finds follows a negative binomial distribution); **it is not a direct copy of that paper's formula, and agreement with the paper has not been checked**.

## 1. Bitcoin whitepaper §11: the probability that the attacker catches up

![Attack success probability](../img/nakamoto_attack.png)

The whitepaper's formula approximates the attacker's number of blocks with a Poisson distribution. Actual arrivals follow a negative binomial distribution, so the values deviate. At the 4 points in the table below, the approximation **underestimates the success probability**.
However, it is not always lower; when z is small the opposite can happen (whitepaper formula > exact solution: 0.2046 > 0.2000 at q=0.1, z=1; 0.4457 > 0.4320 at q=0.3, z=2).

| q | z | Whitepaper formula | Exact solution | Simulation (150,000 runs) |
|---|---|---|---|---|
| 0.1 | 2 | 0.0510 | 0.0560 | 0.0563 |
| 0.1 | 5 | 0.00091 | 0.00178 | 0.00186 |
| 0.3 | 5 | 0.1774 | 0.1976 | 0.1969 |
| 0.3 | 10 | 0.0417 | 0.0651 | 0.0660 |

How to read it: **taking the whitepaper's table values at face value** and concluding "6 confirmations are enough" is too optimistic when q is large (at q=0.3, z=10, 0.042 and 0.065 differ by a factor of 1.6).
However, the fact that re-implementing the whitepaper's formula reproduces the table (= the implementation is faithful to the formula) is a separate matter from the fact that the formula itself is an approximation.

## 3. Selfish Mining

![selfish mining](../img/selfish_mining.png)

The lines are the analytic solution and the dots are the simulation. The threshold is the point where each γ curve overtakes the dotted line (mining honestly, R = α).
If γ (the fraction of honest nodes that choose the pool's branch on a tie) is 0, then α > 1/3; at 0.5, α > 1/4; at 1, it pays no matter how small α is.

Scope of the implementation: only the reward split ratio. Revenue per unit time after difficulty adjustment, pool fees, and multiple attackers are not handled.

## Papers I want to implement next (not yet implemented)

| Paper | Contents |
|---|---|
| Sompolinsky & Zohar, *Secure High-Rate Transaction Processing in Bitcoin* (GHOST) | Chooses the chain by the weight of subtrees rather than the longest chain. One of the origins of Ethereum's design |
| Wood, *Ethereum Yellow Paper* | The EVM specification. Corresponds to implementing gas calculation |
