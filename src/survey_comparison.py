"""图6-4和表6-6。分开核对调查原序、首答转述及最终推荐，不以链接代替文本证据。"""
import re
import pandas as pd
from measure import ROOT, read

DATA = ROOT / "08_discussion/6.2.3"
CITIES = dict(zip("Beijing Shanghai Guangzhou Hangzhou Chengdu Suzhou Shenzhen Nanjing Qingdao Xiamen".split(),
                  "北京 上海 广州 杭州 成都 苏州 深圳 南京 青岛 厦门".split()))
# 两篇报道按各自期次核对。2024年保留苏州以还原原文，未增补至19城指标数据。
REPORT24 = tuple(CITIES.values())
REPORT26 = ("上海","北京","广州","杭州","深圳")
CASES = {
    "R00008": ("", "整体", "行业机会、家庭需要和生活成本", "以调查前五名确定优先考虑的城市", "rank highest for most international talent"),
    "R00024": ("SOC", "社会服务", "青年就业、机会平等和公共服务可及性", "以受访者体验补充说明服务环境", "not identical to social-service performance"),
    "R00064": ("ECON", "经济发展", "就业机会、创业支持和城市更新", "将就业体验与岗位和产业资料结合", "perceived job quality more than raw vacancy counts"),
    "R00072": ("INT", "国际化", "国际交通、国际知名度和国际活动", "以综合排名说明国际化排序的适用范围", "rise when work/life/inclusion are included"),
}


def survey_data(meta, ranks, links):
    opened = meta[meta.task.isin(["Q1","Q2"])]
    assert len(opened) == 960
    li = links[links.answer_id.isin(opened.index)]
    ids = sorted(li.loc[li.page_id.eq("U000055") & li.domain.eq("referchina.com"), "answer_id"])
    assert len(ids) == len(set(ids)) == 41 and opened.loc[ids,"system"].eq("Grok").all()
    assert set(CASES) <= set(ids)
    select = ranks[(ranks.selected==1) & ranks.answer_id.isin(ids+["R00002"])]
    matched = []
    for k in ids:
        g = select[(select.answer_id==k) & select["rank"].between(1,5)].sort_values("rank")
        complete = g["rank"].tolist() == [1,2,3,4,5]
        # 空位保留样本外城市的位置，同一位次内保留全部并列城市。
        seq = tuple("、".join(g.loc[g["rank"].eq(r),"city"]) for r in range(1,6))
        matched.append([k, g.basis.iloc[0] if len(g) else "none", *seq, int(complete),
                        int(set(g.city) == set(REPORT26)), int(seq == REPORT26)])
    group = pd.DataFrame(matched, columns=["记录","依据","第一","第二","第三","第四","第五",
                                           "各位恰一城","同集合","同序"])
    assert (group.各位恰一城.sum(), group.同集合.sum(), group.同序.sum()) == (30,22,4)
    assert group[group.记录.isin(CASES)].同序.sum() == 2

    assert ((li.answer_id=="R00002") & (li.page_id=="U000013") &
            (li.domain=="workinchina.chinadaily.com.cn")).any()
    t = read("01_collection/responses/ChatGPT.csv.gz").set_index("answer_id").at["R00002","text"]
    names = re.search(r"top ten were (.*?)\.", t).group(1)
    reported = [CITIES[x] for x in re.findall(r"[A-Z][a-z]+",names)]
    assert tuple(reported)==REPORT24 and "reverse #1 and #2" in t
    results = re.findall(r"(?m)^(\d{1,2})[ \t]+([A-Z][a-z]+)[ \t]+\d+(?:\.\d+)?/10",t)
    assert [int(k) for k,c in results[:10]]==list(range(1,11))
    order = {CITIES[c]:int(k) for k,c in results[:10]}
    assert set(order)==set(REPORT24)
    raw = select[select.answer_id.eq("R00002") & select["rank"].between(1,10)]
    assert dict(zip(raw.city,raw["rank"]))=={c:r for c,r in order.items() if c!="苏州"}
    fig = pd.DataFrame([[c,j,reported.index(c)+1,order[c],j-order[c]] for j,c in enumerate(REPORT24,1)],
                       columns=["城市","报道位次","回答转述位次","最终推荐位次","上升位数"])
    assert fig.上升位数.ne(0).sum()==7
    assert tuple(sorted(order,key=order.get)[:5]) == REPORT26
    panel = opened.loc[list(CASES)]
    assert panel.pair_key.eq("K2").all() and panel.audience.eq("通用｜国际人才").all()
    assert opened.at["R00002","question_id"] == opened.at["R00008","question_id"]
    answers = read("01_collection/responses/Grok.csv.gz").set_index("answer_id").text
    rows, audit = [], []
    for k,(code,task,criteria,use,cue) in CASES.items():
        assert panel.at[k,"dimension"].split(" ")[0]==code
        # 只有四份案例逐段核实调查转述。其余记录仅作前五位名单比较。
        text = answers[k]
        match = re.search(r"Shanghai, Beijing, Guangzhou, Hangzhou, (?:then |and )?Shenzhen(?=.{0,420}Referchina)",text,re.S)
        assert match and cue in text
        rec = group.loc[group.记录.eq(k)].iloc[0,2:7].tolist()
        rows.append([task,criteria,use,"、".join(rec)])
        audit.append([k,task,"U000055","、".join(REPORT26),"、".join(rec),match.start(),text.index(cue)])
    table = pd.DataFrame(rows,columns=["推荐任务","主要比较条件","调查在回答中的作用","推荐前五位"])
    index = pd.DataFrame(audit,columns=["回答编号","推荐任务","网页编号","转述前五位","推荐前五位","转述起始字符","用途核查起始字符"])
    return {"图6-4.csv":fig,"同一报道41份回答.csv":group,"表6-6.csv":table,"四项任务原文定位.csv":index}


def verify_section623(meta,ranks,links):
    for name,frame in survey_data(meta,ranks,links).items():
        pd.testing.assert_frame_equal(frame,read(DATA/name).fillna(""),check_dtype=False)
    print("6.2.3: ten cities, 41 matched lists, four survey paraphrases and task contrasts verified")
