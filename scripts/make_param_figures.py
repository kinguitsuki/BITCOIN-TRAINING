"""docs/data/measurements.json(実測値)を図にする。日本語版 *.png と英語版 *.en.png を docs/img/ に書く。

実行: python scripts/measure_params.py       (測り直すときだけ)
      python scripts/make_param_figures.py   (matplotlib が必要)
"""
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
from matplotlib.ticker import FuncFormatter, PercentFormatter

ROOT = Path(__file__).parent.parent
OUT = ROOT / "docs" / "img"
M = json.loads((ROOT / "docs" / "data" / "measurements.json").read_text(encoding="utf-8"))

BLUE, ORANGE, AQUA, RED = "#257de0", "#f47230", "#00b894", "#ec4647"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SEQ = LinearSegmentedColormap.from_list("seq", ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"])
DIV = LinearSegmentedColormap.from_list("div", ["#ec4647", "#efefef", "#257de0"])
RAMP = ["#84b9f3", "#519ced", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]      # 順序のある系列(淡い → 濃い)

LANG = "ja"


def T(ja: str, en: str) -> str:
    return ja if LANG == "ja" else en


def style() -> None:
    plt.rcParams.update({
        "font.family": ["Meiryo", "Yu Gothic", "sans-serif"] if LANG == "ja" else ["Segoe UI", "DejaVu Sans"],
        "font.size": 10, "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
        "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.titlecolor": INK, "text.color": INK,
        "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
        "axes.axisbelow": True, "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 2,
        "legend.frameon": False, "figure.dpi": 100, "savefig.dpi": 140, "axes.unicode_minus": False})


def save(fig, name: str) -> None:
    fig.savefig(OUT / (f"{name}.png" if LANG == "ja" else f"{name}.en.png"), facecolor="white",
                metadata={"Software": None})
    plt.close(fig)


def box(ax, x, y, w, h, title, body="", color=BLUE, fill="#ffffff", mono=True, ts=11, bs=8.6):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.12", fc=fill, ec=color, lw=1.6))
    ax.text(x + w / 2, y + h - 0.16, title, ha="center", va="top", fontsize=ts, fontweight="bold")
    if body:
        ax.text(x + w / 2, y + h - 0.56, body, ha="center", va="top", fontsize=bs, color=INK2, linespacing=1.55)


def arrow(ax, a, b, color=INK2, ls="-", rad=0.0, lw=1.6):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=13, color=color, lw=lw, ls=ls,
                                 connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0))


