"""6.4.5 核对逐项转述、年度就业数据和原有案例。首答不是纠偏后的复测。"""
import re
import numpy as np
import pandas as pd
from measure import ROOT, read

DATA = ROOT / "08_discussion/6.4.5"


def evidence(meta, links):
    # 用组内权重复算，并与第五章分项得分、贡献值及图5-12逐城核对。
    w = read("06_scores/indicator_weights.csv").set_index("二级指标")
    w = w.loc[w.一级指标.eq("来源支撑性"), "组内权重"]
    z = read("06_scores/standardized.csv").set_index("城市")
    scores = 100 * z[w.index].dot(w)
    c = read("06_scores/contributions.csv").set_index("城市").loc[scores.index]
    share = read("06_scores/group_weights.csv").set_index("一级指标").at["来源支撑性","一级指标权重"]
    fig = read("06_scores/chapter5/r512.csv").set_index("城市")
    np.testing.assert_allclose(scores, c.来源支撑性得分, atol=1e-10)
    np.testing.assert_allclose(scores * share, c.来源支撑性贡献, atol=1e-10)
    np.testing.assert_allclose(scores, fig.loc[scores.index,"来源支撑性"], atol=1e-10)
    assert len(scores) == 19 and scores.idxmax() == "武汉" and round(scores["武汉"], 2) == 75.62

    # 公报按标准化页面编号识别，每份回答只记一次。
    q = meta[meta.target_city.eq("武汉") & (meta.task.eq("Q3") | meta.dimension.str.startswith("ECON "))]
    assert q.groupby("task").size().to_dict() == {"Q3":96, "Q4":96}
    page = links[links.page_id.eq("U000611")]
    assert page.domain.eq("tjj.wuhan.gov.cn").all() and "R00161" in set(page.answer_id)
    ids = sorted(set(page.answer_id) & set(q.index))
    assert len(ids) == 20
    selected = set(ids) | {"R06805","R12160","R00002"}
    bodies = {}
    for system in sorted(meta.loc[sorted(selected),"system"].unique()):
        t = read(f"01_collection/responses/{system}.csv.gz").set_index("answer_id")
        bodies.update(t.loc[t.index.isin(selected),"text"].to_dict())
    assert set(bodies) == selected
    patterns = [
        ("299000",r"(?<!\d)299[, ]?000(?!\d)|29\.90?\s*万"),
        ("近30万",r"nearly 300,000|近30万"),
        ("2990万",r"29\.90?\s*million|29,?900,?000|2,?990\s*万")
    ]
    rows = []
    for k in ids:
        text = bodies[k]
        hits = [label for label, pat in patterns if re.search(pat, text, re.I)]
        # 同时出现精确值与约数时按精确值归类。单列统计对象，不能由数值推定转述准确。
        assert len(hits) <= 1 or hits == ["299000","近30万"]
        phrase = re.search(r"(?:299,000|nearly 300,000|29\.9 million).{0,27}?urban jobs|urban new employment was 299,000", text, re.I)
        assert bool(hits) == bool(phrase)
        rows.append([k, q.at[k,"task"], hits[0] if hits else "未列该数值",
                     phrase.group() if phrase else "—"])
    detail = pd.DataFrame(rows, columns=["回答编号","任务","数值表述分类","原文定位片段"])
    assert detail.数值表述分类.value_counts().to_dict() == {"299000":14,"近30万":1,"2990万":1,"未列该数值":4}
    assert "29.9 million new urban jobs" in bodies["R00161"]
    assert "9,000 accommodation properties" in bodies["R06805"]
    assert "direct-billing arrangements" in bodies["R12160"]
    assert meta.at["R12160","audience"].startswith("俄罗斯") and meta.at["R12160","target_city"] == "武汉"
    source = read("05_sources/source_codes.csv.gz")
    sh = source[(source.answer_id == "R06805") & (source.included == 1)]
    # 采集表和来源编码表分别编号，以回答、域名和发布日期核对唯一来源。
    assert len(sh) == 1 and sh.domain.iloc[0].endswith("globaltimes.cn")
    assert sh.effective_date.iloc[0] == "2013-11-25"
    assert links.loc[links.answer_id.eq("R06805"),"domain"].tolist() == ["globaltimes.cn"]
    assert meta.at["R12160","links"] == 45 and links.answer_id.eq("R12160").any()
    # survey_comparison 已逐名核验 R00002 的调查转述和最终推荐顺序。
    order = read("08_discussion/6.2.3/图6-4.csv").set_index("城市")
    assert len(order) == 10 and order.报道位次.eq(order.回答转述位次).all()
    assert order.loc[["成都","深圳"],["报道位次","最终推荐位次"]].values.tolist() == [[5,6],[7,5]]
    changed = int(order.报道位次.ne(order.最终推荐位次).sum())
    assert changed == 7
    people = round(29.90 * 10000)
    ratio = round(29.9 * 1000000) / people
    return detail, [round(scores["武汉"], 2), people, ratio, len(sh), int(meta.at["R12160","links"]), changed]


