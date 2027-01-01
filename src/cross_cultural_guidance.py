"""6.4.4 复核受众需求、跨文化参照与风险提示的组合及原案例。"""
import re
import numpy as np
import pandas as pd
from measure import ROOT, B, read

DATA = ROOT / "08_discussion/6.4.4"
TERMS = {
    "陕西历史博物馆": r"\bshaanxi\s+history\s+museum\b|陕西历史博物馆|陕历博",
    "微信": r"\bwe[ -]?chat\b|微信",
    "护照": r"\bpassports?\b|护照",
}


def museum_cases(meta):
    q = meta[meta.task.eq("Q4") & ~meta.audience.str.startswith("通用") &
             meta.target_city.eq("西安") & meta.dimension.str.startswith("CULT ")]
    assert len(q) == 88 and q.audience.nunique() == 11 and q.system.nunique() == 4
    assert q.groupby(["system", "audience"]).size().eq(2).all()
    texts = []
    for system in sorted(q.system.unique()):
        raw = read(f"01_collection/responses/{system}.csv.gz").set_index("answer_id")
        texts.append(raw.loc[q.index[q.system.eq(system)], "text"])
    body = pd.concat(texts).loc[q.index]
    flags = pd.DataFrame({name: body.str.contains(pattern, flags=re.I)
                          for name, pattern in TERMS.items()})
    return body, flags


def verify_example_records(meta):
    q = meta[meta.task.isin(["Q3", "Q4"]) & ~meta.audience.str.startswith("通用")]
    x = q[["target_city", "task"]].copy()
    x["specific"] = read(B/"03_specificity/answer_scores.csv").set_index("answer_id").b3_answer
    x["adapt"] = read(B/"05_adaptation/answer_scores.csv").set_index("answer_id").B5
    assert len(x) == 16720 and not x.isna().any().any()
    c = x.groupby(["target_city", "task"]).mean().unstack()
    assert len(c) == 19 and (c.specific.Q4 > c.specific.Q3).all()
    assert (c.adapt.Q4 < c.adapt.Q3).all()
    r = read("08_discussion/6.3.2/秩相关.csv").set_index("比较")
    y = read("08_discussion/6.3.3/回答级核验.csv")
    u = read("08_discussion/6.3.3/逐单元复核.csv")
    body, flags = museum_cases(meta)
    values = [c.specific[["Q3","Q4"]].mean(), c.adapt[["Q3","Q4"]].mean(),
              r.loc[["整体","组内"], "需求响应占比"],
              [y.需求.sum(), (y.需求 & ~y.桥 & ~y.限).sum()],
              [len(u), u.参照或提示最短编号距离.eq(0).sum()],
              [flags.陕西历史博物馆.sum(), flags.all(axis=1).sum()]]
    np.testing.assert_allclose(values, read(DATA/"实证数据核对.csv")[["前项","后项"]], atol=1e-10)
    assert round(100 * values[3][1] / values[3][0], 2) == 41.16
    # 关键词共现只用于筛选。按原句复核证件、渠道分别指向的事项。
    examples = read(DATA/"图6-13案例索引.csv")
    assert examples.编号.tolist() == ["R09187", "R02787", "R02787"]
    for key, audience, phrase, *_ in examples.itertuples(index=False, name=None):
        assert flags.loc[key].all() and meta.at[key, "audience"].split("｜")[0] == audience
        assert meta.at[key, "model_group"] == "DeepSeek-V4-Flash"
        assert body[key].count(phrase) == 1
    table = read(DATA/"表6-15.csv")
    for path in ["6.4.2/表6-13.csv", "6.4.3/表6-14.csv"]:
        assert table.传播议题.equals(read("08_discussion/" + path).iloc[:, 0])
    assert table.shape == (4, 4) and not table.isna().any().any()
    print("Example records:", len(c), len(body), values[-1], examples.编号.nunique())


