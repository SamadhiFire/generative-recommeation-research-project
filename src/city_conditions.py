"""复核6.3.3的回答分类、具体事实与解释的编号距离以及表中案例。"""
import numpy as np
import pandas as pd
from measure import ROOT, B, read

DATA = ROOT / "08_discussion/6.3.3"
KEY = ["answer_id", "unit_id"]


def explanation_comparison(meta, votes):
    """分别统计已回应需求的首答和长度相近的配对。每份整体评价可对应九份具体需求评价。"""
    q = meta[meta.task.isin(["Q3", "Q4"]) & ~meta.audience.str.startswith("通用")]
    by_answer = votes.groupby("answer_id")
    x = by_answer[["need", "bridge", "risk"]].any()
    assert len(votes) == 713809 and len(x) == len(q) == 16720 and set(x.index) == set(q.index)
    x["units"] = by_answer.size()
    x["neither"] = ~x.bridge & ~x.risk
    keys = ["target_city", "system", "pair_key", "audience"]
    x = x.join(q[keys + ["task", "dimension"]])
    whole, specific = x[x.task.eq("Q3")], x[x.task.eq("Q4")]
    assert len(whole) == 1672 and not whole.duplicated(keys).any()
    assert specific.groupby(keys).dimension.nunique().eq(9).all()
    pairs = specific.reset_index().merge(whole.reset_index(), on=keys, suffixes=("_4", "_3"),
                                          validate="many_to_one")
    assert len(pairs) == 15048
    both = pairs[pairs.need_3 & pairs.need_4]
    close = both[(both.units_3 - both.units_4).abs().le(5)]
    assert len(both) == 11196 and len(close) == 4114
    rows = []
    for kind, a, b in [("按回答统计", whole.loc[whole.need, "neither"], specific.loc[specific.need, "neither"]),
                        ("双方均回应需求的配对", both.neither_3, both.neither_4),
                        ("其中有效语义单元数相差不超过5个", close.neither_3, close.neither_4)]:
        for task, mask in [("整体评价", a), ("具体需求评价", b)]:
            rows.append([kind, task, len(mask), int(mask.sum()), round(100 * mask.mean(), 2)])
    result = pd.DataFrame(rows, columns=["比较范围", "任务", "回应需求的回答数或配对数",
                                         "参照与提示均未出现的次数", "占比（%）"])
    assert result.iloc[:2, 2:4].values.tolist() == [[1614,315], [11493,4730]]
    assert result.iloc[:, -1].tolist() == [19.52, 41.16, 17.82, 40.65, 20.52, 41.66]
    return result


