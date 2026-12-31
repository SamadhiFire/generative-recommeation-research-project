"""复算第6.1.1节的同题跨系统比较，限定于具体需求推荐中的样本城市。"""
from itertools import combinations, product

import numpy as np
import pandas as pd

from measure import ROOT, read, sample

DIR = ROOT / "08_discussion" / "6.1.1"


def section611(meta, ranks, pairs):
    """每道题每个系统有两份首答，跨系统交叉配对。并列不参与同序比较。"""
    q = meta.loc[meta.task.eq("Q2")]
    assert len(q) == 864 and q.question_id.nunique() == 108
    ids = q.groupby(["question_id", "system"]).groups
    assert len(ids) == 432 and all(len(x) == 2 for x in ids.values())
    systems = sorted(q.system.unique())
    city = ranks.loc[ranks.answer_id.isin(q.index)].copy()
    assert len(city) == 864 * 19 and not city.duplicated(["answer_id", "city"]).any()
    chosen = city.loc[city.selected.eq(1)].copy()
    assert (chosen["rank"] >= 1).all()
    chosen["前五"] = chosen["rank"].le(5)
    assert chosen["前五"].eq(chosen.top5).all()
    chosen["四城"] = chosen.city.isin(["北京", "上海", "广州", "深圳"])
    chosen["其余前五"] = chosen["前五"] & ~chosen["四城"]
    chosen["其余后位"] = ~chosen["前五"] & ~chosen["四城"]
    counts = chosen.groupby("answer_id").agg(
        入选数=("city", "size"), 全部前五=("前五", "sum"),
        其余15城前五=("其余前五", "sum"), 其余15城第六及以后=("其余后位", "sum")
    ).reindex(q.index, fill_value=0)
    old = read(DIR / "r61answers.csv").set_index("answer_id")
    pd.testing.assert_frame_equal(counts, old.loc[q.index, counts.columns], check_dtype=False)
    totals = counts.groupby(q.system).sum()
    totals["沪京深穗前五"] = totals.全部前五 - totals.其余15城前五
    totals["四城占样本城市前五记录比例"] = totals.沪京深穗前五 / totals.全部前五
    totals["回答数"] = q.groupby("system").size()
    totals["平均入选数"] = totals.入选数 / totals.回答数
    delta = totals.loc["ChatGPT"] - totals.loc["Gemini"]
    tail = delta.其余15城第六及以后
    assert totals.loc["ChatGPT", "其余15城前五"] == totals.loc["Grok", "其余15城前五"] == 332
    assert (tail, tail + delta.其余15城前五) == (1752, 1843)

    # 逐对得分已在 discussion.compare 中从入选与位次记录复核。
    assert not pairs.duplicated(["回答甲", "回答乙"]).any()
    indexed = pairs.set_index(["回答甲", "回答乙"])
    sets = {i: set(g.city) for i, g in chosen.groupby("answer_id")}
    rows = []
    for left, right in combinations(systems, 2):
        keys = [k for question in q.question_id.unique()
                for k in product(ids[question, left], ids[question, right])]
        group = indexed.loc[keys]
        assert len(group) == 432 and group.iloc[:, :2].notna().all().all()
        rows.append([f"{left} 与 {right}", group.全部入选重合度.mean(), group.前五重合度.mean(),
                     group.同序比例.mean(), group.同序比例.count()])
        if (left, right) == ("ChatGPT", "Gemini"):
            assert sum(sets.get(j, set()) <= sets.get(i, set()) for i, j in keys) == 413
    assert len(pairs) == 432 * len(rows) == 2592
    table = pd.DataFrame(rows, columns=["系统组合", "全部入选重合度", "前五位重合度",
                                      "城市对同序比例", "同序比较有效回答对数"])
    saved = read(DIR / "tab61r.csv").query("范围 == '全部'")
    assert saved.系统组合.tolist() == table.系统组合.tolist()
    np.testing.assert_allclose(table.iloc[:, 1:].to_numpy(float),
                               saved[["全名单重合度", "前五重合度", "共同入选同序比例", "同序有效对"]])
    assert (table.前五位重合度 > table.全部入选重合度).sum() == 5
    # 表内精度与飞书正文一致，全精度结果仍见 tab61r.csv。
    for col in ["全部入选重合度", "前五位重合度"]:
        table[col] = table[col].map("{:.4f}".format)
    table["城市对同序比例"] = table["城市对同序比例"].map("{:.2%}".format)

    example = ["R17609", "R17614"]
    assert q.loc[example, "question_id"].nunique() == 1
    assert q.loc[example, "audience"].str.startswith("南非").all()
    assert q.loc[example, "dimension"].str.startswith("HEA").all()
    case = chosen.loc[chosen.answer_id.isin(example) & chosen["前五"],
                      ["answer_id", "rank", "city"]].sort_values(["answer_id", "rank"])
    case = case.join(q[["system", "model_group"]], on="answer_id").reset_index(drop=True)
    assert case.city.tolist() == ["北京", "上海", "广州", "深圳", "成都",
                                  "上海", "北京", "广州", "深圳", "成都"]
    return {"表6-1": table, "推荐范围与前五位": totals.reset_index(), "南非医疗推荐前五位": case}


def verify_section611(meta, ranks, pairs):
    for name, frame in section611(meta, ranks, pairs).items():
        archived = pd.read_csv(DIR / (name + ".csv"), dtype=str if name == "表6-1" else None)
        if name == "表6-1":
            frame = frame.astype(str)
        pd.testing.assert_frame_equal(frame, archived, check_dtype=False, atol=1e-12, rtol=0)
    print("6.1.1: system totals, overlap, order and healthcare example verified.")


if __name__ == "__main__":
    from discussion import compare
    compare()
