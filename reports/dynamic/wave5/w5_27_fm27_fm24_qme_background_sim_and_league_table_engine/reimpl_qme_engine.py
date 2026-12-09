"""QME 中已识别的算术与独立 Poisson 参考抽样。

比分率、球员比分事件权重和赛果写回尚未接到这些原语。Poisson 的 Python
均匀流和大参数算法仅用于复核分布数学，逐 seed 的原生等价性未建立。
"""

import argparse
import json
import math
import random
import struct
from collections import Counter

POISSON_SPLIT = 12.0
MASK32 = (1 << 32) - 1


class MT19937:
    """两代 Normal 路径中的 32 位 seed 扩展、twist 和 temper。"""

    def __init__(self, seed: int):
        self.words = [seed & MASK32]
        for index in range(1, 624):
            previous = self.words[-1]
            self.words.append((1812433253 * (previous ^ (previous >> 30)) + index) & MASK32)
        self.index = 624

    def next_u32(self) -> int:
        if self.index == 624:
            for index in range(624):
                word = (self.words[index] & 0x80000000) | (self.words[(index + 1) % 624] & 0x7FFFFFFF)
                correction = 0x9908B0DF if word & 1 else 0
                self.words[index] = self.words[(index + 397) % 624] ^ (word >> 1) ^ correction
            self.index = 0
        value = self.words[self.index]
        self.index += 1
        value ^= value >> 11
        value ^= (value << 7) & 0x9D2C5680
        value ^= (value << 15) & 0xEFC60000
        return value ^ (value >> 18)


def poisson_branch(rate: float) -> str:
    if not math.isfinite(rate) or rate < 0:
        raise ValueError('Poisson rate must be finite and nonnegative')
    return 'product' if rate < POISSON_SPLIT else 'rejection'


def poisson_reference(rate: float, rng: random.Random) -> int:
    """分布级参考实现。大参数使用 PTRS，原生实现使用另一拒绝算法。"""
    if poisson_branch(rate) == 'product':
        limit = math.exp(-rate)
        product = rng.random()
        count = 0
        while product > limit:
            count += 1
            product *= rng.random()
        return count

    # Hörmann transformed rejection. Restrict the numeric domain of the
    # floating point reference so the log-PMF difference stays well resolved.
    if rate > 1_000_000:
        raise ValueError('reference sampler supports rates up to 1,000,000')
    log_rate = math.log(rate)
    b = 0.931 + 2.53 * math.sqrt(rate)
    a = -0.059 + 0.02483 * b
    inverse_alpha = 1.1239 + 1.1328 / (b - 3.4)
    squeeze = 0.9277 - 3.6224 / (b - 2)
    while True:
        u = rng.random() - 0.5
        v = 1.0 - rng.random()
        distance = 0.5 - abs(u)
        if distance == 0:
            continue
        candidate = math.floor((2 * a / distance + b) * u + rate + 0.43)
        if candidate < 0 or (distance < 0.013 and v > distance):
            continue
        if distance >= 0.07 and v <= squeeze:
            return candidate
        proposal = math.log(v * inverse_alpha / (a / (distance * distance) + b))
        log_mass = -rate + candidate * log_rate - math.lgamma(candidate + 1)
        if proposal <= log_mass:
            return candidate


def trunc_div(value: int, divisor: int) -> int:
    """x86 有符号整数向零截断。"""
    return -((-value) // divisor) if value < 0 else value // divisor


def signed32(value: int) -> int:
    return (value + (1 << 31)) % (1 << 32) - (1 << 31)


def normalized_attribute(raw: int) -> int:
    """FM27 选行原始有符号属性折算，输出 1..20。"""
    if not -128 <= raw <= 127:
        raise ValueError('expected a signed byte')
    return min(20, max(1, trunc_div(raw + 2, 5)))


def strength_compare(left: int, right: int, factor: float) -> bool:
    """FM24/FM27 QME 的局部强弱门控，按 SSE 单精度相乘再截断。"""
    if factor not in (1.25, 1.35):
        raise ValueError('expected the verified 1.25 or 1.35 comparison factor')
    if not all(-(1 << 31) <= value < (1 << 31) for value in (left, right)):
        raise ValueError('expected signed 32-bit comparison inputs')

    def single(value: float) -> float:
        return struct.unpack('<f', struct.pack('<f', value))[0]

    product = single(single(right) * single(factor))
    threshold = math.trunc(product) if -(1 << 31) <= product < (1 << 31) else -(1 << 31)
    return left > threshold


def rating_writeback(score: int) -> tuple[int, int]:
    """FM27 固定系数块的两处原始字段写回。"""
    integer = min(10, max(1, trunc_div(signed32(score + 500), 1000)))
    hundredths = min(1000, max(1, trunc_div(signed32(score + 5), 10)))
    return integer, hundredths


def fm27_rating_fixed_block(score: int, *, d4: int, n91: int, n92: int, n93: int, aa: int, ab: int) -> tuple[int, int, int]:
    """模式非零且上下文 +0x108 bit 0 清零时的评分分支。参数名为记录偏移。"""
    if not all(0 <= value <= 255 for value in (d4, n91, n92, n93, aa, ab)):
        raise ValueError('expected unsigned byte counters')
    score = signed32(score - 600 * d4 + 350 * n92 - 200 * (n91 - n92)
                     - 750 * n93 - 60 * (aa == 1) - 900 * ab)
    return score, *rating_writeback(score)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rate', type=float)
    parser.add_argument('--seed', type=int, default=27)
    parser.add_argument('--draws', type=int, default=1000)
    args = parser.parse_args()
    if args.draws < 1:
        parser.error('--draws must be positive')
    rng = random.Random(args.seed)
    counts = Counter(poisson_reference(args.rate, rng) for _ in range(args.draws))
    print(json.dumps({'scope': 'Poisson reference distribution', 'branch': poisson_branch(args.rate),
                      'draws': args.draws, 'seed': args.seed,
                      'mean': sum(value * count for value, count in counts.items()) / args.draws}))


if __name__ == '__main__':
    main()
