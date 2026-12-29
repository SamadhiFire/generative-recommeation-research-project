"""复核定稿特征矩阵。Q3 在发现集、验证集分别校正，Q4 按各主题校正。"""
from functools import lru_cache
import numpy as np
import pandas as pd
from scipy.stats import hypergeom, false_discovery_control
from measure import sample, B, read

DIR = B / "02_distinctiveness"


@lru_cache(None)
def survival(n, totals):
    # 每个系统有19城，每城 n 份；在四个系统的条件分布下合并计数。
    p = np.array([1.])
    for count in totals:
        p = np.convolve(p, hypergeom.pmf(np.arange(n+1), 19*n, count, n))
    return np.clip(p[::-1].cumsum()[::-1], 0, 1)


def test(data, ref, key, n, prefix=""):
    assert data.index.nunique() == 76*n
    assert data[~data.index.duplicated()].groupby(["target_city","system"]).size().eq(n).all()
    hits = data.dropna(subset=[key])
    assert not hits.reset_index().duplicated(["answer_id",key]).any()
    idx = pd.MultiIndex.from_frame(ref[["city",key]])
    groups = hits.groupby(["target_city",key])
    counts = groups.size().reindex(idx,fill_value=0).to_numpy()
    systems = groups.system.nunique().reindex(idx,fill_value=0).to_numpy()
    totals = pd.crosstab(hits[key],hits.system).reindex(ref[key],fill_value=0).to_numpy()
    gap = (19*counts-totals.sum(axis=1))/(18*4*n)
    p = [survival(n,tuple(sorted(t)))[k] for k,t in zip(counts,totals)]
    q = false_discovery_control(p)
    for name, values in [("hits",counts),("systems",systems),
                          ("diff" if prefix else "difference",gap),("q",q)]:
        np.testing.assert_allclose(values, ref[prefix+name],atol=1e-9)
    return (counts>=n//2)&(systems>=2)&(gap>=.05-1e-12)&(q<.05)


def check_features():
    meta = sample()
    ref = read(DIR/"q3_tests.csv.gz")
    split = read(DIR/"q3_split.csv").set_index("answer_id")
    data = split.join(meta).join(read(DIR/"q3_hits.csv.gz").set_index("answer_id"))
    keep = ref.term.ne("proximity").to_numpy(copy=True)
    for part,n in [("discovery",16), ("validation",8)]:
        keep &= test(data[data.subset.eq(part)],ref,"term",n,part+"_")
    np.testing.assert_array_equal(keep,ref.selected)
    data = read(DIR/"q4_hits.csv.gz").set_index("answer_id").join(meta)
    data["concept_id"] = data.concept_ids.str.split("|",regex=False)
    data = data.explode("concept_id")
    for dim, ref in read(DIR/"q4_tests.csv").groupby("dimension"):
        subset = data[data.dimension.str.startswith(dim+" ")]
        keep = test(subset,ref,"concept_id",16)
        np.testing.assert_array_equal(keep,ref.selected)
    print("Feature tests verified.")


if __name__=="__main__":
    check_features()