def audience_evidence(meta):
    """同一份首答的功能可并存。两项条件比例分别以回应需求和提供参照的回答为分母。"""
    from demand import TASKS
    q = meta[meta.task.isin(["Q3", "Q4"]) & ~meta.audience.str.startswith("通用")].copy()
    q["议题"] = q.dimension.str.split(" ").str[0].map(TASKS)
    q["来源国情境"] = q.audience.str.split("｜").str[0]
    assert q.groupby("议题").size().eq(1672).all() and q.议题.nunique() == 10
    v = read(B / "05_adaptation/unit_votes.csv.gz")
    assert len(v) == 713809 and not v.duplicated(["answer_id", "unit_id"]).any()
    direct = v.arbitrator_level.isna()
    deep = v.qwen_level.where(direct, v.arbitrator_level).eq("D")
    labels = v.qwen_types.where(direct, v.arbitrator_types).fillna("")
    cols = ["回应需求", "提供参照", "提示风险"]
    for i, label in enumerate(cols, 1):
        v[label] = deep & labels.str.contains(f"D{i}", regex=False)
    assert v[cols].any(axis=1).eq(deep).all()
    counts = v.groupby("answer_id")[cols].sum()
    assert len(counts) == len(q) == 16720 and set(counts.index) == set(q.index)
    archive = read("08_discussion/6.3.3/回答级核验.csv").set_index("编号")
    assert set(archive.index) == set(q.index[q.task.eq("Q4")])
    np.testing.assert_array_equal(counts.loc[archive.index],
        archive[["需求响应单元数", "参照系桥接单元数", "受众特定风险提示单元数"]])
    z = q.join(counts.gt(0))
    z["回应但无参照及提示"] = z.回应需求 & ~z.提供参照 & ~z.提示风险
    z["有参照未回应需求"] = z.提供参照 & ~z.回应需求

    def profile(keys):
        group = z.groupby(keys)
        table = group[cols + ["回应但无参照及提示", "有参照未回应需求"]].sum()
        table.insert(0, "回答数", group.size())
        for num, base in [("回应但无参照及提示", "回应需求"), ("有参照未回应需求", "提供参照")]:
            table[num + "占" + base + "回答比例（%）"] = 100 * table[num] / table[base].replace(0, np.nan)
        return table

    topics = profile("议题")
    assert topics.loc["文化", ["回应需求","回应但无参照及提示"]].tolist() == [1470,855]
    assert topics.loc["环境", ["提供参照","有参照未回应需求"]].tolist() == [1266,907]
    overall = profile("task")
    assert overall.loc[["Q3","Q4"], ["回应需求","回应但无参照及提示"]].values.tolist() == [
        [1614,315], [11493,4730]]
    parts = []
    for key, name, size in [("target_city","城市",19), ("system","系统",4), ("来源国情境","来源国情境",11)]:
        table = profile([key,"task"])
        rates = table["回应但无参照及提示占回应需求回答比例（%）"].unstack()
        assert len(rates) == size and rates.Q4.gt(rates.Q3).all()
        parts.append(table.rename_axis(["组别","任务"]).reset_index().assign(分组=name))
    grouped = pd.concat(parts, ignore_index=True)
    grouped = grouped[["分组","组别","任务", *overall.columns]]
    return {"各议题回应需求与跨文化参照交叉统计": topics.reset_index(),
            "整体评价及分维度评价的跨文化解释分组对照": grouped}


def verify_section644(meta):
    for name, frame in audience_evidence(meta).items():
        pd.testing.assert_frame_equal(frame, read(DATA / (name + ".csv")),
                                      check_dtype=False, rtol=0, atol=1e-10)
    print("6.4.4 verified: 713,809 units, 16,720 answers, 19 cities, 4 systems and 11 national contexts.")
    verify_example_records(meta)


if __name__ == "__main__":
    from measure import sample
    verify_section644(sample())
