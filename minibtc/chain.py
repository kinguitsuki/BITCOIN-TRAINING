"""ブロックチェーン本体: 検証ルール、UTXO 集合、最長(最大仕事量)鎖の選択、リオーグ、採掘。

学習用に省略していること: ネットワーク(P2P)、スクリプト言語(支払い条件は「署名が合う」だけ)、
ブロックサイズ制限、署名へのコミット(Segwit の witness commitment)、永続化。
"""
import copy
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

from .block import (Block, Header, bits_to_target, merkle_has_duplicate_pair, merkle_root, mine,
                    target_to_bits)
from .crypto import check_address
from .tx import COIN, MAX_MONEY, Tx, TxIn, TxOut, coinbase, height_memo
from .wallet import Wallet

MAX_TARGET = bits_to_target(0x207FFFFF)
MAX_FUTURE_SECONDS = 2 * 60 * 60                         # 現在時刻より 2 時間を超えて未来のブロックは拒否
MEDIAN_TIME_SPAN = 11                                    # 時刻の下限 = 直近 11 ブロックの中央値(MTP)
BURN_ADDRESS = "1BitcoinEaterAddressDontSendf59kuE"      # 誰も秘密鍵を持たないアドレス(ジェネシス用)


class InvalidBlock(Exception):
    pass


@dataclass(frozen=True)
class Params:
    subsidy: int = 50 * COIN
    halving_interval: int = 210_000        # このブロック数ごとに報酬が半分になる
    retarget_interval: int = 2016          # このブロック数ごとに難易度を調整する
    target_spacing: int = 600              # 目標のブロック間隔(秒)
    genesis_bits: int = 0x207FFFFF         # 学習用: Python で数ミリ秒で掘れる簡単さ
    coinbase_maturity: int = 100           # コインバースは、このブロック数だけ深くなるまで使えない

    def __post_init__(self):
        if not 0 <= self.subsidy <= MAX_MONEY:
            raise ValueError("subsidy が範囲外")
        if self.halving_interval < 1 or self.target_spacing < 1 or self.coinbase_maturity < 1:
            raise ValueError("halving_interval / target_spacing / coinbase_maturity は 1 以上")
        if self.retarget_interval < 2:     # 1 だと「区間の長さ」が 0 になり、比が計算できない
            raise ValueError("retarget_interval は 2 以上")
        if not 0 < bits_to_target(self.genesis_bits) <= MAX_TARGET:
            raise ValueError("genesis_bits が範囲外")


@dataclass(frozen=True)
class Utxo:
    """未使用の出力 1 つ。取引とは別の、書き換えられない記録として持つ
    (取引のオブジェクトを後から書き換えられても、残高が変わらないようにするため)。"""
    value: int
    address: str
    height: int                            # 作られたブロックの高さ
    is_coinbase: bool = False


OutPoint = tuple[str, int]


