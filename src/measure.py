"""用任务、回答及编码明细复核 12 个指标。权重和排序使用存档精度。"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "03_representation"


def read(path):
    return pd.read_csv(ROOT / path, encoding="utf-8-sig")


def sample():
    q = read("01_collection/questions.csv").fillna("")
    a = read("01_collection/answers.csv")
    assert q.question_id.is_unique and a.answer_id.is_unique
    assert len(q) == 2400 and len(a) == 19200
    assert a.groupby(["system", "question_id"]).size().eq(2).all()
    meta = a.merge(q.drop(columns="prompt_en"), validate="many_to_one", on="question_id")
    assert meta.task.value_counts().to_dict() == {"Q1":96, "Q2":864, "Q3":1824, "Q4":16416}
    return meta.set_index("answer_id")


def blend(frame, columns):
    """整体提问占一半，另九类提问先分别取均值再等权合成。"""
    group = frame.groupby(["city", "dimension"])[columns].mean()
    assert len(group) == 190 and not group.isna().any().any()
    return (group.xs("", level="dimension") +
            group.drop("", level="dimension").groupby(level=0).mean()) / 2


def open_tasks(meta):
    a = read("02_visibility/city_mentions.csv")
    c = read("04_recommendation/ranks.csv")
    x = a.merge(c, on=["answer_id", "city"], validate="one_to_one")
    x = x.join(meta[["dimension"]], on="answer_id")
    assert len(x) == 960*19
    hit = x.selected.eq(1)
    assert ((hit & x["rank"].le(5)).astype(int) == x.top5).all()
    np.testing.assert_allclose(x.log_discount, np.where(hit, 1/np.log2(1+x["rank"]), 0))
    rates = x[x.dimension != ""].groupby(["city", "dimension"]).selected.mean().unstack()
    result = blend(x, ["selected", "top5", "log_discount"])
    result[["selected","top5"]] *= 100
    result["breadth"] = rates.sum(axis=1)**2 / (rates**2).sum(axis=1) * 100/9
    return result


def distinctiveness():
    folder = B / "02_distinctiveness"
    q3 = read(folder/"q3_tests.csv.gz")
    q4 = read(folder/"q4_tests.csv")
    assert len(q3) == 3330*19 and len(q4) == 301*19
    assert q3.selected.sum() == 404 and q4.selected.sum() == 272
    a = q3.groupby("city").selected.sum()
    b = q4.groupby(["city","dimension"]).selected.sum().unstack()
    return 50 * (a/a.max() + (b/b.max()).mean(axis=1))


def representation(meta):
    result = pd.DataFrame()
    idx = meta[["target_city","dimension"]].rename(columns={"target_city":"city"})
    items = read(B/"01_topics/item_votes.csv")
    assert len(items) == 49248 and items.answer_id.nunique() == 1824
    result["topics"] = (100*items.join(idx,on="answer_id").groupby("city").final.mean()).round(6)
    result["distinct"] = distinctiveness()
    for folder, filename, field, size in [
            ("03_specificity", "answer_scores.csv", "b3_answer", 18240),
            ("04_tone", "liwc_scores.csv", "net_pp", 18240),
            ("05_adaptation", "answer_scores.csv", "B5", 16720)]:
        x = read(B/folder/filename).join(idx,on="answer_id")
        assert len(x) == size and x.answer_id.is_unique
        if field == "net_pp":
            np.testing.assert_allclose(x.net_pp, x.tone_pos-x.tone_neg, atol=1e-8)
        if field == "b3_answer":
            np.testing.assert_allclose(x[field], (6-x.raw_mean)*100/6, atol=1e-8)
        result[field] = blend(x, [field])[field]
    return result


def sources(meta):
    x = read("05_sources/answer_scores.csv").join(
        meta[["target_city","dimension"]].rename(columns={"target_city":"city"}), on="answer_id")
    cols = [f"share_{j}" for j in range(1,15)]
    out = pd.DataFrame()
    for field, expected in [("authority",16442), ("diversity",16533), ("recency",13645)]:
        valid = x[x["n_"+field]>0]
        assert len(valid) == expected
        if field == "diversity":
            p = blend(valid,cols)
            np.testing.assert_allclose(p.sum(axis=1),1)
            entropy = -(p*np.log(p.where(p>0,1))).sum(axis=1)
            out[field] = (np.exp(entropy)-1)*100/13
        else:
            out[field] = blend(valid,[field])[field]
    return out.round({"authority":4,"diversity":6,"recency":6})


def calculate():
    meta = sample()
    ac = open_tasks(meta)
    raw = pd.concat([ac[["selected","breadth"]], representation(meta),
                     ac[["top5","log_discount"]], sources(meta)],axis=1)
    raw.index.name = "城市"
    raw.columns = ["生成式提及率", "跨维度可见广度", "表征主题丰富度", "表征独特性",
                   "信息具体度", "评价倾向", "跨文化适配度", "优先推荐率", "推荐位次",
                   "来源权威性", "来源多样性", "来源时新性"]
    assert raw.shape == (19, 12) and raw.index.is_unique and np.isfinite(raw.to_numpy()).all()
    return raw


def check():
    raw = calculate()
    reference = read("06_scores/indicator_matrix.csv").set_index("城市")
    assert raw.columns.equals(reference.columns) and set(raw.index) == set(reference.index)
    errors = (raw-reference).abs().max()
    assert raw.index.is_unique and not raw.isna().any().any()
    assert errors.max() < 1e-9, errors
    print('12 indicators verified. Maximum absolute error:', errors.max())
    return raw.loc[reference.index], reference
if __name__=="__main__":
    if (ROOT/"06_scores/indicator_matrix.csv").exists():
        check()
    else:
        print(calculate())