def verify_section633(meta):
    q = meta[meta.task.eq("Q4") & ~meta.audience.str.startswith("通用")]
    x = read(DATA / "回答级核验.csv").set_index("编号")
    assert len(q) == len(x) == 15048 and set(q.index) == set(x.index)
    q = q.loc[x.index]
    assert x.城市.eq(q.target_city).all() and x.系统.eq(q.system).all()
    assert x.受众.eq(q.audience.str.split("｜").str[0]).all()
    v = read(B / "05_adaptation/unit_votes.csv.gz")
    assert not v.duplicated(KEY).any()
    direct = v.arbitrator_level.isna()
    v["level"] = v.qwen_level.where(direct, v.arbitrator_level)
    v["types"] = v.qwen_types.where(direct, v.arbitrator_types).fillna("")
    v["deep"] = v.level.eq("D")
    for i, name in enumerate(["need", "bridge", "risk"], 1):
        v[name] = v.deep & v.types.str.contains(f"D{i}", regex=False)
    comparison = explanation_comparison(meta, v)
    pd.testing.assert_frame_equal(comparison, read(DATA / "跨文化参照与风险提示任务对照.csv"), check_dtype=False)
    v = v[v.answer_id.isin(q.index)].copy()
    assert len(v) == 630733
    v["either"] = v.bridge | v.risk
    v["same"] = v.need & v.either
    v["s1"] = v.level.eq("S1")
    v["s2"] = v.level.eq("S2")
    groups = v.groupby("answer_id")
    counts = groups[["need", "bridge", "risk", "same", "s1", "s2", "deep"]].sum().loc[x.index]
    assert groups.size().loc[x.index].eq(x.n_units).all()
    np.testing.assert_array_equal(counts.iloc[:, :3], x[["需求响应单元数","参照系桥接单元数","受众特定风险提示单元数"]])
    flags = counts.gt(0)
    np.testing.assert_array_equal(flags.iloc[:, :4], x[["需求","桥","限","需求与参照或提示同单元"]])
    assert x.仅需求.eq(flags.need & ~flags.bridge & ~flags.risk).all()
    assert x.名义.eq(flags.s1 & ~flags.s2 & ~flags.deep).all()
    # 图a限定为至少出现一次需求响应的回答，每份回答只属于一类。
    responded = flags[flags.need]
    combinations = responded.bridge.astype(int) + 2 * responded.risk.astype(int)
    fig = read(DATA / "图6-9a.csv")
    assert fig.解释功能.tolist() == ["均未出现","仅有参照","仅有提示","两者兼有"]
    n = combinations.value_counts().sort_index()
    assert len(responded) == 11493 and n.tolist() == [4730,3378,1587,1798]
    np.testing.assert_array_equal(n, fig.回答数)
    np.testing.assert_allclose(n * 100 / len(responded), fig.占比)
    assert (combinations.gt(0) & ~responded.same).sum() == 4195

    # 归档时按原始编码文本逐字对齐，保留排除索引，避免以脱敏后的字符串重新判断。
    excluded = read(DATA / "未对齐单元.csv.gz")
    index = pd.MultiIndex.from_frame(v[KEY])
    exclude_index = pd.MultiIndex.from_frame(excluded)
    assert exclude_index.is_unique and exclude_index.isin(index).all()
    aligned = v.loc[~index.isin(exclude_index), KEY]
    parts = []
    for file in sorted((B / "03_specificity/units").glob("*.csv.gz")):
        df = pd.read_csv(file, usecols=KEY + ["final_score_raw"])
        parts.append(df[df.answer_id.isin(q.index)])
    aligned = aligned.merge(pd.concat(parts), on=KEY, validate="1:1")
    assert len(aligned) == 509453
    high = aligned[aligned.final_score_raw.between(0, 1)].set_index(KEY)
    detail = read(DATA / "逐单元复核.csv").set_index(["回答编号","原单元号"])
    detail.index.names = KEY
    assert len(high) == len(detail) == 134236 and detail.index.is_unique
    assert high.index.get_level_values(0).nunique() == 10610
    high = high.loc[detail.index]
    np.testing.assert_array_equal(high.final_score_raw, detail.具体度原分)
    # 按原编号计算，缺号不压缩，不跨回答。只描述邻近，不推断解释的对象。
    v["num"] = v.unit_id.str[1:].astype(int)
    origin = high.index.get_level_values(1).str[1:].astype(int).to_numpy()
    ids = high.index.get_level_values(0)
    distances = []
    for name in ("deep","bridge","risk"):
        lookup = v.loc[v[name]].groupby("answer_id").num.agg(lambda z: np.sort(z.to_numpy()))
        dist = np.full(len(ids), np.inf)
        for k, rows in high.groupby(level=0).indices.items():
            if k not in lookup:
                continue
            nums = np.r_[-np.inf, lookup[k], np.inf]
            target = origin[rows]
            j = np.searchsorted(nums, target)
            dist[rows] = np.minimum(nums[j] - target, target - nums[j-1])
        distances.append(dist)
    nearest = np.minimum(distances[1], distances[2])
    np.testing.assert_array_equal(nearest, detail.参照或提示最短编号距离)
    ranges = read(DATA / "邻近范围复核.csv")
    assert ranges.编号范围.tolist() == [0, 1, 2, 3]
    for radius, total, *values in ranges.itertuples(index=False, name=None):
        assert total == len(high)
        found = nearest <= radius
        by_answer = pd.Series(found, index=ids).groupby(level=0).mean().mean()
        actual = [(d <= radius).sum() for d in distances] + [found.sum(), 100*found.mean(), 100*by_answer]
        np.testing.assert_allclose(actual, values, atol=1e-10, rtol=0)

    cases = read(DATA / "案例单元索引.csv").fillna({"功能":""})
    table = read(DATA / "表6-11.csv")
    ref = cases.merge(v, on=KEY, validate="1:1").merge(aligned, on=KEY, validate="1:1")
    assert len(ref) == len(cases) == 12 and ref.answer_id.nunique() == 4
    assert ref.类别.eq(ref.level).all() and ref.功能.eq(ref.types).all()
    assert ref.具体度原分.eq(ref.final_score_raw).all()
    assert set(ref.表中行序) == set(range(1, len(table)+1))
    for row, k in zip(ref.表中行序, ref.answer_id):
        assert q.loc[k].system == "ChatGPT" and q.loc[k].model_group == "GPT-5.6 Sol"
        assert table.iloc[row-1,0] == x.loc[k].城市 + "·" + x.loc[k].受众
    print("6.3.3 verified:",len(q),"answers,",len(v),"units,",len(high),"high-specificity units")
