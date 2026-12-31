"""第五章第 5.4.1 节。按城市计算等级相关，再逐组核对两城在各分项的先后次序。"""
from itertools import combinations

import numpy as np
import pandas as pd

from measure import read
from scores import GROUPS, solve, entropy_index


def association_tables(matrix):
    _, scores, _, parts, _ = solve(matrix)
    city = parts.iloc[:, ::2].copy()
    city.columns = list(GROUPS)
    assert city.index.is_unique and len(city) == 19 and city.nunique().eq(19).all()
    order = matrix.index[np.argsort(-scores[:, 0])]
    ranks = city.loc[order].rank(ascending=False).astype(int)
    rho = ranks.corr()
    keys = pd.MultiIndex.from_tuples(list(combinations(order, 2)), names=["在前城市", "在后城市"])

    def gaps(frame):
        return pd.DataFrame(frame.loc[keys.get_level_values(0)].to_numpy()
                            - frame.loc[keys.get_level_values(1)].to_numpy(),
                            index=keys, columns=frame.columns)

    contribution = parts.iloc[:, 1::2].copy()
    contribution.columns = city.columns
    diff = gaps(contribution)
    assert (diff.gt(0) == gaps(city).gt(0)).all().all()
    visible, representation, priority, source = city.columns
    rows = []
    for left, right in combinations(city.columns, 2):
        same = diff[left].gt(0) == diff[right].gt(0)
        rows.append([left, right, rho.loc[left, right], len(keys), same.sum(), (~same).sum()])
        diff[left+"与"+right+"同序"] = same.astype(int)
    summary = pd.DataFrame(rows, columns=["分项一", "分项二", "Spearman等级相关系数", "城市比较组数", "同序组数", "反序组数"])

    lead = diff[visible].gt(0)
    both = lead == diff[priority].gt(0)
    three = both & (lead == diff[representation].gt(0))
    four = three & (lead == diff[source].gt(0))
    z, _, weight = entropy_index(matrix.to_numpy())
    term = gaps(pd.DataFrame(z * weight * 100, index=matrix.index, columns=matrix.columns))
    wider = lead == term["跨维度可见广度"].gt(0)
    fewer = lead != term["生成式提及率"].gt(0)
    joint = pd.DataFrame({
        "可见性与推荐性同一城市领先": both,
        "可见性、推荐性与表征性同一城市领先": three,
        "可见性、推荐性与表征性同一城市领先且来源支撑性由另一城市领先": three & ~four,
        "四项同一城市领先": four,
        "可见性与推荐性反序且可见性领先方广度更高": ~both & wider,
        "可见性与推荐性反序且可见性领先方广度更高、提及率更低": ~both & wider & fewer,
    }).astype(int).reset_index()
    return {"associations541": summary, "joint541": joint}, ranks, rho, diff, term


def verify_associations(matrix):
    tables, ranks, rho, diff, term = association_tables(matrix)

    def saved(name):
        return read("06_scores/chapter5/" + name + ".csv")

    pd.testing.assert_frame_equal(ranks, saved("r515rank").set_index("城市"), check_dtype=False)
    np.testing.assert_allclose(rho, saved("r515rho").set_index("一级指标").loc[rho.index, rho.columns], atol=1e-12)
    pairs = saved("r515pair").set_index(diff.index.names)
    assert pairs.index.is_unique and len(pairs) == len(diff) == 171
    np.testing.assert_allclose(diff, pairs.loc[diff.index, diff.columns], atol=1e-10)
    reverse = saved("r515opp").set_index(diff.index.names)
    target = diff.index[diff["生成式可见性与生成式推荐性同序"].eq(0)]
    assert reverse.index.is_unique and set(reverse.index) == set(target)
    np.testing.assert_allclose(term.loc[target], reverse.loc[target, term.columns], atol=1e-10)
    for name, frame in tables.items():
        pd.testing.assert_frame_equal(frame, saved(name), check_exact=False, rtol=1e-12, atol=1e-12)
    return tables
