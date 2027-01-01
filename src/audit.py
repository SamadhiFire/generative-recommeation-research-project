"""核对定稿编码、逐答汇总与合并键。不调用在线服务。"""
from measure import read, sample, B, ROOT
import numpy as np
import pandas as pd


def answers():
    meta = sample()
    for system, group in meta.groupby("system"):
        a = read("01_collection/responses/"+system+".csv.gz")
        assert a.text.notna().all() and sorted(a.answer_id)==sorted(group.index)
    counts = read("01_collection/citations.csv.gz").groupby("answer_id").size()
    np.testing.assert_array_equal(counts.reindex(meta.index,fill_value=0),meta.links)
    votes = read("04_recommendation/blind_review.csv")
    assert votes.groupby("answer_id").city.nunique().eq(19).all()
    assert len(votes)==18240 and votes.deepseek.notna().sum()==187*19
    items = read(B/"01_topics/item_votes.csv")
    assert items.groupby("answer_id").item.nunique().eq(27).all()
    agreed = items.qwen.eq(items.deepseek)
    assert items[agreed].qwen.eq(items[agreed].final).all()
    print("Answers and coding keys verified. Topic disagreements:",sum(~agreed))


def specificity():
    path = B/"03_specificity"
    parts = []
    for f in sorted((path/"units").glob("*.gz")):
        x = pd.read_csv(f, usecols=lambda c:c not in ("unit_text","excluded_reason"))
        assert not x.duplicated(["answer_id","unit_id"]).any()
        excluded = x.final_method.eq("excluded_non_claim")
        a,b,c = x.qwen_score,x.deepseek_score,x.glm_score
        arb = (a-b).abs().ge(2) & ~excluded
        lo,mid,hi = np.sort(x[["qwen_score","deepseek_score","glm_score"]].values,axis=1).T
        judge = np.where(mid-lo < hi-mid,(lo+mid)/2,
                         np.where(mid-lo > hi-mid,(mid+hi)/2,mid))
        raw = np.where(excluded,np.nan,np.where(arb,judge,(a+b)/2))
        np.testing.assert_allclose(raw,x.final_score_raw)
        parts.append(x.groupby("answer_id").final_score_raw.agg(["size","count","mean"]))
    ref = read(path/"answer_scores.csv").set_index("answer_id")
    z = pd.concat(parts).loc[ref.index]
    assert z["size"].sum()==852844 and z["count"].sum()==852345
    np.testing.assert_allclose(z,ref[["n_units_total","n_units_scored","raw_mean"]],atol=1e-8)
    print("Specificity verified.")


def adaptation():
    path = B/"05_adaptation"
    x = read(path/"unit_votes.csv.gz")
    for col in x.filter(regex="_(level|types|flags)$"):
        x[col] = x[col].astype("string").fillna("")
    assert len(x)==713809 and not x.duplicated(["answer_id","unit_id"]).any()
    direct = (x.qwen_low_confidence.eq(0) & x.deepseek_low_confidence.eq(0))
    for field in ["level","types","flags"]:
        direct &= x["qwen_"+field].eq(x["deepseek_"+field])
    assert direct.sum()==624033 and direct.eq(x.arbitrator_level.eq("")).all()
    level = x.qwen_level.where(direct,x.arbitrator_level)
    types = x.qwen_types.where(direct,x.arbitrator_types)
    points = np.where(level.eq("D"),types.str.count(r"\|").clip(upper=1)+1,0)
    np.testing.assert_array_equal(points,x.score)
    z = x.groupby("answer_id").score.agg(["size","mean"])
    ref = read(path/"answer_scores.csv").set_index("answer_id")
    np.testing.assert_allclose(z.loc[ref.index],ref[["n_units","B5"]],atol=1e-9)
    print("Cross-cultural adaptation verified.")


def sources():
    x = read("05_sources/source_codes.csv.gz")
    assert len(x)==272641 and x.included.sum()==203541
    assert not x.duplicated(["answer_id", "source_no"]).any()
    assert x[["authority", "publisher_type", "recency"]].count().tolist() == [191399, 198199, 114818]
    assert x.loc[x.included.eq(0), ["authority","publisher_type","recency"]].isna().all().all()
    a = read("05_sources/answer_scores.csv").set_index("answer_id")
    meta = sample()
    eligible = meta.index[meta.task.isin(["Q3","Q4"])]
    assert a.index.is_unique and set(a.index) == set(eligible) and x.answer_id.isin(eligible).all()
    np.testing.assert_array_equal(x.groupby("answer_id").included.sum().reindex(a.index, fill_value=0), a.included)
    levels = {1:1.25,2:1.75,3:2.5,4:3.5,5:4.5}
    np.testing.assert_allclose(x.tier.map(levels),x.authority)
    np.testing.assert_allclose(100*np.exp(-.01*x.age_months),x.recency)
    for col,precision in [("authority",4),("recency",6),("diversity",0)]:
        field = "publisher_type" if col=="diversity" else col
        grouped = x.groupby("answer_id")[field]
        n = grouped.count().reindex(a.index,fill_value=0)
        np.testing.assert_array_equal(n,a["n_"+col])
        valid = a.loc[n>0]
        if col=="diversity":
            shares = pd.crosstab(x.answer_id,x.publisher_type,normalize="index")
            np.testing.assert_allclose(shares.loc[valid.index],valid.filter(regex="^share_"),atol=1e-8)
        else:
            np.testing.assert_allclose(grouped.mean().loc[valid.index],valid[col],
                                       rtol=0,atol=.5001*10**(-precision))
    print("Source denominators, proportions and scores verified.")


if __name__=="__main__":
    answers()
    specificity()
    adaptation()
    sources()
