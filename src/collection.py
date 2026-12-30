"""从采集设计重建四类英文首问，按系统和任务检查运行次数。"""
import json
from itertools import product
from measure import ROOT, read, sample

DIR = ROOT/"01_collection"


def generate(spec):
    cities = {"":"", **spec["cities"]}
    topics = {"":{}, **spec["dimensions"]}
    for audience,city,dim in product(spec["audiences"],cities,topics):
        task = "Q"+str(1+2*bool(city)+bool(dim))
        text = spec["templates"][task].format(
            city=cities[city], audience=spec["audiences"][audience], **topics[dim])
        yield (task,audience,city,dim),text


def check_collection():
    spec = json.loads((DIR/"prompt_design.json").read_text(encoding="utf-8"))
    q = read(DIR/"questions.csv").fillna("")
    prompts = dict(generate(spec))
    assert len(prompts)==len(q)==2400
    for row in q.itertuples():
        assert prompts[(row.task,row.audience,row.target_city,row.dimension)]==row.prompt_en, row.question_id
    a = sample()
    # 分析分组用于样本汇总，系统内配对使用采集标记。
    assert a[["model_group","pair_key"]].notna().all().all()
    assert a.groupby(["system","question_id"])["model_group"].nunique().eq(2).all()
    assert a.groupby(["system","question_id"])["pair_key"].nunique().eq(2).all()
    assert a.groupby(["system","pair_key"]).model_group.nunique().eq(1).all()
    assert a.groupby("system").model_group.nunique().eq(2).all()
    groups = a.groupby("model_group")
    assert groups.ngroups == 8 and groups.question_id.nunique().eq(2400).all()
    assert groups.system.nunique().eq(1).all()
    counts = a.groupby(["system","task"]).size()
    observed = read(DIR/"sample_counts.csv").set_index(["system","task"]).answers
    assert counts.eq(observed).all()
    print(counts.unstack())


if __name__=="__main__":
    check_collection()

