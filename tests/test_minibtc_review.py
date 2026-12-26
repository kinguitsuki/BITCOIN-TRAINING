"""レビューで見つかった不具合の回帰テスト(一部は、直す前から満たしていた性質の確認)。"""
import sys
from dataclasses import FrozenInstanceError
from fractions import Fraction
from math import comb
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from minibtc import crypto
from minibtc.block import Block, Header, bits_to_target, merkle_root, mine
from minibtc.chain import Chain, InvalidBlock, Params
from minibtc.crypto import G, N, P, point_mul, pubkey_bytes, pubkey_from_bytes, sha256d, sign, verify
from minibtc.tx import COIN, Tx, TxIn, TxOut, coinbase
from minibtc.wallet import Wallet
from papers import nakamoto_attack as na
from papers import spv

NOW = 1_800_000_000                     # テスト用の「現在」。ジェネシス(1_700_000_000)より十分に後


def new_chain(maturity=1, **kw):
    return Chain(Params(retarget_interval=1000, coinbase_maturity=maturity, **kw), clock=lambda: NOW)


def build(chain, txs, parent=None, time=None):
    """検証を通さずに、PoW だけ正しいブロックを作る(攻撃者の立場)。"""
    parent = parent or chain.tip
    t = time if time is not None else chain.blocks[parent].header.time + 600
    return Block(mine(Header(bytes.fromhex(parent)[::-1], merkle_root([x.txid for x in txs]), t,
                             chain.expected_bits(parent))), txs)


def signed(wallet, prev, outputs):
    """prev = (txid, index) の列を使う取引を作って署名する。"""
    tx = Tx([TxIn(*k) for k in prev], outputs)
    for i in range(len(prev)):
        tx.sign_input(i, wallet.priv)
    return tx


@pytest.fixture
def funded():
    """alice がコインバースを 1 つ持つチェーン。(chain, alice, その出力)"""
    chain, alice = new_chain(), Wallet.new()
    block = chain.mine_block(alice.address)
    return chain, alice, (block.txs[0].txid, 0)


# ── 1. コインバースの高さ ──────────────────────────────────
def test_coinbase_with_wrong_height_is_rejected(funded):
    chain, alice, _ = funded
    same_as_block1 = coinbase(1, 50 * COIN, alice.address)              # 高さ 1 と全く同じ = txid が衝突する
    with pytest.raises(InvalidBlock, match="高さ"):
        chain.add_block(build(chain, [same_as_block1]))


def test_existing_utxo_is_never_overwritten(funded):
    chain, _, key = funded
    utxo = dict(chain.utxo())
    with pytest.raises(InvalidBlock, match="同じ ID"):
        chain._add_outputs(utxo, chain.blocks[chain.tip].txs[0], 5)
    assert utxo[key].height == 1


# ── 2. 空の入出力、マークル木の複製 ─────────────────────────
@pytest.mark.parametrize("bad", [Tx([], []), Tx([], [TxOut(0, "x")])])
def test_transaction_without_inputs_is_rejected(funded, bad):
    chain, alice, _ = funded
    with pytest.raises(InvalidBlock):
        chain.submit_tx(bad)
    with pytest.raises(InvalidBlock):
        chain.add_block(build(chain, [coinbase(2, 50 * COIN, alice.address), bad]))


def test_transaction_without_outputs_is_rejected(funded):
    chain, alice, key = funded
    with pytest.raises(InvalidBlock, match="空"):
        chain.submit_tx(signed(alice, [key], []))


def test_duplicated_merkle_tail_is_detected():
    chain, w = new_chain(), Wallet.new()
    for _ in range(2):
        chain.mine_block(w.address)
    for k in [k for k, o in chain.utxo().items() if o.address == w.address]:
        chain.submit_tx(signed(w, [k], [TxOut(COIN, w.address)]))
    good = chain.mine_block(w.address)
    assert len(good.txs) == 3
    forged = Block(good.header, good.txs + [good.txs[-1]])
    assert forged.id == good.id and merkle_root([t.txid for t in forged.txs]) == good.header.merkle    # 同じ ID で中身が違う
    other = new_chain()
    for b in reversed([chain.blocks[i] for i in chain.chain_ids()[1:-1]]):
        other.add_block(b)
    with pytest.raises(InvalidBlock, match="複製"):
        other.add_block(forged)
    assert other.add_block(good)                                        # 正しいほうは受け入れる


