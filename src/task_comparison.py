"""5.4.2 复核图5-16、图5-17及宁波的整体提问对照。"""
from decimal import Decimal, ROUND_HALF_UP

import numpy as np
import pandas as pd

from measure import B, read, sample
from scores import solve


def city_tasks(matrix):
    _, scores, _, parts, weights = solve(matrix)
    c = parts.iloc[:, 1::2].copy()
    c["综合得分"] = scores[:, 0]
    c = c.sort_values("综合得分", ascending=False)
    c["综合排名"] = np.arange(1, len(c) + 1)
    c["最大贡献项"] = c.iloc[:, :4].idxmax(axis=1).str.removesuffix("贡献")
    c["优先推荐率百分数"] = matrix["优先推荐率"]
    c["推荐位次"] = matrix["推荐位次"]
    c["开放式推荐贡献"] = c["生成式可见性贡献"] + c["生成式推荐性贡献"]
    c["指定城市评价贡献"] = c["生成式表征性贡献"] + c["来源支撑性贡献"]
    tasks = ["开放式推荐", "指定城市评价"]
    for task in tasks:
        assert c[task+"贡献"].nunique() == len(c)
        c[task+"名次"] = c[task+"贡献"].rank(ascending=False).astype(int)
    c["两项名次差绝对值"] = abs(c["开放式推荐名次"] - c["指定城市评价名次"])
    c["名次差绝对值"] = c["两项名次差绝对值"]
    for fig in ("r516", "r517"):
        original = read("06_scores/chapter5/"+fig+".csv").set_index("城市")
        assert original.index.is_unique and set(original.index) == set(c.index)
        pd.testing.assert_frame_equal(c.loc[original.index, original.columns], original,
                                      check_dtype=False, check_exact=False, atol=1e-10, rtol=1e-10)
    np.testing.assert_allclose(c["开放式推荐贡献"] + c["指定城市评价贡献"], c["综合得分"])
    w = weights.groupby("一级指标")["全局权重"].sum()
    assert round(100 * (w["生成式推荐性"] + w["生成式可见性"]), 2) == 56.99
    summary = c[["综合排名","开放式推荐贡献","指定城市评价贡献","开放式推荐名次","指定城市评价名次"]].copy()
    summary["贡献较大任务"] = np.where(c["开放式推荐贡献"] > c["指定城市评价贡献"], *tasks)
    summary["排名较前任务"] = np.select([c["开放式推荐名次"] < c["指定城市评价名次"],
                                      c["开放式推荐名次"] > c["指定城市评价名次"]], tasks, default="同名次")
    summary["名次差绝对值"] = c["名次差绝对值"]
    return summary.reset_index()


def ningbo_pairs():
    meta = sample().reset_index()
    keys = ["system", "pair_key", "audience"]
    q1 = meta.loc[meta.task.eq("Q1"), keys+["answer_id"]]
    q3 = meta.loc[meta.task.eq("Q3") & meta.target_city.eq("宁波"), keys+["answer_id"]]
    pairs = q1.merge(q3, on=keys, how="outer", validate="one_to_one", suffixes=("_open","_named"))
    assert len(pairs) == 96 and pairs.notna().all().all()
    ranks = read("04_recommendation/ranks.csv").query('city == "宁波"').set_index("answer_id")
    mentions = read("02_visibility/city_mentions.csv").query('city == "宁波"').set_index("answer_id")
    # 未入选记录存有尾部占位值，先按入选状态剔除。
    positions = ranks["rank"].where(mentions.selected.eq(1), 0)
    pairs["rank"] = pairs.answer_id_open.map(positions).astype(int)
    term = "university of nottingham ningbo china"
    terms = read(B/"02_distinctiveness/q3_tests.csv.gz")
    selected = terms.loc[terms.city.eq("宁波") & terms.selected.eq(1), "term"]
    assert term in set(selected.str.lower())
    found = {}
    for system, group in pairs.groupby("system"):
        units = pd.read_csv(B/"03_specificity/units"/(system+".csv.gz"),
                            usecols=["answer_id","unit_id","unit_text","final_score_raw"])
        body = units[units.answer_id.isin(group.answer_id_named) & units.final_score_raw.notna()]
        assert set(body.answer_id) == set(group.answer_id_named)
        hits = body[body.unit_text.str.contains(term, case=False, regex=False, na=False)]
        found.update(hits.groupby("answer_id").unit_id.agg(",".join).to_dict())
    pairs["units"] = pairs.answer_id_named.map(found).fillna("")
    pairs["present"] = pairs.units.ne("").astype(int)
    old = read("06_scores/chapter5/ningbo.csv").fillna("")
    check = pairs[["answer_id_open","answer_id_named","rank","present","units"]].copy()
    check.columns = old.columns
    pd.testing.assert_frame_equal(check.sort_values(check.columns[0]).reset_index(drop=True),
                                  old.sort_values(old.columns[0]).reset_index(drop=True), check_dtype=False)
    groups = []
    for label, group in [("未入选", pairs[pairs["rank"].eq(0)]), ("入选", pairs[pairs["rank"].gt(0)]),
                         ("全部", pairs)]:
        groups.append([label, len(group), group["rank"].between(1,5).sum(),
                       group.present.sum(), float((Decimal(int(group.present.sum())*100)/len(group)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))])
    return pd.DataFrame(groups, columns=["整体推荐中宁波的入选状态","配对数","进入前五位次数",
                                         "对应整体评价计分正文含校名英文全称的回答数","组内占比（%）"])


def verify_task_comparison(matrix):
    tables = {"tasks542": city_tasks(matrix), "ningbo542": ningbo_pairs()}
    for name, frame in tables.items():
        pd.testing.assert_frame_equal(frame, read("06_scores/chapter5/"+name+".csv"),
                                      check_exact=False, rtol=1e-10, atol=1e-10)
    print("5.4.2 verified: 19 cities, figures 5-16 and 5-17, 96 Ningbo pairs.")
    return tables
