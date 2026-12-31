"""6.1.3 按提问条件匹配具体需求推荐与城市整体评价，复核图6-3及成都、西安案例。"""
import numpy as np
import pandas as pd

from measure import read, ROOT, sample
from demand import TASKS

DIR = ROOT / "08_discussion" / "6.1.3"


def check_archive(frame, name, keys):
    saved = read(DIR / (name + ".csv"))
    for data in (saved, frame):
        assert not data.duplicated(keys).any()
    pd.testing.assert_frame_equal(frame.set_index(keys).sort_index(),
                                  saved[frame.columns].set_index(keys).sort_index(),
                                  check_dtype=False, rtol=0, atol=1e-12)


def match_topics(meta, ranks):
    key = ["system", "audience", "pair_key"]
    q2 = meta[meta.task.eq("Q2")].reset_index()
    q3 = meta[meta.task.eq("Q3")].reset_index().rename(
        columns={"target_city": "city", "answer_id": "整体评价编号"})
    data = q2.merge(ranks, on="answer_id", validate="1:m").merge(
        q3[key + ["city", "整体评价编号"]], on=key + ["city"], validate="m:1")
    data = data.rename(columns={"answer_id": "推荐编号", "city": "城市", "system": "系统", "audience": "受众"})
    assert len(data) == 864 * 19 and data.整体评价编号.nunique() == 1824
    assert data.groupby("推荐编号").城市.nunique().eq(19).all()
    data["需求"] = data.dimension.str.split().str[0].map(TASKS)
    data["位次"] = data["rank"].where(data.selected.eq(1), 0).astype(int)
    data["明确有序"] = data.basis.isin(["explicit", "ordered"])
    assert data.位次.between(1, 5).eq(data.top5).all()
    # 27个条目依次对应九类需求。仅使用指定城市整体评价的最终编码。
    votes = read("03_representation/01_topics/item_votes.csv").pivot(
        index="answer_id", columns="item", values="final")
    order = ["医疗", "社会服务", "文化", "旅游", "安全", "环境", "经济", "国际化", "教育"]
    idx = data.需求.map({name: i for i, name in enumerate(order)}).to_numpy()
    items = votes.loc[data.整体评价编号, [f"Var{i}" for i in range(1, 28)]]
    flags = items.to_numpy().reshape(len(data), 9, 3)[np.arange(len(data)), idx]
    assert np.isin(flags, [0, 1]).all()
    cols = ["条目一", "条目二", "条目三"]
    data[cols] = flags
    data["覆盖"] = flags.max(axis=1)
    check_archive(data[["推荐编号", "整体评价编号", "城市", "需求", "系统", "明确有序",
                        "位次", "覆盖", *cols]], "r63cities", ["推荐编号", "城市"])
    return data


def verify_coverage_archive(data):
    # 同一名单内分组，再以回答为单位等权平均。任一组为空即不作同榜比较。
    q = data.drop_duplicates("推荐编号").set_index("推荐编号")[["系统", "需求", "明确有序"]].copy()
    for name, mask in [("前五内", data.位次.between(1, 5)), ("前五后", data.位次.gt(5))]:
        g = data.loc[mask].groupby("推荐编号").覆盖
        q[name + "城市数"] = g.size().reindex(q.index, fill_value=0)
        q[name + "覆盖数"] = g.sum().reindex(q.index, fill_value=0)
        q[name] = g.mean()
    q["前五差"] = q.前五内 - q.前五后
    check_archive(q.reset_index(), "r63rec", ["推荐编号"])
    valid = q.dropna(subset=["前五差"])
    assert len(valid) == 491 and valid.明确有序.sum() == 462
    rows = []
    for scope, sub in [("全部", valid), ("明确有序", valid[valid.明确有序])]:
        for by in ("合计", "系统", "需求"):
            groups = [("总体", sub)] if by == "合计" else sub.groupby(by)
            for label, g in groups:
                rows.append([scope, by, label, len(g), g.前五内.mean(),
                             g.前五后.mean(), 100*g.前五差.mean()])
    result = pd.DataFrame(rows, columns=["范围", "分组", "名称", "可比回答数",
                                        "优先覆盖率", "后位覆盖率", "差值百分点"])
    check_archive(result, "r63", ["范围", "分组", "名称"])



