"""minibtc と papers を実際に動かして、パラメータの効き方を測る(標準ライブラリだけで動く)。

実行: python scripts/measure_params.py   → docs/data/measurements.json(約 20〜60 秒)
図にするのは scripts/make_param_figures.py。測定と作図を分けているので、図だけ直すときに測り直さなくてよい。

乱数の種と鍵を固定しているので、"environment"(速度)以外の値は、同じ環境で繰り返せば同じになる。
"""
import json
import platform
import random
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from minibtc.block import (Block, Header, bits_to_target, merkle_branch, merkle_root, mine,  # noqa: E402
                           target_to_bits, verify_merkle_branch)
from minibtc.chain import MAX_FUTURE_SECONDS, Chain, InvalidBlock, Params  # noqa: E402
from minibtc.crypto import sha256d  # noqa: E402
from minibtc.tx import COIN, Tx, TxIn, TxOut, coinbase  # noqa: E402
from minibtc.wallet import Wallet  # noqa: E402
from papers import nakamoto_attack as na  # noqa: E402
from papers import selfish_mining as sm  # noqa: E402
from papers import spv  # noqa: E402

OUT = ROOT / "docs" / "data" / "measurements.json"
FAR_FUTURE = 4_000_000_000                       # 仮の現在時刻。時刻の上限に当たらないようにするため
A, B, C = Wallet(1), Wallet(2), Wallet(3)        # 誰でも知っている鍵(再現用)。実際の資産には絶対に使わない


def spend(chain: Chain, wallet: Wallet, key, value: int, to: str) -> Tx:
    """Chain.pay を通さず(= 成熟などの事前チェックなしで)、指定した出力を使う署名済みの取引を作る。"""
    tx = Tx([TxIn(*key)], [TxOut(value, to)])
    tx.sign_input(0, wallet.priv)
    return tx


def verdict(fn) -> str:
    """規則に通れば "ok"、拒否されたら minibtc が出した理由。"""
    try:
        fn()
        return "ok"
    except InvalidBlock as e:
        return str(e)


