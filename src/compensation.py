"""第5.4.3节。按未舍入的分项贡献复核图5-18、表5-5与两类任务的补偿关系。"""
from itertools import combinations

import numpy as np
import pandas as pd

from measure import read
from scores import solve


COLUMNS = ["生成式可见性", "生成式推荐性", "开放式推荐", "生成式表征性",
           "来源支撑性", "指定城市评价", "综合分差"]
CASES = [("青岛", "成都"), ("青岛", "杭州"), ("南京", "武汉")]


def compensation_tables(matrix):
    _, scores, ranks, parts, _ = solve(matrix)
    c = parts.iloc[:, 1::2].rename(columns=lambda s: s.removesuffix("贡献")).copy()
    c["开放式推荐"] = c["生成式可见性"] + c["生成式推荐性"]
    c["指定城市评价"] = c["生成式表征性"] + c["来源支撑性"]
    c["综合得分"] = scores[:, 0]
    c = c.sort_values("综合得分", ascending=False)
    position = pd.Series(ranks[:, 0], index=matrix.index)
    assert len(c) == c.index.nunique() == position.nunique() == 19

    def differences(pairs):
        rows = [c.loc[u] - c.loc[v] for u, v in pairs]
        df = pd.DataFrame(rows, index=pd.MultiIndex.from_tuples(pairs, names=["在前城市", "在后城市"]))
        df = df.rename(columns={"综合得分": "综合分差"})[COLUMNS]
        np.testing.assert_allclose(df["开放式推荐"] + df["指定城市评价"], df["综合分差"],
                                   rtol=0, atol=1e-12)
        return df

    pairs = list(combinations(c.index, 2))
    gaps = differences(pairs)
    gaps["名次间距"] = [position[v] - position[u] for u, v in pairs]
    assert (gaps["综合分差"] > 0).all()
    cross = gaps["开放式推荐"] * gaps["指定城市评价"] < 0
    gaps["两类任务各有领先"] = cross.astype(int)
    gaps["抵消分值"] = np.where(cross, -gaps[["开放式推荐", "指定城市评价"]].min(axis=1), 0)
    gaps["综合分差不足1分"] = (gaps["综合分差"] < 1).astype(int)

    for name, frame in [("r515pair", gaps), ("r517a", gaps[gaps["名次间距"].eq(1)])]:
        old = read("06_scores/chapter5/" + name + ".csv").set_index(["在前城市", "在后城市"])
        pd.testing.assert_index_equal(frame.index, old.index)
        cols = COLUMNS + ["名次间距", "两类任务各有领先"]
        np.testing.assert_allclose(frame[cols], old[cols], rtol=0, atol=1e-10)

    # 表5-5的列顺序沿用正文。这里只用于三个案例的分差对照，不参与赋权。
    cases = differences(CASES)
    assert (cases["开放式推荐"] * cases["指定城市评价"] < 0).all()
    # 南京与武汉的指定城市评价分差超过开放式推荐分差，抵消比例可超过100%。
    assert (cases["指定城市评价"].abs() > cases["开放式推荐"].abs()).tolist() == [False, False, True]
    cases["指定城市评价抵消开放式推荐分差的比例（%）"] = (
        100 * cases["指定城市评价"].abs() / cases["开放式推荐"].abs())
    cases.index.names = ["前一城市", "后一城市"]
    return {"pairs543": gaps.reset_index(), "cases543": cases.reset_index()}


def verify_compensation(matrix):
    tables = compensation_tables(matrix)
    for name, frame in tables.items():
        pd.testing.assert_frame_equal(frame, read("06_scores/chapter5/" + name + ".csv"),
                                      check_exact=False, rtol=1e-12, atol=1e-12)
    print("5.4.3 verified: 171 pairs, 18 adjacent gaps and 3 comparisons in table 5-5.")
    return tables
