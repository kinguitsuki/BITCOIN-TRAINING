"""ミニ Bitcoin のテスト。暗号は既知のテストベクトルで、ルールは攻撃シナリオで確かめる。"""
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from minibtc.block import Block, Header, bits_to_target, merkle_branch, merkle_root, mine, target_to_bits, verify_merkle_branch
from minibtc.chain import Chain, InvalidBlock, Params
from minibtc.crypto import G, N, address_from_pubkey, point_mul, pubkey_bytes, sha256d, sign, verify
from minibtc.tx import COIN, TxIn, TxOut, Tx
from minibtc.wallet import Wallet


# ── 暗号: 既知の値と照らす ─────────────────────────────────
def test_secp256k1_known_vectors():
    assert point_mul(1) == G
    x2, _ = point_mul(2)                       # 2G の x 座標(公開されているテストベクトル)
    assert x2 == 0xC6047F9441ED7D6D3045406E95C07CD85C778E4B8CEF3CA7ABAC09B95C709EE5
    assert point_mul(N) is None                # 位数 N 倍すると無限遠点


def test_address_of_private_key_one():
    # 秘密鍵 1 の圧縮公開鍵のメインネットアドレス(広く知られた値)
    assert address_from_pubkey(pubkey_bytes(point_mul(1))) == "1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH"


def test_ecdsa_sign_verify_and_tamper():
    priv = 0xC0FFEE
    h = sha256d(b"hello")
    sig = sign(priv, h)
    assert verify(point_mul(priv), h, sig)
    assert not verify(point_mul(priv), sha256d(b"hellp"), sig)         # メッセージを変えると失敗
    assert not verify(point_mul(priv + 1), h, sig)                     # 別の鍵では失敗
    assert sign(priv, h) == sig                                        # RFC 6979: 同じ入力は同じ署名
    assert sig[1] <= N // 2                                            # low-s


def test_compact_bits_roundtrip():
    assert bits_to_target(0x1D00FFFF) == 0xFFFF * 256 ** (0x1D - 3)    # Bitcoin のジェネシスの難易度
    for bits in (0x1D00FFFF, 0x207FFFFF, 0x1B0404CB):
        assert target_to_bits(bits_to_target(bits)) == bits


# ── マークル木 ─────────────────────────────────────────────
def test_merkle_branch_proves_inclusion():
    txids = [sha256d(bytes([i])).hex() for i in range(7)]               # 奇数個でも動く
    root = merkle_root(txids)
    for i in range(7):
        assert verify_merkle_branch(txids[i], merkle_branch(txids, i), root)
    assert not verify_merkle_branch(sha256d(b"x").hex(), merkle_branch(txids, 0), root)


# ── チェーン: 正常系 ───────────────────────────────────────
@pytest.fixture
def chain():
    return Chain(Params(halving_interval=5, retarget_interval=4, coinbase_maturity=1))


