"""ウォレット = 秘密鍵を持ち、署名できる人。残高はチェーンの UTXO から数える(ウォレットは持たない)。"""
import secrets
from dataclasses import dataclass, field

from .crypto import N, address_from_pubkey, check_private_key, point_mul, pubkey_bytes


@dataclass
class Wallet:
    priv: int = field(repr=False)      # print やログ、例外の表示に秘密鍵を出さない

    def __post_init__(self):
        check_private_key(self.priv)

    @classmethod
    def new(cls) -> "Wallet":
        return cls(secrets.randbelow(N - 1) + 1)

    @property
    def pubkey(self) -> bytes:
        return pubkey_bytes(point_mul(self.priv))

    @property
    def address(self) -> str:
        return address_from_pubkey(self.pubkey)