# ── 3. 時刻 ────────────────────────────────────────────────
def test_far_future_block_is_rejected_and_limit_is_two_hours():
    chain, w = new_chain(), Wallet.new()
    cb = coinbase(1, 50 * COIN, w.address)
    for t in (2**32 - 1, NOW + 7201):
        with pytest.raises(InvalidBlock, match="未来"):
            chain.add_block(build(chain, [cb], time=t))
    assert chain.add_block(build(chain, [cb], time=NOW + 7200))


def test_time_must_exceed_median_of_last_11_blocks():
    chain, w = new_chain(), Wallet.new()
    for _ in range(12):
        chain.mine_block(w.address)
    times = sorted(chain.blocks[i].header.time for i in chain.chain_ids()[:11])
    cb = coinbase(13, 50 * COIN, w.address)
    with pytest.raises(InvalidBlock, match="中央値"):
        chain.add_block(build(chain, [cb], time=times[5]))
    assert chain.add_block(build(chain, [cb], time=times[5] + 1))       # 親より前でも、中央値より後なら有効


# ── 4. 金額の範囲 ──────────────────────────────────────────
@pytest.mark.parametrize("value", [-1, 21_000_000 * COIN + 1, 2**64])
def test_out_of_range_amount_is_invalid_not_struct_error(funded, value):
    chain, alice, key = funded
    bad = Tx([TxIn(*key)], [TxOut(value, alice.address)])
    with pytest.raises(ValueError):
        bad.txid
    with pytest.raises(InvalidBlock):
        chain.submit_tx(bad)
    header = Header(bytes.fromhex(chain.tip)[::-1], b"\x00" * 32, 1_700_010_000, 0x207FFFFF)
    with pytest.raises(InvalidBlock):
        chain.add_block(Block(header, [coinbase(2, 0, alice.address), bad]))


@pytest.mark.parametrize("amount,fee", [(-5, 0), (0, 0), (5, -1)])
def test_pay_rejects_nonpositive_amounts(funded, amount, fee):
    chain, alice, _ = funded
    with pytest.raises(ValueError):
        chain.pay(alice, Wallet.new().address, amount, fee)


# ── 5. mempool の競合 ──────────────────────────────────────
def test_mempool_rejects_conflicting_transaction(funded):
    chain, alice, _ = funded
    tx1 = chain.pay(alice, Wallet.new().address, COIN)
    tx2 = chain.pay(alice, Wallet.new().address, COIN)                  # 同じ出力を使う
    chain.submit_tx(tx1)
    with pytest.raises(InvalidBlock, match="二重支払い"):
        chain.submit_tx(tx2)
    assert list(chain.mempool) == [tx1.txid]


def test_pay_skips_outputs_used_in_mempool(funded):
    chain, alice, first = funded
    chain.mine_block(alice.address)
    tx1 = chain.pay(alice, Wallet.new().address, COIN)
    chain.submit_tx(tx1)
    tx2 = chain.pay(alice, Wallet.new().address, COIN)                  # もう 1 つの出力が選ばれる
    assert {(i.prev_txid, i.index) for i in tx1.inputs}.isdisjoint((i.prev_txid, i.index) for i in tx2.inputs)
    chain.submit_tx(tx2)
    with pytest.raises(ValueError, match="残高不足"):
        chain.pay(alice, Wallet.new().address, COIN)


# ── 6. コインバースの成熟 ──────────────────────────────────
def test_default_maturity_is_100():
    assert Params().coinbase_maturity == 100


def test_coinbase_cannot_be_spent_until_mature():
    chain, alice, miner = new_chain(maturity=3), Wallet.new(), Wallet.new()
    key = (chain.mine_block(alice.address).txs[0].txid, 0)              # 高さ 1 → 高さ 4 から使える
    early = signed(alice, [key], [TxOut(COIN, miner.address)])
    chain.mine_block(miner.address)                                     # 次は高さ 3
    with pytest.raises(InvalidBlock, match="未成熟"):
        chain.submit_tx(early)
    with pytest.raises(ValueError, match="残高不足"):
        chain.pay(alice, miner.address, COIN)
    with pytest.raises(InvalidBlock, match="未成熟"):
        chain.add_block(build(chain, [coinbase(3, 50 * COIN, miner.address), early]))
    chain.mine_block(miner.address)                                     # 次は高さ 4
    chain.submit_tx(early)


