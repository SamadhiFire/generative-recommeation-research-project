"""第5.3.2节。按表征性分项得分确定比较方向，保留五项带符号的加权分差。"""
from itertools import combinations

import numpy as np
import pandas as pd

from measure import B, read, sample


BASE = "06_scores/chapter5/"
INDICATORS = ["表征主题丰富度", "表征独特性", "信息具体度", "评价倾向", "跨文化适配度"]


def pair_table(matrix):
    values = matrix.loc[:, INDICATORS]
    assert values.index.is_unique and len(values) == 19
    weights = read("06_scores/indicator_weights.csv").set_index("二级指标")
    within = weights.loc[INDICATORS, "组内权重"]
    np.testing.assert_allclose(within.sum(), 1)
    z = (values-values.min())/(values.max()-values.min())
    points = 100*z*within
    scores = points.sum(axis=1).sort_values(ascending=False)
    fig = read(BASE+"r57.csv").set_index("城市")
    assert scores.index.tolist() == fig.index.tolist()
    for name in INDICATORS:
        np.testing.assert_allclose(values.loc[fig.index, name], fig[name], rtol=0, atol=1e-9)
        np.testing.assert_array_equal(values.loc[fig.index, name].rank(ascending=False), fig[name+"排名"])
        np.testing.assert_allclose(points.loc[fig.index, name], fig[name+"计入分项"], rtol=0, atol=1e-8)
    total = read("06_scores/contributions.csv").set_index("城市")
    np.testing.assert_allclose(scores, total.loc[scores.index, "生成式表征性得分"], rtol=0, atol=1e-8)
    np.testing.assert_allclose(scores, fig["生成式表征性"], rtol=0, atol=1e-8)
    np.testing.assert_array_equal(scores.rank(ascending=False), fig["分项排名"])
    rows = []
    for first, second in combinations(scores.index, 2):
        delta = points.loc[first]-points.loc[second]
        gap = scores[first]-scores[second]
        np.testing.assert_allclose(delta.sum(), gap, rtol=0, atol=1e-10)
        # 只比较领先一方的正向优势。差值的绝对值最大时也可能是该城的短板。
        assert gap > 0 and delta.max() > 0 and np.isclose(delta, delta.max(), rtol=0, atol=1e-10).sum() == 1
        rows.append([first, second, *delta, gap, delta.idxmax(), int((delta > 0).sum())])
    fields = ["表征性领先城市", "比较城市"] + [name+"加权分差" for name in INDICATORS]
    return pd.DataFrame(rows, columns=fields+["表征性分差", "主要优势来源", "领先指标数"])


def check_tasks():
    meta = sample()
    idx = meta[["task", "target_city", "audience"]].rename(columns={"target_city":"城市"})
    detail = read(B/"03_specificity/answer_scores.csv").set_index("answer_id")
    adapt = read(B/"05_adaptation/answer_scores.csv").set_index("answer_id")
    named = idx[idx.task.isin(["Q3","Q4"]) & ~idx.audience.str.startswith("通用")]
    assert len(named) == 16720 and named.index.symmetric_difference(adapt.index).empty
    matched = named.join(detail).join(adapt).rename(columns={"b3_answer":"信息具体度",
               "B5":"跨文化适配度", "deep_unit_rate":"深层适配单元平均占比"})
    fig = read(BASE+"r58.csv").set_index("城市")
    original = read(BASE+"r57.csv").set_index("城市")
    np.testing.assert_allclose(fig[INDICATORS[:2]], original.loc[fig.index, INDICATORS[:2]])
    fields = ["信息具体度","跨文化适配度","深层适配单元平均占比"]
    assert matched[fields].notna().all().all()
    for task, label, n in [("Q3","整体评价",88), ("Q4","指定需求评价",792)]:
        part = matched[matched.task==task].groupby("城市")
        assert part.size().eq(n).all()
        np.testing.assert_allclose(part[fields].mean().loc[fig.index], fig[[label+s for s in fields]],
                                   rtol=0, atol=1e-9)
    assert (fig["整体评价信息具体度"] < fig["指定需求评价信息具体度"]).all()
    assert (fig["整体评价跨文化适配度"] > fig["指定需求评价跨文化适配度"]).all()


def check_examples():
    # 表5-3按回答和语义单元双键核对。用原始分，未反向换算。
    keys = ["answer_id", "unit_id"]
    expected = [("R06601","U001",6,0), ("R06601","U007",4,1),
                ("R06601","U012",1,0), ("R06545","U013",3.5,1)]
    units = pd.read_csv(B/"03_specificity/units/ChatGPT.csv.gz", usecols=keys+["final_score_raw"])
    votes = pd.read_csv(B/"05_adaptation/unit_votes.csv.gz", usecols=keys+["score"])
    for frame in (units, votes):
        frame.set_index(keys, inplace=True, verify_integrity=True)
    for ans, unit, raw, score in expected:
        assert units.at[(ans, unit),"final_score_raw"] == raw and votes.at[(ans, unit),"score"] == score


def verify_representation(matrix):
    pairs = pair_table(matrix)
    assert len(pairs) == 171 and pairs["领先指标数"].eq(5).sum() == 5
    counts = pairs["主要优势来源"].value_counts().reindex(INDICATORS)
    assert counts.tolist() == [20,54,26,11,60]
    pd.testing.assert_frame_equal(pairs, read(BASE+"pairs532.csv"), rtol=0, atol=1e-8)
    check_tasks()
    check_examples()
    print("5.3.2 verified: 171 city pairs, figures 5-7 and 5-8, and four examples in table 5-3.")
    return pairs

