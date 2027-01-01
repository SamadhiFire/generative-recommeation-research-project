"""6.4.3 城市评价的议题与发布主体构成，并复核跨任务门户及院校资料。"""
import numpy as np
import pandas as pd
from measure import ROOT, read
from task_sources import PORTALS, matched

DATA = ROOT / "08_discussion/6.4.3"


def portal_pairs(ok, meta, links):
    rows = []
    for city, (_, host) in PORTALS.items():
        urls = links.loc[links.domain.eq(host)].groupby("answer_id").page_id.agg(set).to_dict()
        for x, y in ok.loc[ok.城市.eq(city), ["推荐编号","评价编号"]].itertuples(index=False, name=None):
            if x in urls and y in urls:
                rows.append([city, host, x, y, meta.at[x,"system"], meta.at[y,"task"], len(urls[x] & urls[y])])
    detail = pd.DataFrame(rows, columns="城市 门户主机 推荐编号 评价编号 系统 评价任务 共有页面数".split())
    assert len(detail)==387 and detail.推荐编号.nunique()==226
    assert detail.系统.eq("ChatGPT").sum()==197 and detail.共有页面数.gt(0).sum()==127
    summary = []
    for city, group in detail.groupby("城市", sort=False):
        n = len(group)
        same = group.共有页面数.gt(0).sum()
        summary.append([city, n, same, n-same, f"{same/n:.1%}"])
    return detail, pd.DataFrame(summary, columns="城市 两侧均列门户 共用门户网址 无共同门户网址 共用比例".split())


def university_pairs(ok, links):
    # 纳入南京入选且两侧均有链接的教育配对，区别于6.2.2的前五位子样本。
    nj = ok[ok.城市.eq("南京") & ok.需求.str.startswith("EDU")].copy()
    assert len(nj)==69 and nj.入选位次.le(5).sum()==58
    key = links.domain.str.contains(r"(?:^|\.)(?:nju|nuaa)\.edu\.cn$",na=False)
    hosts = links[key].groupby("answer_id").domain.agg(set).to_dict()
    colleges = {"hwxy.nju.edu.cn", "cie.nuaa.edu.cn"}
    rows = []
    for i, j in nj[["推荐编号","评价编号"]].itertuples(index=False, name=None):
        a, b = hosts.get(i,set()), hosts.get(j,set())
        rows.append([i, j, " ".join(sorted(a)), " ".join(sorted(b)), int(bool(a & colleges)), int(bool(b & colleges))])
    detail = pd.DataFrame(rows, columns="推荐编号 评价编号 推荐所列两校站点 评价所列两校站点 推荐列学院站点 评价列学院站点".split())
    summary = []
    for scope, x, y in [
        ("两所高校国际教育相关学院网站",detail.推荐列学院站点.eq(1),detail.评价列学院站点.eq(1)),
        ("两所高校主域及全部子域",detail.推荐所列两校站点.ne(""),detail.评价所列两校站点.ne("")),
    ]:
        summary.append([scope,x.sum(),y.sum(),(x & y).sum(),(x & ~y).sum(),(~x & y).sum(),(~x & ~y).sum()])
    assert summary[1][1:]==[3,53,3,0,50,16]
    assert summary[0][1:]==[0,35,0,0,35,34]
    return detail, pd.DataFrame(summary, columns="站点范围 开放式推荐 指定城市评价 两者均列 仅推荐列出 仅评价列出 均未列出".split())


def plot_data(a):
    # 两图均以配对为计数单位。不同网址不代表原始信息来源相互独立。
    rows = []
    for city, n, same, diff, _ in a.itertuples(index=False,name=None):
        rows.append(["城市门户",city,n,same,diff])
    rows.insert(0,["城市门户","合计",a.两侧均列门户.sum(),a.共用门户网址.sum(),a.无共同门户网址.sum()])
    return pd.DataFrame(rows, columns="范围 城市 回答对数 共用网址 未共用网址".split())


def verify_portal_records(meta,lookup,lists,sites,pages,links):
    pairs = read("06_scores/chapter5/pairs534r.csv")
    base = pairs[pairs.方案.eq("基准")]
    leads = base[["来源权威性加权分差","来源多样性加权分差","来源时新性加权分差"]].gt(0).all(axis=1)
    assert len(base)==171 and leads.sum()==18 and leads.eq(base.三项均领先.eq("是")).all()
    ok = matched(meta,lookup,lists,sites,pages)
    portals, a = portal_pairs(ok,meta,links)
    nj, b = university_pairs(ok,links)
    for name, expected, key in [
        ("六个门户逐对复核.csv",portals,"评价编号"),("图6-12a.csv",a,"城市"),
        ("南京逐对核对.csv",nj,"评价编号"),("图6-12b.csv",b,"站点范围"),
        ("门户网址重合汇总.csv",plot_data(a),"城市"),
    ]:
        assert expected[key].is_unique
        pd.testing.assert_frame_equal(expected.set_index(key).sort_index(),
            read(DATA/name).fillna("").set_index(key).sort_index(),check_dtype=False)
    topics = read("08_discussion/6.4.2/表6-13.csv").备选议题
    table = read(DATA/"表6-14.csv")
    assert topics.tolist()==table.传播议题.tolist() and not table.isna().any().any()
    print("Portal records: 171 city pairs, 387 portal pairs, 69 education pairs, 4 topics")