def fig_flow() -> None:
    fig, ax = plt.subplots(figsize=(13.4, 7.6), layout="constrained")
    ax.set(xlim=(0, 13), ylim=(0.35, 7.75)); ax.axis("off")
    ax.text(0.2, 7.65, T("ビットコインの流れ — minibtc のどの関数が何をするか", "The flow of Bitcoin — which minibtc function does what"),
            fontsize=15, fontweight="bold", va="top")
    # 上段: 取引ができてから、ブロックに入るまで
    y, h = 5.2, 1.75
    box(ax, 0.2, y, 2.9, h, T("① 取引を作る", "1. Create a transaction"),
        T("Chain.pay()\nspendable() で使える UTXO を選ぶ\nTx(inputs=[TxIn], outputs=[TxOut])\nおつりは自分のアドレスへ",
          "Chain.pay()\nspendable() picks usable UTXOs\nTx(inputs=[TxIn], outputs=[TxOut])\nchange goes back to the sender"))
    box(ax, 3.5, y, 2.7, h, T("② 署名する", "2. Sign"),
        T("Tx.sign_input()\nsighash() を ECDSA で署名\ncrypto.sign()(k は RFC 6979)\n鍵は Wallet.priv",
          "Tx.sign_input()\nECDSA over sighash()\ncrypto.sign() (k: RFC 6979)\nkey is Wallet.priv"))
    box(ax, 6.6, y, 2.8, h, T("③ mempool で待つ", "3. Wait in the mempool"),
        T("Chain.submit_tx()\n_apply_tx(): 署名・二重支払い・\n残高・成熟を検査\n通れば Chain.mempool へ",
          "Chain.submit_tx()\n_apply_tx() checks signature,\ndouble spend, amount, maturity\nif valid → Chain.mempool"))
    box(ax, 9.8, y, 3.0, h, T("④ 採掘(PoW)", "4. Mine (PoW)"),
        T("Chain.mine_block()\ncoinbase() + 取引 → merkle_root()\nblock.mine(): nonce を 0 から増やし\nHeader.meets_target() になるまで",
          "Chain.mine_block()\ncoinbase() + txs → merkle_root()\nblock.mine(): nonce = 0, 1, 2, …\nuntil Header.meets_target()"), color=ORANGE)
    for x0, x1 in ((3.1, 3.5), (6.2, 6.6), (9.4, 9.8)):
        arrow(ax, (x0, y + h / 2), (x1, y + h / 2))
    # 中段: 検証
    box(ax, 0.2, 3.45, 12.6, 1.25, T("⑤ ブロックを検証してつなぐ  Chain.add_block()", "5. Validate and connect the block  Chain.add_block()"),
        T("bits = expected_bits() → PoW → 時刻 _check_time()(MTP より後、現在 + 2 時間まで)→ マークル根 → コインバース → 全取引 _apply_tx() → 報酬 ≤ subsidy() + 手数料\n"
          "どれか 1 つでも違反なら InvalidBlock。通れば UTXO 集合を更新し、累積仕事量 work が最大の先端を tip にする",
          "bits = expected_bits() → PoW → time _check_time() (after MTP, at most now + 2 h) → Merkle root → coinbase → every tx _apply_tx() → reward ≤ subsidy() + fees\n"
          "Any violation raises InvalidBlock. Otherwise the UTXO set is updated and the tip becomes the block with the most accumulated work"),
        color=AQUA, bs=9)
    arrow(ax, (11.3, y), (11.3, 4.7))
    # 下段: チェーンとリオルグ(measure_flow の実測値)
    f = M["flow"]
    ax.text(0.2, 3.05, T("⑥ チェーン・承認・リオルグ(実際に動かした記録)", "6. Chain, confirmations and reorg (recorded from an actual run)"),
            fontsize=11, fontweight="bold", va="top")

    def blk(x, yy, name, sub, color, fill="#ffffff"):
        ax.add_patch(FancyBboxPatch((x, yy), 1.75, 0.72, boxstyle="round,pad=0,rounding_size=0.08", fc=fill, ec=color, lw=1.6))
        ax.text(x + 0.875, yy + 0.5, name, ha="center", va="center", fontsize=9.5, fontweight="bold")
        ax.text(x + 0.875, yy + 0.21, sub, ha="center", va="center", fontsize=8, color=INK2)

    blk(0.2, 1.2, T("ジェネシス", "genesis"), "_make_genesis()", INK2)
    blk(2.35, 1.2, "1", T("A が採掘 +50", "A mines +50"), BLUE)
    blk(4.5, 1.9, "2a", T("A→B 12 が承認", "A→B 12 confirmed"), INK2, "#f3f3f3")
    blk(4.5, 0.5, "2b", T("送金なし", "no payment"), BLUE)
    blk(6.65, 0.5, "3b", T("枝 b が重くなる", "branch b is heavier"), BLUE)
    blk(8.8, 0.5, "4b", T("送金を再び承認", "payment again"), BLUE)
    arrow(ax, (2.35, 1.56), (1.95, 1.56)); arrow(ax, (4.5, 2.2), (4.1, 1.7)); arrow(ax, (4.5, 0.9), (4.1, 1.4))
    arrow(ax, (6.65, 0.86), (6.25, 0.86)); arrow(ax, (8.8, 0.86), (8.4, 0.86))
    ax.text(6.4, 2.4, T(f"2a が先端のとき: B の残高 {f[3]['B']:g}(1 承認)\n2b は同じ仕事量なので、先に見た 2a のまま",
                        f"While 2a is the tip: B has {f[3]['B']:g} (1 confirmation)\n2b has equal work, so the first-seen 2a stays"),
            fontsize=8.8, va="center", color=INK2, linespacing=1.5)
    ax.text(6.4, 1.62, T(f"3b でリオルグ: B の残高 {f[6]['B']:g}、送金は mempool に戻る({f[6]['mempool']} 件)",
                         f"Reorg at 3b: B has {f[6]['B']:g}; the payment returns to the mempool ({f[6]['mempool']} tx)"),
            fontsize=8.8, va="center", color=RED, fontweight="bold")
    ax.text(10.7, 0.86, T(f"4b の後: B の残高 {f[7]['B']:g}\n矢印 = prev_hash(親を指す)", f"After 4b: B has {f[7]['B']:g}\narrow = prev_hash (to parent)"),
            fontsize=8.8, va="center", color=INK2, linespacing=1.5)
    save(fig, "btc_flow")


