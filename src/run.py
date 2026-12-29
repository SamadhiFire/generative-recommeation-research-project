"""从归档的提问和编码记录复核论文，离线运行。"""
import csv
import hashlib

import numpy as np
from measure import read, check, ROOT
from scores import verify, solve
from collection import check_collection
from distinctiveness import check_features
from sensitivity import evaluate
from discussion import compare
from audit import answers, specificity, adaptation, sources
from d_rules import self_check


def inventory():
    with (ROOT/"manifest.csv").open("r",encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            path = ROOT/r["path"]
            assert path.resolve().is_relative_to(ROOT)
            assert hashlib.sha256(path.read_bytes()).hexdigest()==r["sha256"],path
    print("Archive checksums verified.")


def main():
    if not __debug__:
        raise RuntimeError("Run Python without -O to retain validation checks.")
    inventory()
    check_collection()
    answers()
    check_features()
    specificity()
    adaptation()
    self_check()
    sources()
    recommendations, source_checks, changes = evaluate()
    raw, matrix = check()
    parts, info = verify(matrix)
    np.testing.assert_allclose(parts,read("06_scores/contributions.csv").set_index("城市").loc[parts.index])
    compare()
    out = ROOT/"build"
    out.mkdir(exist_ok=True)
    _, points, ranks, _, _ = solve(raw)
    data = raw.copy()
    data["综合得分"] = points[:,0]
    data["综合排名"] = ranks[:,0]
    for name, df in [("city_results",data),("contributions",parts),
                     ("indicator_weights",info),("thresholds",recommendations),
                     ("sources",source_checks),("sensitivity",changes)]:
        df.to_csv(out/(name+".csv"),encoding="utf-8-sig",
                  index=name not in {"indicator_weights","sensitivity"})
    print("Checks passed. Results saved in build/.")


if __name__=="__main__":
    main()

