"""論文実装のテスト: 論文に載っている数値・主張と照らす。"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from minibtc.block import Block, Header, merkle_root, mine
from minibtc.chain import Chain, Params
from minibtc.tx import COIN, coinbase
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
    params = Params(halving_interval=100, retarget_interval=100, coinbase_maturity=1)
    chain = Chain(params)
    genesis_id = chain.tip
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
    assert spv.spv_verify(headers, block.id, target, branch, genesis_id, params)
    assert not spv.spv_verify(headers, block.id, "ab" * 32, branch, genesis_id, params)  # 含まれない取引は検証に失敗
    assert len(branch) == 3                                          # 6 取引 → 枝は 3 つ(対数オーダー)


# 難易度は「約 512 回に 1 回当たる」。難易度調整を 4 ブロックごとに起こして、途中で bits が変わる鎖にする
SPV_PARAMS = Params(genesis_bits=0x1F7FFFFF, retarget_interval=4, target_spacing=600, coinbase_maturity=1)
EASY_BITS = 0x207FFFFF                                                # 2 回に 1 回当たる(攻撃者に都合のよい難易度)


@pytest.fixture(scope="module")
def spv_chain():
    """高さ 9 まで掘った鎖。ブロックの間隔を目標より短くしたので、調整のたびに難しくなる。"""
    chain = Chain(SPV_PARAMS)
    genesis_id, miner = chain.tip, Wallet(1)
    for _ in range(9):
        chain.mine_block(miner.address, now=chain.blocks[chain.tip].header.time + 400)
    return chain, genesis_id


def light_client(spv_chain):
    chain, genesis_id = spv_chain
    return {i: b.header for i, b in chain.blocks.items()}, genesis_id


def accepts(headers, genesis_id, block):
    """軽量クライアントが、block のコインバースの包含証明を受け入れるか。"""
    txid = block.txs[0].txid
    return spv.spv_verify(headers, block.id, txid, spv.prove(None, block, txid), genesis_id, SPV_PARAMS)


def forge(parent_id, bits, time, *, valid_pow):
    """攻撃者が、台帳にない支払い(コインバース)を入れて作るブロック。マークル枝は常に正しい。"""
    tx = coinbase(99, 1_000_000 * COIN, Wallet(2).address)
    header = Header(bytes.fromhex(parent_id)[::-1], merkle_root([tx.txid]), time, bits)
    if valid_pow:
        mine(header)
    else:
        while header.meets_target():                                  # 掘らない。偶然当たる nonce は避ける
            header.nonce += 1
    return Block(header, [tx])


def test_spv_accepts_every_block_across_retargets(spv_chain):
    chain, _ = spv_chain
    assert len({b.header.bits for b in chain.blocks.values()}) == 3   # 高さ 4 と 8 で bits が変わっている
    assert all(accepts(*light_client(spv_chain), b) for b in chain.blocks.values())


def test_spv_rejects_header_without_proof_of_work(spv_chain):
    chain, _ = spv_chain
    headers, genesis_id = light_client(spv_chain)
    fake = forge(chain.tip, chain.expected_bits(chain.tip), 1_800_000_000, valid_pow=False)
    assert not accepts({**headers, fake.id: fake.header}, genesis_id, fake)


def test_spv_rejects_self_declared_easy_difficulty(spv_chain):
    """「ハッシュ <= target」だけを見ると、target を決める bits を攻撃者が選べてしまう。"""
    chain, _ = spv_chain
    headers, genesis_id = light_client(spv_chain)
    fake = forge(chain.tip, EASY_BITS, 1_800_000_000, valid_pow=True)
    assert fake.header.meets_target()
    assert not accepts({**headers, fake.id: fake.header}, genesis_id, fake)


def test_spv_rejects_headers_not_linked_to_genesis(spv_chain):
    chain, _ = spv_chain
    headers, genesis_id = light_client(spv_chain)
    orphan = forge("ab" * 32, SPV_PARAMS.genesis_bits, 1_800_000_000, valid_pow=True)     # 親が存在しない
    assert not accepts({**headers, orphan.id: orphan.header}, genesis_id, orphan)
    own_genesis = forge("00" * 32, SPV_PARAMS.genesis_bits, 1_800_000_000, valid_pow=True)  # 勝手に作ったジェネシス
    assert not accepts({**headers, own_genesis.id: own_genesis.header}, genesis_id, own_genesis)
    middle = chain.chain_ids()[5]                                     # 途中のヘッダが欠けている
    assert not accepts({i: h for i, h in headers.items() if i != middle}, genesis_id, chain.blocks[chain.tip])


def test_spv_rejects_header_stored_under_another_id(spv_chain):
    """正しいブロックの ID に、偽のヘッダを結び付けて渡す攻撃。"""
    chain, _ = spv_chain
    headers, genesis_id = light_client(spv_chain)
    tip = chain.blocks[chain.tip]
    fake = forge(tip.header.prev_hash[::-1].hex(), tip.header.bits, tip.header.time, valid_pow=True)
    txid = fake.txs[0].txid
    assert not spv.spv_verify({**headers, tip.id: fake.header}, tip.id, txid, spv.prove(None, fake, txid),
                              genesis_id, SPV_PARAMS)


def test_spv_terminates_on_header_cycle(spv_chain):
    """自分自身を親だと名乗るヘッダ(ID を偽れば作れる)を渡されても、無限に遡らない。"""
    chain, _ = spv_chain
    headers, genesis_id = light_client(spv_chain)
    tip = chain.blocks[chain.tip]
    looped = Header(**{**vars(tip.header), "prev_hash": bytes.fromhex(tip.id)[::-1]})
    assert spv.verified_header_chain({**headers, tip.id: looped}, tip.id, genesis_id, SPV_PARAMS) is None


@pytest.mark.parametrize("field,value", [("version", 1 << 40), ("time", -1), ("merkle", b"short"), ("bits", 1 << 40)])
def test_spv_returns_false_for_malformed_header(spv_chain, field, value):
    chain, _ = spv_chain
    headers, genesis_id = light_client(spv_chain)
    tip = chain.blocks[chain.tip]
    broken = Header(**{**vars(tip.header), field: value})
    txid = tip.txs[0].txid
    assert not spv.spv_verify({**headers, tip.id: broken}, tip.id, txid, spv.prove(None, tip, txid),
                              genesis_id, SPV_PARAMS)


def test_spv_mutation_disabling_pow_check_lets_the_forgery_through(spv_chain, monkeypatch):
    """変異テスト: PoW の判定をわざと壊すと、同じ偽ブロックが通る。
    = 上の拒否は、別の検査に偶然引っかかったのではなく、PoW の検査が効いた結果である。"""
    chain, _ = spv_chain
    headers, genesis_id = light_client(spv_chain)
    fake = forge(chain.tip, chain.expected_bits(chain.tip), 1_800_000_000, valid_pow=False)
    headers[fake.id] = fake.header
    assert not accepts(headers, genesis_id, fake)
    monkeypatch.setattr(Header, "meets_target", lambda self: True)
    assert accepts(headers, genesis_id, fake)
