"""トランザクション(UTXO モデル)。

  入力(TxIn)  … 「どの過去の出力(txid, index)を使うか」+ 署名 + 公開鍵
  出力(TxOut) … 「いくら(単位: 最小単位 satoshi)を、どのアドレスへ」

残高という概念はない。あるのは「まだ使われていない出力(UTXO)」の集まり。
"""
import struct
from dataclasses import dataclass, field

from .crypto import address_from_pubkey, pubkey_bytes, pubkey_from_bytes, sha256d, sign, verify, point_mul

COIN = 100_000_000          # 1 BTC = 1 億 satoshi


@dataclass
class TxIn:
    prev_txid: str            # 使う出力を持つトランザクションの ID(16 進)
    index: int                # その何番目の出力か
    sig: bytes = b""          # 署名(r||s, 64 バイト)
    pubkey: bytes = b""       # 圧縮公開鍵(33 バイト)


@dataclass
class TxOut:
    value: int
    address: str


@dataclass
class Tx:
    inputs: list[TxIn] = field(default_factory=list)
    outputs: list[TxOut] = field(default_factory=list)
    memo: bytes = b""         # コインバースの区別用(高さなど)

    def is_coinbase(self) -> bool:
        return len(self.inputs) == 1 and self.inputs[0].prev_txid == "00" * 32

    def _serialize(self, with_sigs: bool) -> bytes:
        out = struct.pack("<I", len(self.inputs))
        for i in self.inputs:
            out += bytes.fromhex(i.prev_txid) + struct.pack("<I", i.index)
            if with_sigs:
                out += struct.pack("<H", len(i.sig)) + i.sig + struct.pack("<H", len(i.pubkey)) + i.pubkey
        out += struct.pack("<I", len(self.outputs))
        for o in self.outputs:
            a = o.address.encode()
            out += struct.pack("<QH", o.value, len(a)) + a
        return out + struct.pack("<H", len(self.memo)) + self.memo

    @property
    def txid(self) -> str:
        return sha256d(self._serialize(with_sigs=False))[::-1].hex()   # 署名を含めない = 署名で ID が変わらない

    def sighash(self) -> bytes:
        """署名する対象。署名欄を空にした全体(簡略化した SIGHASH_ALL)。"""
        return sha256d(self._serialize(with_sigs=False))

    def sign_input(self, index: int, priv: int) -> None:
        r, s = sign(priv, self.sighash())
        self.inputs[index].sig = r.to_bytes(32, "big") + s.to_bytes(32, "big")
        self.inputs[index].pubkey = pubkey_bytes(point_mul(priv))

    def verify_input(self, index: int, expected_address: str) -> bool:
        i = self.inputs[index]
        if len(i.sig) != 64 or len(i.pubkey) != 33:
            return False
        if address_from_pubkey(i.pubkey) != expected_address:   # その UTXO の持ち主の鍵か
            return False
        sig = (int.from_bytes(i.sig[:32], "big"), int.from_bytes(i.sig[32:], "big"))
        return verify(pubkey_from_bytes(i.pubkey), self.sighash(), sig)


def coinbase(height: int, value: int, address: str) -> Tx:
    """採掘者への報酬。入力は存在しない(ゼロの ID)。height を memo に入れて txid の衝突を避ける。"""
    return Tx([TxIn("00" * 32, 0xFFFFFFFF)], [TxOut(value, address)], memo=struct.pack("<I", height))
