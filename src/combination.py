"""5.5.3 三项指标的等级相关与组合调整后的表5-8。"""
from itertools import combinations

import numpy as np
import pandas as pd

from measure import read
from scores import entropy_index


RELATED = ["生成式提及率", "优先推荐率", "推荐位次"]


def combination_tables(matrix):
    def archive(name):
        return read("07_robustness/" + name + ".csv")

    weights = archive("weights").set_index("方案")
    summary = archive("summary").set_index("方案")
    ranks = archive("ranks").set_index("城市").loc[matrix.index]
    scores = archive("scores").set_index("城市").loc[matrix.index]
    z, _, base = entropy_index(matrix.to_numpy())
    z = pd.DataFrame(z, index=matrix.index, columns=matrix.columns)
    base = pd.Series(base, index=matrix.columns)
    baseline = ranks["基准名次"]
    # 对并列取平均秩，按19座城市计算，而非对汇总后的名次差求相关。
    corr = matrix[RELATED].rank(method="average").corr()
    correlations = pd.DataFrame([(a, b, corr.loc[a, b]) for a, b in combinations(RELATED, 2)],
                                columns=["指标一", "指标二", "Spearman等级相关系数"])
    rows = []
    for mode in ("重新赋权", "固定合计权重"):
        for keep in RELATED:
            name = mode + "，仅保留" + keep
            reduced = matrix.drop(columns=[k for k in RELATED if k != keep])
            if mode == "重新赋权":
                _, _, w = entropy_index(reduced.to_numpy())
                w = pd.Series(w, index=reduced.columns)
            else:
                w = base.loc[reduced.columns].copy()
                w[keep] = base[RELATED].sum()
            np.testing.assert_allclose(w.sum(), 1, atol=1e-12, rtol=0)
            np.testing.assert_allclose(w.reindex(matrix.columns, fill_value=0),
                                       weights.loc[name, matrix.columns], rtol=0, atol=1e-12)
            total = 100 * (z[w.index] @ w)
            rank = total.rank(method="min", ascending=False).astype(int)
            np.testing.assert_allclose(total, scores[name], rtol=0, atol=1e-10)
            np.testing.assert_array_equal(rank, ranks[name])
            shift = (rank - baseline).abs()
            overlap = ((rank <= 5) & (baseline <= 5)).sum()
            values = [rank.corr(baseline), shift.mean(), shift.max(), overlap]
            fields = ["秩相关", "平均绝对秩差", "最大绝对秩差", "保留基准前五数"]
            np.testing.assert_allclose(values, summary.loc[name, fields].to_numpy(float),
                                       rtol=0, atol=1e-10)
            rows.append([mode, keep, w[keep], *values[:-1], overlap / 5])
    table = pd.DataFrame(rows, columns=["权重处理方式", "保留指标", "保留项权重", "秩相关系数",
                                        "平均名次变动", "最大名次变动", "前五名重合率"])
    return {"table58": table, "rho553": correlations}


def verify_combinations(matrix):
    tables = combination_tables(matrix)
    for name, frame in tables.items():
        pd.testing.assert_frame_equal(frame, read("07_robustness/"+name+".csv"),
                                      check_exact=False, rtol=1e-12, atol=1e-12)
    print("5.5.3 verified: 3 correlations, 6 weighting scenarios and table 5-8.")
    return tables
