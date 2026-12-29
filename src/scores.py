"""Reproduce the published city index and all ranking sensitivity scenarios."""
import numpy as np
import pandas as pd
from measure import ROOT, read, check

GROUPS = {"生成式可见性":[0,1],"生成式表征性":[2,3,4,5,6],
          "生成式推荐性":[7,8],"来源支撑性":[9,10,11]}


def entropy_index(values):
    span = np.ptp(values, axis=0)
    if (span <= 0).any():
        raise ValueError("Constant indicator")
    z = (values-values.min(axis=0))/span
    p = z/z.sum(axis=0)
    entropy = -(p*np.log(np.where(p>0,p,1))).sum(axis=0)/np.log(len(z))
    d = 1-entropy
    return z, entropy, d/d.sum()


def weights(w):
    """Baseline, 19 alternatives, then the separate equal-group comparison."""
    result = [w, np.full_like(w,1/len(w))]
    for i in range(len(w)):
        v = w.copy()
        v[i] = 0
        result.append(v/v.sum())
    related = [0,7,8]
    for fixed in [False,True]:
        for i in related:
            v = w.copy()
            v[related] = 0
            v[i] = w[related].sum() if fixed else w[i]
            result.append(v/v.sum())
    equal_groups = w.copy()
    for idx in GROUPS.values():
        equal_groups[idx] = w[idx]/w[idx].sum()/len(GROUPS)
    return np.vstack(result+[equal_groups])


def solve(matrix):
    z,h,w = entropy_index(matrix.to_numpy())
    variants = weights(w)
    scores = z @ variants.T * 100
    ranks = (-scores).argsort(axis=0).argsort(axis=0)+1
    decomposition = {}
    by_indicator = []
    for name,ids in GROUPS.items():
        contribution = z[:,ids]@w[ids]*100
        decomposition[name+"得分"] = contribution/w[ids].sum()
        decomposition[name+"贡献"] = contribution
        for i in ids:
            by_indicator.append([name,matrix.columns[i],h[i],w[i],w[i]/w[ids].sum()])
    parts = pd.DataFrame(decomposition,index=matrix.index)
    np.testing.assert_allclose(parts.iloc[:,1::2].sum(axis=1),scores[:,0])
    return variants, scores, ranks, parts, pd.DataFrame(
        by_indicator,columns=["一级指标","二级指标","标准化信息熵","全局权重","组内权重"])


def verify(matrix):
    variants, scores, ranks, parts, indicators = solve(matrix)
    expected = read("06_scores/ranking.csv").set_index("城市").loc[matrix.index]
    np.testing.assert_allclose(expected["综合得分"],scores[:,0],rtol=0,atol=1e-9)
    np.testing.assert_array_equal(expected["综合排名"],ranks[:,0])
    for field,x in [("ranks",ranks),("scores",scores)]:
        archive = read("07_robustness/"+field+".csv").set_index("城市").loc[matrix.index]
        np.testing.assert_allclose(x[:,:20],archive.values,rtol=0,atol=1e-9)
    archive = read("07_robustness/weights.csv")
    np.testing.assert_allclose(variants[:20],archive.iloc[:,1:].values,rtol=0,atol=1e-12)
    other = read("07_robustness/equal_weights.csv").set_index("城市").loc[matrix.index]
    np.testing.assert_allclose(scores[:,-1],other["一级指标等权得分"],atol=1e-9,rtol=0)
    np.testing.assert_array_equal(ranks[:,-1],other["一级指标等权名次"])
    print("Verified 19 cities, baseline, 19 alternatives and the equal-group supplement.")
    return parts, indicators

if __name__=="__main__":
    raw, matrix = check()
    parts, indicators = verify(matrix)
    print(parts.round(4).to_string())

