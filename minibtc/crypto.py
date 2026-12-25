"""暗号部品を、標準ライブラリだけでゼロから実装する(学習用。本番の秘密鍵には使わないこと)。

  - 楕円曲線 secp256k1 の点の足し算・スカラー倍
  - ECDSA の署名と検証(k は RFC 6979 の決定的な作り方)
  - 公開鍵 → アドレス(SHA-256 → RIPEMD-160 → Base58Check)

学習用の注意: Python の整数演算は一定時間ではないため、サイドチャネル攻撃には無防備です。
"""
import hashlib
import hmac

# secp256k1 のパラメータ  y^2 = x^3 + 7  (mod P)
P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8,
)
Point = tuple[int, int] | None   # None は無限遠点(足し算の単位元)


def sha256d(b: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(b).digest()).digest()


def hash160(b: bytes) -> bytes:
    return hashlib.new("ripemd160", hashlib.sha256(b).digest()).digest()


def point_add(a: Point, b: Point) -> Point:
    if a is None:
        return b
    if b is None:
        return a
    (x1, y1), (x2, y2) = a, b
    if x1 == x2 and (y1 + y2) % P == 0:
        return None
    if a == b:
        lam = 3 * x1 * x1 * pow(2 * y1, -1, P) % P
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, P) % P
    x3 = (lam * lam - x1 - x2) % P
    return x3, (lam * (x1 - x3) - y1) % P


def point_mul(k: int, point: Point = G) -> Point:
    """double-and-add。k·point を求める。"""
    result: Point = None
    addend = point
    while k:
        if k & 1:
            result = point_add(result, addend)
        addend = point_add(addend, addend)
        k >>= 1
    return result


def pubkey_bytes(point: Point) -> bytes:
    """圧縮公開鍵(33 バイト): y の偶奇 + x。"""
    x, y = point
    return bytes([2 + (y & 1)]) + x.to_bytes(32, "big")


def is_on_curve(point: Point) -> bool:
    """無限遠点(None)でなく、座標が範囲内で、曲線の式を満たすか。"""
    if point is None:
        return False
    x, y = point
    return 0 <= x < P and 0 <= y < P and (y * y - x**3 - 7) % P == 0


def pubkey_from_bytes(b: bytes) -> Point:
    """圧縮公開鍵を点に戻す。形式・範囲・曲線上のどれかに違反したら ValueError。"""
    if len(b) != 33 or b[0] not in (2, 3):
        raise ValueError("圧縮公開鍵は 02/03 で始まる 33 バイト")
    x = int.from_bytes(b[1:], "big")
    if x >= P:
        raise ValueError("公開鍵の x 座標が範囲外")
    y = pow((x**3 + 7) % P, (P + 1) // 4, P)     # P ≡ 3 (mod 4) なので平方根はこの式
    if not is_on_curve((x, y)):                  # 平方根が存在しない x もある(約半分)
        raise ValueError("公開鍵が曲線上にない")
    if (y & 1) != (b[0] & 1):
        y = P - y
    return x, y


def _rfc6979_k(priv: int, z: int) -> int:
    """RFC 6979: 秘密鍵とメッセージのハッシュから、決定的な k を作る(乱数の失敗で鍵が漏れない)。"""
    x = priv.to_bytes(32, "big")
    h1 = (z % N).to_bytes(32, "big")             # RFC の bits2octets(位数で割った余り)
    v, k = b"\x01" * 32, b"\x00" * 32
    k = hmac.new(k, v + b"\x00" + x + h1, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()
    k = hmac.new(k, v + b"\x01" + x + h1, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()
    while True:
        v = hmac.new(k, v, hashlib.sha256).digest()
        cand = int.from_bytes(v, "big")
        if 1 <= cand < N:
            return cand
        k = hmac.new(k, v + b"\x00", hashlib.sha256).digest()
        v = hmac.new(k, v, hashlib.sha256).digest()


def check_private_key(priv: int) -> None:
    if not isinstance(priv, int) or not 1 <= priv < N:
        raise ValueError("秘密鍵は 1 以上 N 未満の整数")      # 値そのものはメッセージに出さない


def sign(priv: int, msg_hash: bytes) -> tuple[int, int]:
    check_private_key(priv)
    z = int.from_bytes(msg_hash, "big")
    k = _rfc6979_k(priv, z)
    r = point_mul(k)[0] % N
    s = pow(k, -1, N) * (z + r * priv) % N
    if s > N // 2:           # low-s に正規化(署名の改変可能性を減らす。Bitcoin の標準ルール)
        s = N - s
    return r, s


def verify(pub: Point, msg_hash: bytes, sig: tuple[int, int]) -> bool:
    """署名を検証する。high-s(s > N/2)は拒否する。

    (r, s) が正しければ (r, N−s) も数学的には正しい。両方を認めると、秘密鍵を持たない第三者が
    署名を書き換えられるため、片方だけに決める(Bitcoin では中継の標準ルール)。"""
    if not is_on_curve(pub):     # None(無限遠点)を通すと、誰でも署名を偽造できる
        return False
    r, s = sig
    if not (1 <= r < N and 1 <= s <= N // 2):
        return False
    z = int.from_bytes(msg_hash, "big")
    w = pow(s, -1, N)
    pt = point_add(point_mul(z * w % N), point_mul(r * w % N, pub))
    return pt is not None and pt[0] % N == r


_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def base58check(payload: bytes) -> str:
    data = payload + sha256d(payload)[:4]
    num = int.from_bytes(data, "big")
    out = ""
    while num:
        num, rem = divmod(num, 58)
        out = _B58[rem] + out
    return "1" * (len(data) - len(data.lstrip(b"\x00"))) + out


def base58check_decode(text: str) -> bytes:
    """Base58Check を復号し、チェックサムを確かめて中身を返す。打ち間違いなどは ValueError。"""
    num = 0
    for ch in text:
        digit = _B58.find(ch)
        if digit < 0:
            raise ValueError(f"Base58 にない文字: {ch!r}")
        num = num * 58 + digit
    zeros = len(text) - len(text.lstrip("1"))
    data = b"\x00" * zeros + num.to_bytes((num.bit_length() + 7) // 8, "big")
    if len(data) < 5 or sha256d(data[:-4])[:4] != data[-4:]:
        raise ValueError("アドレスのチェックサムが合わない")
    return data[:-4]


def check_address(address: str) -> None:
    """メインネットの P2PKH アドレス(0x00 + 20 バイト)でなければ ValueError。"""
    payload = base58check_decode(address)
    if len(payload) != 21 or payload[0] != 0:
        raise ValueError("P2PKH アドレスではない")


def address_from_pubkey(pub: bytes) -> str:
    return base58check(b"\x00" + hash160(pub))      # 0x00 = メインネットの P2PKH
