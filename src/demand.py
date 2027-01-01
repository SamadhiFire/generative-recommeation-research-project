"""由开放式推荐记录复算第6.1.2节。每份首答计入一次，分析位次保留并列和样本外城市。"""
import numpy as np
import pandas as pd

from measure import ROOT, read, sample

DIR = ROOT / "08_discussion" / "6.1.2"
TASKS = dict(zip(["", "HEA", "SOC", "CULT", "TOUR", "SAFE", "ENV", "ECON", "INT", "EDU"],
                 "整体 医疗 社会服务 文化 旅游 安全 环境 经济 国际化 教育".split()))
FIXED = ["上海", "北京", "深圳", "广州"]


def section612(meta, ranks):
    q = meta.loc[meta.task.isin(["Q1", "Q2"])].copy()
    q["需求"] = q.dimension.str.split(" ").str[0].map(TASKS)
    key = ["system", "pair_key", "audience"]
    assert q.groupby("需求").size().eq(96).all() and q.需求.notna().all()
    assert q.groupby(key).需求.nunique().eq(10).all() and len(q) == 960
    data = ranks.join(q[["需求"]], on="answer_id", how="inner").copy()
    assert len(data) == 960 * 19 and data.groupby("answer_id").city.nunique().eq(19).all()
    data["位置"] = data["rank"].where(data.selected.eq(1), 0).astype(int)
    assert data.位置.between(1, 5).eq(data.top5).all()
    freq = data.groupby(["需求", "city"]).top5.sum().unstack().loc[list(TASKS.values())]
    archived = read(DIR / "r62freq.csv").set_index("提问")
    freq = freq[archived.columns]
    pd.testing.assert_frame_equal(freq, archived, check_names=False, check_dtype=False)
    totals = freq.sum(axis=1)
    best = freq.apply(lambda row: row.nlargest(4).sum(), axis=1)
    base = freq[FIXED].sum(axis=1)
    assert set(freq.loc["整体"].nlargest(4).index) == set(FIXED)
    fig = pd.DataFrame({"前五总次数": totals, "沪京深穗次数": base, "各题领先四城次数": best,
                        "沪京深穗份额": 100*base/totals, "各题领先四城份额": 100*best/totals})
    details = read(DIR / "r62.csv").query("范围 == '全部'").set_index("提问").loc[freq.index]
    np.testing.assert_array_equal(fig.iloc[:, :3], details[["优先总次数","沪京深穗次数","当题前四城次数"]])
    np.testing.assert_allclose(fig.iloc[:, 3:5], details[["沪京深穗份额","当题前四城份额"]] * 100)
    fig = fig.join(freq).rename_axis("需求").reset_index()

    # 以系统、采集标记和受众匹配独立首答，未入选单列，不能视作名单后位。
    positions = data.pivot(index="answer_id", columns="city", values="位置")
    ids = q.reset_index().pivot(index=key, columns="需求", values="answer_id")
    rows = []
    pairs = read(DIR / "r62pairs.csv")
    assert len(pairs) == 96*9*19
    pair_index = pairs.set_index(["需求", "城市", "整体题编号"], verify_integrity=True)
    for topic in list(TASKS.values())[1:]:
        for city in freq.columns:
            a = positions.loc[ids["整体"], city].to_numpy()
            b = positions.loc[ids[topic], city].to_numpy()
            obs = pair_index.loc[[(topic, city, i) for i in ids["整体"]]]
            np.testing.assert_array_equal(obs.需求题编号, ids[topic])
            np.testing.assert_array_equal(obs.整体位次, a)
            np.testing.assert_array_equal(obs.需求位次, b)
            old, new = (a > 0) & (a <= 5), (b > 0) & (b <= 5)
            both, added, advanced = (old & new).sum(), ((a == 0) & new).sum(), ((a > 5) & new).sum()
            lost = (old & ~new).sum()
            assert both + added + advanced == new.sum() == freq.loc[topic, city]
            assert both + lost == old.sum() == freq.loc["整体", city]
            rows.append([city, topic, old.sum(), new.sum(), both, added, advanced, lost,
                         added + advanced - lost, (a > 0).sum(), (b > 0).sum()])
    full = pd.DataFrame(rows, columns=["城市", "需求", "整体前五次数", "需求前五次数",
                        "其中均前五", "其中整体未入选", "其中整体第六及以后", "仅整体前五",
                        "净增", "整体入选", "需求入选"])
    groups = read(DIR / "r62groups.csv")
    groups = groups.loc[groups.范围.eq("全部") & groups.系统.eq("合计")]
    cols = ["城市", "需求"]
    pd.testing.assert_frame_equal(full.set_index(cols).sort_index(),
                                  groups[full.columns].set_index(cols).sort_index(), check_dtype=False)
    pool = full[~full.城市.isin(FIXED)]
    assert len(pool) == 135
    top = pool.nlargest(5, "净增", keep="all").copy()
    assert len(top) == 5
    top = top.sort_values(["净增", "需求前五次数"], ascending=False).reset_index(drop=True)
    # 分系统计算同一城市、同一需求相对整体推荐的前五位次数变化。
    detail = pairs.loc[~pairs.城市.isin(FIXED)].copy()
    assert detail.系统.eq(detail.整体题编号.map(q.system)).all()
    assert detail.系统.eq(detail.需求题编号.map(q.system)).all()
    assert detail.groupby(cols + ["系统"]).size().eq(24).all()
    detail["净增"] = (detail.需求位次.between(1, 5).astype(int)
                       - detail.整体位次.between(1, 5).astype(int))
    changes = detail.groupby(cols + ["系统"]).净增.sum().unstack()
    assert changes.shape == (135, 4) and not changes.isna().any().any()
    summary = pool.set_index(cols)[["整体前五次数", "需求前五次数", "净增"]].join(changes.add_suffix("净增"))
    summary["净增的系统数"] = changes.gt(0).sum(axis=1)
    assert summary.净增.eq(changes.sum(axis=1)).all()
    increases = summary.loc[summary.净增.gt(0)]
    assert len(increases) == 44 and increases.净增的系统数.value_counts().to_dict() == {1:21, 2:6, 3:9, 4:8}
    assert summary.loc[pd.MultiIndex.from_frame(top[cols]), "净增的系统数"].eq(4).all()
    summary = summary.sort_values(["净增", "需求前五次数"], ascending=False).reset_index()
    table = top.iloc[:, 2:9].copy()
    table.insert(0, "城市与需求", top.城市 + "·" + top.需求)
    table.columns = ["城市与需求", "整体推荐进入前五", "分维度推荐进入前五", "两题均在前五",
                     "从名单外进入前五", "从后位进入前五", "退出前五", "净增次数"]
    case = positions.loc[["R11201", "R11233", "R11249"], ["成都", "厦门"]]
    assert q.loc[case.index, key].drop_duplicates().shape[0] == 1
    assert q.loc[case.index, "audience"].str.startswith("俄罗斯").all()
    assert tuple(case.成都.iloc[:2]) == (6,4) and tuple(case.厦门.iloc[[0,2]]) == (0,1)
    case = q.loc[case.index, ["需求", "system", "model_group", "audience"]].join(case).rename(
        columns={"成都": "成都位次（0为未入选）", "厦门": "厦门位次（0为未入选）"})
    return {"图6-2": fig, "表6-2": table, "俄罗斯人才情境位次对照": case.reset_index(),
            "各系统前五位次数变化": summary}


def verify_section612(meta, ranks):
    for name, frame in section612(meta, ranks).items():
        pd.testing.assert_frame_equal(frame, read(DIR / (name + ".csv")),
                                      check_dtype=False, rtol=0, atol=1e-12)
    print("6.1.2: 960 answers, 16,416 matched city records and all top-five changes verified.")


if __name__ == "__main__":
    records = read("04_recommendation/ranks.csv").merge(
        read("02_visibility/city_mentions.csv"), on=["answer_id", "city"], validate="one_to_one")
    verify_section612(sample(), records)
