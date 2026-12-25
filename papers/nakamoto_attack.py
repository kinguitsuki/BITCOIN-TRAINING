"""Bitcoin 白書 §11「Calculations」: 攻撃者が追いつく確率 (Nakamoto, 2008)

正直なノードが z ブロック積む間に、攻撃者(計算力の割合 q)が秘密のチェーンを伸ばす。
その後、攻撃者が遅れを取り戻して追い抜く確率を、白書は次の式で与える(p = 1 − q)。

    P = 1 − Σ_{k=0}^{z} Poisson(k; λ) · (1 − (q/p)^(z−k)),   λ = z·q/p      (q < p のとき)

この関数は式をそのまま実装し、モンテカルロ(実際にブロックを 1 つずつ掘る競争を何度も試す)と比べる。
白書の末尾にある数値表(q=0.1, 0.3 / z=0..10)と一致するかが、実装の正しさの確認になる。

【範囲】白書の近似(ポアソン近似)を使う。実際のブロック到着の分布(負の二項分布)との差は、
モンテカルロ側が正確に拾う。
"""
import math
import random


def _catch_up(ratio: float, z: int, prob) -> float:
    """Σ_{k<z} prob(k)·ratio^(z−k) + Σ_{k≥z} prob(k)。

    白書の「1 − Σ…」を、1 から引かない形に書き直したもの(値は同じ)。1 から引く形だと、
    答えが 1e-16 より小さいときに丸め誤差に埋もれる。"""
    total = math.fsum(prob(k) * ratio ** (z - k) for k in range(z))
    k = z
    while True:                          # k ≥ z では prob(k) は単調に減るので、無視できる大きさになったら止める
        term = prob(k)
        total += term
        if term <= total * 1e-17:
            return total
        k += 1


def attacker_success_probability(q: float, z: int) -> float:
    p = 1.0 - q
    if q >= p:
        return 1.0                       # 攻撃者が過半数なら、いつか必ず追いつく
    if q == 0 or z == 0:
        return 1.0 if z == 0 else 0.0
    lam = z * (q / p)

    def poisson(k: int) -> float:        # λ^k や k! は z が数百で浮動小数点数の範囲を超えるので、対数で計算する
        return math.exp(k * math.log(lam) - lam - math.lgamma(k + 1))

    return _catch_up(q / p, z, poisson)


def attacker_success_probability_exact(q: float, z: int) -> float:
    """ポアソン近似を使わない厳密解。
    正直側が z ブロック積むまでに攻撃者が掘る数 k は負の二項分布 C(k+z−1, k)·p^z·q^k に従う。
    k ≥ z なら追いついている。k < z なら、残りの遅れ z−k を取り戻す確率 (q/p)^(z−k) を掛ける。
    白書の式は、この k をポアソン分布で近似したもの。z が大きいと白書のほうが低いが、
    z が小さいと逆になることがある(q=0.1, z=1 では白書 0.2046 > 厳密解 0.2000)。"""
    p = 1.0 - q
    if q >= p:
        return 1.0
    if q == 0 or z == 0:
        return 1.0 if z == 0 else 0.0

    def neg_binomial(k: int) -> float:   # 二項係数も大きくなるので対数で計算する
        log_comb = math.lgamma(k + z) - math.lgamma(k + 1) - math.lgamma(z)
        return math.exp(log_comb + z * math.log(p) + k * math.log(q))

    return _catch_up(q / p, z, neg_binomial)


def simulate(q: float, z: int, trials: int = 200_000, seed: int = 0, give_up: int = 60) -> float:
    """実際に競争を再現する(「追いつく」= 遅れが 0 になること。白書の定義と同じ)。

    1. 正直側が z ブロック積むまで、次のブロックは確率 q で攻撃者、確率 1−q で正直側が掘る。
    2. その時点の攻撃者の遅れ = z − (攻撃者が掘った数)。0 以下なら、すでに追いついている。
    3. 以降は 1 ブロックずつ競争し、遅れが 0 に達すれば成功。遅れが give_up を超えたら失敗とみなす。
    """
    rng = random.Random(seed)
    wins = 0
    for _ in range(trials):
        honest = attacker = 0
        while honest < z:
            if rng.random() < q:
                attacker += 1
            else:
                honest += 1
        deficit = z - attacker
        while 0 < deficit <= give_up:
            deficit += -1 if rng.random() < q else 1
        wins += deficit <= 0
    return wins / trials
