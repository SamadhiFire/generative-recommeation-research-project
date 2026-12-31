"""5.5.1 两个等权层级的全局权重、图5-18名次及171对城市的先后次序。"""
from itertools import combinations

import numpy as np
import pandas as pd

from measure import read
from scores import GROUPS, solve


def equal_tables(matrix):
    _, _, _, parts, info = solve(matrix)
    names = ["熵权法（基准）", "二级指标等权", "一级指标等权"]
    weights = info[["一级指标", "二级指标"]].copy()
    weights[names[0]] = info["全局权重"]
    weights[names[1]] = 1 / len(info)
    weights[names[2]] = info["组内权重"] / len(GROUPS)
    np.testing.assert_allclose(weights[names].sum(), 1)
    np.testing.assert_allclose(weights.groupby("一级指标")[names[2]].sum(), 1 / len(GROUPS))

    z = (matrix - matrix.min()) / (matrix.max() - matrix.min())
    scores = 100 * (z @ weights.set_index("二级指标")[names])
    np.testing.assert_allclose(scores[names[1]], 100 * z.mean(axis=1), atol=1e-10, rtol=0)
    np.testing.assert_allclose(scores[names[2]], parts.iloc[:, ::2].mean(axis=1), atol=1e-10, rtol=0)
    ranks = scores.rank(ascending=False, method="min").astype(int)
    assert len(ranks) == 19 and ranks.nunique().eq(len(ranks)).all()
    chart = read("07_robustness/equal_weights.csv").set_index("城市").loc[matrix.index]
    np.testing.assert_allclose(scores, chart[[n+"得分" for n in names]], atol=1e-9, rtol=0)
    np.testing.assert_array_equal(ranks, chart[[n+"名次" for n in names]])

    order = ranks.sort_values(names[0]).index
    pairs = pd.DataFrame(combinations(order, 2), columns=["基准在前城市", "基准在后城市"])
    summary = read("07_robustness/summary.csv")
    assert summary["类别"].eq("主检验").sum() == 19
    for n, category in zip(names[1:], ["主检验", "补充"]):
        col = n + "同序"
        pairs[col] = (pairs["基准在前城市"].map(ranks[n]) < pairs["基准在后城市"].map(ranks[n])).astype(int)
        result = summary[summary["方案"].str.startswith(n)]
        assert len(result) == 1 and result.iloc[0]["类别"] == category
        row = result.iloc[0]
        rho = ranks[names[0]].corr(ranks[n])
        mean_change = (ranks[names[0]] - ranks[n]).abs().mean()
        np.testing.assert_allclose([rho, mean_change], [row["秩相关"], row["平均绝对秩差"]], atol=1e-12)
        assert "、".join(ranks.nsmallest(5, n).index) == row["前五顺序"]
        assert (pairs[col] == 0).sum() == row["逆转对数"]
    pairs["两种方案均同序"] = pairs["二级指标等权同序"] * pairs["一级指标等权同序"]
    return {"weights551": weights, "pairs551": pairs}


def verify_equal_weighting(matrix):
    tables = equal_tables(matrix)
    for name, frame in tables.items():
        pd.testing.assert_frame_equal(frame, read("07_robustness/"+name+".csv"),
                                      check_exact=False, rtol=1e-12, atol=1e-12)
    print("5.5.1 verified: both weighting levels, figure 5-18 and 171 city pairs.")
    return tables
