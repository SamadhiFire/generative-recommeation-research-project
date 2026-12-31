"""第5.5.2节：逐项剔除二级指标，复核表5-7和图5-19。"""
import numpy as np
import pandas as pd

from measure import read
from scores import entropy_index


def omission_tables(matrix):
    z, _, weights = entropy_index(matrix.to_numpy())
    original = pd.Series(weights, index=matrix.columns)
    baseline = pd.Series(z @ weights, index=matrix.index).rank(ascending=False, method="min").astype(int)
    archive = read("07_robustness/ranks.csv").set_index("城市").loc[matrix.index]
    summary = read("07_robustness/summary.csv").set_index("方案")
    np.testing.assert_array_equal(baseline, archive["基准名次"])
    shifts = pd.DataFrame(index=matrix.index)
    rows = []
    for indicator in matrix.columns:
        keep = matrix.drop(columns=indicator)
        scaled, _, recomputed = entropy_index(keep.to_numpy())
        # 样本与标准化不变，重算熵权应等同于将其余11项的原权重归一化。
        retained = original.drop(indicator)
        np.testing.assert_allclose(recomputed, retained / retained.sum(), rtol=0, atol=1e-12)
        scores = pd.Series(scaled @ recomputed, index=matrix.index)
        ranks = scores.rank(ascending=False, method="min").astype(int)
        scenario = "剔除"+indicator
        np.testing.assert_array_equal(ranks, archive[scenario])
        assert set(ranks.index[ranks <= 5]) == set(baseline.index[baseline <= 5])
        shifts[indicator] = baseline - ranks
        distance = shifts[indicator].abs()
        values = [baseline.corr(ranks), distance.mean(), distance.max(), distance.eq(0).sum()]
        fields = ["秩相关", "平均绝对秩差", "最大绝对秩差", "未变城市数"]
        np.testing.assert_allclose(values, summary.loc[scenario, fields].to_numpy(float), rtol=0, atol=1e-10)
        rows.append([indicator, *values])
    table = pd.DataFrame(rows, columns=["剔除的二级指标", "等级相关系数", "平均名次变动", "最大名次变动", "名次不变城市数"])
    # 分母为城市数乘以剔除方案数，每次比较均以该城市的基准名次为参照。
    change = shifts.abs().to_numpy()
    assert change.shape == (19, 12)
    assert (change == 0).sum() == 126 and (change == 1).sum() == 71
    assert round(100 * (change <= 1).mean(), 2) == 86.40
    shifts.insert(0, "基准名次", baseline)
    return {"table57": table, "fig519": shifts.sort_values("基准名次").reset_index()}


def verify_omissions(matrix):
    tables = omission_tables(matrix)
    for name, frame in tables.items():
        pd.testing.assert_frame_equal(frame, read("07_robustness/"+name+".csv"),
                                      check_exact=False, rtol=1e-12, atol=1e-12)
    print("5.5.2 verified: 12 omissions, table 5-7, figure 5-19, 197/228 changes within one rank.")
    return tables