# ── 7. リオーグ ────────────────────────────────────────────
def test_reorged_out_transactions_return_to_mempool():
    chain, alice, bob, miner = new_chain(), Wallet.new(), Wallet.new(), Wallet.new()
    chain.mine_block(alice.address)
    fork = chain.tip
    tx1 = chain.pay(alice, bob.address, 20 * COIN)
    chain.submit_tx(tx1)
    chain.mine_block(miner.address)
    tx2 = chain.pay(bob, miner.address, 5 * COIN)                       # tx1 の出力を使う(順番どおりに戻す必要がある)
    chain.submit_tx(tx2)
    chain.mine_block(miner.address)
    b = fork
    for _ in range(3):
        b = chain.mine_block(miner.address, parent=b).id
    assert chain.tip == b
    assert list(chain.mempool) == [tx1.txid, tx2.txid]
    chain.mine_block(miner.address)
    assert not chain.mempool and chain.balance(bob.address) == 15 * COIN


# ── 8〜10. 鍵と署名 ─────────────────────────────────────────
def test_signature_for_point_at_infinity_is_rejected():
    z = int.from_bytes(sha256d(b"any message"), "big")
    r = point_mul(z)[0] % N                                             # 公開鍵なし(None)で「検証に通る」署名
    assert not verify(None, sha256d(b"any message"), (r, 1))


def test_verify_rejects_point_not_on_curve():
    h = sha256d(b"m")
    assert not verify((G[0], G[1] + 1), h, sign(1, h))


@pytest.mark.parametrize("raw", [
    b"\x04" + G[0].to_bytes(32, "big"),                                 # 接頭辞が違う
    b"\x02" + (P + 1).to_bytes(32, "big"),                              # x が範囲外
    b"\x02" + (5).to_bytes(32, "big"),                                  # x=5 に対応する点はない
    b"\x02" + G[0].to_bytes(32, "big")[:-1],                            # 長さが違う
    b"",
])
def test_invalid_public_keys_are_rejected(raw):
    with pytest.raises(ValueError):
        pubkey_from_bytes(raw)


@pytest.mark.parametrize("priv", [0, -1, N, N + 1])
def test_private_key_range(priv):
    with pytest.raises(ValueError):
        Wallet(priv)
    with pytest.raises(ValueError):
        sign(priv, sha256d(b"x"))


def test_repr_does_not_leak_private_key():
    w = Wallet(0xDEADBEEF12345)
    assert str(0xDEADBEEF12345) not in repr(w) and "deadbeef" not in repr(w).lower()


def test_high_s_signature_is_rejected(funded):
    h = sha256d(b"hello")
    r, s = sign(7, h)
    assert verify(point_mul(7), h, (r, s)) and not verify(point_mul(7), h, (r, N - s))

    chain, alice, key = funded                                          # ブロックに入れても拒否される
    tx = signed(alice, [key], [TxOut(COIN, alice.address)])
    s = int.from_bytes(tx.inputs[0].sig[32:], "big")
    tx.inputs[0].sig = tx.inputs[0].sig[:32] + (N - s).to_bytes(32, "big")
    with pytest.raises(InvalidBlock, match="署名"):
        chain.add_block(build(chain, [coinbase(2, 50 * COIN, alice.address), tx]))


def test_coinbase_signature_fields_must_be_empty(funded):
    chain, alice, _ = funded
    cb = coinbase(2, 50 * COIN, alice.address)
    cb.inputs[0].sig = b"junk"                                          # txid に含まれないので、同じ ID の別ブロックになる
    with pytest.raises(InvalidBlock, match="署名欄"):
        chain.add_block(build(chain, [cb]))


def test_rfc6979_public_vector():
    """secp256k1 + SHA-256 の公開ベクトル(秘密鍵 1、"Satoshi Nakamoto")。"""
    import hashlib
    r, s = sign(1, hashlib.sha256(b"Satoshi Nakamoto").digest())
    assert r == 0x934B1EA10A4B3C1757E2B0C017D0B6143CE3C9A7E6A4A49860D7A6AB210EE3D8
    assert s == 0x2442CE9D2B916064108014783E923EC36B49743E2FFA1C4496F01A512AAFD9E5