def fig_pow() -> None:
    p, rows = M["pow"], M["pow"]["rows"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.8), layout="constrained")
    k = [r["zero_bits"] for r in rows]
    a.fill_between(k, [r["p10"] for r in rows], [r["p90"] for r in rows], color=BLUE, alpha=0.15, lw=0,
                   label=T("実測の 10〜90% の範囲", "measured 10–90% range"))
    a.plot(k, [r["expected"] for r in rows], color=INK2, lw=1.5, ls="--", label=T("理論値 2²⁵⁶/(target+1)", "theory 2²⁵⁶/(target+1)"))
    a.plot(k, [r["mean"] for r in rows], "o", color=BLUE, ms=7, label=T("実測の平均", "measured mean"))
    a.set_yscale("log", base=2); a.set_xticks(k)
    a.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    a.set(xlabel=T("難易度(target の先頭に並ぶ 0 のビット数)", "difficulty (leading zero bits of the target)"),
          ylabel=T("見つかるまでのハッシュ回数(対数軸)", "hashes until found (log scale)"),
          title=T(f"0 のビットが 1 つ増えるごとに 2 倍(各 {p['trials']} 回採掘)", f"Each extra zero bit doubles the work ({p['trials']} runs each)"))
    a.legend(loc="upper left")
    s, r = p["sample"], next(r for r in rows if r["zero_bits"] == p["sample_zero_bits"])
    w = 512
    b.hist(s, bins=range(0, int(max(s)) + w, w), color=BLUE, rwidth=0.92)
    top = b.get_ylim()[1]
    b.set_ylim(0, top * 1.1)
    for v, name, yy in ((r["median"], T("中央値", "median"), 1.04), (r["mean"], T("平均", "mean"), 0.92)):
        b.plot([v, v], [0, top * yy], color=INK, lw=1.2, ls=":")
        b.text(v + 90, top * yy, f"{name} {v:,.0f}", va="center", fontsize=9.5)
    b.set(xlabel=T("見つかるまでのハッシュ回数", "hashes until found"), ylabel=T("回数", "runs"),
          title=T(f"同じ難易度({p['sample_zero_bits']} ビット)でも運で大きくばらつく(最大 {r['max']:,})",
                  f"Same difficulty ({p['sample_zero_bits']} bits), very different luck (max {r['max']:,})"))
    b.grid(axis="x", visible=False)
    save(fig, "param_pow")


def fig_retarget() -> None:
    d = M["retarget"]
    h = [r["height"] for r in d["rows"]]
    fig, ax = plt.subplots(2, 1, figsize=(10, 6.4), sharex=True, layout="constrained")
    ax[0].step(h, [r["rate"] * 512 for r in d["rows"]], where="post", color=ORANGE,
               label=T("計算力に見合う難易度(目標)", "difficulty that matches the hash power (ideal)"))
    ax[0].step(h, [r["work"] for r in d["rows"]], where="post", color=BLUE,
               label=T("実際の難易度 Header.work()", "actual difficulty Header.work()"))
    ax[0].set(ylabel=T("平均ハッシュ回数", "expected hashes"), ylim=(0, None),
              title=T(f"難易度は {d['interval']} ブロックごとに、計算力の変化を遅れて追いかける",
                      f"Every {d['interval']} blocks the difficulty catches up with the hash power"))
    ax[0].legend(loc="upper left")
    for p in d["periods"]:
        ax[1].bar(p["from"] - 0.5, p["mean_seconds"], width=d["interval"] - 4, align="edge", color=BLUE)
        ax[1].text((p["from"] + p["to"]) / 2, p["mean_seconds"] + 45, f"{p['mean_seconds']:,.0f}", ha="center", va="bottom", fontsize=9,
                   bbox={"fc": "white", "ec": "none", "pad": 0.8}, zorder=4)
    ax[1].axhline(d["spacing"], color=INK, lw=1.2, ls="--")
    ax[1].text(h[-1] + 6, d["spacing"] + 40, T("目標 600 秒", "target 600 s"), va="bottom", fontsize=9)
    ax[1].set(xlabel=T("ブロックの高さ", "block height"), ylabel=T("平均ブロック間隔(秒)", "mean block interval (s)"), xlim=(0, h[-1] + 85), ylim=(0, 1.12 * max(p["mean_seconds"] for p in d["periods"])),
              title=T("計算力が 4 倍の区間は間隔が縮み、調整後に 600 秒付近へ戻る", "Blocks speed up when hash power is 4x, then return to about 600 s"))
    ax[1].grid(axis="x", visible=False)
    for x in (d["rate_up_at"], d["rate_down_at"]):
        for q in ax:
            q.axvline(x - 0.5, color=INK2, lw=1, ls=":")
    fig.text(0.995, 0.002, T("間隔 = 実際に数えた試行回数 ÷ 仮定した計算力(仮想の時計)", "interval = counted hashes ÷ assumed hash power (virtual clock)"),
             ha="right", va="bottom", fontsize=8, color=INK2)
    fig.get_layout_engine().set(rect=(0, 0.03, 1, 0.97))
    save(fig, "param_retarget")


