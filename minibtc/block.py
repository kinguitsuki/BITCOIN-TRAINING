"""ブロックと Proof of Work、マークル木。

ブロックヘッダは 80 バイト固定(version 4 + 前ブロック 32 + マークル根 32 + 時刻 4 + bits 4 + nonce 4)。
PoW = ヘッダの SHA-256d(を数値と見たもの)が target 以下になる nonce を探すこと。
"""
import struct
from dataclasses import dataclass, field

from .crypto import sha256d
from .tx import Tx


def bits_to_target(bits: int) -> int:
    """compact 表現(例 0x1d00ffff)→ target。指数部 1 バイト + 仮数部 3 バイト。"""
    exp, mant = bits >> 24, bits & 0xFFFFFF
    return mant << (8 * (exp - 3)) if exp > 3 else mant >> (8 * (3 - exp))


def target_to_bits(target: int) -> int:
    exp = (target.bit_length() + 7) // 8
    mant = target >> (8 * (exp - 3)) if exp > 3 else target << (8 * (3 - exp))
    if mant & 0x800000:          # 仮数部の最上位ビットは符号なので、立っていたら桁を 1 つ上げる
        mant >>= 8
        exp += 1
    return (exp << 24) | mant


def merkle_root(txids: list[str]) -> bytes:
    """トランザクション ID を 2 つずつハッシュして根まで畳む。奇数なら最後を複製する(Bitcoin の仕様)。"""
    if not txids:
        return b"\x00" * 32
    level = [bytes.fromhex(t)[::-1] for t in txids]
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        level = [sha256d(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
    return level[0]


def merkle_branch(txids: list[str], index: int) -> list[tuple[bytes, bool]]:
    """index 番目のトランザクションが含まれることの証明(兄弟ハッシュの列)。SPV 検証に使う。
    各要素は (兄弟ハッシュ, 兄弟が右側か)。"""
    level = [bytes.fromhex(t)[::-1] for t in txids]
    branch = []
    while len(level) > 1:
        if len(level) % 2:
            level.append(level[-1])
        sib = index ^ 1
        branch.append((level[sib], sib > index))
        level = [sha256d(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
        index //= 2
    return branch


def verify_merkle_branch(txid: str, branch: list[tuple[bytes, bool]], root: bytes) -> bool:
    h = bytes.fromhex(txid)[::-1]
    for sibling, sibling_is_right in branch:
        h = sha256d(h + sibling) if sibling_is_right else sha256d(sibling + h)
    return h == root


@dataclass
class Header:
    prev_hash: bytes
    merkle: bytes
    time: int
    bits: int
    nonce: int = 0
    version: int = 1

    def serialize(self) -> bytes:
        return struct.pack("<i32s32sIII", self.version, self.prev_hash, self.merkle, self.time, self.bits, self.nonce)

    def hash(self) -> bytes:
        return sha256d(self.serialize())

    @property
    def id(self) -> str:
        return self.hash()[::-1].hex()      # 表示は慣習で逆順

    def meets_target(self) -> bool:
        return int.from_bytes(self.hash(), "little") <= bits_to_target(self.bits)

    def work(self) -> int:
        """このブロックの「仕事量」の目安 = 2^256 / (target+1)。最も仕事量の多い鎖が正しい鎖。"""
        return (1 << 256) // (bits_to_target(self.bits) + 1)


@dataclass
class Block:
    header: Header
    txs: list[Tx] = field(default_factory=list)

    @property
    def id(self) -> str:
        return self.header.id


def mine(header: Header, max_nonce: int = 1 << 32) -> Header:
    """nonce を 0 から増やして、target 以下のハッシュが出るまで繰り返す(総当たり)。"""
    for nonce in range(max_nonce):
        header.nonce = nonce
        if header.meets_target():
            return header
    raise RuntimeError("nonce を使い切りました。time を変えて再試行してください")
