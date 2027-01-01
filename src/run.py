"""从归档的提问和编码记录复核论文，离线运行。"""
import csv
import hashlib

import numpy as np
import pandas as pd
from measure import read, check, calculate, ROOT
from scores import verify, solve, evaluation_tables
from collection import check_collection
from distinctiveness import check_features
from sensitivity import evaluate
from discussion import compare
from audit import answers, specificity, adaptation, sources
from d_rules import self_check
from source_review import verify_sources
from source_pairs import verify_source_pairs
from rank_stability import verify_rank_stability
from combination import verify_combinations
from leave_one_out import verify_omissions
from equal_weighting import verify_equal_weighting
from compensation import verify_compensation
from task_comparison import verify_task_comparison
from association import verify_associations
from recommendation import verify_recommendation
from visibility import verify_visibility
from representation_pairs import verify_representation
from recommendation_pairs import verify_recommendation_pairs


def inventory():
    with (ROOT/"manifest.csv").open("r",encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            path = ROOT/r["path"]
            assert path.resolve().is_relative_to(ROOT)
            assert hashlib.sha256(path.read_bytes()).hexdigest()==r["sha256"],path
    print("Archive checksums verified.")


def comparison_summary(frames):
    """第5.3节。四个分项分别确定领先方，用组内加权分差解释分项差距。"""
    from itertools import combinations
    spec = [
        ("生成式可见性", "可见性领先城市", ["生成式提及率","跨维度可见广度"]),
        ("生成式表征性", "表征性领先城市", ["表征主题丰富度","表征独特性","信息具体度","评价倾向","跨文化适配度"]),
        ("生成式推荐性", "推荐性领先城市", ["优先推荐率","推荐位次"]),
        ("来源支撑性", "分项领先城市", ["来源权威性","来源多样性","来源时新性"]),
    ]
    scores = read("06_scores/contributions.csv").set_index("城市", verify_integrity=True)
    expected = {frozenset(pair) for pair in combinations(scores.index, 2)}
    assert len(expected) == 171 and len(frames) == len(spec)
    rows = []
    for frame, (group, leader, indicators) in zip(frames, spec):
        if "方案" in frame:
            frame = frame.loc[frame["方案"] == "基准"]
        keys = {frozenset(pair) for pair in zip(frame[leader], frame["比较城市"])}
        assert keys == expected and len(frame) == len(keys)
        unit = "计入分差" if group == "生成式可见性" else "加权分差"
        delta = frame[[name + unit for name in indicators]].to_numpy()
        points = scores[group+"得分"]
        gap = frame[leader].map(points) - frame["比较城市"].map(points)
        np.testing.assert_allclose(delta.sum(axis=1), gap, atol=1e-8, rtol=0)
        assert gap.gt(0).all() and (np.diff(np.sort(delta, axis=1)[:, -2:], axis=1) > 1e-10).all()
        # 取正向优势最大项，不能将抵消优势的负分差按绝对值计入。
        key = "主要优势来源" if "主要优势来源" in frame else "正向分差最大的指标"
        np.testing.assert_array_equal(np.array(indicators)[delta.argmax(axis=1)], frame[key])
        for item in indicators:
            count = int(frame[key].eq(item).sum())
            rows.append([group, item, len(frame), count, count/len(frame)])
    return pd.DataFrame(rows, columns=["分项","二级指标","比较组数","主要优势组数","占本分项比较组数的比例"])


def source_results(raw):
    """由公开的逐答记录重算来源检验及第六章的信源对照。"""
    from collections import defaultdict
    from itertools import combinations
    from measure import sample
    from source_review import LABELS, source_review
    from sensitivity import source_tests
    from source_overlap import section621
    from task_sources import matched, portal_tables
    from survey_comparison import survey_data

    meta = sample()
    results = source_review(raw[LABELS])
    scenarios, results["sensitivity_summary"] = source_tests(meta)
    results["source_scenarios"] = scenarios.reset_index()
    links = read("08_discussion/6.2.1/normalized_links.csv.gz")
    assert len(links) == 277913 and not links.duplicated(["answer_id", "page_id"]).any()
    assert links.answer_id.isin(meta.index).all()
    sites, pages = defaultdict(set), defaultdict(set)
    for i, site, page in links[["answer_id", "site_id", "page_id"]].itertuples(index=False, name=None):
        sites[i].add(site)
        pages[i].add(page)

    records = read("04_recommendation/ranks.csv").merge(
        read("02_visibility/city_mentions.csv"), on=["answer_id", "city"], validate="one_to_one")
    orders = defaultdict(dict)
    for row in records[records.selected.eq(1)].itertuples():
        orders[row.answer_id][row.city] = row.rank
    rec = meta[meta.task.isin(["Q1", "Q2"])]
    lookup = {(a.system, a.pair_key, a.audience, a.dimension): a.Index for a in rec.itertuples()}
    assert len(lookup) == len(rec) == 960
    top = {i: {city: pos for city, pos in orders[i].items() if pos <= 5} for i in rec.index}
    rows = []
    for _, group in rec[rec.task.eq("Q2")].groupby("question_id"):
        for i, j in combinations(group.index, 2):
            if group.at[i, "system"] != group.at[j, "system"]:
                rows.append([i, j, top[i] == top[j], len(sites[i] & sites[j]), len(pages[i] & pages[j])])
    pairs = pd.DataFrame(rows, columns=["回答甲", "回答乙", "前五同序", "共同站点数", "共同网址数"])
    overlap = section621(meta, records, pairs, links, check_local=False)
    results["source_overlap"] = overlap["表6-4.csv"]
    eligible = matched(meta, lookup, orders, sites, pages)
    results["portal_comparison"], _ = portal_tables(eligible, links, check_local=False)
    survey = survey_data(meta, records, links)
    results["survey_comparison"] = survey["同一报道41份回答.csv"]
    return results




def reproduce():
    """仅用采集与编码记录复算，所有输出都留在忽略目录中。"""
    raw = calculate()
    variants, points, ranks, parts, info = solve(raw)
    related = [raw.columns[i] for i in (0, 7, 8)]
    names = (["基准", "二级指标等权"] + ["剔除" + item for item in raw.columns] +
             [mode + "，仅保留" + item for mode in ("重新赋权", "固定合计权重") for item in related] +
             ["一级指标等权"])
    out = ROOT / "build" / "core"
    out.mkdir(parents=True, exist_ok=True)
    tables = {
        "city_results": raw.assign(综合得分=points[:, 0], 综合排名=ranks[:, 0]).sort_values("综合排名"),
        "indicator_weights": info, "contributions": parts,
        "weights": pd.DataFrame(variants, index=pd.Index(names, name="方案"), columns=raw.columns),
        "scores": pd.DataFrame(points, index=raw.index, columns=names),
        "ranks": pd.DataFrame(ranks, index=raw.index, columns=names),
    }
    for name, frame in tables.items():
        frame.to_csv(out / (name + ".csv"), index=name != "indicator_weights", encoding="utf-8-sig")
    for name, frame in source_results(raw).items():
        frame.to_csv(out / (name + ".csv"), index=False, encoding="utf-8-sig")
    print("Source coding, seven sensitivity tests, system weighting and link comparisons verified.")
    print("19 cities, 12 indicators and 21 weighting scenarios calculated in build/core/.")


def main():
    if not __debug__:
        raise RuntimeError("Run Python without -O to retain validation checks.")
    inventory()
    check_collection()
    answers()
    check_features()
    specificity()
    adaptation()
    self_check()
    sources()
    reproduce()
    if not (ROOT / "06_scores/indicator_matrix.csv").is_file():
        return
    verify_sources()
    recommendations, source_checks, changes = evaluate()
    decomposition = verify_recommendation()
    raw, matrix = check()
    parts, info = verify(matrix)
    np.testing.assert_allclose(parts,read("06_scores/contributions.csv").set_index("城市").loc[parts.index])
    compare()
    out = ROOT/"build"
    out.mkdir(exist_ok=True)
    visible = verify_visibility()
    represented = verify_representation(matrix)
    recommended = verify_recommendation_pairs()
    source_pairs, ages = verify_source_pairs()
    summary = comparison_summary([visible, represented, recommended, source_pairs])
    pd.testing.assert_frame_equal(summary, read("06_scores/chapter5/advantage_summary.csv"),
                                  rtol=0, atol=1e-12)
    for name, frame in [("pairs531",visible), ("pairs532",represented), ("pairs533",recommended),
                        ("pairs534r",source_pairs), ("age534",ages), ("advantage_summary",summary)]:
        frame.to_csv(out/(name+".csv"),index=False,encoding="utf-8-sig",lineterminator="\n")
    for name, frame in verify_associations(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_task_comparison(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_compensation(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_equal_weighting(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_omissions(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_combinations(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_rank_stability().items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in evaluation_tables(matrix).items():
        archive = read("06_scores/"+name+".csv")
        pd.testing.assert_frame_equal(frame, archive, atol=1e-14, rtol=0)
        frame.to_csv(out/(name+".csv"), encoding="utf-8-sig", index=False)
    print("Section 4.5: normalization, hierarchy, subranks and 171 pairwise gaps verified.")
    _, points, ranks, _, _ = solve(raw)
    data = raw.copy()
    data["综合得分"] = points[:,0]
    data["综合排名"] = ranks[:,0]
    for name, df in [("city_results",data),("contributions",parts),("conditional_positions",decomposition),
                     ("indicator_weights",info),("thresholds",recommendations),
                     ("sources",source_checks),("sensitivity",changes)]:
        df.to_csv(out/(name+".csv"),encoding="utf-8-sig",
                  index=name not in {"indicator_weights","sensitivity"})
    print("Checks passed. Results saved in build/.")


if __name__=="__main__":
    main()

