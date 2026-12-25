"""簡易支払い検証 SPV (Bitcoin 白書 §8, Nakamoto 2008)

フルノードでなくても、「ブロックヘッダ(80 バイト)」だけを持ち、
取引が含まれることを「マークル枝」(兄弟ハッシュの列)で確かめられる。

白書 §8 の見積もり: ヘッダは 80 バイト × 6 ブロック/時 × 24 × 365 = 約 4.2 MB/年。
"""
from minibtc.block import Block, merkle_branch, verify_merkle_branch
from minibtc.chain import Chain

HEADER_BYTES = 80


def header_bytes_per_year(blocks_per_hour: int = 6) -> int:
    return HEADER_BYTES * blocks_per_hour * 24 * 365


def prove(chain: Chain, block: Block, txid: str):
    """フルノード側: 取引 txid が block に含まれる証明(マークル枝)を作る。"""
    ids = [t.txid for t in block.txs]
    return merkle_branch(ids, ids.index(txid))


def spv_verify(headers: dict[str, "object"], block_id: str, txid: str, branch) -> bool:
    """軽量クライアント側: ヘッダ(のマークル根)と枝だけで、取引の包含を確かめる。取引本体は要らない。"""
    return verify_merkle_branch(txid, branch, headers[block_id].merkle)