# ── 11. SPV ────────────────────────────────────────────────
def test_spv_rejects_internal_nodes_and_empty_branch():
    chain, w = new_chain(), Wallet.new()
    genesis_id = chain.tip
    for _ in range(3):
        chain.mine_block(w.address)
    for k in [k for k, o in chain.utxo().items() if o.address == w.address]:
        chain.submit_tx(signed(w, [k], [TxOut(COIN, w.address)]))
    block = chain.mine_block(w.address)
    assert len(block.txs) == 4
    headers = {b.id: b.header for b in chain.blocks.values()}
    ids = [t.txid for t in block.txs]
    proof = spv.prove(chain, block, ids[0])
    assert all(spv.spv_verify(headers, block.id, t, spv.prove(chain, block, t), genesis_id, chain.p) for t in ids)

    def attack(txid, branch):
        if hasattr(proof, "coinbase"):
            branch = spv.MerkleProof(branch, proof.coinbase, proof.coinbase_branch)
        return spv.spv_verify(headers, block.id, txid, branch, genesis_id, chain.p)

    assert not attack(block.header.merkle[::-1].hex(), [])              # 根そのもの + 空の枝
    node = sha256d(bytes.fromhex(ids[0])[::-1] + bytes.fromhex(ids[1])[::-1])
    assert not attack(node[::-1].hex(), list(proof)[1:])                # 途中のハッシュ
    assert not spv.spv_verify(headers, block.id, ids[0], list(proof), genesis_id, chain.p)   # 深さの証拠がない


def test_spv_single_transaction_block():
    chain = new_chain()
    genesis_id = chain.tip
    block = chain.mine_block(Wallet.new().address)                      # 取引 1 つなら、空の枝が正しい
    headers = {b.id: b.header for b in chain.blocks.values()}
    txid = block.txs[0].txid
    assert spv.spv_verify(headers, block.id, txid, spv.prove(chain, block, txid), genesis_id, chain.p)


# ── 12. UTXO の不変性 ──────────────────────────────────────
def test_mutating_objects_does_not_change_ledger(funded):
    chain, alice, key = funded
    block = chain.mine_block(alice.address)
    block.txs[0].outputs[0].value = 10**12
    assert chain.balance(alice.address) == 100 * COIN
    with pytest.raises(FrozenInstanceError):
        chain.utxo()[key].value = 1
    with pytest.raises(TypeError):
        chain.utxo()[key] = None


# ── 13. パラメータ、報酬、アドレス、bits ───────────────────
@pytest.mark.parametrize("kw", [
    {"retarget_interval": 1}, {"retarget_interval": 0}, {"halving_interval": 0}, {"target_spacing": 0},
    {"subsidy": -1}, {"coinbase_maturity": 0}, {"genesis_bits": 0x2100FFFF},
])
def test_invalid_params_are_rejected(kw):
    with pytest.raises(ValueError):
        Params(**kw)


def test_miner_may_claim_less_than_the_reward():
    chain, w = new_chain(), Wallet.new()
    assert chain.add_block(build(chain, [coinbase(1, 49 * COIN, w.address)]))
    assert chain.balance(w.address) == 49 * COIN


def test_pay_validates_destination_address(funded):
    chain, alice, _ = funded
    good = Wallet.new().address
    typo = good[:-1] + ("2" if good[-1] != "2" else "3")
    for bad in (typo, "", "not an address", good + "0"):
        with pytest.raises(ValueError):
            chain.pay(alice, bad, COIN)
    assert crypto.base58check_decode("1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH") == b"\x00" + crypto.hash160(pubkey_bytes(G))


@pytest.mark.parametrize("bits", [0x1D800000, 0x04FFFFFF, 0x217FFFFF, 0xFF00FFFF, -1, 2**32])
def test_negative_or_overflowing_bits_are_rejected(bits):
    with pytest.raises(ValueError):
        bits_to_target(bits)


# ── 14. 大きな z ───────────────────────────────────────────
def exact_fraction(q: Fraction, z: int) -> float:
    p = 1 - q
    lost = sum(comb(k + z - 1, k) * p**z * q**k * (1 - (q / p) ** (z - k)) for k in range(z))
    return float(1 - lost)


@pytest.mark.parametrize("q,z", [(0.45, 340), (0.45, 600), (0.1, 50), (0.1, 1)])
def test_exact_solution_for_large_z(q, z):
    assert na.attacker_success_probability_exact(q, z) == pytest.approx(exact_fraction(Fraction(str(q)), z), rel=1e-9)


@pytest.mark.parametrize("z", [340, 600, 2000])
def test_whitepaper_formula_does_not_overflow(z):
    assert 0 < na.attacker_success_probability(0.45, z) < na.attacker_success_probability(0.45, z - 1)


def test_whitepaper_is_not_always_lower_than_exact():
    assert na.attacker_success_probability(0.1, 1) > na.attacker_success_probability_exact(0.1, 1) == pytest.approx(0.2)
