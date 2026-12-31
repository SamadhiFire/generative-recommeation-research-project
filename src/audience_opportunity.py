"""图6-7采用全部回答，表6-9仅采用顺序明确的配对。两类提问各占一半。"""
import numpy as np
import pandas as pd
from measure import ROOT, read

DATA = ROOT / "08_discussion/6.3.1"
EXAMPLES = [("青岛","韩国"), ("哈尔滨","俄罗斯"), ("大连","日本"), ("大连","韩国"), ("北京","马来西亚")]


def measures(r):
    return np.stack([100*(r>0).astype(float),100*((r>0)&(r<=5)).astype(float),
                     np.divide(1.,np.log2(r+1),out=np.zeros_like(r,dtype=float),where=r>0)],axis=1)


def contrasts(meta,ranks,paired):
    q = meta[meta.task.isin(["Q1","Q2"])].copy()
    q["来源国"] = q.audience.str.split("｜").str[0]
    counts = q.groupby(["来源国","task"]).size().unstack()
    assert counts.shape==(12,2) and counts.Q1.eq(8).all() and counts.Q2.eq(72).all()
    scores = ["入选率差","优先推荐率差","推荐位次差"]
    x = ranks.merge(q[["来源国","task"]],left_on="answer_id",right_index=True,validate="many_to_one")
    assert len(x)==19*960 and not x.duplicated(["answer_id","city"]).any()
    x["城市"] = x.city
    x[scores] = measures(x["rank"].where(x.selected.eq(1),0).to_numpy())
    total = x.groupby(["城市","来源国","task"])[scores].mean().groupby(level=[0,1]).mean()
    base = total.xs("通用",level="来源国")
    dif = total.sub(base,level="城市").drop("通用",level="来源国")
    assert len(dif)==209
    # 未入选为零。先算同一议题、系统、采集标记的差值，再在各类任务内等权平均。
    t = paired.copy()
    assert t.具体编号.map(q.来源国).eq(t.来源国).all() and t.通用编号.map(q.来源国).eq("通用").all()
    for field,src in [("系统","system"),("任务","task")]:
        assert all(t[side].map(q[src]).eq(t[field]).all() for side in ["通用编号","具体编号"])
    ps = ["配对"+name for name in scores]
    t[ps] = measures(t.具体位次.to_numpy())-measures(t.通用位次.to_numpy())
    n = t.groupby(["城市","来源国","任务"]).size().unstack().rename(columns={"Q1":"整体对数","Q2":"需求对数"})
    assert (n>0).all().all()
    delta = t.groupby(["城市","来源国","任务"])[ps].mean().groupby(level=[0,1]).mean()
    out = dif.join(n).join(delta)
    assert not out.isna().any().any()
    assert out.iloc[:,[0,1,5,6]].abs().median().round(2).tolist()==[9.72,1.39,11.99,1.16]
    assert ((out.入选率差.abs()-out.优先推荐率差.abs())>1e-8).sum()==144
    return out


def compare_cases(paired):
    # 同一通用首答同时匹配日本、韩国情境。共同子样本仅用于整体推荐案例。
    d = paired[(paired.城市=="大连") & (paired.任务=="Q1") & paired.来源国.isin(["日本","韩国"])]
    cols = ["通用编号","系统","通用位次"]
    jp,kr = [d[d.来源国.eq(ct)][cols+["具体编号","具体位次"]] for ct in ["日本","韩国"]]
    c = jp.merge(kr,on=cols,suffixes=("日本","韩国"),validate="one_to_one").sort_values("通用编号")
    c.columns = cols+["日本编号","日本位次","韩国编号","韩国位次"]
    assert len(c)==5 and c.通用位次.eq(0).all() and c.日本位次.gt(0).equals(c.韩国位次.gt(0))
    assert sorted(c.日本位次)==[0,5,5,6,7] and sorted(c.韩国位次)==[0,7,7,8,10]
    assert c.loc[c.通用编号.eq("R00002"),["日本位次","韩国位次"]].values.tolist()==[[5,8]]
    return c.reset_index(drop=True)


def section631(meta,ranks,paired):
    all_rows = contrasts(meta,ranks,paired)
    for name in ["图6-7.csv","全部与配对复核.csv"]:
        saved = read(DATA/name).set_index(["城市","来源国"])
        assert set(saved.index)==set(all_rows.index) and saved.index.is_unique
        np.testing.assert_allclose(all_rows.loc[saved.index,saved.columns],saved,atol=1e-9)
    tab = []
    for city,country in EXAMPLES:
        row = all_rows.loc[(city,country)]
        tab.append([city+"·"+country,f"{int(row.整体对数)}／{int(row.需求对数)}",
                    f"{row.配对入选率差:+.2f}",f"{row.配对优先推荐率差:+.2f}",f"{row.配对推荐位次差:+.4f}"])
    result = pd.DataFrame(tab,columns=["城市与来源国","配对数","入选率差","优先推荐率差","推荐位次得分差"])
    for prefix in ["通用","具体"]:
        pos = paired[prefix+"位次"]
        assert (np.where(pos==0,"未入选",np.where(pos<=5,"前五位","第六位及以后"))==paired[prefix+"状态"]).all()
    state = paired.groupby(["通用状态","具体状态"]).size().rename("次数")
    assert state.to_dict()==read(DATA/"位次交叉核验.csv").set_index(["通用状态","具体状态"]).次数.to_dict()
    assert state["第六位及以后","前五位"]==251 and state["未入选","前五位"]==188
    same = paired[paired.通用状态.eq("前五位") & paired.具体状态.eq("前五位")]
    assert len(same)==2067 and same.通用位次.ne(same.具体位次).sum()==1036
    return {"表6-9.csv":result,"大连整体推荐同组对照.csv":compare_cases(paired)}


def verify_section631(meta,ranks,paired):
    for name,t in section631(meta,ranks,paired).items():
        expected = pd.read_csv(DATA/name,dtype=str,encoding="utf-8-sig")
        pd.testing.assert_frame_equal(t.astype(str),expected)
    print("6.3.1: 209 full and paired contrasts, all transitions and five Dalian triplets verified")
