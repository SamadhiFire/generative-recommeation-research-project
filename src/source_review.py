"""第4.4节逐项有效性、任务内汇总与系统等权检验。使用最终计分字段，保留处理状态。"""
import pandas as pd
import numpy as np
from measure import read, sample, blend

FIELDS = ["authority", "diversity", "recency"]
LABELS = ["来源权威性", "来源多样性", "来源时新性"]
SHARES = [f"share_{n}" for n in range(1, 15)]


def aggregate(x, equal_system):
    """先在各任务内汇总。多样性仅对城市的最终份额向量计算一次。"""
    values = {}
    for field, label in zip(FIELDS, LABELS):
        cols = SHARES if field == "diversity" else [field]
        rows = x.loc[x["n_" + field].gt(0)]
        if equal_system:
            rows = rows.groupby(["city", "dimension", "system"])[cols].mean().reset_index()
            assert len(rows) == 19 * 10 * 4
        means = blend(rows, cols)
        if field == "diversity":
            np.testing.assert_allclose(means.sum(axis=1), 1)
            h = -(means * np.log(means.where(means > 0, 1))).sum(axis=1)
            values[label] = 100 * np.expm1(h) / (len(SHARES)-1)
        else:
            values[label] = means[field]
    return pd.DataFrame(values).round(dict(zip(LABELS, [4, 6, 6])))


def source_review(expected=None):
    x = read("05_sources/answer_scores.csv").set_index("answer_id")
    x = x.join(sample()[["system","target_city","dimension"]]).rename(columns={"target_city":"city"})
    r = read("05_sources/source_codes.csv.gz")
    assert len(x) == 18240 and x.index.is_unique
    assert r.answer_id.isin(x.index).all() and r.included.sum() == 203541
    good = x[["n_"+k for k in FIELDS]].gt(0)
    good.columns = LABELS
    counts = good.groupby([x.city,x.dimension,x.system]).sum()
    assert len(counts) == 760 and counts.min().tolist() == [10,11,2]
    combos = good.value_counts().rename("回答数").reset_index()
    combos[LABELS] = combos[LABELS].astype(int)
    totals = good.sum(axis=1).value_counts().sort_index()
    assert totals.to_dict() == {0:1691,1:78,2:2871,3:13600}
    assert (good.iloc[:,0] & good.iloc[:,1] & ~good.iloc[:,2]).sum() == 2842
    assert (good.iloc[:,1] & x.n_diversity.lt(x.included)).sum() == 3479
    status = r.loc[r.authority.notna(), ["answer_id","authority_status"]]
    freq = pd.crosstab(status.answer_id, status.authority_status)
    assert list(freq.columns) == ["provisional","verified"]
    assert freq.sum().tolist() == [189055,2344]
    groups = freq.gt(0).value_counts().rename("回答数").reset_index()
    assert freq.gt(0).value_counts().to_dict() == {(True,False):14782,(True,True):1547,(False,True):113}
    remain = x.loc[freq.index[freq.verified.gt(0)]]
    missing = x.groupby(["city","dimension"]).size().index.difference(
        remain.groupby(["city","dimension"]).size().index)
    assert len(missing) == 2 and set(missing.get_level_values(0)) == {"南京","沈阳"}
    drop = r.authority_status.eq("provisional") & r.has_authority_evidence.eq(0)
    assert drop.sum() == 5541 and r.loc[~drop & r.authority.notna(),"answer_id"].nunique() == 16195
    omit = r.recency.notna() & r.has_date_evidence.eq(0)
    assert omit.sum() == 20 and r.loc[omit,"answer_id"].nunique() == 18
    assert r.loc[~omit & r.recency.notna(),"answer_id"].nunique() == 13645
    base, system = aggregate(x,False), aggregate(x,True)
    ref = expected if expected is not None else read("05_sources/cities.csv").set_index("城市")
    np.testing.assert_allclose(base, ref.loc[base.index], rtol=0, atol=1e-9)
    rho = base.rank().corrwith(system.rank())
    np.testing.assert_allclose(rho, [.9877,.9842,.9737], rtol=0, atol=.00005)
    n = good.groupby(x.city).sum().rename_axis("城市")
    result = n.join(base.add_suffix("基准")).join(system.add_suffix("系统等权"))
    by_system = good.groupby(x.system).sum().rename_axis("系统")
    by_system.insert(0, "回答总数", x.groupby("system").size())
    return {"validity":combos, "authority_status":groups,
            "city_review":result.reset_index(), "system_counts":by_system.reset_index(),
            "system_sensitivity":rho.rename_axis("指标").rename("秩相关").reset_index()}


def verify_sources():
    for name, df in source_review().items():
        pd.testing.assert_frame_equal(df,read("05_sources/"+name+".csv"),
                                      check_dtype=False,atol=1e-9,rtol=0)
    print("Section 4.4 verified: eligibility, evidence, 760 groups and system weighting.")

