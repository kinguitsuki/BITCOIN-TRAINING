"""論文実装の結果を図にする。 実行: python scripts/make_figures.py  → docs/img/*.png(数十秒)"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
from papers import nakamoto_attack as na  # noqa: E402
from papers import selfish_mining as sm  # noqa: E402

plt.rcParams["font.family"] = ["Yu Gothic", "Meiryo", "MS Gothic", "sans-serif"]
OUT = ROOT / "docs" / "img"
OUT.mkdir(parents=True, exist_ok=True)


def fig_nakamoto():
    zs = list(range(0, 11))
    plt.figure(figsize=(6.4, 4))
    for q, c in ((0.1, "#1e88e5"), (0.3, "#e53935")):
        plt.plot(zs, [na.attacker_success_probability(q, z) for z in zs], "o--", c=c, label=f"q={q} 白書の式(ポアソン近似)")
        plt.plot(zs, [na.attacker_success_probability_exact(q, z) for z in zs], "-", c=c, label=f"q={q} 厳密解")
        sim_z = [2, 5, 8]
        plt.plot(sim_z, [na.simulate(q, z, trials=100_000) for z in sim_z], "k*", ms=9, label="シミュレーション" if q == 0.1 else None)
    plt.yscale("log"); plt.xlabel("確認ブロック数 z"); plt.ylabel("攻撃者が追いつく確率(対数軸)")
    plt.title("Bitcoin 白書 §11: 攻撃成功確率"); plt.legend(fontsize=7); plt.tight_layout()
    plt.savefig(OUT / "nakamoto_attack.png", dpi=130); plt.close()


def fig_selfish():
    alphas = np.linspace(0.05, 0.45, 17)
    plt.figure(figsize=(6.4, 4))
    plt.plot(alphas, alphas, "k:", label="正直に掘る(R = α)")
    for g, c in ((0.0, "#e53935"), (0.5, "#fb8c00"), (1.0, "#1e88e5")):
        plt.plot(alphas, [sm.analytic_revenue(a, g) for a in alphas], c=c, label=f"γ={g} 解析解")
        pts = np.linspace(0.1, 0.45, 6)
        plt.plot(pts, [sm.simulate(a, g, blocks=400_000) for a in pts], "o", c=c, ms=4)
        plt.axvline(sm.threshold(g), c=c, ls=":", lw=0.8)
    plt.xlabel("プールの計算力の割合 α"); plt.ylabel("プールの報酬割合 R"); plt.ylim(0, 0.8)
    plt.title("Selfish Mining: 線 = 解析解、点 = シミュレーション、縦点線 = 閾値"); plt.legend(fontsize=7)
    plt.tight_layout(); plt.savefig(OUT / "selfish_mining.png", dpi=130); plt.close()


if __name__ == "__main__":
    fig_nakamoto(); fig_selfish()
