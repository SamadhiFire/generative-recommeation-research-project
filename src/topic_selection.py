"""6.4.2 跨系统、跨受众的议题比较与优先推荐机会来源。保留原案例核验。"""
import numpy as np
import pandas as pd
from measure import ROOT, read

DATA = ROOT / "08_discussion/6.4.2"


def verify_example_records(meta):
    scores = read("06_scores/indicator_matrix.csv").set_index("城市")
    positions = scores.rank(ascending=False, method="min").loc["西安"]
    assert len(scores) == 19 and positions.表征主题丰富度 == 1 and positions.跨文化适配度 == 17
    q = meta[meta.task.eq("Q3")]
    detail = read(DATA/"西安大连逐答核对.csv")
    items = read("03_representation/01_topics/item_votes.csv")
    sights = items[items["item"].eq("Var10")].set_index("answer_id").final
    hits = read("03_representation/02_distinctiveness/q3_hits.csv.gz")
    software = set(hits.loc[hits.term.eq("software"), "answer_id"])
    xa, dl = detail.西安整体评价, detail.大连整体评价
    for city, ids in [("西安",xa),("大连",dl)]:
        assert ids.nunique() == len(ids) == 96 and set(ids) == set(q.index[q.target_city.eq(city)])
    np.testing.assert_array_equal(sights.loc[xa], detail.涉及景点数量和重要性)
    np.testing.assert_array_equal(dl.isin(software), detail.含software)
    # 两城分别复核主题标签和词项命中，不将两者视为同一指标。
    responses = read("08_discussion/6.3.2/回答级复核.csv")
    rho = responses.特色数.rank().corr((responses.D1 / responses.n_units).rank())
    checks = read(DATA/"正文数据核验.csv")
    np.testing.assert_array_equal(checks.样本量,[19,19,len(responses),len(xa),len(dl)])
    np.testing.assert_allclose(checks.结果, [positions.表征主题丰富度,positions.跨文化适配度,
        rho, sights.loc[xa].sum(), dl.isin(software).sum()],rtol=0,atol=1e-12)
    assert len(responses)==1672 and round(rho,3)==-0.100 and dl.isin(software).sum()==76
    assert sights.loc[xa].sum()==42
    table = read(DATA/"表6-13.csv")
    assert table.备选议题.tolist()==["厦门滨海休闲","杭州骑行通勤","大连跨境软件项目","西安周末文化生活"]
    cases = read(DATA/"选题案例索引.csv")
    assert cases.表中行序.tolist()==[1,2,2,3,4] and cases.answer_id.is_unique
    raw = read("01_collection/responses/ChatGPT.csv.gz").set_index("answer_id").text
    for row, k, task, audience, a, b in cases.itertuples(index=False, name=None):
        r = meta.loc[k]
        assert r.system=="ChatGPT" and r.task==task and r.audience.split("｜")[0]==audience
        assert r.model_group == ("GPT-5.6 Sol" if row==2 else "GPT-5.5 Thinking")
        city = table.备选议题.iloc[row-1][:2]
        if task != "Q2":
            assert r.target_city == city
        else:
            assert {"杭州":"Hangzhou","西安":"Xi’an"}[city] in raw[k]
        assert a in raw[k] and b in raw[k]
    assert "Japanese-language customer support" in raw["R04993"] and "localization roles" in raw["R04993"]
    print("Example records: Xi'an ranks, 1,672 evaluations, 192 topic/term checks, 5 case records")


