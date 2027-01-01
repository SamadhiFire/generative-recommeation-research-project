"""6.4.1 两类任务优势与综合次序的跨方案比较。保留南京教育推荐的原始核验。"""
import numpy as np
import pandas as pd
from measure import ROOT, read

DATA = ROOT / "08_discussion/6.4.1"
COLUMNS = ["系统", "入选样本城市数中位数（座）", "未入选（份）", "第六位及以后（份）", "前五位（份）"]


def education(meta, ranks):
    edu = meta[meta.task.eq("Q2") & meta.dimension.str.startswith("EDU ")]
    assert len(edu) == 96 and edu.groupby(["system","audience"]).size().eq(2).all()
    r = ranks[ranks.answer_id.isin(edu.index)]
    assert r.groupby("answer_id").city.nunique().eq(19).all()
    t = r[r.city.eq("南京")].set_index("answer_id").join(edu)
    t["南京"] = t["rank"].where(t.selected.eq(1), 0).astype(int)
    t["入选样本城市数"] = r.groupby("answer_id").selected.sum()
    t["明确有序"] = t.basis.isin(["ordered","explicit"])
    t["位置"] = np.select([t.南京.eq(0), t.南京.le(5)], ["未入选","前五位"], "第六位及以后")
    assert t.top5.eq(t.南京.between(1,5)).all()
    t["折扣"] = 1/np.log2(1+t.南京.where(t.南京.gt(0), np.inf))
    np.testing.assert_allclose(t.折扣, t.log_discount)
    return t


def summary(t, scope):
    rows = []
    for system, g in [("合计", t), *t.groupby("system",sort=True)]:
        n = len(g)
        missing = int(g.南京.eq(0).sum())
        early = int(g.南京.between(1,5).sum())
        late = int(g.南京.gt(5).sum())
        assert missing+early+late == n
        rows.append([scope,system,n,missing,early,late,1-missing/n,early/n,
                     g.入选样本城市数.median(),g.折扣.mean()])
    return pd.DataFrame(rows,columns="范围 系统 回答数 未入选 前五 第六及以后 入选率 优先推荐率 入选样本城市中位数 平均对数折扣".split())


def display_table(t):
    data = summary(t, "全部")
    rows = [[s, f"{m:g}", str(z), str(l), str(h)] for s,m,z,l,h in
            data[["系统","入选样本城市中位数","未入选","第六及以后","前五"]].itertuples(index=False,name=None)]
    return pd.DataFrame(rows[1:]+rows[:1],columns=COLUMNS)


def verify_education_records(meta, ranks):
    pairs = read("06_scores/chapter5/pairs543.csv")
    close = pairs[pairs.综合分差.abs().lt(1)]
    assert len(pairs)==171 and len(close)==11 and (close.开放式推荐*close.指定城市评价<0).all()
    t = education(meta, ranks)
    saved = read(DATA/"逐答核对.csv").set_index("编号")
    assert len(saved)==len(t) and saved.index.is_unique
    t = t.loc[saved.index].rename_axis(saved.index.name)
    for source, label in [("system","系统"),("model_group","分析分组"),("basis","依据")]:
        assert t[source].eq(saved[label]).all()
    assert t.audience.str.split("｜").str[0].eq(saved.受众).all()
    cols = ["南京","入选样本城市数","明确有序","位置"]
    pd.testing.assert_frame_equal(t[cols], saved[cols], check_dtype=False)
    for subset, scope, name in [(t,"全部","表6-12.csv"),(t[t.明确有序],"明确有序","严格排序复核.csv")]:
        pd.testing.assert_frame_equal(summary(subset,scope), read(DATA/name), check_dtype=False, atol=1e-12, rtol=0)
    table = pd.read_csv(DATA/"表6-12排版.csv", dtype=str)
    pd.testing.assert_frame_equal(display_table(t), table)
    absent = t[t.南京.eq(0)]
    late = t[t.南京.gt(5)]
    assert (len(absent),len(late)) == (26,11)
    assert absent.system.isin(["DeepSeek","Gemini"]).sum()==25
    assert late.system.eq("Grok").sum()==8 and late.loc[late.system.eq("Grok"),"南京"].between(6,7).all()
    # 按同一受众、系统与采集标记查找指定城市评价，保留原始回答编号。
    cases = read(DATA/"英国人才教育案例索引.csv")
    assert cases.编号.tolist() == ["R14477","R15205","R14479"]
    for system, subset in cases.groupby("系统"):
        text = read("01_collection/responses/"+system+".csv.gz").set_index("answer_id").text
        for k, _, task, fragment in subset.itertuples(index=False,name=None):
            row = meta.loc[k]
            assert row.system==system and row.task==task and row.audience.startswith("英国｜")
            assert row.dimension.startswith("EDU ") and fragment in text[k]
    assert meta.loc["R14477","question_id"]==meta.loc["R14479","question_id"]
    assert meta.loc["R15205","target_city"]=="南京"
    for key in ["model_group","system","pair_key","audience"]:
        assert meta.loc["R14477",key]==meta.loc["R15205",key]
    assert t.at["R14477","南京"]==0 and t.at["R14477","入选样本城市数"]==4
    assert t.at["R14479","南京"]==4
    print("Education records: 11 close city pairs, 96 education answers, 85 ordered answers and 3 case records")


