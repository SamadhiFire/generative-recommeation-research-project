"""从城市特色词项、适配编码和单元匹配索引复核 6.3.2。"""
import numpy as np
import pandas as pd
from measure import ROOT, B, read

DATA = ROOT / "08_discussion/6.3.2"
KEY = ["answer_id", "unit_id"]


def rates(units, width):
    """同一回答内，仅比较两类单元都存在的长度区间。"""
    bins = units.words // width if width else 0
    means = units.assign(interval=bins).groupby(
        ["answer_id", "interval", "F"]
    ).need.mean().unstack("F").dropna()
    return means.groupby(level=0).mean()[[1, 0]]


def verify_section632(meta):
    q = meta[meta.task.eq("Q3") & ~meta.audience.str.startswith("通用")]
    x = read(DATA / "回答级复核.csv").set_index("编号")
    assert len(q) == len(x) == 1672 and set(q.index) == set(x.index)
    q = q.loc[x.index]
    assert x.城市.eq(q.target_city).all() and x.系统.eq(q.system).all()
    assert x.受众.eq(q.audience.str.split("｜").str[0]).all()
    vocab = read(B / "02_distinctiveness/q3_tests.csv.gz").query("selected == 1")
    assert len(vocab) == 404
    hits = read(B / "02_distinctiveness/q3_hits.csv.gz").join(
        q.target_city.rename("city"), on="answer_id"
    ).merge(vocab[["city", "term"]], on=["city", "term"], validate="m:1")
    terms = hits.groupby("answer_id").term.agg(set).to_dict()
    assert all(n == len(terms.get(k, set())) for k, n in x.特色数.items())

    # 沿用跨文化适配编码所用英文文本的词数、匹配结果和原文匹配标记。
    # 词数按空白分词，词项忽略大小写、按完整词组匹配。多次命中只计一个单元。
    idx = read(DATA / "语义单元复核.csv.gz").fillna({"terms": ""})
    assert all(not t or set(t.split(" | ")) <= terms[k] for k, t in zip(idx.answer_id, idx.terms))
    votes = read(B / "05_adaptation/unit_votes.csv.gz")
    votes = votes[votes.answer_id.isin(x.index)]
    u = idx.merge(votes, on=KEY, validate="1:1")
    assert len(u) == len(idx) == len(votes) == 83076
    labels = u.qwen_types.where(u.arbitrator_level.isna(), u.arbitrator_types)
    u["need"] = (u.score.gt(0) & labels.str.contains("D1", na=False)).astype(int)
    u["F"] = u.terms.ne("").astype(int)
    u["FD"] = u.F * u.need
    count = u.groupby("answer_id").agg(n_units=("need","size"), D1=("need","sum"),
                                      F=("F","sum"), FD=("FD","sum")).loc[x.index]
    assert np.array_equal(count, x[count.columns])
    assert (u.need.sum(), u.F.sum(), u.FD.sum()) == (12491, 12094, 2234)
    assert u.groupby("F").words.median().tolist() == [18, 22]
    scores = read(B / "05_adaptation/answer_scores.csv").set_index("answer_id")
    np.testing.assert_allclose(scores.loc[x.index].B5, x.B5, atol=1e-10)
    data = x[["特色数", "B5", "D1"]].assign(rate=x.D1 / x.n_units)
    keys = [x.系统, x.受众]
    rank = data.groupby(keys).rank()
    centered = rank - rank.groupby(keys).transform("mean")
    corr = [d.corr().iloc[0, 1:] for d in (data.rank(), centered)]
    np.testing.assert_allclose(corr, read(DATA / "秩相关.csv").iloc[:, 1:], atol=1e-12)

    direct, matched = rates(u, 0), rates(u, 5)
    assert (len(direct), len(matched)) == (1586, 1581)
    for t, cols in [(direct, ["原_a","原_b"]), (matched, ["5词_a","5词_b"])]:
        np.testing.assert_allclose(t.reindex(x.index), x[cols], atol=1e-12, equal_nan=True)
    for label, n, *row in read(DATA / "图6-8.csv").itertuples(index=False, name=None):
        ids = matched.index if label == "全部回答" else matched.index[x.loc[matched.index].系统.eq(label)]
        assert len(ids) == n
        values = []
        for r in (direct, matched):
            a, b = r.loc[ids].mean() * 100
            values.extend([a, b, a-b])
        np.testing.assert_allclose(values, row, atol=1e-12)
    for test, n, before, after in read(DATA / "长度复核.csv").itertuples(index=False, name=None):
        subset = u if test.endswith("词") else u[u.verbatim.eq(1)]
        result = rates(subset, int(test[:-1]) if test.endswith("词") else 5)
        assert len(result) == n
        gaps = [(t[1] - t[0]).mean() * 100 for t in (rates(subset, 0).loc[result.index], result)]
        np.testing.assert_allclose(gaps, [before, after], atol=1e-12)

    cases = read(DATA / "案例单元索引.csv").fillna({"命中特色词项": ""})
    table = read(DATA / "表6-10.csv")
    case = cases.merge(u, on=KEY, validate="1:1")
    assert len(case) == len(cases) == 11 and case.verbatim.eq(1).all()
    assert case.命中特色词项.eq(case.terms).all() and case.需求响应.eq(case.need).all()
    assert case.answer_id.nunique() == 4 and set(case.表中行序) == set(range(1, 6))
    for n, k in zip(case.表中行序, case.answer_id):
        assert q.loc[k].system == "ChatGPT" and q.loc[k].model_group == "GPT-5.5 Thinking"
        assert table.iloc[n-1, 0] == x.loc[k].城市 + "·" + x.loc[k].受众
    print("6.3.2 verified:", len(x), "answers,", len(u), "units,", len(matched), "comparisons")
