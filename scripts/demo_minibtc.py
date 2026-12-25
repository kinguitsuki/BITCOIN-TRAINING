"""ミニ Bitcoin の一連の流れを画面に出すデモ。  実行: python scripts/demo_minibtc.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from minibtc.chain import Chain, InvalidBlock, Params
from minibtc.tx import COIN
from minibtc.wallet import Wallet


def show(chain, names):
    print("   残高: " + " / ".join(f"{n}={chain.balance(w.address) / COIN:g}" for n, w in names.items()))


chain = Chain(Params(halving_interval=5, retarget_interval=4, coinbase_maturity=1))
alice, bob, carol = Wallet.new(), Wallet.new(), Wallet.new()
names = {"alice": alice, "bob": bob, "carol": carol}
print(f"アドレス alice={alice.address}")

print("\n[1] alice がブロックを掘る(報酬 50)")
chain.mine_block(alice.address); show(chain, names)

print("\n[2] alice → bob に 12 送る(手数料 0.1)。bob がその取引を含むブロックを掘る")
chain.submit_tx(chain.pay(alice, bob.address, 12 * COIN, fee=COIN // 10))
chain.mine_block(bob.address); show(chain, names)

print("\n[3] 同じ出力を 2 回使う(二重支払い)を試す")
tx1 = chain.pay(bob, carol.address, 5 * COIN)
tx2 = chain.pay(bob, alice.address, 5 * COIN)
chain.submit_tx(tx1); chain.mine_block(bob.address)
try:
    chain.submit_tx(tx2)
except InvalidBlock as e:
    print(f"   拒否された: {e}")

print("\n[4] 報酬は半減期ごとに半分になる")
print("   高さ別の報酬: " + ", ".join(f"h={h}: {chain.subsidy(h) / COIN:g}" for h in (0, 4, 5, 10, 15)))

print(f"\nチェーンの高さ: {chain.height[chain.tip]}  先頭: {chain.tip[:16]}…")
