"""Reproducible stress test. Each replicate is one synthetic study, not a real-paper benchmark."""
from collections import Counter
from decimal import Decimal
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/rs-paper-audit/scripts'))
from origins import check_origins


def outcome(kind, basis, **fields):
    condition = dict(kind=kind, basis=basis, verified=True, metric='synthetic',
                     evidence='known construction', location='simulation', **fields)
    row, = check_origins(dict(origin_checks=[condition]))
    return row['status']


def measurements(rng, sigma):
    xs = [rng.gauss(0, 1) for _ in range(16)]
    return [[f'{x:.4f}', f'{x+rng.gauss(0, sigma):.4f}'] for x in xs]


def trial(rng, mode):
    blocks = []
    for j in range(12):
        # The same-law replacement is deliberately indistinguishable from another null draw.
        target = measurements(rng, 1.6 if mode == 'noise' else .55)
        if mode == 'shuffled_all' or (mode == 'shuffled_half' and j < 6):
            ys = [y for x, y in target]
            rng.shuffle(ys)
            target = [[x, y] for (x, _), y in zip(target, ys)]
        blocks.append(dict(id=f'b{j}', target=target, control=measurements(rng, .55)))
    opts = dict(direction='positive', prespecified=True, independent=True, exchangeable=True,
                reference='matched simulation', blocks=blocks)
    quality = dict(target='regime A', control='regime A', matched=True)
    yield mode, outcome('association', 'matched_blocks', quality=quality, **opts)
    if mode == 'noise':
        # Same data with the quality difference disclosed.
        quality.update(target='higher noise', matched=False)
        yield 'noise_disclosed', outcome('association', 'matched_blocks', quality=quality, **opts)


def simulate(repetitions=1000):
    rng = random.Random(610208)
    for mode in ('null', 'shuffled_all', 'shuffled_half', 'regenerated_joint', 'noise'):
        counts = Counter(pair for _ in range(repetitions) for pair in trial(rng, mode))
        print(dict(counts), flush=True)
    step = Decimal('0.0000275')
    for decimals in (7, 3):
        for mode in ('native', 'uniform'):
            counts = Counter()
            for _ in range(repetitions):
                x = (rng.randint(8000, 40000)*step - Decimal('.2') if mode == 'native'
                     else Decimal(str(rng.uniform(.02, .90))))
                counts[outcome('grid', 'native_readings', step=str(step), offset='-0.2',
                               values=[f'{x:.{decimals}f}'])] += 1
            print(mode, decimals, dict(counts))
    data = []
    for _ in range(repetitions):
        r, n = rng.uniform(.05, .35), rng.uniform(.25, .65)
        data.append([f'{r:.4f}', f'{n:.4f}', f'{(n-r)/(n+r):.4f}'])
    for mode in ('physical', 'permuted'):
        if mode == 'permuted':
            col = [row[-1] for row in data]
            rng.shuffle(col)
            for row, value in zip(data, col):
                row[-1] = value
        print(mode, dict(Counter(outcome('ndvi', 'same_pixel', rows=[r]) for r in data)))
    for mode in ('count', 'uniform_percent'):
        counts = Counter()
        for _ in range(repetitions):
            n = rng.randint(37, 350)
            x = 100*rng.randint(int(.8*n), n)/n if mode == 'count' else rng.uniform(80, 100)
            counts[outcome('accuracy', 'counts', n=n, value=f'{x:.2f}')] += 1
        print(mode, dict(counts))


if __name__ == '__main__':
    simulate()