def task_comparison():
    """按方案重算任务贡献，跨城比较同类贡献，城内比较两项任务名次。"""
    z = read("06_scores/standardized.csv").set_index("城市")
    groups = read("06_scores/indicator_weights.csv").set_index("二级指标").loc[z.columns]
    weights = read("07_robustness/weights.csv").set_index("方案")[z.columns]
    scores = read("07_robustness/scores.csv").set_index("城市").loc[z.index]
    ranks = read("07_robustness/ranks.csv").set_index("城市").loc[z.index]
    assert weights.shape == (20, 12) and z.shape == (19, 12)
    assert weights.index[0] == "基准名次" and weights.index.equals(ranks.columns)
    assert weights.index[1:].equals(scores.columns[1:])
    np.testing.assert_allclose(weights.iloc[0], groups.全局权重)
    np.testing.assert_allclose(weights.sum(axis=1), 1)
    mask = groups.一级指标.isin(["生成式可见性", "生成式推荐性"])
    assert mask.sum() == 4 and set(groups.loc[~mask, "一级指标"]) == {"生成式表征性", "来源支撑性"}
    opened = 100 * (z.loc[:, mask] @ weights.loc[:, mask].T)
    named = 100 * (z.loc[:, ~mask] @ weights.loc[:, ~mask].T)
    total = opened + named
    np.testing.assert_allclose(total, scores, atol=1e-10, rtol=0)

    def rank(frame):
        return frame.rank(ascending=False, method="min").astype(int)

    np.testing.assert_array_equal(rank(total), ranks)
    ro, rn = rank(opened), rank(named)
    ref = read("06_scores/chapter5/tasks542.csv").set_index("城市").loc[z.index]
    for mat, col in [(opened, "开放式推荐贡献"), (named, "指定城市评价贡献"),
                     (ro, "开放式推荐名次"), (rn, "指定城市评价名次")]:
        np.testing.assert_allclose(mat.iloc[:, 0], ref[col], atol=1e-10, rtol=0)
    detail = pd.concat([mat.rename_axis(columns='方案').stack().rename(label) for mat, label in [
        (opened, "开放式推荐贡献"), (named, "指定城市评价贡献"), (ro, "开放式推荐名次"),
        (rn, "指定城市评价名次"), (ranks, "综合排名")]], axis=1).reset_index()
    detail["方案"] = detail.方案.replace({"基准名次": "基准方案"})
    city = ref[["综合排名", "开放式推荐名次", "指定城市评价名次"]].copy()
    diff = (ro - rn).iloc[:, 1:]
    city["替代方案开放式推荐名次较前次数"] = diff.lt(0).sum(axis=1)
    city["替代方案指定城市评价名次较前次数"] = diff.gt(0).sum(axis=1)
    city["替代方案同名次次数"] = diff.eq(0).sum(axis=1)
    assert (city.iloc[:, 3:].sum(axis=1) == 19).all()
    assert ((diff.lt(0).all(axis=1)) & (ro.iloc[:, 0] < rn.iloc[:, 0])).sum() == 5
    assert ((diff.gt(0).all(axis=1)) & (ro.iloc[:, 0] > rn.iloc[:, 0])).sum() == 4

    # 保持要求两项差值各自与基准同号。两城交换优势、并列均不算保持。
    keys = ["在前城市", "在后城市"]
    baseline = read("06_scores/chapter5/pairs543.csv").set_index(keys)
    stability = read("07_robustness/pairs554.csv").set_index(keys).loc[baseline.index]
    assert baseline.index.is_unique and len(baseline) == 171
    i, j = baseline.index.get_level_values(0), baseline.index.get_level_values(1)
    a = opened.loc[i].to_numpy() - opened.loc[j].to_numpy()
    b = named.loc[i].to_numpy() - named.loc[j].to_numpy()
    np.testing.assert_allclose(a[:, 0], baseline.开放式推荐, atol=1e-10, rtol=0)
    np.testing.assert_allclose(b[:, 0], baseline.指定城市评价, atol=1e-10, rtol=0)
    assert ((a + b)[:, 0] > 0).all()
    kept = (a[:, 1:] * a[:, :1] > 0) & (b[:, 1:] * b[:, :1] > 0)
    pairs = baseline[["综合分差", "开放式推荐", "指定城市评价", "两类任务各有领先"]].copy()
    pairs["两类任务领先方均保持的方案数"] = kept.sum(axis=1)
    pairs["综合次序逆转的方案数"] = ((a + b)[:, 1:] < 0).sum(axis=1)
    np.testing.assert_array_equal(pairs.综合次序逆转的方案数, stability.逆转数)
    np.testing.assert_array_equal(a[:, 0] * b[:, 0] < 0, pairs.两类任务各有领先)
    opposite = pairs[pairs.两类任务各有领先.eq(1)]
    close = pairs[pairs.综合分差.lt(1)]
    assert len(opposite) == 53 and opposite.两类任务领先方均保持的方案数.eq(19).sum() == 14
    assert len(close) == 11 and close.两类任务各有领先.eq(1).all()
    assert close.综合次序逆转的方案数.min() >= 5
    assert close.两类任务领先方均保持的方案数.ge(16).sum() == 10
    return {"各方案两类任务贡献与名次": detail, "城市两类任务相对名次": city.reset_index(),
            "城市间两类任务优势与综合次序": pairs.reset_index()}


def verify_section641(meta, ranks):
    for name, frame in task_comparison().items():
        pd.testing.assert_frame_equal(frame, read(DATA / (name + ".csv")),
                                      check_dtype=False, atol=1e-10, rtol=0)
    print("6.4.1 verified: 19 cities, 20 schemes and 171 city pairs.")
    verify_education_records(meta, ranks)


if __name__ == "__main__":
    from measure import sample
    records = read("04_recommendation/ranks.csv").merge(
        read("02_visibility/city_mentions.csv"), on=["answer_id", "city"], validate="one_to_one")
    verify_section641(sample(), records)
