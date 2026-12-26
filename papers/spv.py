"""簡易支払い検証 SPV (Bitcoin 白書 §8, Nakamoto 2008)

フルノードでなくても、「ブロックヘッダ(80 バイト)」だけを持ち、
取引が含まれることを「マークル枝」(兄弟ハッシュの列)で確かめられる。

白書 §8 の見積もり: ヘッダは 80 バイト × 6 ブロック/時 × 24 × 365 = 約 4.2 MB/年。

【注意】枝が根につながることだけを見ると、木の途中のハッシュを「取引 ID」と偽る証明も通る
(例: 根そのもの + 空の枝)。取引は必ず木の一番下にあるので、枝の長さが木の深さと同じかも確かめる。
木の深さはヘッダに書かれていないため、中身を見てコインバースだと分かる取引(必ず一番下の左端)と
その枝を証明に含め、その枝の長さを木の深さとする。

枝の根になるヘッダ自体も、ジェネシスまでの連鎖・難易度・PoW を検査してから使う(verified_header_chain)。
"""
import struct
from collections.abc import Mapping

from minibtc.block import Block, Header, merkle_branch, verify_merkle_branch
from minibtc.chain import Chain, Params, retarget_bits
from minibtc.tx import Tx

HEADER_BYTES = 80


def header_bytes_per_year(blocks_per_hour: int = 6) -> int:
    return HEADER_BYTES * blocks_per_hour * 24 * 365


class MerkleProof(list):
    """取引のマークル枝(list そのもの)+ 木の深さを確かめるためのコインバースとその枝。"""

    def __init__(self, branch, coinbase: Tx, coinbase_branch):
        super().__init__(branch)
        self.coinbase = coinbase
        self.coinbase_branch = coinbase_branch


def prove(chain: Chain, block: Block, txid: str) -> MerkleProof:
    """フルノード側: 取引 txid が block に含まれる証明を作る。"""
    ids = [t.txid for t in block.txs]
    return MerkleProof(merkle_branch(ids, ids.index(txid)), block.txs[0], merkle_branch(ids, 0))


def verified_header_chain(headers: Mapping[str, Header], block_id: str, genesis_id: str,
                          params: Params) -> list[Header] | None:
    """block_id からジェネシスまで prev_hash で遡り、全ヘッダを検査する。正しければ古い順の列、不正なら None。

    ジェネシスの ID と params(難易度の規則)は、クライアントが最初から持つ「信頼の起点」。相手から受け取ってはいけない。"""
    ids = [block_id]
    while ids[-1] != genesis_id:                        # ① 連鎖: 途切れずにジェネシスへ届くか
        if ids[-1] not in headers:
            return None
        ids.append(headers[ids[-1]].prev_hash[::-1].hex())
        if len(ids) > len(headers):                     # ID を偽ったヘッダで輪を作られても止まる
            return None
    if genesis_id not in headers:
        return None
    chain: list[Header] = []
    try:
        for height, header_id in enumerate(reversed(ids)):
            header = headers[header_id]
            if header.id != header_id:                  # ② ID は渡された値を信じず、80 バイトから計算し直す
                return None
            if height == 0:
                bits = params.genesis_bits
            elif height % params.retarget_interval:
                bits = chain[-1].bits
            else:
                bits = retarget_bits(params, chain[-params.retarget_interval], chain[-1])
            if header.bits != bits:                     # ③ 難易度: 攻撃者が自分で決めた簡単な target を認めない
                return None
            if not header.meets_target():               # ④ PoW: ハッシュ <= target
                return None
            chain.append(header)
    except (ValueError, struct.error):                  # 80 バイトにできない値
        return None
    return chain


def spv_verify(headers: Mapping[str, Header], block_id: str, txid: str, proof, genesis_id: str,
               params: Params) -> bool:
    """軽量クライアント側: ヘッダと証明だけで、取引の包含を確かめる。取引本体は要らない。

    先にヘッダの鎖(PoW・難易度・連鎖)を検査する。これがないと、誰でも手間なしに偽のヘッダと
    「正しいマークル枝」を作れてしまう。複数の鎖のうち、最も仕事量の多いものを選ぶのは呼び出し側の役目。"""
    if not isinstance(proof, MerkleProof):
        return False
    chain = verified_header_chain(headers, block_id, genesis_id, params)
    if chain is None:
        return False
    root = chain[-1].merkle
    try:
        # コインバースのバイト列の先頭 40 バイトは決まった値(入力 1 個、ゼロの ID、番号)なので、
        # 途中のハッシュ 2 つをつないだものをコインバースに見せかけることはできない
        if not proof.coinbase.is_coinbase():
            return False
        if not all(is_right for _, is_right in proof.coinbase_branch):      # 左端にあるか
            return False
        if not verify_merkle_branch(proof.coinbase.txid, proof.coinbase_branch, root):
            return False
        return len(proof) == len(proof.coinbase_branch) and verify_merkle_branch(txid, proof, root)
    except ValueError:                                                      # 16 進でない ID など
        return False