def associations(data):
    """同一需求下按19城计算秩相关。相同频次取平均秩，未入选不进入前五。"""
    d = data.assign(入选=data.位次.gt(0).astype(int), 前五=data.位次.between(1, 5).astype(int))
    assert d.需求.notna().all() and d.需求.nunique() == 9
    assert d.groupby("整体评价编号").需求.nunique().eq(9).all()
    assert d.groupby(["城市", "需求"]).整体评价编号.nunique().eq(96).all()
    city = d.groupby(["需求", "城市"], sort=False).agg(
        整体评价数=("整体评价编号", "size"), 主题提及次数=("覆盖", "sum"),
        需求推荐数=("推荐编号", "nunique"), 入选次数=("入选", "sum"), 前五次数=("前五", "sum")).reset_index()
    assert len(city) == 171 and city[["整体评价数", "需求推荐数"]].eq(96).all().all()
    city["主题提及率"] = city.主题提及次数 / city.整体评价数
    city["入选率"] = city.入选次数 / city.需求推荐数
    city["优先推荐率"] = city.前五次数 / city.需求推荐数
    summary = []
    for topic in list(TASKS.values())[1:]:
        g = city.loc[city.需求.eq(topic)]
        assert len(g) == 19 and g.主题提及次数.nunique() > 1
        rho = g[["主题提及率", "入选率", "优先推荐率"]].corr(method="spearman")
        summary.append([topic, len(g), g.主题提及次数.min(), g.主题提及次数.max(),
                        rho.loc["主题提及率", "入选率"], rho.loc["主题提及率", "优先推荐率"]])
    fig = pd.DataFrame(summary, columns=["需求", "城市数", "最少提及次数", "最多提及次数",
                                         "入选率相关系数", "优先推荐率相关系数"])

    # 先在同一份推荐题下比较，再对可比回答等权平均。未入选的城市保留在前两项分母中。
    unit = ["推荐编号", "系统", "需求", "受众", "明确有序"]
    detail = d[unit].drop_duplicates().set_index("推荐编号")
    assert len(detail) == 864 and detail.index.is_unique
    for flag, label in [(1, "涉及"), (0, "未涉及")]:
        rows = d.loc[d.覆盖.eq(flag)].groupby("推荐编号")
        for field, values in [("城市数", rows.size()), ("入选数", rows.入选.sum()), ("前五数", rows.前五.sum())]:
            detail[label+field] = values.reindex(detail.index, fill_value=0).astype(int)
    assert (detail.涉及城市数 + detail.未涉及城市数).eq(19).all()
    stats = []
    for metric, num, den in [("入选率", "入选数", "城市数"), ("优先推荐率", "前五数", "城市数"),
                             ("入选后进入前五位比例", "前五数", "入选数")]:
        for label in ("涉及", "未涉及"):
            detail[label+metric] = detail[label+num] / detail[label+den].replace(0, np.nan)
        detail[metric+"差值"] = detail["涉及"+metric] - detail["未涉及"+metric]
        for scope, group in [("全部", detail), ("明确有序", detail[detail.明确有序]),
                             *detail.groupby("系统"), *detail.groupby("需求")]:
            use = group.dropna(subset=[metric+"差值"])
            stats.append([scope, metric, len(group), len(use), use["涉及"+metric].mean(),
                          use["未涉及"+metric].mean(), 100 * use[metric+"差值"].mean()])
    stats = pd.DataFrame(stats, columns=["范围", "比较指标", "回答数", "可比回答数",
                                         "涉及组均值", "未涉及组均值", "差值百分点"])
    assert stats.loc[stats.范围.eq("全部"), "可比回答数"].tolist() == [594, 594, 436]
    return {"图6-3": fig, "城市主题与推荐表现": city, "同题比较明细": detail.reset_index(), "同题比较汇总": stats}


def tourism(data):
    # 两城同榜无需名单同时含前五与后位城市，从全部96份旅游推荐出发。
    z = data[data.需求.eq("旅游") & data.城市.isin(["成都", "西安"])]
    x = z.pivot(index="推荐编号", columns="城市", values=["位次", "覆盖", "整体评价编号"])
    out = pd.DataFrame(index=x.index)
    for city in ["成都", "西安"]:
        out[city+"位次"] = x["位次", city].astype(int)
        out[city+"旅游主题"] = x["覆盖", city].astype(int)
        out[city+"评价编号"] = x["整体评价编号", city]
    both = (out.成都位次 > 0) & (out.西安位次 > 0)
    out["同榜次序"] = np.select([~both, out.成都位次 < out.西安位次, out.成都位次 > out.西安位次],
                              ["未共同入选", "成都在前", "西安在前"], default="并列")
    check_archive(out.loc[both].drop(columns=["成都评价编号", "西安评价编号"]).reset_index(),
                  "r63cross", ["推荐编号"])
    only_xian = both & out.成都旅游主题.eq(0) & out.西安旅游主题.eq(1)
    assert (len(out), out.成都旅游主题.sum(), out.西安旅游主题.sum()) == (96, 24, 42)
    assert (out.成都位次.between(1, 5).sum(), out.西安位次.between(1, 5).sum()) == (87, 49)
    assert (both.sum(), out.同榜次序.eq("成都在前").sum()) == (75, 64)
    assert (only_xian.sum(), out.loc[only_xian, "同榜次序"].eq("成都在前").sum()) == (20, 16)
    case = out.loc[["R00033", "R11233"]]
    assert case[["成都评价编号", "西安评价编号"]].values.tolist() == [
        ["R00177", "R00185"], ["R11377", "R11385"]]
    np.testing.assert_array_equal(case[["成都位次", "西安位次"]], [[3, 5], [4, 3]])
    table = read(DIR / "tab63r.csv")
    np.testing.assert_array_equal(table.推荐位次, case[["成都位次", "西安位次"]].to_numpy().ravel())
    return out.reset_index()


def section613(meta, ranks):
    matched = match_topics(meta, ranks)
    verify_coverage_archive(matched)
    return {**associations(matched), "成都西安旅游推荐对照": tourism(matched)}


def verify_section613(meta, ranks):
    for name, frame in section613(meta, ranks).items():
        pd.testing.assert_frame_equal(frame, read(DIR / (name + ".csv")),
                                      check_dtype=False, rtol=0, atol=1e-12)
    print("6.1.3: 9 correlations for each outcome, 594 matched lists, 436 conditional comparisons and tourism cases verified.")


if __name__ == "__main__":
    records = read("04_recommendation/ranks.csv").merge(
        read("02_visibility/city_mentions.csv"), on=["answer_id","city"], validate="1:1")
    verify_section613(sample(), records)
