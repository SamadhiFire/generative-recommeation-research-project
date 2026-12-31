"""第5.3.3节。核对完整位次分布，分解171对城市的推荐性分差。"""
from itertools import combinations

import numpy as np
import pandas as pd

from measure import read, sample, blend


BASE = "06_scores/chapter5/"


def check_examples(records):
    """按同一回答比较北京与深圳。只在两城同时入选时比较先后。"""
    ranks = records.pivot(index="answer_id", columns="city", values="rank")
    a, b = ranks["北京"], ranks["深圳"]
    both = a.notna() & b.notna()
    front_a, front_b = a.between(1,5), b.between(1,5)
    dims = records.drop_duplicates("answer_id").set_index("answer_id").dimension.replace("", "整体")
    counts = pd.DataFrame({"样本":1, "北京前五":front_a, "深圳前五":front_b,
                           "共同前五":front_a & front_b, "北京在前":both & (a < b),
                           "并列":both & (a == b), "深圳在前":both & (b < a), "共同入选":both})
    result = counts.groupby(dims).sum()
    ref = read(BASE+"r510.csv").set_index("情境")
    assert len(result) == len(ref) == 10
    np.testing.assert_array_equal(result.loc[ref.index, ref.columns], ref)
    ids = ["R00001", "R00065", "R00049"]
    np.testing.assert_array_equal(ranks.loc[ids, ["北京","深圳"]], [[2,3],[2,4],[8,2]])
    assert dims.loc[ids].tolist() == ["整体", "INT 国际化程度", "ENV 城市环境质量"]


def city_results():
    meta = sample()
    records = read("04_recommendation/ranks.csv").merge(
        read("02_visibility/city_mentions.csv"), on=["answer_id","city"], validate="one_to_one")
    records = records.join(meta[["dimension","task"]], on="answer_id")
    # 原始数据中未入选的城市也有占位数值。仅对已入选城市使用位次。
    records["rank"] = records["rank"].where(records.selected.eq(1))
    rank = records["rank"]
    assert records.shape[0] == 960*19 and records.groupby("city").size().eq(960).all()
    assert records.task.isin(["Q1","Q2"]).all()
    np.testing.assert_array_equal(rank.notna(), records.selected)
    np.testing.assert_array_equal(rank.between(1,5), records.top5)
    discount = 1 / np.log2(1 + rank.fillna(np.inf))
    np.testing.assert_allclose(discount, records.log_discount)
    check_examples(records)
    # 先按两类任务的原权重汇总，再分别除以加权入选比例。
    cols = [f"第{k}位百分数" for k in range(1,6)]
    for k, field in enumerate(cols, 1):
        records[field] = 100 * rank.eq(k)
    records["第六位及以后百分数"] = 100 * rank.gt(5)
    records["未入选百分数"] = 100 * rank.isna()
    records["优先推荐率百分数"] = 100 * records.top5
    records["前五位位次分"] = discount * records.top5
    records["第六位及以后位次分"] = discount * rank.gt(5)
    records["推荐位次"] = discount
    records["生成式提及率百分数"] = 100 * records.selected
    cols += ["第六位及以后百分数","未入选百分数","优先推荐率百分数","前五位位次分",
             "第六位及以后位次分","推荐位次","生成式提及率百分数"]
    city = blend(records, cols)
    p = city.生成式提及率百分数/100
    assert p.gt(0).all()
    city["入选后前五比例百分数"] = city.优先推荐率百分数/p
    city["入选后平均对数折扣"] = city.推荐位次/p
    np.testing.assert_allclose(city.前五位位次分+city.第六位及以后位次分,city.推荐位次)
    np.testing.assert_allclose(city[cols[:5]].sum(axis=1),city.优先推荐率百分数)
    raw = city[["优先推荐率百分数","推荐位次"]].rename(columns={"优先推荐率百分数":"优先推荐率"})
    weights = read("06_scores/indicator_weights.csv").set_index("二级指标").loc[raw.columns, "组内权重"]
    np.testing.assert_allclose(weights.sum(), 1)
    points = 100*weights*((raw-raw.min())/(raw.max()-raw.min()))
    city["优先推荐率分项计入分"] = points.优先推荐率
    city["推荐位次分项计入分"] = points.推荐位次
    city["推荐性分项得分"] = points.sum(axis=1)
    city["推荐性排名"] = city.推荐性分项得分.rank(ascending=False)
    city = city.sort_values("推荐性排名")
    for file in ("r59", "r511"):
        fig = read(BASE+file+".csv").set_index("城市")
        assert len(fig) == 19 and fig.index.is_unique
        np.testing.assert_allclose(city.loc[fig.index,fig.columns], fig, atol=1e-9, rtol=0)
    scores = read("06_scores/contributions.csv").set_index("城市")
    np.testing.assert_allclose(city.推荐性分项得分, scores.loc[city.index, "生成式推荐性得分"], atol=1e-9, rtol=0)
    return city


def pair_table():
    city = city_results()
    rows = []
    for u, v in combinations(city.index, 2):
        delta = city.loc[u] - city.loc[v]
        front, order = delta.优先推荐率分项计入分, delta.推荐位次分项计入分
        delta = delta.mask(delta.abs() < 1e-12, 0.0)
        gap = delta.推荐性分项得分
        np.testing.assert_allclose(front+order, gap, rtol=0, atol=1e-10)
        assert gap > 0 and abs(front-order) > 1e-10
        source = "优先推荐率" if front > order else "推荐位次"
        if abs(front) < 1e-10:
            relation = "优先推荐率相同"
        elif abs(order) < 1e-10:
            relation = "推荐位次相同"
        else:
            relation = "同向" if front * order > 0 else "反向"
        rows.append([u,v,delta.生成式提及率百分数,delta.入选后前五比例百分数,
                     delta.入选后平均对数折扣,delta.优先推荐率百分数,delta.推荐位次,
                     front,order,gap,source,relation])
    return pd.DataFrame(rows, columns=["推荐性领先城市","比较城市","提及率差（百分点）",
        "入选后前五比例差（百分点）","入选后平均对数折扣差","优先推荐率差（百分点）",
        "推荐位次原始分差","优先推荐率加权分差","推荐位次加权分差","推荐性分差",
        "主要优势来源","两项指标排序"])


def verify_recommendation_pairs():
    pairs = pair_table()
    pd.testing.assert_frame_equal(pairs, read(BASE+"pairs533.csv"), atol=1e-10, rtol=0)
    assert len(pairs) == 171 and pairs["主要优势来源"].value_counts().to_dict() == {"优先推荐率":113, "推荐位次":58}
    assert pairs["两项指标排序"].value_counts().to_dict() == {"同向":164, "反向":6, "优先推荐率相同":1}
    assert (pairs["提及率差（百分点）"] > 1e-10).sum() == 168
    print("5.3.3 verified: 960 answers, 171 city pairs, figures 5-9 to 5-11 and table 5-4.")
    return pairs

