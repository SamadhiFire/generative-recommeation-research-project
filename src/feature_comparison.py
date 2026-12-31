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
    data = data.rename(columns={"answer_id": "推荐编号", "city": "城市", "system": "系统"})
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


def coverage(data):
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
    fig = result[result.范围.eq("全部")].set_index("名称")
    order = ["ChatGPT", "DeepSeek", "Gemini", "Grok", "总体", *list(TASKS.values())[1:]]
    return fig.loc[order].drop(columns="范围").reset_index()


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
    return {"图6-3": coverage(matched), "成都西安旅游推荐对照": tourism(matched)}


def verify_section613(meta, ranks):
    for name, frame in section613(meta, ranks).items():
        pd.testing.assert_frame_equal(frame, read(DIR / (name + ".csv")),
                                      check_dtype=False, rtol=0, atol=1e-12)
    print("6.1.3: 491 comparable lists, 96 tourism answers and the two case rankings verified.")


if __name__ == "__main__":
    records = read("04_recommendation/ranks.csv").merge(
        read("02_visibility/city_mentions.csv"), on=["answer_id","city"], validate="1:1")
    verify_section613(sample(), records)
