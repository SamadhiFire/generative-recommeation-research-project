"""第6.2.1节。按回答去重统计链接，按相同提问核对跨系统配对。"""
from itertools import combinations
import pandas as pd
from measure import ROOT, read

DATA = ROOT / "08_discussion/6.2.1"
SAME = "城市与次序均相同"
REORDER = "城市相同次序不同"
OTHER = "城市构成不同"


def coverage(q, links):
    summary = []
    for name in ["ChatGPT", "DeepSeek", "Gemini", "Grok", "合计"]:
        ids = q.index if name == "合计" else q.index[q.system.eq(name)]
        rows = links[links.answer_id.isin(ids)]
        counts = rows.groupby("answer_id").page_id.nunique()
        n = len(counts)
        summary.append([name, len(ids), f"{n}（{n/len(ids):.1%}）", int(counts.median()),
                        f"{len(rows):,}", f"{rows.page_id.nunique():,}", rows.site_id.nunique()])
    full = pd.DataFrame(summary, columns=["生成式系统", "回答数（份）", "有链接回答数（占比）",
                                         "每份回答网址数中位数", "网址记录数", "不同网址数", "不同站点数"])
    return full


def match_answers(q, ranks, pairs, links):
    by_id = q.question_id.to_dict()
    expected = {tuple(sorted([i, j])) for _, t in q[q.task.eq("Q2")].groupby("question_id")
                for i, j in combinations(t.index, 2) if q.at[i,"system"] != q.at[j,"system"]}
    assert len(expected) == len(pairs) == 2592
    assert expected == {tuple(sorted(p)) for p in zip(pairs.回答甲, pairs.回答乙)}
    ranked = ranks[ranks.selected.eq(1) & ranks["rank"].between(1, 5)]
    # 仅比较前五位明确、无并列且各位都有一座样本城市的有序回答。
    order = {i: tuple(t.city) for i,t in ranked.sort_values("rank").groupby("answer_id")
             if list(t["rank"]) == [1,2,3,4,5] and t.basis.isin(["explicit", "ordered"]).all()}
    pages = links.groupby("answer_id").page_id.agg(set).to_dict()
    sites = links.groupby("answer_id").site_id.agg(set).to_dict()
    details = []
    linked = 0
    for i,j,same,h,u in pairs.itertuples(index=False, name=None):
        if i not in pages or j not in pages:
            continue
        linked += 1
        if i not in order or j not in order:
            continue
        assert h == len(sites[i] & sites[j]) and u == len(pages[i] & pages[j])
        assert (order[i] == order[j]) == same and (not u or h)
        label = SAME if same else REORDER if set(order[i]) == set(order[j]) else OTHER
        details.append([by_id[i], i, j, label, h, u])
    df = pd.DataFrame(details, columns=["提问","回答甲","回答乙","前五位比较","共用站点数","共用网址数"])
    assert linked == 2312 and len(df) == 839 and df.提问.nunique() == 102
    assert df.前五位比较.value_counts().to_dict() == {SAME:54, REORDER:173, OTHER:612}
    common = df.groupby("提问").前五位比较.transform("nunique").eq(3)
    assert df[common].提问.nunique() == 18 and common.sum() == 203 and df.loc[common,"共用网址数"].gt(0).sum() == 14
    out = {"统计项目":["回答对数（对）","提问情境数（种）","无共同站点（对）","仅共用站点（对）",
                       "共用网页（对）","共用站点比例","共用网页比例"]}
    for name,t in [(SAME,df[df.前五位比较.eq(SAME)]), (REORDER,df[df.前五位比较.eq(REORDER)]),
                   ("城市相同小计",df[df.前五位比较.ne(OTHER)]), (OTHER,df[df.前五位比较.eq(OTHER)])]:
        h,u = t.共用站点数.gt(0).sum(), t.共用网址数.gt(0).sum()
        out[name] = [len(t), t.提问.nunique(), len(t)-h, h-u, u, f"{h/len(t):.2%}", f"{u/len(t):.2%}"]
    return pd.DataFrame(out), df, order


def check_figure(q, links):
    frame = read(DATA/"图6-4.csv").set_index("站点")
    assert frame.iloc[:-1].equals(read(DATA/"矩阵.csv").set_index("站点"))
    issues = ["ALL","HEA","SOC","CULT","TOUR","SAFE","ENV","ECON","INT","EDU"]
    subjects = q.dimension.str.split().str[0].fillna("ALL")
    grouped = links.assign(issue=links.answer_id.map(subjects))
    leaders = set()
    for col,issue in zip(frame.columns,issues,strict=True):
        t = grouped[grouped.issue.eq(issue)]
        counts = t.groupby("site_id").answer_id.nunique()
        assert subjects.eq(issue).sum()==96 and frame.at["有链接回答数",col]==t.answer_id.nunique()
        leaders.update(counts[counts.eq(counts.max())].index)
        observed = t.groupby("domain").answer_id.nunique().reindex(frame.index[:-1],fill_value=0)
        assert observed.tolist() == frame[col].tolist()[:-1]
    assert leaders == set(links.loc[links.domain.isin(frame.index[:-1]), "site_id"])
    portal = grouped[grouped.domain.eq("english.shanghai.gov.cn")]
    econ,cult = [set(portal[portal.issue.eq(x)].page_id) for x in ["ECON","CULT"]]
    assert len(econ)==23 and len(cult)==37 and not econ & cult
    cycling = grouped[grouped.domain.eq("itdp.org")]
    assert cycling.issue.eq("SAFE").all() and cycling.groupby("page_id").answer_id.nunique().max()==20


def section621(meta, ranks, pairs, links, *, check_local=True):
    q = meta[meta.task.isin(["Q1","Q2"])]
    t = links[links.answer_id.isin(q.index)]
    assert len(q)==960 and len(t)==13746 and not t.duplicated(["answer_id","page_id"]).any()
    full = coverage(q,t)
    tab, df, order = match_answers(q,ranks,pairs,t)
    if check_local:
        check_figure(q,t)
    cases = []
    for i,topic in [("R00057","城市更新范围"), ("R00064","人才净流入占比"), ("R00060","临港国际学生创业支持")]:
        assert q.at[i,"question_id"]=="P0008"
        page = t.loc[t.answer_id.eq(i) & t.domain.eq("english.shanghai.gov.cn"), "page_id"].item()
        cases.append([i, q.at[i,"system"], "、".join(order[i]), page, topic])
    assert order["R00057"] == order["R00064"] and order["R00060"][:4] == order["R00057"][:4]
    assert len({r[3] for r in cases})==3
    case = pd.DataFrame(cases,columns=["回答编号","系统","前五位","上海市政府英文门户网页编号","对照内容"])
    return {"开放式链接覆盖.csv":full.iloc[:,:4], "链接统计明细.csv":full, "表6-4.csv":tab,
            "前五位与信源重合逐对复核.csv":df, "上海经济发展推荐对照.csv":case}


def verify_section621(meta, ranks, pairs, links):
    for name,frame in section621(meta,ranks,pairs,links).items():
        pd.testing.assert_frame_equal(frame.astype(str),read(DATA/name).astype(str))
    print("6.2.1: 960 answers, 839 eligible pairs, Shanghai case and Table 6-4 verified")
