"""按同一问题、受众、系统及运行条件核验第六章对照关系。"""
from collections import defaultdict
from itertools import combinations
import numpy as np
from measure import sample, read, ROOT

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
        scores = [overlap(i,j,n) for n in (100,3,5)] + [np.mean(votes) if votes else np.nan]
        np.testing.assert_allclose(scores,line[:4])
    print("Open list comparisons:",len(pairs))

    sites,pages = defaultdict(set),defaultdict(set)
    links = read(X/"6.2.1/normalized_links.csv.gz")
    for i,s,p in links[["answer_id","site_id","page_id"]].itertuples(index=False,name=None):
        sites[i].add(s)
        pages[i].add(p)
    pairs = read(X/"6.2.1/全部配对.csv")
    for i,j,same,h,u in pairs.itertuples(index=False,name=None):
        assert ids[i]==ids[j] and (top(i,3)==top(j,3))==same
        assert h==len(sites[i]&sites[j]) and u==len(pages[i]&pages[j])
    assert pairs["前三同序"].sum()==220
    print("Source comparisons:",len(pairs))

    lookup = {}
    for a in meta.itertuples():
        if a.task in ["Q1","Q2"]:
            lookup[a.system,a.mode,a.audience,a.dimension] = a.Index
    assert len(lookup)==960
    groups = defaultdict(lambda:np.zeros(3,dtype=int))
    for a in meta.itertuples():
        if a.task not in ["Q3","Q4"]:
            continue
        i = lookup[a.system,a.mode,a.audience,a.dimension]
        j = a.Index
        if not pages[i] or not pages[j]:
            continue
        r = lists[i].get(a.target_city,0)
        label = "未入选" if r==0 else "前三位" if r<=3 else "第四位及以后"
        groups[a.task,i,label] += [1,bool(sites[i]&sites[j]),bool(pages[i]&pages[j])]
    # 同一开放式回答的三个位次组均有可匹配案例时才纳入比较。
    n_groups = defaultdict(int)
    for q,i,label in groups:
        n_groups[q,i] += 1
    groups = {k:v for k,v in groups.items() if n_groups[k[:2]]==3}
    assert len(groups)==(64+514)*3
    for q,i,_,label,*counts in read(X/"6.2.2/按回答分组复核.csv").itertuples(index=False,name=None):
        np.testing.assert_array_equal(groups.pop((q,i,label),np.zeros(3)),counts)
    assert not groups
    print("Paired open and named-city comparisons verified.")

    audience = read(X/"6.3.1/537对回答逐城对照.csv")
    assert len(audience)==537*19
    for i,j,_,_,c,a,b,*_ in audience.fillna(0).itertuples(index=False,name=None):
        assert a==lists[i].get(c,0) and b==lists[j].get(c,0)
    print("Audience contrasts verified.")


if __name__=="__main__":
    compare()

