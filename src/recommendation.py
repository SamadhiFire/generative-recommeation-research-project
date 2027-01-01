"""第4.3节及附录的信度与敏感性检验，第5.3.3节的条件分解。"""
import numpy as np
import pandas as pd
from measure import read, sample, blend
from sensitivity import recommendation


def alpha(a, b, ordinal=False):
    q = np.column_stack([a, b]).astype(int)
    levels, counts = np.unique(q, return_counts=True)
    if ordinal:
        mid = counts.cumsum() - counts / 2
        r = mid[np.searchsorted(levels, q)]
        observed = ((r[:, 0] - r[:, 1]) ** 2).mean()
        expected = 2 * r.var(ddof=1)
    else:
        observed = (a != b).mean()
        expected = (q.size**2 - (counts**2).sum()) / (q.size * (q.size-1))
    return 1 - observed / expected


def diagnostics():
    meta = sample()
    y = read("04_recommendation/review_groups.csv")
    assert len(y) == 960*19 and not y.duplicated(["序号","城市"]).any()
    agreement, tests = [], []
    for name, mask in [("预实验", y.预实验 == 1), ("正式", y.预实验 == 0),
                       ("正式子样本", (y.预实验 == 0) & (y.工具标识一致 == 1))]:
        f = y.loc[mask]
        a, b = f.GLM.to_numpy(), f.Qwen.to_numpy()
        ok = (a > 0) & (b > 0)
        for label, u, v, ordinal in [
            ("是否入选", a>0, b>0, False),
            ("前五", (a>0)&(a<=5), (b>0)&(b<=5), False),
            ("共同入选位次", a[ok], b[ok], True)]:
            agreement.append([name, f.序号.nunique(), label, len(u), (u==v).sum(),
                              (u==v).mean(), alpha(u, v, ordinal)])
    agreement = pd.DataFrame(agreement, columns=[
        "样本","回答数","检验项","比较数","一致数","一致率","Krippendorff_alpha"])
    agreement["达到0.80"] = agreement.Krippendorff_alpha.ge(.8)

    x = read("04_recommendation/ranks.csv").merge(read("02_visibility/city_mentions.csv"),
             on=["answer_id","city"], validate="one_to_one").join(meta[["dimension","task"]],on="answer_id")
    x["pos"] = x["rank"].where(x.selected.eq(1), 0)
    x["p"] = x.selected
    x["h"] = x.top5
    x["v"] = x.log_discount
    b = blend(x, ["p","h","v"])
    b["h_given_selected"] = b.h / b.p.replace(0, np.nan)
    b["v_given_selected"] = b.v / b.p.replace(0, np.nan)
    for c in ("h","v"):
        np.testing.assert_allclose(b[c], b.p * b[c+"_given_selected"].fillna(0))
    base = pd.DataFrame({"优先推荐率":100*b.h, "推荐位次":b.v})
    def check(name, field, alt):
        left, right = base[field].round(10), alt.reindex(base.index).round(10)
        assert not right.isna().any()
        diff = left.rank(ascending=False, method="min")-right.rank(ascending=False, method="min")
        tests.append([name, field, left.rank().corr(right.rank()), int(diff.abs().max())])
    def compare(name, r, cities, whole):
        # 剔除特殊名单后，每类任务按实际保留回答等权，整体推荐与分维度推荐各占一半。
        df = pd.DataFrame({"city":cities,"整体":whole, "优先推荐率":100*r.between(1,5),
                           "推荐位次":1/np.log2(1+r.replace(0,np.inf))})
        scores = df.groupby(["city","整体"]).mean().groupby(level=0).mean()
        if name == "原编码":
            np.testing.assert_allclose(scores.loc[base.index],base)
        for field in base:
            check(name,field,scores[field])
    for name in ["原编码","GLM","Qwen","仲裁含回退"]:
        compare(name, y[name], y.城市, y.任务.eq("Q1"))
    for name, exclude in [("剔除无序17份",["unordered"]),("剔除无序和梯队44份",["unordered","tier"])]:
        f = x[~x.basis.isin(exclude)]
        compare(name, f.pos, f.city, f.task.eq("Q1"))
    t = recommendation(meta)
    for k in [4,6]:
        check(f"前{k}位与对数","优先推荐率",t[f"前{k}位百分比"])
    check("前5位与倒数","推荐位次",t["倒数折扣"])
    limits = []
    for k in (4,5,6):
        front = x.pos.between(1,k).groupby(x.answer_id).sum()
        later = x.pos.gt(k).groupby(x.answer_id).sum()
        limits.append([k,len(front),((front>0)&(later>0)).sum(),(front>k).sum()])
    return agreement, pd.DataFrame(tests,columns=["方案","指标","秩相关","最大名次差（并列跳号）"]), b, pd.DataFrame(
        limits,columns=["界限","回答数","界限内外均有样本城市","界限内城市数超过界限"])


def verify_recommendation():
    agreement, tests, b, limits = diagnostics()
    for df, name in [(agreement,"agreement"),(tests,"sensitivity"),(limits,"cutoffs")]:
        pd.testing.assert_frame_equal(df,read("04_recommendation/"+name+".csv"),check_dtype=False)
    ref = read("06_scores/chapter5/r511.csv").set_index("城市").loc[b.index]
    np.testing.assert_allclose(b,ref[["生成式提及率百分数","优先推荐率百分数","推荐位次",
            "入选后前五比例百分数","入选后平均对数折扣"]].values/[100,100,1,100,1])
    print("Verified coding agreement, rank sensitivity and conditional decomposition.")
    return b

