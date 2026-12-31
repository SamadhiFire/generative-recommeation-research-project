"""5.5.4：核对图5-21、附录表C-1，并与5.4.3的城市比较逐组匹配。"""
from itertools import combinations
import numpy as np
import pandas as pd

from measure import read


def stability_tables():
    def archive(name):
        return read("07_robustness/" + name + ".csv")

    summary = archive("summary").set_index("方案")
    main = summary.loc[summary["类别"].eq("主检验")]
    ranks = archive("ranks").set_index("城市").sort_values("基准名次")
    ref = ranks["基准名次"]
    # 按方案名选择主检验，排除基准和另列的一级指标等权补充方案。
    alt = ranks[main.index]
    assert alt.shape == (19, 19) and main.index.is_unique
    assert (np.sort(alt.to_numpy(), axis=0) == np.arange(1, 20)[:, None]).all()
    np.testing.assert_array_equal(ref, np.arange(1, 20))
    rho = alt.corrwith(ref)
    np.testing.assert_allclose(rho, main["秩相关"], rtol=0, atol=1e-11)
    np.testing.assert_array_equal((alt.iloc[:5] <= 5).sum(), main["保留基准前五数"])
    top5 = (alt.iloc[:5] <= 5).all()
    ordered = alt.iloc[:5].eq(ref.iloc[:5], axis=0).all()
    assert (top5.sum(), ordered.sum()) == (17, 5)
    assert alt.loc["上海"].eq(1).all()
    ranges = archive("city_ranges").set_index("城市").loc[ref.index]
    np.testing.assert_array_equal(
        ranges[["基准排名","最好名次","最末名次","名次保持次数"]],
        np.column_stack([ref, alt.min(axis=1), alt.max(axis=1), alt.eq(ref, axis=0).sum(axis=1)]))

    keys = ["在前城市", "在后城市"]
    index = pd.MultiIndex.from_tuples(list(combinations(ref.index, 2)), names=keys)
    before, after = (index.get_level_values(k) for k in keys)
    changes = alt.loc[before].to_numpy() > alt.loc[after].to_numpy()
    np.testing.assert_array_equal(changes.sum(axis=0), main["逆转对数"])
    old = archive("pair_order").set_index(keys)
    gaps = read("06_scores/chapter5/pairs543.csv").set_index(keys)
    for df in (gaps, old):
        assert df.index.is_unique and set(df.index) == set(index)
    pairs = gaps.loc[index, ["名次间距","综合分差","两类任务各有领先"]].copy()
    pairs["逆转数"] = changes.sum(axis=1)
    pairs["同序数"] = len(main) - pairs["逆转数"]
    np.testing.assert_array_equal(pairs["名次间距"], ref.loc[after].values-ref.loc[before].values)
    np.testing.assert_array_equal(pairs[["名次间距","逆转数","同序数"]],
                                  old.loc[index, ["基准间距","逆转数","同序数"]])
    np.testing.assert_array_equal(pairs["两类任务各有领先"],
                                  (gaps.loc[index,"开放式推荐"]*gaps.loc[index,"指定城市评价"] < 0).astype(int))

    def counts(label, group):
        n = group["逆转数"]
        same = n.eq(0).sum()
        return [label, len(group), same, n.eq(1).sum(), n.ge(2).sum(), same/len(group)]

    rows = [counts(f"{k}名" if k < 5 else "5名及以上", group)
            for k, group in pairs.groupby(pairs["名次间距"].clip(upper=5))]
    rows.append(counts("合计", pairs))
    appendix = pd.DataFrame(rows, columns=["基准名次之差","城市对数","始终同序","仅1种方案逆转",
                                          "至少2种方案逆转","始终同序占比"])
    return {"table_c1": appendix, "pairs554": pairs.reset_index()}


def verify_rank_stability():
    tables = stability_tables()
    for name, frame in tables.items():
        pd.testing.assert_frame_equal(frame, read("07_robustness/"+name+".csv"),
                                      check_exact=False, rtol=1e-12, atol=1e-12)
    print("5.5.4 verified: 19 scenarios, 171 pairs, figure 5-21 and appendix table C-1.")
    return tables
