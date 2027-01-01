"""复核表6-5和南京教育案例。比较对象为独立首答中列出的链接。"""
import pandas as pd
from measure import ROOT, read

DATA = ROOT / "08_discussion/6.2.2"
PORTALS = {
    "上海": ("上海英文门户", "english.shanghai.gov.cn"),
    "北京": ("北京英文门户", "english.beijing.gov.cn"),
    "深圳": ("深圳市政府网站", "sz.gov.cn"),
    "广州": ("广州市政府网站", "gz.gov.cn"),
    "杭州": ("杭州英文门户", "ehangzhou.gov.cn"),
    "青岛": ("青岛市政府网站", "qingdao.gov.cn"),
}


def figure_data():
    # 三个位次组都可比较时，先对每份推荐的各组求比例，再按推荐等权平均。
    groups = read(DATA/"按回答分组复核.csv")
    assert not groups.duplicated(["推荐编号","位次组"]).any()
    assert groups.groupby("推荐编号").size().eq(3).all() and groups.城市数.gt(0).all()
    rows = []
    for task, label in [("Q3", "整体推荐"), ("Q4", "具体需求推荐")]:
        for pos in ["前五位","第六位及以后","未入选"]:
            g = groups[groups.任务.eq(task) & groups.位次组.eq(pos)]
            rows.append([label,len(g),pos,g.城市数.sum(),(g.同站城市数/g.城市数).mean(),
                         (g.同网址城市数/g.城市数).mean()])
    return pd.DataFrame(rows, columns=["任务","回答数","位次组","配对数","共用站点比例","共用网址比例"])


def matched(meta, lookup, lists, sites, pages):
    data = []
    for a in meta[meta.task.isin(["Q3","Q4"])].itertuples():
        i = lookup[a.system,a.pair_key,a.audience,a.dimension]
        j = a.Index
        assert meta.at[i,"task"] == {"Q3":"Q1","Q4":"Q2"}[a.task]
        r = lists[i].get(a.target_city,0)
        data.append([i,j,a.target_city,a.dimension,r,len(pages[i]),len(pages[j]),
                     bool(sites[i] & sites[j]),bool(pages[i] & pages[j])])
    t = pd.DataFrame(data,columns=["推荐编号","评价编号","城市","需求","入选位次","推荐网址数","评价网址数","同站","同页"])
    assert len(t)==18240 and t.评价编号.is_unique and t.groupby("推荐编号").城市.nunique().eq(19).all()
    assert t.入选位次.gt(0).sum()==7322
    n = t[t.城市.eq("南京") & t.需求.str.startswith("EDU")]
    assert (len(n),n.入选位次.gt(0).sum(),n.入选位次.between(1,5).sum())==(96,70,59)
    ok = t[t.入选位次.gt(0) & t.推荐网址数.gt(0) & t.评价网址数.gt(0)]
    assert (len(ok),ok.同站.sum(),ok.同页.sum())==(6937,3145,1408)
    return ok


def portal_tables(ok, links, *, check_local=True):
    display, details = [], []
    for city,(title,host) in PORTALS.items():
        pairs = ok[ok.城市.eq(city)]
        urls = links[links.domain.eq(host)].groupby("answer_id").page_id.agg(set).to_dict()
        for group,g in [("全部",pairs), ("等量",pairs[pairs.推荐网址数.eq(pairs.评价网址数)]),
                        ("推荐更多",pairs[pairs.推荐网址数.gt(pairs.评价网址数)]),
                        ("前五位",pairs[pairs.入选位次.le(5)])]:
            m = len(g)
            x,y = g.推荐编号.isin(urls), g.评价编号.isin(urls)
            a,b = x.sum(),y.sum()
            same = sum(bool(urls.get(i,set()) & urls.get(j,set())) for i,j in zip(g.推荐编号,g.评价编号))
            assert b>a
            details.append([city,host,group,m,a,b,(x & y).sum(),same])
            if group=="全部":
                display.append([title,m,f"{a}（{a/m:.1%}）",f"{b}（{b/m:.1%}）",round(100*(b-a)/m,1)])
    rec = pd.DataFrame(details,columns=["城市","站点","范围","配对数","推荐","评价","共用站点","共用该站网址"])
    if not check_local:
        return pd.DataFrame(display,columns=["城市门户","配对数","开放式推荐","指定城市评价","覆盖率差值（百分点）"]), rec
    old = read(DATA/"六门户复核.csv")
    pd.testing.assert_frame_equal(rec[rec.范围.ne("前五位")].reset_index(drop=True),old[old.范围.ne("前五位")].reset_index(drop=True))
    return pd.DataFrame(display,columns=["城市门户","配对数","开放式推荐","指定城市评价","覆盖率差值（百分点）"]),rec


def nanjing(ok, links):
    t = ok[ok.城市.eq("南京") & ok.需求.str.startswith("EDU")].copy()
    which = links.domain.str.contains(r"(?:^|\.)(?:nju|nuaa)\.edu\.cn$",na=False)
    hosts = links[which].groupby("answer_id").domain.agg(lambda x:" ".join(sorted(set(x))))
    for s in ["推荐","评价"]:
        t[s+"两校主机"] = t[s+"编号"].map(hosts).fillna("")
    saved = read(DATA/"南京教育配对与推荐位次.csv").fillna("")
    actual = t.rename(columns={"入选位次":"南京分析位次"})[saved.columns]
    key = "推荐编号"
    pd.testing.assert_frame_equal(actual.sort_values(key).reset_index(drop=True),saved.sort_values(key).reset_index(drop=True),check_dtype=False)
    def counts(g):
        return len(g),g.推荐两校主机.ne("").sum(),g.评价两校主机.ne("").sum()
    assert counts(t)==(69,3,53)
    assert counts(t[t.入选位次.le(5)])==(58,2,43)
    cases = t[t.推荐编号.isin(["R00074","R14475"])].sort_values(key)
    assert cases.评价编号.tolist()==["R00802","R15203"] and cases.入选位次.eq(3).all()
    assert cases.同页.tolist()==[True,False]
    return cases[["推荐编号","评价编号","入选位次","推荐网址数","评价网址数","同页"]]


def section622(meta,lookup,lists,sites,pages,links):
    ok = matched(meta,lookup,lists,sites,pages)
    table, details = portal_tables(ok,links)
    return {"表6-5.csv":table,"六门户复核.csv":details,"图6-5.csv":figure_data(),
            "南京教育案例索引.csv":nanjing(ok,links)}


def verify_section622(meta,lookup,lists,sites,pages,links):
    for file,t in section622(meta,lookup,lists,sites,pages,links).items():
        pd.testing.assert_frame_equal(t.reset_index(drop=True),read(DATA/file),check_dtype=False,rtol=1e-10)
    cases = read(DATA/"南京两校案例.csv")
    assert cases.提问任务.tolist()==["开放式推荐","指定城市评价"]*2
    assert cases.iloc[:,0].str.split().str[0].tolist()==["ChatGPT"]*2+["DeepSeek"]*2
    print("6.2.2: 18,240 task pairs, six portals and Nanjing education cases verified")