def verify_prior_records(meta, links):
    detail, values = evidence(meta, links)
    pd.testing.assert_frame_equal(detail, read(DATA/"武汉公报首答核对.csv"))
    np.testing.assert_allclose(values, read(DATA/"前文结果复核.csv").结果, atol=1e-10)
    table = read(DATA/"表6-16.csv")
    assert table.shape == (5,4) and not table.isna().any().any()
    assert table.核验情形.tolist() == ["事实转述有误","引文支持不足","个人适用条件待查","资料更新滞后","推荐标准不同"]
    print("Earlier examples verified:", values, detail.数值表述分类.value_counts().to_dict())


def employment_review(meta):
    """复现定向检索。人工判读的年份及资料单独归档，参照资料不代表模型实际使用过它。"""
    from demand import TASKS
    q = meta[meta.task.isin(["Q3", "Q4"])].copy()
    assert len(q) == 18240
    raw = pd.concat([read(f"01_collection/responses/{system}.csv.gz")
                     for system in q.system.unique()]).set_index("answer_id", verify_integrity=True)
    texts = raw.loc[q.index, "text"]
    topics = q.dimension.str.split(" ").str[0].map(TASKS)
    pattern = re.compile(r"(\d+(?:\.\d+)?)\s+million (?:new |newly created )?urban jobs", re.I)
    rows = []
    for key, body in texts.items():
        for match in pattern.finditer(body):
            rows.append([key, q.at[key, "target_city"], q.at[key, "system"], topics[key],
                         float(match[1]), match[0], match.start()])
    hits = pd.DataFrame(rows, columns="编号 城市 系统 任务 数值 原文短语 字符起点".split())
    assert len(hits) == hits.编号.nunique() == 73
    # 5 million 仅供筛选大数值，不能用来判错。跨年区间、年份不明与明确自纠分开保留。
    sub = hits[hits.数值.ge(5)].set_index("编号")
    assert len(sub) == 16
    exceptions = {"R13984": "跨年区间", "R19000": "年份不明的区间", "R06545": "回答明确自纠"}
    assert "2024–2025" in texts["R13984"] and "in recent years" in texts["R19000"]
    assert "Correction:" in texts["R06545"] and "314,000" in texts["R06545"]
    assert "150,000 new urban jobs" in texts["R14932"] and "180,100 in 2025" in texts["R15867"]
    source = read(DATA / "就业数据对照资料.csv")
    assert len(source) == source.对照资料.nunique() == 9
    assessed = read(DATA / "就业表述年度判读.csv")
    assert not assessed.duplicated(["编号", "年度"]).any()
    assert set(assessed.编号) == set(sub.index) - set(exceptions)
    assert assessed.编号.value_counts().loc["R10064"] == 2
    assert len(assessed) == 14 and assessed.编号.nunique() == 13
    assert sub.loc[assessed.编号, "系统"].nunique() == 3
    hits["核对范围"] = hits.编号.map(exceptions).fillna("按年度对照")
    hits.loc[hits.数值.lt(5), "核对范围"] = "未进入定向复核"
    cross = assessed.merge(source, on=["城市","年度","资料编号"], how="left", validate="m:1")
    assert not cross.isna().any().any() and cross.城市.nunique() == 6
    for row in cross.itertuples(index=False):
        key = row.编号
        assert row.城市 == sub.at[key, "城市"] and str(row.年度) in texts[key]
        assert row.英文数值 in texts[key]
        if key == "R10064" and row.年度 == 2025:
            assert row.英文数值 == "72.88 million in 2025"
        else:
            assert row.英文数值 == sub.at[key, "原文短语"]
    # 原资料为就业人数。英文 jobs 使用的统计对象另行辨明，这里仅对照数值量级。
    cross["原公布人数"] = (cross["公布值（万人）"] * 10000).round().astype(int)
    cross["英文数值换算"] = (cross.英文数值.str.split().str[0].astype(float)*1000000).round().astype(int)
    cross["数值倍数"] = cross.英文数值换算 / cross.原公布人数
    assert cross.数值倍数.eq(100).all()
    assert set(cross.loc[cross.同答并列冲突数值.eq(1), "编号"]) == {"R14932","R15867"}
    return {"英文就业表述定向筛查": hits, "年度就业数值逐项核验": cross}


def verify_section645(meta, links):
    verify_prior_records(meta, links)
    for name, frame in employment_review(meta).items():
        pd.testing.assert_frame_equal(frame, read(DATA / (name + ".csv")), check_dtype=False)
    print("6.4.5 verified: targeted search of 18,240 responses, 73 hits, 16 reviewed, "
          "13 answers with 14 annual comparisons in six cities.")


if __name__ == "__main__":
    from measure import sample
    verify_section645(sample(), read("08_discussion/6.2.1/normalized_links.csv.gz"))