def retarget_bits(p: Params, first: Header, last: Header) -> int:
    """難易度調整: 区間の最初と最後のヘッダの時刻から、次の区間の bits を決める。
    ヘッダだけで計算できるので、フルノード(Chain)と軽量クライアント(papers/spv.py)が同じ規則を使う。"""
    expected = p.target_spacing * (p.retarget_interval - 1)
    actual = max(expected // 4, 1, min(last.time - first.time, expected * 4))   # 急な変化は 1/4〜4 倍に制限
    new_target = min(bits_to_target(last.bits) * actual // expected, MAX_TARGET)
    return target_to_bits(max(new_target, 1))


class Chain:
    def __init__(self, params: Params | None = None, clock: Callable[[], float] = time.time):
        self.p = params or Params()
        self.clock = clock                                               # 現在時刻。テストでは差し替える
        self.blocks: dict[str, Block] = {}
        self.height: dict[str, int] = {}
        self.work: dict[str, int] = {}
        self._utxo: dict[str, dict[OutPoint, Utxo]] = {}                 # ブロックごとの UTXO スナップショット
        self.mempool: dict[str, Tx] = {}
        g = self._make_genesis()
        self.blocks[g.id], self.height[g.id], self.work[g.id] = g, 0, g.header.work()
        self._utxo[g.id] = {}
        self._add_outputs(self._utxo[g.id], g.txs[0], 0)
        self.tip = g.id
        self._mempool_view = dict(self._utxo[g.id])                      # tip の UTXO に mempool を適用したもの

    # ── 基本の問い合わせ ─────────────────────────────────────────
    def _make_genesis(self) -> Block:
        cb = coinbase(0, self.p.subsidy, BURN_ADDRESS)
        h = Header(b"\x00" * 32, merkle_root([cb.txid]), time=1_700_000_000, bits=self.p.genesis_bits)
        return Block(mine(h), [cb])

    def subsidy(self, height: int) -> int:
        return self.p.subsidy >> (height // self.p.halving_interval)      # 半減期ごとに右シフト = 半分

    def chain_ids(self, tip: str | None = None) -> list[str]:
        """tip から遡った ID の列(新しい順)。"""
        out, cur = [], tip or self.tip
        while cur != "00" * 32:
            out.append(cur)
            cur = self.blocks[cur].header.prev_hash[::-1].hex()
            if cur not in self.blocks:
                break
        return out

    def utxo(self, tip: str | None = None) -> Mapping[OutPoint, Utxo]:
        return MappingProxyType(self._utxo[tip or self.tip])              # 読み取り専用で渡す

    def balance(self, address: str) -> int:
        """確定済みの残高。まだ成熟していない(使えない)コインバースも含む。"""
        return sum(o.value for o in self.utxo().values() if o.address == address)

    def spendable(self, address: str) -> list[tuple[OutPoint, Utxo]]:
        """次のブロックで使える確定済みの出力。未成熟のコインバースと、mempool で使用中のものを除く。"""
        next_height = self.height[self.tip] + 1
        return [(k, o) for k, o in self.utxo().items()
                if o.address == address and k in self._mempool_view and self._is_mature(o, next_height)]

    def _is_mature(self, o: Utxo, spend_height: int) -> bool:
        return not o.is_coinbase or spend_height - o.height >= self.p.coinbase_maturity

    def median_time_past(self, block_id: str) -> int:
        """block_id までの直近 11 ブロックの時刻の中央値。次のブロックはこれより後でなければならない。"""
        times = []
        while block_id in self.blocks and len(times) < MEDIAN_TIME_SPAN:
            header = self.blocks[block_id].header
            times.append(header.time)
            block_id = header.prev_hash[::-1].hex()
        return sorted(times)[len(times) // 2]

    def _check_time(self, t: int, parent_id: str) -> None:
        if t <= self.median_time_past(parent_id):
            raise InvalidBlock("時刻が直近 11 ブロックの中央値以前")
        if t > self.clock() + MAX_FUTURE_SECONDS:
            raise InvalidBlock("時刻が未来すぎる(現在 + 2 時間まで)")

    def expected_bits(self, parent_id: str) -> int:
        """次のブロックの難易度。retarget_interval ごとに、実際の所要時間と目標の比で調整する。"""
        parent = self.blocks[parent_id]
        next_height = self.height[parent_id] + 1
        if next_height % self.p.retarget_interval:
            return parent.header.bits
        first_id = parent_id
        for _ in range(self.p.retarget_interval - 1):
            first_id = self.blocks[first_id].header.prev_hash[::-1].hex()
        return retarget_bits(self.p, self.blocks[first_id].header, parent.header)

    # ── 検証 ────────────────────────────────────────────────────
    @staticmethod
    def _add_outputs(utxo: dict[OutPoint, Utxo], tx: Tx, height: int) -> None:
        txid, is_cb = tx.txid, tx.is_coinbase()
        if any((txid, k) in utxo for k in range(len(tx.outputs))):     # 上書きすると、元の持ち主のコインが消える(BIP 30)
            raise InvalidBlock("未使用の出力と同じ ID の出力を作ろうとしている")
        for k, o in enumerate(tx.outputs):
            utxo[(txid, k)] = Utxo(o.value, o.address, height, is_cb)

    def _apply_tx(self, utxo: dict[OutPoint, Utxo], tx: Tx, height: int) -> int:
        """通常の取引を検証して utxo に適用し、手数料を返す。不正なら InvalidBlock(utxo は変えない)。"""
        try:
            tx.check()
        except ValueError as e:
            raise InvalidBlock(str(e)) from e
        if tx.is_coinbase():
            raise InvalidBlock("コインバースはブロックの先頭の 1 つだけ")
        spent: dict[OutPoint, Utxo] = {}
        for idx, i in enumerate(tx.inputs):
            key = (i.prev_txid, i.index)
            if key in spent:
                raise InvalidBlock("同じ出力を 1 つのトランザクションで 2 回使っている")
            prev = utxo.get(key)
            if prev is None:
                raise InvalidBlock(f"存在しない/使用済みの出力: {key[0][:8]}…:{key[1]}(二重支払い)")
            if not self._is_mature(prev, height):
                raise InvalidBlock(f"コインバースが未成熟({self.p.coinbase_maturity} ブロック待つ)")
            if not tx.verify_input(idx, prev.address):
                raise InvalidBlock("署名が不正")
            spent[key] = prev
        fee = sum(o.value for o in spent.values()) - sum(o.value for o in tx.outputs)
        if fee < 0:
            raise InvalidBlock("出力の合計が入力を超えている")
        self._add_outputs(utxo, tx, height)
        for key in spent:
            del utxo[key]                               # 使用済みにする
        return fee

    def _check_coinbase(self, cb: Tx, height: int) -> None:
        try:
            cb.check()
        except ValueError as e:
            raise InvalidBlock(str(e)) from e
        if cb.memo != height_memo(height):              # 高さを入れないと、別ブロックの報酬と txid が衝突しうる(BIP 34)
            raise InvalidBlock("コインバースの memo がブロックの高さと違う")
        if cb.inputs[0].sig or cb.inputs[0].pubkey:     # txid に含まれない欄なので、空以外を認めると中身違いの同一 ID ができる
            raise InvalidBlock("コインバースの署名欄は空にする")

    def add_block(self, block: Block) -> bool:
        """検証して追加する。最大仕事量の鎖が変わったら True(リオーグを含む)。"""
        try:
            block_id = block.id
            root = merkle_root([t.txid for t in block.txs])
        except ValueError as e:                         # バイト列にできない値(負の金額など)
            raise InvalidBlock(str(e)) from e
        if block_id in self.blocks:
            return False
        parent_id = block.header.prev_hash[::-1].hex()
        if parent_id not in self.blocks:
            raise InvalidBlock("親ブロックが不明")
        h = self.height[parent_id] + 1
        if block.header.bits != self.expected_bits(parent_id):
            raise InvalidBlock("難易度(bits)が規則と違う")
        if not block.header.meets_target():
            raise InvalidBlock("PoW が target を満たしていない")
        self._check_time(block.header.time, parent_id)
        if block.header.merkle != root:
            raise InvalidBlock("マークル根が一致しない")
        if merkle_has_duplicate_pair([t.txid for t in block.txs]):
            raise InvalidBlock("マークル木に複製された取引がある")
        if not block.txs or not block.txs[0].is_coinbase():
            raise InvalidBlock("先頭はコインバース")
        cb = block.txs[0]
        self._check_coinbase(cb, h)
        utxo = dict(self._utxo[parent_id])
        fees = sum(self._apply_tx(utxo, tx, h) for tx in block.txs[1:])
        if sum(o.value for o in cb.outputs) > self.subsidy(h) + fees:     # 少なく受け取るのは自由(差額は失われる)
            raise InvalidBlock("コインバースの金額が 報酬+手数料 を超えている")
        self._add_outputs(utxo, cb, h)
        self.blocks[block_id], self.height[block_id] = copy.deepcopy(block), h    # 呼び出し側の書き換えから切り離す
        self.work[block_id] = self.work[parent_id] + block.header.work()
        self._utxo[block_id] = utxo
        if self.work[block_id] > self.work[self.tip]:
            old_tip, self.tip = self.tip, block_id
            self._rebuild_mempool(self._disconnected_txs(old_tip))
            return True
        return False

    def _disconnected_txs(self, old_tip: str) -> list[Tx]:
        """old_tip から今の tip に乗り換えたとき、本線から外れたブロックの取引(古い順)。"""
        old, new, blocks = old_tip, self.tip, []
        while old != new:                               # 高いほうを 1 つずつ戻し、分岐点で出会う
            if self.height[old] >= self.height[new]:
                blocks.append(self.blocks[old])
                old = self.blocks[old].header.prev_hash[::-1].hex()
            else:
                new = self.blocks[new].header.prev_hash[::-1].hex()
        return [tx for b in reversed(blocks) for tx in b.txs[1:]]

    def _rebuild_mempool(self, returned: list[Tx]) -> None:
        """tip が変わった後、外れた取引と今の mempool を、新しい UTXO に対して入れ直す。
        新しい鎖で確定済み・使用済みになった取引は、ここで落ちる。"""
        candidates = returned + list(self.mempool.values())
        self.mempool, self._mempool_view = {}, dict(self._utxo[self.tip])
        for tx in candidates:
            try:
                self.submit_tx(tx)
            except InvalidBlock:
                pass

    # ── 取引と採掘 ────────────────────────────────────────────────
    def submit_tx(self, tx: Tx) -> None:
        """メモリプール(まだ掘られていない取引の待機場所)に入れる。検証に通らなければ例外。
        すでに待機中の取引と同じ出力を使うものは、二重支払いとして拒否する(先に来たほうを優先)。"""
        try:
            txid = tx.txid
        except ValueError as e:
            raise InvalidBlock(str(e)) from e
        if txid in self.mempool:
            return
        self._apply_tx(self._mempool_view, tx, self.height[self.tip] + 1)
        self.mempool[txid] = copy.deepcopy(tx)

    def pay(self, wallet: Wallet, to: str, amount: int, fee: int = 0) -> Tx:
        """wallet の UTXO から amount を to へ送る取引を作って署名する。おつりは自分のアドレスへ。"""
        check_address(to)                               # 打ち間違えた宛先に送ると、二度と取り戻せない
        if amount <= 0 or fee < 0:
            raise ValueError("送金額は 1 以上、手数料は 0 以上")
        chosen, total = [], 0
        for k, o in sorted(self.spendable(wallet.address), key=lambda x: -x[1].value):
            chosen.append(k); total += o.value
            if total >= amount + fee:
                break
        if total < amount + fee:
            raise ValueError("残高不足(未成熟の報酬と、確認待ちの取引で使用中の分は使えない)")
        tx = Tx([TxIn(*k) for k in chosen], [TxOut(amount, to)])
        if total - amount - fee > 0:
            tx.outputs.append(TxOut(total - amount - fee, wallet.address))
        for i in range(len(tx.inputs)):
            tx.sign_input(i, wallet.priv)
        return tx

    def mine_block(self, miner: str, now: int | None = None, parent: str | None = None) -> Block:
        """メモリプールの取引を詰めて、コインバースを付け、PoW を解いて追加する。"""
        parent = parent or self.tip
        h = self.height[parent] + 1
        if now is None:
            now = min(self.blocks[parent].header.time + self.p.target_spacing, int(self.clock()) + MAX_FUTURE_SECONDS)
        t = max(now, self.median_time_past(parent) + 1)
        self._check_time(t, parent)                     # 拒否されると分かっているブロックは掘らない
        utxo = dict(self._utxo[parent])
        txs, fees = [], 0
        for tx in self.mempool.values():
            try:
                fees += self._apply_tx(utxo, tx, h)
            except InvalidBlock:
                continue
            txs.append(tx)
        all_txs = [coinbase(h, self.subsidy(h) + fees, miner)] + txs
        header = Header(bytes.fromhex(parent)[::-1], merkle_root([x.txid for x in all_txs]), t, self.expected_bits(parent))
        block = Block(mine(header), all_txs)
        self.add_block(block)
        return block