def topic_evidence(meta):
    """按原采集标记匹配整体推荐与分维度推荐。系统和受众分别汇总，不解读为交叉组一致。"""
    from demand import FIXED, TASKS
    q = meta[meta.task.isin(["Q1", "Q2"])].copy()
    q["需求"] = q.dimension.str.split(" ").str[0].map(TASKS)
    ids = q.reset_index().pivot(index=["system", "pair_key", "audience"],
                                columns="需求", values="answer_id")
    assert ids.shape == (96, 10) and ids.notna().all().all()
    table = read("04_recommendation/ranks.csv").merge(
        read("02_visibility/city_mentions.csv"), on=["answer_id", "city"], validate="1:1")
    table["位次"] = table["rank"].where(table.selected.eq(1), 0)
    assert table.位次.between(1, 5).eq(table.top5).all()
    pos = table.pivot(index="answer_id", columns="city", values="位次")
    assert pos.shape == (960, 19) and pos.notna().all().all()
    a = pos.loc[ids["整体"]].to_numpy()
    base = (a > 0) & (a <= 5)
    assert set(pos.columns[base.sum(axis=0).argsort()[-4:]]) == set(FIXED)
    systems = ids.index.get_level_values("system")
    audiences = ids.index.get_level_values("audience").str.split("｜").str[0]
    assert systems.nunique() == 4 and systems.value_counts().eq(24).all()
    assert audiences.nunique() == 12 and audiences.value_counts().eq(8).all()
    rows, contexts = [], []
    for topic in ids.columns.drop("整体"):
        b = pos.loc[ids[topic]].to_numpy()
        hit = (b > 0) & (b <= 5)
        delta = hit.astype(int) - base.astype(int)
        by_system = pd.DataFrame(delta, index=systems, columns=pos.columns).groupby(level=0).sum().T
        by_audience = pd.DataFrame(delta, index=audiences, columns=pos.columns).groupby(level=0).sum().T
        part = pd.DataFrame({"整体前五次数": base.sum(axis=0), "需求前五次数": hit.sum(axis=0),
                             "名单外进入前五": ((a == 0) & hit).sum(axis=0),
                             "后位进入前五": ((a > 5) & hit).sum(axis=0),
                             "退出前五": (base & ~hit).sum(axis=0),
                             "净增": delta.sum(axis=0),
                             "净增的系统数": by_system.gt(0).sum(axis=1),
                             "净增的受众情境数": by_audience.gt(0).sum(axis=1)}, index=pos.columns)
        assert part.净增.eq(part.名单外进入前五 + part.后位进入前五 - part.退出前五).all()
        assert part.净增.eq(by_system.sum(axis=1)).all() and part.净增.eq(by_audience.sum(axis=1)).all()
        part["整体推荐领先四城"] = part.index.isin(FIXED)
        rows.append(part.assign(需求=topic))
        contexts.append(by_audience.assign(需求=topic))
    def combine(parts):
        return pd.concat(parts).rename_axis("城市").reset_index().set_index(["城市", "需求"]).sort_index()
    all_cities, context = combine(rows), combine(contexts)
    assert all_cities.shape[0] == 171 and all_cities.index.is_unique
    pool = all_cities[~all_cities.整体推荐领先四城]
    prior = read("08_discussion/6.1.2/各系统前五位次数变化.csv").set_index(["城市", "需求"]).sort_index()
    cols = ["整体前五次数", "需求前五次数", "净增", "净增的系统数"]
    pd.testing.assert_frame_equal(pool[cols], prior[cols], check_dtype=False)
    gains = pool[pool.净增.gt(0)]
    common = gains[gains.净增的系统数.eq(4)]
    assert (len(pool), len(gains), len(common)) == (135, 44, 8)
    assert common.净增的受众情境数.eq(12).sum() == 5
    # 新增的两种来源按进入前五的次数比较，不把退出次数划给任一来源。
    assert (common.名单外进入前五 > common.后位进入前五).sum() == 4
    assert (common.名单外进入前五 < common.后位进入前五).sum() == 4
    return {"城市议题优先推荐机会及来源": all_cities.reset_index(),
            "各受众情境前五次数净增": context.rename_axis(columns=None).reset_index()}


def verify_section642(meta):
    for name, data in topic_evidence(meta).items():
        pd.testing.assert_frame_equal(data, read(DATA / (name + ".csv")), check_dtype=False)
    print("6.4.2 verified: 171 city-topic combinations, 135 outside the four leaders, 8 gains across systems.")
    verify_example_records(meta)


if __name__ == "__main__":
    from measure import sample
    verify_section642(sample())
