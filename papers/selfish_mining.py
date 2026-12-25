"""Selfish Mining (Eyal & Sirer, 2013, arXiv:1311.0243)

マイニングプールが、見つけたブロックをすぐ公開せずに隠しておき、他の人が追いつきそうな
タイミングで公開すると、計算力の割合 α が過半数に遠く及ばなくても、自分の取り分が α を超える。

状態機械(論文の Algorithm 1 と同じ戦略):
  状態 0   リードなし。
  状態 k   プールが公開前のブロックを k 個先行している。
  状態 0'  同じ高さで 2 本のチェーンが競っている(プールが 1 ブロックだけ公開した直後)。
パラメータ: α = プールの計算力の割合、γ = 同点のとき、正直なノードがプール側の枝を選ぶ割合。

報酬の数え方: 最終的にメインチェーンに残ったブロックだけを数える。
解析解(論文 式 8):  R = [α(1−α)²(4α+γ(1−2α)) − α³] / [1 − α(1+(2−α)α)]
利益が出る閾値:     α > (1−γ) / (3−2γ)

【範囲】報酬の分配比のみを見る(難易度調整後の時間あたり収益や、プール手数料は扱わない)。
"""
import random


def analytic_revenue(alpha: float, gamma: float) -> float:
    a = alpha
    num = a * (1 - a) ** 2 * (4 * a + gamma * (1 - 2 * a)) - a**3
    den = 1 - a * (1 + (2 - a) * a)
    return num / den


def threshold(gamma: float) -> float:
    return (1 - gamma) / (3 - 2 * gamma)


def simulate(alpha: float, gamma: float, blocks: int = 2_000_000, seed: int = 0) -> float:
    """次のブロックを誰が掘るかを blocks 回ランダムに決め、状態機械を進めて、プールの報酬割合を返す。"""
    rng = random.Random(seed)
    pool = others = 0
    lead = 0           # 状態 k
    tie = False        # 状態 0'
    for _ in range(blocks):
        pool_finds = rng.random() < alpha
        if tie:
            if pool_finds:
                pool += 2                         # 公開して勝つ: 自分のブロック 2 つがチェーンに残る
            elif rng.random() < gamma:
                pool += 1; others += 1            # 正直側がプールの枝に続けた
            else:
                others += 2                       # 正直側が自分の枝に続けた
            tie, lead = False, 0
        elif pool_finds:
            lead += 1                             # 隠して先行する
        else:
            if lead == 0:
                others += 1
            elif lead == 1:
                tie, lead = True, 0               # 公開して同点に持ち込む
            elif lead == 2:
                pool += 2; lead = 0               # 全部公開して追い抜く
            else:
                pool += 1; lead -= 1              # 1 つずつ公開(正直側のブロックは孤立する)
    pool += lead                                  # 打ち切り時点の先行分(ごく少数)
    return pool / (pool + others)