# ── 1. 一連の流れ ─────────────────────────────────────────────
def measure_flow() -> list[dict]:
    chain = Chain(Params(coinbase_maturity=1), clock=lambda: FAR_FUTURE)
    log = []

    def snap(step, **extra):
        log.append({"step": step, "height": chain.height[chain.tip], "mempool": len(chain.mempool),
                    "A": chain.balance(A.address) / COIN, "B": chain.balance(B.address) / COIN,
                    "C": chain.balance(C.address) / COIN, **extra})

    snap("genesis")
    chain.mine_block(A.address); snap("A mines block 1")
    fork_point = chain.tip
    tx = chain.pay(A, B.address, 12 * COIN, fee=COIN // 10)
    chain.submit_tx(tx); snap("A pays B 12 (fee 0.1): submit_tx")
    chain.mine_block(C.address); snap("C mines block 2a with the payment")
    snap("double spend of the same output: submit_tx",
         result=verdict(lambda: chain.submit_tx(spend(chain, A, (tx.inputs[0].prev_txid, 0), COIN, C.address))))
    b2 = chain.mine_block(C.address, parent=fork_point, now=chain.blocks[chain.tip].header.time + 1)
    snap("fork: block 2b on block 1 (same work, no switch)", switched=chain.tip == b2.id)
    b3 = chain.mine_block(C.address, parent=b2.id)
    snap("block 3b makes branch b heavier: reorg", switched=chain.tip == b3.id, tx_back=tx.txid in chain.mempool)
    chain.mine_block(C.address); snap("block 4b confirms the payment again")
    return log


# ── 2. 難易度と試行回数 ────────────────────────────────────────
def measure_pow(max_zero_bits: int = 14, trials: int = 200) -> dict:
    """target を 1/2 ずつ小さくしながら mine() を実行し、見つかるまでのハッシュ回数(nonce + 1)を数える。"""
    rows, sample, hashes, t0 = [], None, 0, time.perf_counter()
    for k in range(1, max_zero_bits + 1):
        bits = target_to_bits((1 << (256 - k)) - 1)
        tries = []
        for i in range(trials):
            h = mine(Header(b"\x00" * 32, sha256d(f"pow {k} {i}".encode()), time=1_700_000_000, bits=bits))
            tries.append(h.nonce + 1)
        hashes += sum(tries)
        tries.sort()
        rows.append({"zero_bits": k, "bits": f"0x{bits:08x}", "expected": 2**256 / (bits_to_target(bits) + 1),
                     "mean": statistics.fmean(tries), "median": statistics.median(tries),
                     "p10": tries[trials // 10], "p90": tries[trials * 9 // 10], "max": tries[-1]})
        if k == 10:
            sample = tries
    return {"trials": trials, "rows": rows, "sample_zero_bits": 10, "sample": sample,
            "_hashes": hashes, "_seconds": time.perf_counter() - t0}


# ── 3. 難易度調整 ────────────────────────────────────────────
def measure_retarget(interval: int = 64, n_periods: int = 12) -> dict:
    """採掘の計算力を途中で 4 倍にし、また元に戻す。ブロック間隔は「実際に数えた試行回数 ÷ 仮の計算力」。"""
    p = Params(retarget_interval=interval, genesis_bits=target_to_bits((1 << 247) - 1), coinbase_maturity=1)
    chain = Chain(p, clock=lambda: FAR_FUTURE)
    base = 512 / p.target_spacing                # 開始時の難易度(平均 512 回)で、ちょうど 600 秒になる計算力
    up, down, blocks = interval * n_periods // 3, interval * n_periods * 2 // 3, interval * n_periods - 1
    rows, elapsed = [], 0
    t = chain.blocks[chain.tip].header.time
    for h in range(1, blocks + 1):
        rate = base * (4 if up <= h < down else 1)
        t += max(1, round(elapsed))
        blk = chain.mine_block(A.address, now=t)
        elapsed = (blk.header.nonce + 1) / rate  # このブロックを掘るのにかかった時間 → 次のブロックの時刻に効く
        rows.append({"height": h, "rate": rate / base, "work": blk.header.work(), "attempts": blk.header.nonce + 1,
                     "seconds": elapsed})
    periods = []
    for n in range(n_periods):                   # 難易度は、高さが interval の倍数のブロックで変わる
        part = [r for r in rows if r["height"] // interval == n]
        periods.append({"from": part[0]["height"], "to": part[-1]["height"],
                        "mean_seconds": statistics.fmean(r["seconds"] for r in part)})
    return {"interval": interval, "spacing": p.target_spacing, "rate_up_at": up, "rate_down_at": down,
            "rows": rows, "periods": periods}


# ── 4. 成熟・時刻の規則 ──────────────────────────────────────────
def measure_maturity(blocks: int = 130) -> dict:
    """既定値(成熟 100)で A が掘り続け、残高と「使える額」を記録する。高さ 1 の報酬を毎回使ってみる。"""
    chain = Chain(clock=lambda: FAR_FUTURE)
    first = chain.mine_block(A.address)
    key, value = (first.txs[0].txid, 0), first.txs[0].outputs[0].value
    tx = spend(chain, A, key, value, B.address)
    rows = []
    for h in range(1, blocks + 1):
        if h > 1:
            chain.mine_block(A.address)
        utxo = dict(chain.utxo())                # 本体の mempool を変えずに、次の高さで使えるかだけを調べる
        res = verdict(lambda: chain._apply_tx(utxo, tx, h + 1))
        rows.append({"height": h, "balance": chain.balance(A.address) / COIN,
                     "spendable": sum(o.value for _, o in chain.spendable(A.address)) / COIN,
                     "spend_depth": h,          # 使うブロックの高さ(h+1) − 作られた高さ(1)
                     "result": res})
    first_ok = next(r for r in rows if r["result"] == "ok")
    return {"maturity": chain.p.coinbase_maturity, "rows": rows, "first_ok_depth": first_ok["spend_depth"],
            "first_ok_tip": first_ok["height"], "reject_reason": rows[0]["result"]}


def probe_time(chain: Chain, t: int) -> str:
    """時刻 t のブロックを、mine_block の自動補正を通さずに掘って add_block に渡す(chain は変えない)。"""
    trial = Chain(chain.p, clock=chain.clock)
    for bid in reversed(chain.chain_ids()[:-1]):
        trial.add_block(chain.blocks[bid])
    h = trial.height[trial.tip] + 1
    cb = coinbase(h, trial.subsidy(h), A.address)
    header = Header(bytes.fromhex(trial.tip)[::-1], merkle_root([cb.txid]), t, trial.expected_bits(trial.tip))
    return verdict(lambda: trial.add_block(Block(mine(header), [cb])))


def measure_time_rules() -> dict:
    start = 1_700_000_000
    now = start + 11 * 600
    chain = Chain(clock=lambda: now)
    jitter = [0, 420, -300, 900, 60, -240, 3000, 120, -60, 300, -120]   # わざと順序の乱れた時刻にする
    for i, j in enumerate(jitter, 1):
        chain.mine_block(A.address, now=start + i * 600 + j)
    ids = chain.chain_ids()[:11][::-1]
    mtp = chain.median_time_past(chain.tip)
    low = [{"offset": d, "result": probe_time(chain, mtp + d)} for d in range(-3, 4)]
    high = [{"offset": d, "result": probe_time(chain, now + MAX_FUTURE_SECONDS + d)} for d in range(-3, 4)]
    return {"start": start, "now": now, "mtp": mtp, "max_future": MAX_FUTURE_SECONDS,
            "times": [chain.blocks[b].header.time for b in ids], "low": low, "high": high}


# ── 5. マークル木と SPV ─────────────────────────────────────────
def sample_txs(n: int) -> list[Tx]:
    """コインバース 1 つ + 「1 入力・2 出力」の取引 n−1 個。署名は長さだけ本物と同じ詰め物(大きさを測るため)。"""
    txs = [coinbase(1, 50 * COIN, A.address)]
    for i in range(n - 1):
        prev = sha256d(f"prev {i}".encode()).hex()
        txs.append(Tx([TxIn(prev, 0, b"\x01" * 64, b"\x02" * 33)], [TxOut(COIN, B.address), TxOut(COIN, A.address)]))
    return txs


def measure_merkle(n: int = 5, target: int = 2) -> dict:
    ids = [t.txid for t in sample_txs(n)]
    levels, level = [], [bytes.fromhex(t)[::-1] for t in ids]
    while len(level) > 1:                        # merkle_root と同じ手順で、途中の段も残す
        dup = len(level) % 2 == 1
        if dup:
            level.append(level[-1])
        levels.append({"hashes": [x[::-1].hex() for x in level], "duplicated_last": dup})
        level = [sha256d(level[i] + level[i + 1]) for i in range(0, len(level), 2)]
    root = merkle_root(ids)
    assert level[0] == root                      # 図の木が minibtc の計算と同じであること
    levels.append({"hashes": [root[::-1].hex()], "duplicated_last": False})
    branch = merkle_branch(ids, target)
    assert verify_merkle_branch(ids[target], branch, root)
    return {"n": n, "target": target, "levels": levels, "branch": [h[::-1].hex() for h, _ in branch]}


def measure_spv() -> dict:
    real = Tx([TxIn("11" * 32, 0)], [TxOut(COIN, B.address), TxOut(COIN, A.address)])
    real.sign_input(0, A.priv)
    rows, params = [], Params()
    for n in (1, 2, 3, 4, 5, 8, 9, 16, 17, 32, 64, 65, 128, 256, 257, 512, 1024, 1025, 2048, 4096):
        txs = sample_txs(n)
        root = merkle_root([t.txid for t in txs])
        blk = Block(mine(Header(b"\x00" * 32, root, 1_700_000_000, params.genesis_bits)), txs)
        txid = txs[-1].txid
        proof = spv.prove(None, blk, txid)       # prove は chain を参照しない
        # 枝の大きさだけを測るので、このブロック自身をジェネシス(信頼の起点)として渡す
        assert spv.spv_verify({blk.id: blk.header}, blk.id, txid, proof, blk.id, params)
        rows.append({"txs": n, "branch_hashes": len(proof), "branch_bytes": 32 * len(proof),
                     "full_proof_bytes": 32 * (len(proof) + len(proof.coinbase_branch))
                     + len(proof.coinbase._serialize(True)),
                     "txid_list_bytes": 32 * n, "block_bytes": 80 + sum(len(t._serialize(True)) for t in txs)})
    return {"rows": rows, "signed_tx_bytes": len(real._serialize(True)),
            "filler_tx_bytes": len(sample_txs(2)[1]._serialize(True)),
            "header_bytes_per_year": spv.header_bytes_per_year()}


# ── 6. 論文の実装 ─────────────────────────────────────────────
def required_z(fn, q: float, limit: float = 0.001) -> int:
    z = 0
    while fn(q, z) >= limit:
        z += 1
    return z


def measure_nakamoto() -> dict:
    qs = [i / 100 for i in range(1, 50)]
    zs = list(range(0, 31))
    curves = (0.05, 0.10, 0.20, 0.30, 0.40, 0.45)
    return {"qs": qs, "zs": zs,
            "exact": [[na.attacker_success_probability_exact(q, z) for z in zs] for q in qs],
            "curves": [{"q": q, "exact": [na.attacker_success_probability_exact(q, z) for z in zs],
                        "paper": [na.attacker_success_probability(q, z) for z in zs]} for q in curves],
            "simulation": [{"q": q, "z": z, "value": na.simulate(q, z, trials=50_000)}
                           for q in (0.10, 0.20, 0.30) for z in (1, 3, 6)],
            "z_for_0.1pct": [{"q": q, "exact": required_z(na.attacker_success_probability_exact, q),
                              "paper": required_z(na.attacker_success_probability, q)}
                             for q in (0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.35, 0.40)]}


def measure_selfish() -> dict:
    alphas = [round(0.01 * i, 2) for i in range(1, 50)]
    gammas = [round(0.05 * i, 2) for i in range(0, 21)]
    return {"alphas": alphas, "gammas": gammas,
            "revenue": [[sm.analytic_revenue(a, g) for a in alphas] for g in gammas],
            "thresholds": [sm.threshold(g) for g in gammas],
            "simulation": [{"alpha": a, "gamma": g, "value": sm.simulate(a, g, blocks=400_000),
                            "analytic": sm.analytic_revenue(a, g)}
                           for g in (0.0, 0.5, 1.0) for a in (0.1, 0.2, 0.3, 0.4, 0.45)]}


# ── 7. 発行量 ────────────────────────────────────────────────
def measure_supply() -> dict:
    chain = Chain()
    step, h, total, rows = chain.p.halving_interval, 0, 0, []
    while chain.subsidy(h):                      # 同じ報酬が続く区間ごとに足す
        rows.append({"height": h, "subsidy": chain.subsidy(h) / COIN, "issued_before": total / COIN})
        total += chain.subsidy(h) * step
        h += step
    return {"rows": rows, "total_satoshi": total, "eras": len(rows), "last_height": h}


def measure_environment(pow_result: dict) -> dict:
    """速度は PC によって変わる。値の目安として記録するだけ。"""
    tx = Tx([TxIn("11" * 32, 0)], [TxOut(COIN, B.address)])
    reps = 30

    def ms(fn):
        t0 = time.perf_counter()
        for _ in range(reps):
            fn()
        return (time.perf_counter() - t0) / reps * 1000

    sign_ms = ms(lambda: tx.sign_input(0, random.Random(0).getrandbits(255)))
    tx.sign_input(0, A.priv)
    return {"python": platform.python_version(), "hashes_per_second": pow_result.pop("_hashes") / pow_result.pop("_seconds"),
            "sign_input_ms": sign_ms, "verify_input_ms": ms(lambda: tx.verify_input(0, A.address))}


def main() -> None:
    result = {}
    for name, fn in (("flow", measure_flow), ("pow", measure_pow), ("retarget", measure_retarget),
                     ("maturity", measure_maturity), ("time_rules", measure_time_rules), ("merkle", measure_merkle),
                     ("spv", measure_spv), ("nakamoto", measure_nakamoto), ("selfish", measure_selfish),
                     ("supply", measure_supply)):
        t0 = time.perf_counter()
        result[name] = fn()
        print(f"{name:12s} {time.perf_counter() - t0:6.1f} 秒")
    result["environment"] = measure_environment(result["pow"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"→ {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