def verdict_dots(ax, rows, xs) -> None:
    ok = [r["result"] == "ok" for r in rows]
    ax.scatter([x for x, o in zip(xs, ok) if o], [1] * sum(ok), s=110, color=BLUE, marker="o", zorder=3)
    ax.scatter([x for x, o in zip(xs, ok) if not o], [0] * (len(ok) - sum(ok)), s=110, color=RED, marker="X", zorder=3)
    ax.set(ylim=(-0.6, 1.6), yticks=[0, 1])
    ax.set_yticklabels([T("✕ 拒否", "✕ rejected"), T("● 受理", "● accepted")])


def fig_rules() -> None:
    m, t = M["maturity"], M["time_rules"]
    fig, ax = plt.subplots(2, 2, figsize=(12.5, 7.4), layout="constrained")
    a, b, c, d = ax.flat
    h = [r["height"] for r in m["rows"]]
    a.plot(h, [r["balance"] for r in m["rows"]], color=ORANGE)
    a.plot(h, [r["spendable"] for r in m["rows"]], color=BLUE)
    a.text(62, 3900, "balance()", ha="right"); a.text(97, 420, "spendable()", ha="right")
    a.set(xlabel=T("チェーンの高さ", "chain height"), ylabel="BTC",
          title=T("成熟 100: 残高はあっても、報酬はすぐには使えない", "Maturity 100: rewards count but cannot be spent yet"))
    rows = [r for r in m["rows"] if 95 <= r["spend_depth"] <= 105]
    verdict_dots(b, rows, [r["spend_depth"] for r in rows])
    b.set_xticks([r["spend_depth"] for r in rows])
    b.set(xlabel=T("使うブロックの高さ − 報酬が作られた高さ", "height of spending block − height of coinbase"),
          title=T(f"コインバースは深さ {m['first_ok_depth']} から使える", f"A coinbase is spendable from depth {m['first_ok_depth']}"))
    mins = [(x - t["start"]) / 60 for x in t["times"]]
    c.plot(range(1, 12), mins, "o", color=BLUE, ms=8)
    mtp = (t["mtp"] - t["start"]) / 60
    i = t["times"].index(t["mtp"])
    c.plot([i + 1], [mtp], "o", ms=15, mfc="none", mec=INK, mew=1.6)
    c.axhline(mtp, color=INK, lw=1.2, ls="--")
    c.text(11.3, mtp - 4, T(f"中央値 MTP = {mtp:.0f} 分", f"median (MTP) = {mtp:.0f} min"), ha="right", va="top")
    c.set_xticks(range(1, 12))
    c.set(xlabel=T("ブロックの高さ(時刻はわざと乱してある)", "block height (timestamps deliberately jittered)"), ylabel=T("時刻(分)", "time (min)"),
          title=T("次のブロックは、直近 11 個の時刻の中央値より後", "The next block must be later than the median of the last 11"))
    xs = [r["offset"] for r in t["low"]] + [r["offset"] + 10 for r in t["high"]]
    verdict_dots(d, t["low"] + t["high"], xs)
    d.set_xticks(xs)
    d.set_xticklabels([f"{r['offset']:+d}" if r["offset"] else "0" for r in t["low"] + t["high"]])
    d.axvline(5, color=AXIS, lw=1)
    d.text(0, 1.42, T("下限: MTP + x 秒", "lower limit: MTP + x s"), ha="center")
    d.text(10, 1.42, T("上限: 現在 + 7200 + x 秒", "upper limit: now + 7200 + x s"), ha="center")
    d.set(xlabel=T("境界からのずれ x(秒)", "offset x from the limit (s)"),
          title=T("時刻の境界を 1 秒ずつ add_block() で確認", "Both limits probed second by second with add_block()"))
    save(fig, "param_rules")


