"""5.3.1：还原入选记录、两项分项计入分和171组不重复的城市比较。"""
from itertools import combinations

import numpy as np
import pandas as pd

from measure import read, sample


def visibility_tables():
    meta = sample()
    tasks = meta.loc[meta.task.isin(["Q1", "Q2"]), "dimension"]
    archive = read("06_scores/chapter5/fig55r.csv").set_index("城市")
    data = read("02_visibility/city_mentions.csv")
    hits = data.pivot(index="answer_id", columns="city", values="selected")
    assert hits.shape == (960, 19) and hits.isin([0, 1]).all().all()
    assert hits.index.difference(tasks.index).empty and tasks.value_counts().eq(96).all()
    counts = hits.groupby(tasks).sum().T.loc[archive.index]
    overall = counts.pop("")
    assert counts.shape == (19, 9)
    pd.testing.assert_series_equal(overall, archive["整体入选数"], check_names=False)
    for col in counts:
        pd.testing.assert_series_equal(counts[col], archive[col+"入选数"], check_names=False)
    exposure = (overall/96 + counts.sum(axis=1)/864)*50
    effective = counts.sum(axis=1)**2/(counts**2).sum(axis=1)
    frame = pd.DataFrame({"生成式提及率":exposure, "跨维度可见广度":effective*100/9})
    np.testing.assert_allclose(effective, archive["有效可见维度数"])
    np.testing.assert_allclose(frame, archive[frame.columns], rtol=0, atol=1e-10)
    np.testing.assert_array_equal(frame.rank(ascending=False,method="min"),
                                  archive[[k+"排名" for k in frame]])
    weights = read("06_scores/indicator_weights.csv").set_index("二级指标")
    z = (frame-frame.min())/(frame.max()-frame.min())
    points = z*weights.loc[frame.columns,"组内权重"]*100
    score = points.sum(axis=1)
    np.testing.assert_allclose(points, archive[[k+"计入分项" for k in points]], rtol=0, atol=1e-10)
    np.testing.assert_allclose(score, archive["生成式可见性"], rtol=0, atol=1e-10)
    known = read("06_scores/contributions.csv").set_index("城市")
    np.testing.assert_allclose(score, known.loc[score.index,"生成式可见性得分"], rtol=0, atol=1e-10)
    np.testing.assert_array_equal(score.rank(ascending=False,method="min"),archive["分项排名"])
    detail = read("06_scores/chapter5/fig56r.csv").set_index("城市维度")
    assert detail["回答数"].eq(96).all() and len(detail)==9 and detail.index.is_unique
    counts.columns = [s.split(" ",1)[1] for s in counts]
    for city in ["西安","大连"]:
        n = counts.loc[city,detail.index]
        np.testing.assert_array_equal(n,detail[city+"入选数"])
        np.testing.assert_allclose(n*100/96,detail[city+"入选率（%）"])
    # 每组均以前者（可见性较高的城市）减后者，负值表示该项落后。
    rows = []
    for a,b in combinations(score.sort_values(ascending=False).index, 2):
        df, db = points.loc[a]-points.loc[b]
        gap = score[a]-score[b]
        assert gap > 0 and not np.isclose(df,db,atol=1e-12,rtol=0)
        np.testing.assert_allclose(df+db, gap, rtol=0, atol=1e-12)
        delta = exposure[a]-exposure[b]
        order = "相同" if abs(delta)<1e-12 else ("较高" if delta>0 else "较低")
        rows.append([a,b,delta,df,db,gap,points.columns[int(db>df)],order])
    pairs = pd.DataFrame(rows,columns=["可见性领先城市","比较城市","提及率差（百分点）",
                         "生成式提及率计入分差","跨维度可见广度计入分差","可见性分差",
                         "主要优势来源","领先城市的提及率"])
    return pairs


def verify_visibility():
    pairs = visibility_tables()
    pd.testing.assert_frame_equal(pairs, read("06_scores/chapter5/pairs531.csv"), rtol=0, atol=1e-10)
    assert len(pairs) == 171
    assert pairs["主要优势来源"].value_counts().to_dict() == {"生成式提及率":137,"跨维度可见广度":34}
    wide = pairs[pairs["主要优势来源"]=="跨维度可见广度"]
    assert wide["领先城市的提及率"].value_counts().to_dict() == {"较低":25,"相同":1,"较高":8}
    print("5.3.1 verified: 960 answers, 19 cities, 171 pairs, figures 5-5 and 5-6.")
    return pairs

