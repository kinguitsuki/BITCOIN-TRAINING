"""ブロックチェーン本体: 検証ルール、UTXO 集合、最長(最大仕事量)鎖の選択、リオーグ、採掘。

学習用に省略していること: ネットワーク(P2P)、スクリプト言語(支払い条件は「署名が合う」だけ)、
タイムスタンプの厳密な検証(過去 11 ブロックの中央値など)、ブロックサイズ制限、永続化。
"""
from dataclasses import dataclass

from .block import Block, Header, bits_to_target, merkle_root, mine, target_to_bits
from .tx import COIN, Tx, TxOut, coinbase
from .wallet import Wallet

MAX_TARGET = bits_to_target(0x207FFFFF)
BURN_ADDRESS = "1BitcoinEaterAddressDontSendf59kuE"      # 誰も秘密鍵を持たないアドレス(ジェネシス用)


class InvalidBlock(Exception):
    pass


@dataclass
class Params:
    subsidy: int = 50 * COIN
    halving_interval: int = 210_000        # このブロック数ごとに報酬が半分になる
    retarget_interval: int = 2016          # このブロック数ごとに難易度を調整する
    target_spacing: int = 600              # 目標のブロック間隔(秒)
    genesis_bits: int = 0x207FFFFF         # 学習用: Python で数ミリ秒で掘れる簡単さ


