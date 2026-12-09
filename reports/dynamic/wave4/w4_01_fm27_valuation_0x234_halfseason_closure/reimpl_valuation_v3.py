"""FM27 recovered scalar branches and a separately fitted snapshot estimator."""
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

CAP = 300_000_000
FEATURES = ['ca', 'pa', 'rep', 'home_rep', 'world_rep', 'age', 'expiry_days', 'has_contract', 'has_team', 'hybrid']


def i32(value):
    return (int(value) + 2**31) % 2**32 - 2**31


def update_slot(calculated, current):
    """Post-state of FM27 0x1407f89 / FM24 homologous slot, signed dwords."""
    calculated, current = i32(calculated), i32(current)
    if current < 250_001 and current <= i32(calculated + 25_000):
        return current
    return calculated


def cap_branch(amount):
    """0x167068a..695, valid only after this path has been selected."""
    return min(i32(amount), CAP)


def floor_cap_branch(amount):
    """0x1671fef..2006 intermediate before the next flag test."""
    return 0 if i32(amount) < 1000 else cap_branch(amount)


def cached_max_branch(previous, team_ptr, candidate):
    """0x166ee69..ee82 local result."""
    return max(i32(previous) if team_ptr else 0, i32(candidate))


REP_TABLE = (10, 100, 1000, 5000, 10000, 30000, 50000, 100000, 200000, 300000, 400000, 500000, 1000000, 5000000, 15000000, 30000000, 50000000, 70000000, 85000000, 95000000, 100000000)
POSITION_BITS = (8, 16, 4, 128, 512, 1024, 256, 4096, 8192, 2048, 16384, 64, 32)


def position_mask(positions):
    """0x110720, mode zero. Input signed bytes at player+0x150..0x15e."""
    if positions[0] >= 20:
        return 1
    for threshold in (20, 15):
        mask = sum(bit for level, bit in zip(positions[2:], POSITION_BITS, strict=True) if level >= threshold)
        if mask:
            return mask
    return 0


def reputation_quote(home_rep, mask):
    """0x1685fb0, DL=0 as called by 0x18d986a. Native table, float32 truncations."""
    if not 0 <= home_rep <= 10000:
        raise ValueError('Expected a captured home reputation in 0..10000')
    index = min(19, max(0, (home_rep - 1) // 500))
    fraction = np.float32(home_rep % 500) / np.float32(500)
    amount = max(500, REP_TABLE[index] + int(np.float32(REP_TABLE[index + 1] - REP_TABLE[index]) * fraction))
    if mask & 0x1f800:
        adjusted = min(amount, 120000000)
    else:
        if mask & 0x780:
            factor, ceiling = 0.95, 90000000
        elif mask & 0x6c:
            factor, ceiling = 0.90, 60000000
        elif mask & 0x10:
            factor, ceiling = 0.90, 65000000
        else:
            factor, ceiling = 0.75, 60000000
        adjusted = min(int(np.float32(amount) * np.float32(factor)), ceiling)
    difference = amount - adjusted
    return amount - (difference if difference <= amount * 0.5 else int(np.float32(amount) * np.float32(0.5)))


def empirical_predictions(train, test):
    """Estimate conditional mean in raw field units. Hold out the same UID in both runs."""
    pred = np.full(len(test), np.nan)
    for fold in range(5):
        kept = train.loc[train.index % 5 != fold]
        selected = test.index % 5 == fold
        model = HistGradientBoostingRegressor(max_iter=100, max_leaf_nodes=23, min_samples_leaf=35, random_state=2701, early_stopping=False)
        model.fit(kept[FEATURES], kept.value)
        pred[selected] = np.rint(np.clip(model.predict(test.loc[selected, FEATURES]), -1, CAP))
    assert np.all(np.isfinite(pred))
    return pred