def publisher_shares(meta):
    """按第四章口径计算指定城市评价中逐答的发布主体份额。无可分类来源的回答不填零。"""
    from demand import TASKS
    labels = ("新闻媒体 企业 政府及公共机构 非营利组织 数字资讯站 非政府组织 协会 学术出版 "
              "教育机构 政策研究机构 社交媒体平台 个人发布 搜索服务 其他").split()
    kind = read("05_sources/publisher_types.csv").type_id.tolist()
    assert kind == list(range(1, 15))
    links = read("05_sources/source_codes.csv.gz")
    valid = links[links.included.eq(1) & links.publisher_status.eq("classified")]
    assert len(valid) == 198199 and valid.publisher_type.isin(kind).all()
    counts = pd.crosstab(valid.answer_id, valid.publisher_type).loc[:, kind]
    counts.columns = labels
    scores = read("05_sources/answer_scores.csv").set_index("answer_id")
    assert set(counts.index) == set(scores.index[scores.n_diversity.gt(0)]) and len(counts) == 16533
    scores = scores.loc[counts.index]
    np.testing.assert_array_equal(counts.sum(axis=1), scores.n_diversity)
    shares = counts.div(counts.sum(axis=1), axis=0)
    np.testing.assert_allclose(shares, scores[[f"share_{i}" for i in kind]], atol=1e-9)
    z = shares.join(meta[["task", "system", "pair_key", "target_city", "audience", "dimension"]])
    assert set(z.task) == {"Q3", "Q4"}
    z["议题"] = z.dimension.str.split(" ").str[0].map(TASKS)
    assert z.议题.notna().all() and z.议题.eq("整体").eq(z.task.eq("Q3")).all()
    z["全部可分类"] = scores.included.eq(scores.n_diversity)
    means = z.groupby(["target_city", "议题"])[labels].mean()
    assert len(means) == 190
    profile = (means.xs("整体", level=1) + means.drop("整体", level=1).groupby(level=0).mean()) / 2
    entropy = -(profile * np.log(profile.where(profile > 0, 1))).sum(axis=1)
    scores = read("06_scores/indicator_matrix.csv").set_index("城市").loc[profile.index]
    np.testing.assert_allclose((np.exp(entropy)-1)*100/13, scores.来源多样性, rtol=0, atol=1e-6)
    return z, labels


def compare_publishers(meta):
    """各议题用自己的有效配对，先算答内份额再按对平均。城和系统分别分组。"""
    z, labels = publisher_shares(meta)
    keys = ["target_city", "system", "pair_key", "audience"]
    results, grouped = [], []
    for scope, records in [("双方均有可分类来源", z), ("双方纳入来源均可分类", z[z.全部可分类])]:
        base = records[records.task.eq("Q3")].set_index(keys, verify_integrity=True)
        specific = records[records.task.eq("Q4")].set_index(keys)
        pairs = specific.join(base[labels].add_suffix("_整体"), how="inner", validate="m:1").reset_index()
        assert not pairs.duplicated(keys + ["议题"]).any()
        for topic, group in pairs.groupby("议题"):
            whole = group[[name + "_整体" for name in labels]].set_axis(labels, axis=1)
            part = group[labels]
            diff = (part - whole) * 100
            np.testing.assert_allclose(diff.sum(axis=1), 0, atol=1e-10)
            city = diff.groupby(group.target_city).mean()
            system = diff.groupby(group.system).mean()
            for name in labels:
                col = diff[name]
                results.append([scope, topic, name, len(group), 100*whole[name].mean(),
                                100*part[name].mean(), col.mean(), (col>0).sum(), (col<0).sum(),
                                (col==0).sum(), (city[name]>0).sum(), len(city),
                                (system[name]>0).sum(), len(system)])
            for tag, key in [("城市", "target_city"), ("系统", "system")]:
                blocks = diff.groupby(group[key])
                tab = blocks.mean()
                tab.insert(0, "有效对数", blocks.size())
                grouped.append(tab.rename_axis("组别").reset_index().assign(范围=scope, 议题=topic, 分组=tag))
    summary = pd.DataFrame(results, columns=(
        "范围 议题 发布主体 有效对数 整体评价均值（%） 指定需求评价均值（%） 平均差（百分点） "
        "上升对数 下降对数 持平对数 均值上升城市数 可比较城市数 均值上升系统数 可比较系统数").split())
    detail = pd.concat(grouped, ignore_index=True)[["范围","议题","分组","组别","有效对数"] + labels]
    assert len(summary) == 2 * 9 * 14
    for topic, publisher, size, delta, strict in [
            ("教育", "教育机构", 1534, 37.11, 37.26), ("旅游", "企业", 1521, 23.21, 25.45),
            ("国际化", "新闻媒体", 1481, 12.96, 12.44)]:
        rows = summary[summary.议题.eq(topic) & summary.发布主体.eq(publisher)]
        main = rows.iloc[0]
        assert main.有效对数 == size and main.均值上升城市数 == 19 and main.均值上升系统数 == 4
        assert rows["平均差（百分点）"].round(2).tolist() == [delta, strict]
    return {"指定城市评价各议题信源份额对照": summary, "各城市与系统的信源份额差（百分点）": detail}


def verify_section643(meta, lookup, lists, sites, pages, links):
    for name, data in compare_publishers(meta).items():
        pd.testing.assert_frame_equal(data, read(DATA / (name + ".csv")),
                                      check_dtype=False, rtol=0, atol=1e-10)
    verify_portal_records(meta, lookup, lists, sites, pages, links)
    print("6.4.3 verified: 198,199 classified links, 16,533 answers, 9 topics and 14 publisher types.")
