"""簡易支払い検証 SPV (Bitcoin 白書 §8, Nakamoto 2008)

フルノードでなくても、「ブロックヘッダ(80 バイト)」だけを持ち、
取引が含まれることを「マークル枝」(兄弟ハッシュの列)で確かめられる。

白書 §8 の見積もり: ヘッダは 80 バイト × 6 ブロック/時 × 24 × 365 = 約 4.2 MB/年。

【注意】枝が根につながることだけを見ると、木の途中のハッシュを「取引 ID」と偽る証明も通る
(例: 根そのもの + 空の枝)。取引は必ず木の一番下にあるので、枝の長さが木の深さと同じかも確かめる。
木の深さはヘッダに書かれていないため、中身を見てコインバースだと分かる取引(必ず一番下の左端)と
その枝を証明に含め、その枝の長さを木の深さとする。
"""
from minibtc.block import Block, merkle_branch, verify_merkle_branch
from minibtc.chain import Chain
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


def spv_verify(headers: dict[str, "object"], block_id: str, txid: str, proof) -> bool:
    """軽量クライアント側: ヘッダ(のマークル根)と証明だけで、取引の包含を確かめる。取引本体は要らない。"""
    if block_id not in headers or not isinstance(proof, MerkleProof):
        return False
    root = headers[block_id].merkle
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
