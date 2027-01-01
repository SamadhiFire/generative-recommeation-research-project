"""第5.3.4节。三项来源指标的城市对分差、资料年龄与图表复核。"""
from itertools import combinations

import numpy as np
import pandas as pd

from measure import read, sample, blend
from scores import entropy_index
from source_review import LABELS, FIELDS, aggregate

BASE = "06_scores/chapter5/"


def source_detail():
    meta = sample()[["target_city","dimension","system"]].rename(columns={"target_city":"city"})
    data = read("05_sources/source_codes.csv.gz")
    units = {}
    dist = []
    for key, count in [("tier",5),("publisher_type",14)]:
        freq = pd.crosstab(data.answer_id, data[key], normalize="index")
        assert freq.columns.tolist() == list(range(1,count+1))
        shares = blend(freq.join(meta), list(freq.columns))
        dist.append(shares)
    tiers, publishers = dist
    units["authority"] = data.groupby("answer_id").authority.mean()
    units["recency"] = data.groupby("answer_id").recency.mean()
    # 每份回答仅按该项有效的来源计分。独立还原图5-13的五档、14类及有效类型数。
    fig = read(BASE+"r513.csv").set_index("城市")
    np.testing.assert_allclose(tiers.loc[fig.index]*100, fig.iloc[:,:5], atol=1e-9, rtol=0)
    np.testing.assert_allclose(publishers.loc[fig.index]*100, fig.iloc[:,5:19], atol=1e-9, rtol=0)
    hill = np.exp(-(publishers*np.log(publishers.where(publishers>0,1))).sum(axis=1))
    np.testing.assert_allclose(hill.loc[fig.index], fig["有效类型数"], atol=1e-9, rtol=0)
    by_answer = pd.DataFrame(units).join(meta)
    check = blend(by_answer, ["authority","recency"])
    np.testing.assert_allclose(tiers.to_numpy() @ [1.25,1.75,2.5,3.5,4.5],check.loc[tiers.index,"authority"],atol=1e-9)
    # 按逐答归档精度汇总。权威性保留4位，时新性保留6位。
    check = blend(by_answer.round({"authority":4,"recency":6}), ["authority","recency"])
    check["diversity"] = (hill-1)*100/13
    # 年龄区间只用于解释时新性，不替代连续衰减得分。
    dated = data.loc[data.recency.notna()].copy()
    assert dated.age_months.notna().all() and len(dated)==114818
    dated["不超过12个月（%）"] = dated.age_months.le(12)*100
    dated["超过36个月（%）"] = dated.age_months.gt(36)*100
    fields = ["时新性","不超过12个月（%）","超过36个月（%）"]
    dated["时新性"] = dated.recency
    per = dated.groupby("answer_id")[fields].mean().join(meta)
    per["时新性"] = per["时新性"].round(6)
    parts = per.groupby(["city","dimension"])[fields].mean()
    assert len(parts)==190
    rows = []
    for label, overall in [("整体评价",True),("分维度评价",False)]:
        block = parts[(parts.index.get_level_values(1)=="") == overall]
        means = block.groupby(level=0).mean()
        means.insert(0,"有效回答数",per[per.dimension.eq("") == overall].groupby("city").size())
        means.insert(0,"提问",label)
        rows.append(means)
    age = pd.concat(rows).sort_index(kind="stable").rename_axis("城市").reset_index()
    np.testing.assert_allclose(age.groupby("城市").时新性.mean(),check.sort_index().recency,rtol=0,atol=1e-10)
    for key, actual in [("R00937",{3:12}),("R01153",{1:3,2:1,3:1,7:1})]:
        assert data.loc[data.answer_id==key,"publisher_type"].value_counts().to_dict()==actual
    assert data.loc[data.answer_id=="R00161","effective_date"].isin(
        ["2026-04-09","2025-12-05","2022-05-13"]).sum()==3
    x = read("05_sources/answer_scores.csv").set_index("answer_id").join(meta)
    raw = aggregate(x,False)
    np.testing.assert_allclose(check.loc[raw.index,FIELDS].round(dict(zip(FIELDS,[4,6,6]))),
                               raw,atol=1e-9,rtol=0)
    valid = x[["n_"+field for field in FIELDS]].gt(0).groupby(x.city).sum()
    return raw, aggregate(x,True), valid, age