def fig_merkle() -> None:
    m = M["merkle"]
    fig, ax = plt.subplots(figsize=(12, 5.8), layout="constrained")
    ax.set(xlim=(-0.2, 12.6), ylim=(-0.75, 5.0)); ax.axis("off")
    ax.text(0, 4.95, T(f"マークル木: 取引 {m['n']} 個(txid は実際の計算値の先頭 8 桁)", f"Merkle tree of {m['n']} transactions (first 8 hex digits of real txids)"),
            fontsize=13, fontweight="bold", va="top")
    pos, dy, w = [], 1.3, 1.6
    for lv, level in enumerate(m["levels"]):
        n = len(level["hashes"])
        pos.append([(0.8 + 2.0 * i if lv == 0 else (pos[-1][2 * i] + pos[-1][2 * i + 1]) / 2) for i in range(n)]
                   if lv == 0 or 2 * n <= len(pos[-1]) else
                   [(pos[-1][2 * i] + pos[-1][2 * i + 1]) / 2 for i in range(len(pos[-1]) // 2)] + [pos[-1][-1] + 0.8])
    path, idx = [], m["target"]
    for lv in range(len(m["levels"])):
        path.append(idx); idx //= 2
    for lv, level in enumerate(m["levels"]):
        n = len(level["hashes"])
        for i, hx in enumerate(level["hashes"]):
            x, y = pos[lv][i], lv * dy
            dup = level["duplicated_last"] and i == n - 1
            sib = lv < len(m["branch"]) and i == path[lv] ^ 1
            on = i == path[lv]
            ec, fc = (BLUE, "#e6f1fe") if on else (ORANGE, "#fef0e8") if sib else (AXIS, "#ffffff")
            ax.add_patch(FancyBboxPatch((x - w / 2, y), w, 0.62, boxstyle="round,pad=0,rounding_size=0.08", fc=fc, ec=ec,
                                        lw=2 if on or sib else 1.3, ls="--" if dup else "-"))
            name = T("根 merkle_root", "merkle_root") if lv == len(m["levels"]) - 1 else \
                T("複製", "copy") if dup else (f"tx{i}" + (T("(報酬)", " (coinbase)") if i == 0 else "")) if lv == 0 else f"H{lv},{i}"
            ax.text(x, y + 0.44, name, ha="center", va="center", fontsize=9, fontweight="bold")
            ax.text(x, y + 0.18, hx[:8] + "…", ha="center", va="center", fontsize=8.5, color=INK2)
            if lv + 1 < len(m["levels"]):
                px = pos[lv + 1][i // 2]
                ax.plot([x, px], [y + 0.62, y + dy], color=BLUE if on else ORANGE if sib else AXIS, lw=2 if on or sib else 1.2, zorder=0)
    ax.text(0, -0.3, T(f"青 = tx{m['target']} から根まで計算し直す道   橙 = 証明として渡す兄弟ハッシュ {len(m['branch'])} 個(32 バイト × {len(m['branch'])} = {32 * len(m['branch'])} バイト)   破線 = 奇数のとき複製した最後の要素",
                       f"Blue = path recomputed from tx{m['target']} to the root   Orange = {len(m['branch'])} sibling hashes sent as the proof (32 bytes × {len(m['branch'])} = {32 * len(m['branch'])} bytes)   Dashed = last item copied when the count is odd"),
            fontsize=9.5, va="top")
    save(fig, "param_merkle")


def fig_nakamoto() -> None:
    d = M["nakamoto"]
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.2), layout="constrained")
    n = 16
    for c, col in zip(d["curves"], RAMP):
        a.plot(d["zs"][:n], c["exact"][:n], color=col)
        a.plot(d["zs"][:n], c["paper"][:n], color=col, lw=1.2, ls="--")
        y = max(c["exact"][n - 1], 2e-6)
        if c["exact"][n - 1] >= 1e-6:
            a.text(n - 1 + 0.25, y, f"q={c['q']:.2f}", va="center", fontsize=9)
        else:
            i = next(i for i, v in enumerate(c["exact"]) if v < 5e-5)      # 線が下端に抜けるものは、線のすぐ右に書く
            lo, hi = math.log(c["exact"][i - 1]), math.log(c["exact"][i])
            z = i - 1 + (lo - math.log(5e-5)) / (lo - hi)                  # 確率が 5e-5 になる位置(対数で内挿)
            a.text(z + 0.15, 5e-5, f"q={c['q']:.2f}", fontsize=9)
    a.plot([s["z"] for s in d["simulation"]], [s["value"] for s in d["simulation"]], "o", color=ORANGE, ms=7, mec="white", mew=1, zorder=4)
    a.axhline(0.001, color=INK, lw=1, ls=":"); a.text(0.1, 0.00078, "0.1%", va="top", fontsize=9)
    a.plot([], [], color=INK2, label=T("厳密解", "exact")); a.plot([], [], color=INK2, lw=1.2, ls="--", label=T("白書の式(ポアソン近似)", "whitepaper formula (Poisson)"))
    a.plot([], [], "o", color=ORANGE, label=T("シミュレーション(5 万回)", "simulation (50,000 trials)"))
    a.set_yscale("log"); a.set(ylim=(1e-6, 1.5), xlim=(0, n + 1))
    a.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3, fontsize=9)
    a.set(xlabel=T("承認数 z", "confirmations z"), ylabel=T("攻撃者が追いつく確率(対数軸)", "attacker success probability (log scale)"),
          title=T("承認を待つほど、指数的に安全になる", "Safety grows exponentially with confirmations"))
    import numpy as np
    import matplotlib.colors as mc
    z = np.clip(np.array(d["exact"]), 1e-6, 1)
    im = b.pcolormesh(d["zs"], [q * 100 for q in d["qs"]], z, norm=mc.LogNorm(1e-6, 1), cmap=SEQ, shading="nearest", rasterized=True)
    cs = b.contour(d["zs"], [q * 100 for q in d["qs"]], z, levels=[1e-3, 1e-2, 1e-1], colors="white", linewidths=1.6)
    b.clabel(cs, fmt={1e-3: "0.1%", 1e-2: "1%", 1e-1: "10%"}, fontsize=9)
    b.grid(False)
    b.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    b.set(xlabel=T("承認数 z", "confirmations z"), ylabel=T("攻撃者の計算力の割合 q", "attacker share of hash power q"),
          title=T("厳密解のヒートマップ(白線 = 等確率)", "Exact solution (white lines = equal probability)"))
    fig.colorbar(im, ax=b, label=T("成功確率(10⁻⁶ 以下は同じ色)", "success probability (same color below 10⁻⁶)")).outline.set_visible(False)
    save(fig, "param_nakamoto")


def fig_selfish() -> None:
    import numpy as np
    d = M["selfish"]
    al, ga, R = np.array(d["alphas"]), np.array(d["gammas"]), np.array(d["revenue"])
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.2), layout="constrained")
    a.plot(al * 100, al * 100, color=INK2, lw=1.4, ls="--", label=T("正直に掘る(R = α)", "honest mining (R = α)"))
    for g, c in ((0.0, BLUE), (0.5, ORANGE), (1.0, AQUA)):
        i = d["gammas"].index(g)
        a.plot(al * 100, R[i] * 100, color=c, label=T(f"γ = {g:g}(閾値 {d['thresholds'][i]:.1%})", f"γ = {g:g} (threshold {d['thresholds'][i]:.1%})"))
        pts = [s for s in d["simulation"] if s["gamma"] == g]
        a.plot([s["alpha"] * 100 for s in pts], [s["value"] * 100 for s in pts], "o", color=c, ms=8, mec="white", mew=1.2)
    a.set(xlim=(0, 50), ylim=(0, 100), xlabel=T("攻撃者の計算力の割合 α", "attacker share of hash power α"),
          ylabel=T("攻撃者の報酬の割合 R", "attacker share of rewards R"),
          title=T("線 = 解析解、点 = シミュレーション(40 万ブロック)", "Lines = analytic, dots = simulation (400,000 blocks)"))
    a.legend(loc="upper left")
    gain = (R - al) * 100
    im = b.pcolormesh(al * 100, ga, gain, cmap=DIV, norm=TwoSlopeNorm(0, -30, 30), shading="nearest", rasterized=True)
    b.plot([x * 100 for x in d["thresholds"]], ga, color=INK, lw=2)
    b.text(23, 0.36, T("損得の境目\n(1−γ)/(3−2γ)", "break-even\n(1−γ)/(3−2γ)"), ha="right", va="center", fontsize=9.5)
    b.text(8, 0.08, T("損", "loss"), fontsize=12, fontweight="bold"); b.text(43, 0.6, T("得", "gain"), fontsize=12, fontweight="bold", color="white", ha="center")
    b.grid(False)
    b.set(xlabel=T("攻撃者の計算力の割合 α", "attacker share of hash power α"), ylabel=T("同点で攻撃者側の枝が選ばれる割合 γ", "share of honest miners on attacker's branch γ"),
          title=T("正直に掘る場合との差 R − α", "Difference from honest mining, R − α"), xlim=(0.5, 49.5), ylim=(0, 1))
    fig.colorbar(im, ax=b, extend="max" if gain.max() > 30 else "neither", label=T("差(ポイント)", "difference (points)")).outline.set_visible(False)
    for q in (a.xaxis, a.yaxis, b.xaxis):
        q.set_major_formatter(PercentFormatter(decimals=0))
    save(fig, "param_selfish")