class Chain:
    def __init__(self, params: Params | None = None):
        self.p = params or Params()
        self.blocks: dict[str, Block] = {}
        self.height: dict[str, int] = {}
        self.work: dict[str, int] = {}
        self._utxo: dict[str, dict[tuple[str, int], TxOut]] = {}     # ブロックごとの UTXO スナップショット
        self.mempool: dict[str, Tx] = {}
        g = self._make_genesis()
        self.blocks[g.id], self.height[g.id], self.work[g.id] = g, 0, g.header.work()
        self._utxo[g.id] = {(g.txs[0].txid, 0): g.txs[0].outputs[0]}
        self.tip = g.id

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

    def utxo(self, tip: str | None = None) -> dict[tuple[str, int], TxOut]:
        return self._utxo[tip or self.tip]

    def balance(self, address: str) -> int:
        return sum(o.value for o in self.utxo().values() if o.address == address)

    def expected_bits(self, parent_id: str) -> int:
        """次のブロックの難易度。retarget_interval ごとに、実際の所要時間と目標の比で調整する。"""
        parent = self.blocks[parent_id]
        next_height = self.height[parent_id] + 1
        if next_height % self.p.retarget_interval:
            return parent.header.bits
        first_id = parent_id
        for _ in range(self.p.retarget_interval - 1):
            first_id = self.blocks[first_id].header.prev_hash[::-1].hex()
        actual = parent.header.time - self.blocks[first_id].header.time
        expected = self.p.target_spacing * (self.p.retarget_interval - 1)
        actual = max(expected // 4, min(actual, expected * 4))            # 急な変化は 1/4〜4 倍に制限
        new_target = min(bits_to_target(parent.header.bits) * actual // expected, MAX_TARGET)
        return target_to_bits(new_target)

    # ── 検証 ────────────────────────────────────────────────────
    def _apply_txs(self, utxo: dict, txs: list[Tx], height: int) -> int:
        """txs を utxo に適用し、手数料の合計を返す。不正なら InvalidBlock。utxo は書き換わる。"""
        fees = 0
        for n, tx in enumerate(txs):
            if tx.is_coinbase():
                if n != 0:
                    raise InvalidBlock("コインバースは先頭の 1 つだけ")
                continue
            in_sum = 0
            seen = set()
            for idx, i in enumerate(tx.inputs):
                key = (i.prev_txid, i.index)
                if key in seen:
                    raise InvalidBlock("同じ出力を 1 つのトランザクションで 2 回使っている")
                seen.add(key)
                prev = utxo.pop(key, None)                  # 取り出す = 使用済みにする
                if prev is None:
                    raise InvalidBlock(f"存在しない/使用済みの出力: {key[0][:8]}…:{key[1]}(二重支払い)")
                if not tx.verify_input(idx, prev.address):
                    raise InvalidBlock("署名が不正")
                in_sum += prev.value
            out_sum = sum(o.value for o in tx.outputs)
            if any(o.value <= 0 for o in tx.outputs) or out_sum > in_sum:
                raise InvalidBlock("出力の合計が入力を超えている")
            fees += in_sum - out_sum
            for k, o in enumerate(tx.outputs):
                utxo[(tx.txid, k)] = o
        if not txs or not txs[0].is_coinbase():
            raise InvalidBlock("先頭はコインバース")
        return fees

    def add_block(self, block: Block) -> bool:
        """検証して追加する。最大仕事量の鎖が変わったら True(リオーグを含む)。"""
        if block.id in self.blocks:
            return False
        parent_id = block.header.prev_hash[::-1].hex()
        if parent_id not in self.blocks:
            raise InvalidBlock("親ブロックが不明")
        h = self.height[parent_id] + 1
        if not block.header.meets_target():
            raise InvalidBlock("PoW が target を満たしていない")
        if block.header.bits != self.expected_bits(parent_id):
            raise InvalidBlock("難易度(bits)が規則と違う")
        if block.header.time <= self.blocks[parent_id].header.time:
            raise InvalidBlock("時刻が親より前")
        if block.header.merkle != merkle_root([t.txid for t in block.txs]):
            raise InvalidBlock("マークル根が一致しない")
        utxo = dict(self._utxo[parent_id])
        fees = self._apply_txs(utxo, block.txs, h)
        cb = block.txs[0]
        if sum(o.value for o in cb.outputs) != self.subsidy(h) + fees:
            raise InvalidBlock("コインバースの金額が 報酬+手数料 と違う")
        for k, o in enumerate(cb.outputs):
            utxo[(cb.txid, k)] = o
        self.blocks[block.id], self.height[block.id] = block, h
        self.work[block.id] = self.work[parent_id] + block.header.work()
        self._utxo[block.id] = utxo
        if self.work[block.id] > self.work[self.tip]:
            self.tip = block.id
            self.mempool = {k: t for k, t in self.mempool.items() if self._still_valid(t)}
            return True
        return False

    def _still_valid(self, tx: Tx) -> bool:
        try:
            self._apply_txs_single(dict(self.utxo()), tx)
            return True
        except InvalidBlock:
            return False

    def _apply_txs_single(self, utxo: dict, tx: Tx) -> None:
        self._apply_txs(utxo, [coinbase(0, 0, BURN_ADDRESS), tx], 0)

    # ── 取引と採掘 ────────────────────────────────────────────────
    def submit_tx(self, tx: Tx) -> None:
        """メモリプール(まだ掘られていない取引の待機場所)に入れる。検証に通らなければ例外。"""
        self._apply_txs_single(dict(self.utxo()), tx)
        self.mempool[tx.txid] = tx

    def pay(self, wallet: Wallet, to: str, amount: int, fee: int = 0) -> Tx:
        """wallet の UTXO から amount を to へ送る取引を作って署名する。おつりは自分のアドレスへ。"""
        from .tx import TxIn
        mine_utxos = [(k, o) for k, o in self.utxo().items() if o.address == wallet.address]
        chosen, total = [], 0
        for k, o in sorted(mine_utxos, key=lambda x: -x[1].value):
            chosen.append((k, o)); total += o.value
            if total >= amount + fee:
                break
        if total < amount + fee:
            raise ValueError("残高不足")
        tx = Tx([TxIn(k[0], k[1]) for k, _ in chosen], [TxOut(amount, to)])
        if total - amount - fee > 0:
            tx.outputs.append(TxOut(total - amount - fee, wallet.address))
        for i in range(len(tx.inputs)):
            tx.sign_input(i, wallet.priv)
        return tx

    def mine_block(self, miner: str, now: int | None = None, parent: str | None = None) -> Block:
        """メモリプールの取引を詰めて、コインバースを付け、PoW を解いて追加する。"""
        parent = parent or self.tip
        h = self.height[parent] + 1
        utxo = dict(self._utxo[parent])
        txs, fees = [], 0
        for tx in list(self.mempool.values()):
            trial = dict(utxo)
            try:
                f = self._apply_txs(trial, [coinbase(0, 0, BURN_ADDRESS), tx], h)
            except InvalidBlock:
                continue
            utxo, fees = trial, fees + f
            txs.append(tx)
        cb = coinbase(h, self.subsidy(h) + fees, miner)
        all_txs = [cb] + txs
        t = max(now or self.blocks[parent].header.time + self.p.target_spacing, self.blocks[parent].header.time + 1)
        header = Header(bytes.fromhex(parent)[::-1], merkle_root([x.txid for x in all_txs]), t, self.expected_bits(parent))
        block = Block(mine(header), all_txs)
        self.add_block(block)
        return block
