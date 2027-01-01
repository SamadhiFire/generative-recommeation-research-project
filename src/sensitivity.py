"""第四章位次界限、折扣、信源赋分、Hill 数和时间衰减检验。"""
import numpy as np
import pandas as pd
from measure import read, sample, blend


def source_scenarios(meta):
    src = read("05_sources/source_codes.csv.gz")
    x = pd.DataFrame(index=src.index)
    x["权威性"] = src.authority
    x["五档等距"] = src.tier
    x["剔除无证据暂定记录"] = src.authority.mask(
        src.authority_status.eq("provisional") & src.has_authority_evidence.eq(0))
    x["时新性"] = src.recency
    for months in [36,60,96]:
        x[f"半衰期{months}个月"] = 100*2**(-src.age_months/months)
    x["保留日期证据"] = src.recency.where(src.has_date_evidence.eq(1))
    ans = x.groupby(src.answer_id).mean()
    shares = pd.crosstab(src.answer_id,src.publisher_type,normalize="index")
    cols = list(shares.columns)
    ans = ans.join(shares,how="outer")
    data = ans.join(meta[["target_city","dimension"]]).rename(columns={"target_city":"city"})
    results = blend(data,list(x.columns)+cols)
    p = results[cols]
    results["多样性"] = (np.exp(-(p*np.log(p.where(p>0,1))).sum(axis=1))-1)*100/13
    results["二阶Hill数"] = (1/(p*p).sum(axis=1)-1)*100/13
    return results.drop(columns=cols)


def recommendation(meta):
    x = read("04_recommendation/ranks.csv").merge(
        read("02_visibility/city_mentions.csv"),on=["answer_id","city"],validate="one_to_one")
    x = x.join(meta[["dimension"]],on="answer_id")
    cols = []
    for k in [4,5,6]:
        name = f"前{k}位百分比"
        x[name] = 100*(x["rank"].le(k)&x.selected.eq(1))
        cols.append(name)
    x["对数折扣"] = x.selected/np.log2(1+x["rank"])
    x["倒数折扣"] = x.selected/x["rank"]
    score = blend(x,cols+["对数折扣","倒数折扣"])
    check = read("04_recommendation/discount_comparison.csv").set_index("城市")
    np.testing.assert_allclose(score.loc[check.index,["对数折扣","倒数折扣"]],
                               check[["对数折扣","倒数折扣"]])
    return score


def source_tests(meta):
    s = source_scenarios(meta)
    checks = {"权威性":["五档等距","剔除无证据暂定记录"],"多样性":["二阶Hill数"],
              "时新性":["半衰期36个月","半衰期60个月","半衰期96个月","保留日期证据"]}
    values = []
    for base, alternatives in checks.items():
        for other in alternatives:
            a,b = s[base].rank(),s[other].rank()
            values.append([base,other,a.corr(b),(a-b).abs().mean(),(a-b).abs().max()])
    report = pd.DataFrame(values,columns=["基准","调整","秩相关","平均绝对秩差","最大绝对秩差"])
    return s, report


def evaluate():
    meta = sample()
    s, report = source_tests(meta)
    expected = read("05_sources/sensitivity_summary.csv")
    pd.testing.assert_frame_equal(report,expected,check_dtype=False,atol=1e-9,rtol=0)
    return recommendation(meta),s,report


if __name__=="__main__":
    print(evaluate()[2].round(4).to_string(index=False))

