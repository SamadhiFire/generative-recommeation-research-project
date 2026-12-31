"""从归档的提问和编码记录复核论文，离线运行。"""
import csv
import hashlib

import numpy as np
import pandas as pd
from measure import read, check, ROOT
from scores import verify, solve, evaluation_tables
from collection import check_collection
from distinctiveness import check_features
from sensitivity import evaluate
from discussion import compare
from audit import answers, specificity, adaptation, sources
from d_rules import self_check
from source_review import verify_sources
from source_pairs import verify_source_pairs
from rank_stability import verify_rank_stability
from combination import verify_combinations
from leave_one_out import verify_omissions
from equal_weighting import verify_equal_weighting
from compensation import verify_compensation
from task_comparison import verify_task_comparison
from association import verify_associations
from recommendation import verify_recommendation
from visibility import verify_visibility
from representation_pairs import verify_representation
from recommendation_pairs import verify_recommendation_pairs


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
    verify_sources()
    recommendations, source_checks, changes = evaluate()
    decomposition = verify_recommendation()
    raw, matrix = check()
    parts, info = verify(matrix)
    np.testing.assert_allclose(parts,read("06_scores/contributions.csv").set_index("城市").loc[parts.index])
    compare()
    out = ROOT/"build"
    out.mkdir(exist_ok=True)
    verify_visibility().to_csv(out/"pairs531.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
    verify_representation(matrix).to_csv(out/"pairs532.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
    verify_recommendation_pairs().to_csv(out/"pairs533.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
    source_pairs, ages = verify_source_pairs()
    for name, frame in [("pairs534r",source_pairs),("age534",ages)]:
        frame.to_csv(out/(name+".csv"),index=False,encoding="utf-8-sig",lineterminator="\n")
    for name, frame in verify_associations(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_task_comparison(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_compensation(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_equal_weighting(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_omissions(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_combinations(matrix).items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in verify_rank_stability().items():
        frame.to_csv(out/(name+".csv"), index=False, encoding="utf-8-sig", lineterminator="\n")
    for name, frame in evaluation_tables(matrix).items():
        archive = read("06_scores/"+name+".csv")
        pd.testing.assert_frame_equal(frame, archive, atol=1e-14, rtol=0)
        frame.to_csv(out/(name+".csv"), encoding="utf-8-sig", index=False)
    print("Section 4.5: normalization, hierarchy, subranks and 171 pairwise gaps verified.")
    _, points, ranks, _, _ = solve(raw)
    data = raw.copy()
    data["综合得分"] = points[:,0]
    data["综合排名"] = ranks[:,0]
    for name, df in [("city_results",data),("contributions",parts),("conditional_positions",decomposition),
                     ("indicator_weights",info),("thresholds",recommendations),
                     ("sources",source_checks),("sensitivity",changes)]:
        df.to_csv(out/(name+".csv"),encoding="utf-8-sig",
                  index=name not in {"indicator_weights","sensitivity"})
    print("Checks passed. Results saved in build/.")


if __name__=="__main__":
    main()

