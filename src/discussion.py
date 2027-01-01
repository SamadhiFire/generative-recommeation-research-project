"""按同一问题、受众、系统及采集标记核验第六章对照关系。"""
from collections import defaultdict
from itertools import combinations
import numpy as np
from measure import sample, read, ROOT
from opportunity import verify_section611
from demand import verify_section612
from feature_comparison import verify_section613
from source_overlap import verify_section621
from task_sources import verify_section622
from survey_comparison import verify_section623
from audience_opportunity import verify_section631
from feature_needs import verify_section632
from city_conditions import verify_section633
from monitoring import verify_section641
from topic_selection import verify_section642
from source_coordination import verify_section643
from cross_cultural_guidance import verify_section644
from correction_review import verify_section645

X = ROOT/"08_discussion"


def compare():
    meta = sample()
    selected = read("02_visibility/city_mentions.csv")
    ranks = read("04_recommendation/ranks.csv").merge(selected,on=["answer_id","city"])
    lists = defaultdict(dict)
    for a in ranks[ranks.selected.eq(1)].itertuples():
        lists[a.answer_id][a.city] = a.rank
    def top(i,n):
        return {c:r for c,r in lists[i].items() if r<=n}
    def overlap(i,j,n):
        a,b = set(top(i,n)),set(top(j,n))
        return len(a&b)/len(a|b) if a|b else np.nan

    pairs = read(X/"6.1.1/r61pairs.csv")
    ids = meta.question_id.to_dict()
    for i,j,*line in pairs.itertuples(index=False,name=None):
        assert ids[i]==ids[j]
        a,b = lists[i],lists[j]
        signs = [(a[c]-a[d])*(b[c]-b[d]) for c,d in combinations(a.keys()&b.keys(),2)]
        votes = [v>0 for v in signs if v]
        scores = [overlap(i,j,n) for n in (100,5)] + [np.mean(votes) if votes else np.nan]
        np.testing.assert_allclose(scores,line[:3])
    print("Open list comparisons:",len(pairs))
    verify_section611(meta, ranks, pairs)
    verify_section612(meta, ranks)
    verify_section613(meta, ranks)

    sites,pages = defaultdict(set),defaultdict(set)
    links = read(X/"6.2.1/normalized_links.csv.gz")
    for i,s,p in links[["answer_id","site_id","page_id"]].itertuples(index=False,name=None):
        sites[i].add(s)
        pages[i].add(p)
    pairs = read(X/"6.2.1/全部配对.csv")
    for i,j,same,h,u in pairs.itertuples(index=False,name=None):
        assert ids[i]==ids[j] and (top(i,5)==top(j,5))==same
        assert h==len(sites[i]&sites[j]) and u==len(pages[i]&pages[j])
    assert pairs["前五同序"].sum()==67
    strict = read(X/"6.2.1/前五同序逐对复核.csv")
    assert len(strict)==54 and strict["前五均有序且占满"].all() and strict["均有链接"].all()
    assert strict["同站"].sum()==13 and strict["同页"].sum()==5
    assert set(zip(strict.回答甲,strict.回答乙)) <= set(zip(pairs.回答甲,pairs.回答乙))
    verify_section621(meta, ranks, pairs, links)
    print("Source comparisons:",len(pairs))

    lookup = {}
    for a in meta.itertuples():
        if a.task in ["Q1","Q2"]:
            lookup[a.system,a.pair_key,a.audience,a.dimension] = a.Index
    assert len(lookup)==960
    groups = defaultdict(lambda:np.zeros(3,dtype=int))
    for a in meta.itertuples():
        if a.task not in ["Q3","Q4"]:
            continue
        i = lookup[a.system,a.pair_key,a.audience,a.dimension]
        j = a.Index
        if not pages[i] or not pages[j]:
            continue
        r = lists[i].get(a.target_city,0)
        label = "未入选" if r==0 else "前五位" if r<=5 else "第六位及以后"
        groups[a.task,i,label] += [1,bool(sites[i]&sites[j]),bool(pages[i]&pages[j])]
    # 同一开放式回答的三个位次组均有可匹配案例时才纳入比较。
    n_groups = defaultdict(int)
    for q,i,label in groups:
        n_groups[q,i] += 1
    groups = {k:v for k,v in groups.items() if n_groups[k[:2]]==3}
    assert len(groups)==(57+441)*3
    for q,i,_,label,*counts in read(X/"6.2.2/按回答分组复核.csv").itertuples(index=False,name=None):
        np.testing.assert_array_equal(groups.pop((q,i,label),np.zeros(3)),counts)
    assert not groups
    verify_section622(meta, lookup, lists, sites, pages, links)
    verify_section623(meta, ranks, links)
    print("Paired open and named-city comparisons verified.")

    for path, cols in [("6.1.2/r62pairs.csv", ["整体题编号", "需求题编号"]),
                       ("6.4.1/逐答核对.csv", ["编号"])]:
        records = read(X/path)
        for col in cols:
            assert records[col].map(meta.model_group).eq(records["分析分组"]).all()
            assert records[col].map(meta.system).eq(records["系统"]).all()
            assert records[col].map(meta.pair_key).eq(records[cols[0]].map(meta.pair_key)).all()

    # 6.3.1 按系统、采集标记和议题匹配，双方均有明确顺序时才比较位次。
    basis = ranks.groupby("answer_id").basis
    assert basis.nunique().eq(1).all()
    ordered = set(basis.first().loc[lambda x: x.isin(["explicit", "ordered"])].index)
    reference = {(s,k,d): i for (s,k,u,d),i in lookup.items() if u=="通用｜国际人才"}
    assert len(reference)==80
    matched = {(reference[s,k,d],j) for (s,k,u,d),j in lookup.items()
               if u!="通用｜国际人才" and (s,k,d) in reference}
    valid = {(i,j) for i,j in matched if i in ordered and j in ordered}
    assert len(matched)==780 and len(valid)==537
    audience = read(X/"6.3.1/537对回答逐城对照.csv")
    assert len(audience)==537*19
    assert set(zip(audience["通用编号"],audience["具体编号"]))==valid
    assert audience.groupby(["通用编号","具体编号"]).城市.nunique().eq(19).all()
    for i,j,_,_,c,a,b,*_ in audience.fillna(0).itertuples(index=False,name=None):
        assert a==lists[i].get(c,0) and b==lists[j].get(c,0)
    verify_section631(meta, ranks, audience)
    verify_section632(meta)
    verify_section633(meta)
    verify_section641(meta, ranks)
    verify_section642(meta)
    verify_section643(meta,lookup,lists,sites,pages,links)
    verify_section644(meta)
    verify_section645(meta, links)
    print("Audience contrasts verified:",len(valid),"ordered pairs from",len(matched))


if __name__=="__main__":
    compare()