def fig_spv() -> None:
    rows = M["spv"]["rows"]
    n = [r["txs"] for r in rows]
    fig, ax = plt.subplots(figsize=(10, 5.2), layout="constrained")
    for key, c, ja, en in (("block_bytes", INK2, "ブロック全体", "whole block"),
                           ("txid_list_bytes", ORANGE, "全 txid の一覧", "list of all txids"),
                           ("full_proof_bytes", AQUA, "MerkleProof 全体(深さの確認つき)", "full MerkleProof (with depth check)"),
                           ("branch_bytes", BLUE, "マークル枝だけ", "Merkle branch only")):
        pts = [(x, r[key]) for x, r in zip(n, rows) if r[key] > 0]
        ax.plot(*zip(*pts), "o-", color=c, ms=5)
        ax.text(n[-1] * 1.15, rows[-1][key] * {"full_proof_bytes": 1.2, "branch_bytes": 0.8}.get(key, 1), T(ja, en) + f"\n{rows[-1][key]:,} B", va="center", fontsize=9.5, linespacing=1.3)
    ax.set_xscale("log", base=2); ax.set_yscale("log")
    ax.set_xticks([2**i for i in range(0, 13, 2)]); ax.set_xlim(0.9, 4096 * 20)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set(xlabel=T("ブロック内の取引数(対数軸)", "transactions in the block (log scale)"), ylabel=T("バイト(対数軸)", "bytes (log scale)"),
           title=T("取引が 2 倍になっても、枝はハッシュ 1 個(32 バイト)ぶんしか増えない", "Doubling the transactions adds only one 32-byte hash to the branch"))
    save(fig, "param_spv")