def source_tables():
    raw, system, valid, age = source_detail()
    matrix = read("06_scores/indicator_matrix.csv").set_index("城市")
    np.testing.assert_allclose(matrix[LABELS],raw.loc[matrix.index],atol=1e-9,rtol=0)
    alternative = matrix.copy()
    alternative[LABELS] = system.loc[matrix.index,LABELS]
    z0, _, w0 = entropy_index(matrix.to_numpy())
    z1, _, w1 = entropy_index(alternative.to_numpy())
    fig = read(BASE+"r512.csv").set_index("城市")
    ranks = read(BASE+"r514.csv").set_index("城市").loc[matrix.index]
    np.testing.assert_allclose(ranks[FIELDS],system.loc[matrix.index],atol=1e-9,rtol=0)
    np.testing.assert_allclose(fig[LABELS],raw.loc[fig.index],atol=1e-9,rtol=0)
    np.testing.assert_array_equal(fig[[s+"排名" for s in LABELS]],raw.loc[fig.index].rank(ascending=False))
    np.testing.assert_array_equal(fig[[s+"有效回答数" for s in LABELS]],valid.loc[fig.index])
    rows = []
    indices = matrix.columns.get_indexer(LABELS)
    assert min(indices)>=0
    for name,z,w in [("基准",z0,w0),("系统等权重算熵权",z1,w1),("系统等权固定权重",z1,w0)]:
        points = pd.DataFrame(z[:,indices]*w[indices]*100/w[indices].sum(),index=matrix.index,columns=LABELS)
        scores = points.sum(axis=1)
        total = pd.Series(z@w*100,index=matrix.index)
        for label, line in [("来源支撑性",scores),("综合",total)]:
            np.testing.assert_allclose(line,ranks[label+name+"得分"],rtol=0,atol=1e-8)
            np.testing.assert_array_equal(line.rank(ascending=False),ranks[label+name+"名次"])
        if name == "基准":
            np.testing.assert_allclose(fig[[s+"计入分项" for s in LABELS]],points.loc[fig.index],rtol=0,atol=1e-8)
            np.testing.assert_allclose(fig["来源支撑性"],scores.loc[fig.index],rtol=0,atol=1e-8)
            np.testing.assert_array_equal(fig["分项排名"],scores.loc[fig.index].rank(ascending=False))
        for u,v in combinations(scores.sort_values(ascending=False).index,2):
            delta = points.loc[u]-points.loc[v]
            gap = scores[u]-scores[v]
            np.testing.assert_allclose(delta.sum(),gap,atol=1e-10,rtol=0)
            assert gap > 0 and np.isclose(delta,delta.max(),atol=1e-10,rtol=0).sum()==1
            rows.append([name,u,v,*delta,gap,delta.idxmax(),"是" if delta.gt(0).all() else "否"])
    columns = ["方案","分项领先城市","比较城市"]+[s+"加权分差" for s in LABELS]
    pairs = pd.DataFrame(rows,columns=columns+["分项分差","正向分差最大的指标","三项均领先"])
    return pairs,age


def verify_source_pairs():
    pairs,age = source_tables()
    pd.testing.assert_frame_equal(pairs,read(BASE+"pairs534r.csv"),rtol=0,atol=1e-8)
    pd.testing.assert_frame_equal(age,read(BASE+"age534.csv"),rtol=0,atol=1e-9)
    base = pairs[pairs.方案=="基准"]
    assert len(base)==171 and base.三项均领先.eq("是").sum()==18
    assert base["正向分差最大的指标"].value_counts().reindex(LABELS).tolist()==[105,18,48]
    print("5.3.4 verified: 171 pairs x 3 schemes, figures 5-12 to 5-14, cases and source ages.")
    return pairs,age

