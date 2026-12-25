"""論文実装のテスト: 論文に載っている数値・主張と照らす。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from minibtc.chain import Chain, Params
from minibtc.tx import COIN
from minibtc.wallet import Wallet
from papers import nakamoto_attack as na
from papers import selfish_mining as sm
from papers import spv


# ── Bitcoin 白書 §11 の数値表(q=0.1 と q=0.3)────────────────────────
NAKAMOTO_TABLE = {
    (0.1, 0): 1.0, (0.1, 1): 0.2045873, (0.1, 2): 0.0509779, (0.1, 3): 0.0131722,
    (0.1, 4): 0.0034552, (0.1, 5): 0.0009137, (0.1, 10): 0.0000012,
    (0.3, 0): 1.0, (0.3, 5): 0.1773523, (0.3, 10): 0.0416605,
}


@pytest.mark.parametrize("key,expected", NAKAMOTO_TABLE.items())
def test_formula_matches_whitepaper_table(key, expected):
    q, z = key
    assert na.attacker_success_probability(q, z) == pytest.approx(expected, abs=1e-6)


def test_majority_attacker_always_wins():
    assert na.attacker_success_probability(0.51, 6) == 1.0


def test_simulation_matches_exact_solution_and_shows_whitepaper_approximation_gap():
    """シミュレーションは、ポアソン近似(白書)ではなく厳密解と一致する。
    z=5, q=0.3 では、白書の式 0.1774 は厳密解 0.1976 より約 2 ポイント低い(近似の誤差)。"""
    for q, z in [(0.1, 2), (0.3, 5), (0.3, 10)]:
        exact = na.attacker_success_probability_exact(q, z)
        assert na.simulate(q, z, trials=120_000) == pytest.approx(exact, abs=0.006)
    gap = na.attacker_success_probability_exact(0.3, 5) - na.attacker_success_probability(0.3, 5)
    assert 0.015 < gap < 0.03


# ── Selfish Mining ───────────────────────────────────────────────
def test_threshold_values_from_paper():
    assert sm.threshold(0.0) == pytest.approx(1 / 3)      # γ=0 なら 1/3
    assert sm.threshold(0.5) == pytest.approx(1 / 4)      # γ=1/2 なら 1/4
    assert sm.threshold(1.0) == pytest.approx(0.0)        # γ=1 なら、どんなに小さくても得


@pytest.mark.parametrize("alpha,gamma", [(0.25, 0.5), (0.35, 0.0), (0.40, 0.5), (0.30, 1.0)])
def test_simulation_matches_analytic_revenue(alpha, gamma):
    assert sm.simulate(alpha, gamma, blocks=600_000) == pytest.approx(sm.analytic_revenue(alpha, gamma), abs=0.01)


def test_selfish_mining_pays_only_above_threshold():
    below = sm.simulate(0.30, 0.0, blocks=600_000)        # 閾値 1/3 未満 → 正直に掘るより損
    above = sm.simulate(0.40, 0.0, blocks=600_000)        # 閾値超え → 得
    assert below < 0.30
    assert above > 0.40


# ── SPV ──────────────────────────────────────────────────────────
def test_header_size_matches_whitepaper_claim():
    assert spv.header_bytes_per_year() == 4_204_800        # 約 4.2 MB/年


def test_spv_client_verifies_payment_with_headers_only():
    chain = Chain(Params(halving_interval=100, retarget_interval=100, coinbase_maturity=1))
    payers = [Wallet.new() for _ in range(5)]
    bob = Wallet.new()
    for w in payers:
        chain.mine_block(w.address)                                  # 5 人がそれぞれ報酬(UTXO)を持つ
    for w in payers:
        chain.submit_tx(chain.pay(w, bob.address, COIN))             # 5 件の支払いを 1 ブロックに入れる
    block = chain.mine_block(bob.address)
    assert len(block.txs) == 6
    target = block.txs[3].txid
    branch = spv.prove(chain, block, target)
    headers = {b.id: b.header for b in chain.blocks.values()}        # 軽量クライアントが持つのはヘッダだけ
    assert spv.spv_verify(headers, block.id, target, branch)
    assert not spv.spv_verify(headers, block.id, "ab" * 32, branch)  # 含まれない取引は検証に失敗
    assert len(branch) == 3                                          # 6 取引 → 枝は 3 つ(対数オーダー)