def fig_supply() -> None:
    d = M["supply"]
    rows = d["rows"][:10]
    x = [r["height"] / 10_000 for r in rows]
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.4), layout="constrained")
    a.step(x, [r["subsidy"] for r in rows], where="post", color=BLUE)
    for r in rows[:5]:
        a.text(r["height"] / 10_000 + 10.5, r["subsidy"] + 1.2, f"{r['subsidy']:g}", ha="center", fontsize=9)
    a.set(ylim=(0, 55), ylabel="BTC", title=T("1 ブロックの報酬 subsidy(): 21 万ブロックごとに半分", "Block reward subsidy(): halves every 210,000 blocks"))
    b.plot(x, [r["issued_before"] / 1e6 for r in rows], "o-", color=BLUE, ms=6)
    b.axhline(21, color=INK, lw=1.2, ls="--"); b.text(0, 21.3, T("2,100 万 BTC", "21 million BTC"), fontsize=9)
    b.set(ylim=(0, 23.5), ylabel=T("累計(百万 BTC)", "issued so far (million BTC)"),
          title=T(f"発行量の合計は {d['total_satoshi'] / 1e8:,.4f} BTC で止まる", f"Total issuance stops at {d['total_satoshi'] / 1e8:,.4f} BTC"))
    for q in (a, b):
        q.set_xlabel(T("ブロックの高さ(万)", "block height (×10,000)"))
    save(fig, "param_supply")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for LANG in ("ja", "en"):
        style()
        for f in (fig_flow, fig_pow, fig_retarget, fig_rules, fig_merkle, fig_nakamoto, fig_selfish, fig_spv, fig_supply):
            f()