def test_mining_pays_reward_and_transfer_with_change_and_fee(chain):
    alice, bob = Wallet.new(), Wallet.new()
    chain.mine_block(alice.address)
    assert chain.balance(alice.address) == 50 * COIN
    chain.submit_tx(chain.pay(alice, bob.address, 12 * COIN, fee=COIN // 10))
    chain.mine_block(alice.address)                                    # alice が自分で掘ると手数料も受け取る
    assert chain.balance(bob.address) == 12 * COIN
    assert chain.balance(alice.address) == 50 * COIN + 50 * COIN - 12 * COIN   # 報酬 2 回 − 送金(手数料は戻る)


def test_halving(chain):
    assert chain.subsidy(0) == 50 * COIN and chain.subsidy(4) == 50 * COIN
    assert chain.subsidy(5) == 25 * COIN and chain.subsidy(10) == 12 * COIN + COIN // 2


def test_difficulty_rises_when_blocks_are_too_fast(chain):
    w = Wallet.new()
    before = bits_to_target(chain.blocks[chain.tip].header.bits)
    for _ in range(4):
        chain.mine_block(w.address, now=chain.blocks[chain.tip].header.time + 1)    # 1 秒間隔(目標は 600 秒)
    after = bits_to_target(chain.blocks[chain.tip].header.bits)
    assert after < before                                              # target が下がる = 難しくなる


# ── チェーン: 攻撃を拒否する ───────────────────────────────
def test_double_spend_inside_one_block_is_rejected(chain):
    """同じ出力を使う 2 つの取引を、1 つのブロックに入れて掘っても、ブロックごと拒否される。"""
    from minibtc.tx import coinbase
    alice, bob, carol = Wallet.new(), Wallet.new(), Wallet.new()
    chain.mine_block(alice.address)
    tx1 = chain.pay(alice, bob.address, 10 * COIN)
    tx2 = chain.pay(alice, carol.address, 10 * COIN)                   # 同じ入力
    parent = chain.tip
    cb = coinbase(2, chain.subsidy(2), alice.address)
    txs = [cb, tx1, tx2]
    header = Header(bytes.fromhex(parent)[::-1], merkle_root([t.txid for t in txs]),
                    chain.blocks[parent].header.time + 600, chain.expected_bits(parent))
    with pytest.raises(InvalidBlock, match="二重支払い"):
        chain.add_block(Block(mine(header), txs))


def test_second_spend_of_same_output_is_rejected_after_confirmation(chain):
    alice, bob, carol = Wallet.new(), Wallet.new(), Wallet.new()
    chain.mine_block(alice.address)
    tx1 = chain.pay(alice, bob.address, 10 * COIN)
    tx2 = chain.pay(alice, carol.address, 10 * COIN)                   # 同じ入力
    chain.submit_tx(tx1)
    chain.mine_block(alice.address)                                    # tx1 が確定
    with pytest.raises(InvalidBlock, match="二重支払い"):
        chain.submit_tx(tx2)                                           # 使用済みの出力


def test_forged_signature_is_rejected(chain):
    alice, mallory = Wallet.new(), Wallet.new()
    chain.mine_block(alice.address)
    tx = chain.pay(alice, mallory.address, 10 * COIN)
    thief = Tx([TxIn(i.prev_txid, i.index) for i in tx.inputs], [TxOut(50 * COIN, mallory.address)])
    for k in range(len(thief.inputs)):
        thief.sign_input(k, mallory.priv)                              # 他人の UTXO を自分の鍵で署名
    with pytest.raises(InvalidBlock, match="署名"):
        chain.submit_tx(thief)


def test_cannot_create_money_from_nothing(chain):
    alice, bob = Wallet.new(), Wallet.new()
    chain.mine_block(alice.address)
    tx = chain.pay(alice, bob.address, 10 * COIN)
    tx.outputs[0].value = 60 * COIN                                    # 入力(50)より多く出力
    for k in range(len(tx.inputs)):
        tx.sign_input(k, alice.priv)
    with pytest.raises(InvalidBlock, match="超えている"):
        chain.submit_tx(tx)


def test_greedy_coinbase_is_rejected(chain):
    w = Wallet.new()
    parent = chain.tip
    cb = Tx([TxIn("00" * 32, 0xFFFFFFFF)], [TxOut(51 * COIN, w.address)], memo=(1).to_bytes(4, "little"))   # 報酬 50 のところ 51
    header = Header(bytes.fromhex(parent)[::-1], merkle_root([cb.txid]), chain.blocks[parent].header.time + 600, chain.expected_bits(parent))
    with pytest.raises(InvalidBlock, match="コインバース"):
        chain.add_block(Block(mine(header), [cb]))


def test_tampered_block_fails_pow_or_merkle(chain):
    w = Wallet.new()
    block = chain.mine_block(w.address)
    forged = Block(replace(block.header), [Tx(block.txs[0].inputs, [TxOut(5000 * COIN, w.address)], block.txs[0].memo)])
    with pytest.raises(InvalidBlock):
        Chain(Params(halving_interval=5, retarget_interval=4, coinbase_maturity=1)).add_block(forged)


# ── フォーク: 最大仕事量の鎖が勝つ(リオーグ)───────────────
def test_reorg_to_longer_chain_returns_the_spent_coins(chain):
    alice, bob, miner = Wallet.new(), Wallet.new(), Wallet.new()
    chain.mine_block(alice.address)
    fork_point = chain.tip
    chain.submit_tx(chain.pay(alice, bob.address, 20 * COIN))
    chain.mine_block(miner.address)                                    # 枝 A: alice → bob の送金が入る
    assert chain.balance(bob.address) == 20 * COIN
    # 枝 B: 分岐点から送金なしで 2 ブロック掘る → A より長くなる
    b1 = chain.mine_block(miner.address, parent=fork_point)
    assert chain.balance(bob.address) == 20 * COIN                     # まだ A が最良(同じ長さ)
    chain.mine_block(miner.address, parent=b1.id)
    assert chain.balance(bob.address) == 0                             # B に乗り換え: 送金は「無かったこと」に
    assert chain.balance(alice.address) == 50 * COIN
