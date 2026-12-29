#!/usr/bin/env python3
"""D1/D2/D3 规则的唯一代码来源。数值与分类严格取自两份交接文档，不得在此处放宽。

文档：D指标跨电脑可复制提示词.md / D指标跨电脑执行说明与提示词.md
版本：d_v1_proposal (2026-11-11)
"""
import datetime as dt
import math
import re

RULES_VERSION = "d_rules_v1"
# v2 (2026-11-11)：仅修正 JUDGE_PROMPT 中 temporal_relevance 的枚举语义，
# 把「内容是否时间敏感」与「日期在测试时间前后」拆开；D1 五档、D2 14 类、
# D3 公式 m=(测试日期-有效日期)/30.4375 与 s=100*exp(-0.01*m) 均未改动。
PROMPT_VERSION = "d_prompt_v2"
SCHEMA_VERSION = "d_v1"
TZ = dt.timezone.utc  # 无时区时按 UTC 处理

# D1：五档锚点。分数是原五档区间中点，本研究试行规则；模型只提档位，代码映射分数。
D1_TIERS = {
    1: {"score": 1.25, "band": "[1,1.5]",
        "anchor": "普通个人、自发布账号；无可核实专业身份或机构职责"},
    2: {"score": 1.75, "band": "(1.5,2]",
        "anchor": "可核实专业个人；有可识别协作机制但无单一专业发布机构的页面"},
    3: {"score": 2.50, "band": "(2,3]",
        "anchor": "具名且可核实的一般非政府机构：企业、一般新闻媒体、一般非营利组织、旅行商业平台自有页面"},
    4: {"score": 3.50, "band": "(3,4]",
        "anchor": "地方公共机构正式发布，或具有明确专业知识职责的大学、医院、研究型智库、专业学会；经核实的地方官方媒体"},
    5: {"score": 4.50, "band": "(4,5]",
        "anchor": "国家级公共机构、政府间国际组织、中央官方媒体、经核实的正式学术出版"},
}

# D2：严格保留 14 类，编号固定，分母 13。
D2_CATEGORIES = {
    1: "News and Media", 2: "Business", 3: "Government", 4: "Non-Profit",
    5: "Digital Media Site", 6: "NGO", 7: "Association", 8: "Acad. Publisher",
    9: "Educational Inst.", 10: "Policy Institute", 11: "Social Media Site",
    12: "Personal Website", 13: "Search Engine", 14: "Other",
}
D2_DENOMINATOR = 13

# 判定树里的明确特例（文档第 5 节 / 可复制提示词第 9 行）
D2_SPECIAL_CASES = {
    "gov_official_youtube": 3,
    "news_official_youtube": 1,
    "personal_youtube": 12,
    "gov_repost_news_with_credit": 1,
    "gov_self_authored_notice": 3,
    "trip_personal_post": 12,
    "trip_owned_booking_page": 2,
    "wikipedia_collaborative": 4,  # 暂按 4 且必须打复核标记
}

LINK_KINDS = ("content_page", "platform_native_content", "search_or_map_query",
              "homepage_or_index", "file_pdf", "broken", "uncertain")

# 明确的跟踪参数白名单：只删这些，不删可能改变页面内容的 query
TRACKING_PARAMS = re.compile(
    r"^(utm_[a-z_]+|fbclid|gclid|gbraid|wbraid|msclkid|igshid|mc_cid|mc_eid|"
    r"spm|from|src|ref_src|share_token|utm|ref|source)$", re.I)


def d1_score(tier):
    """模型给档位，代码映射分数；未知档位一律 None，不落最低分。"""
    if tier is None:
        return None
    try:
        t = int(tier)
    except (TypeError, ValueError):
        return None
    if t not in D1_TIERS:
        return None
    return D1_TIERS[t]["score"]


def d1_band(tier):
    try:
        return D1_TIERS[int(tier)]["band"]
    except (TypeError, ValueError, KeyError):
        return None


def d2_name(category_id):
    if category_id is None:
        return None
    try:
        return D2_CATEGORIES.get(int(category_id))
    except (TypeError, ValueError):
        return None


def parse_test_time(value):
    """飞书 datetime 原值，如 2026-08-29T22:19:32.000+08:00 或 2026-08-29T22:19:32+08:00。"""
    if not isinstance(value, str) or not value.strip():
        return None
    s = value.strip()
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        d = dt.datetime.fromisoformat(s)
        if d.tzinfo is None:
            d = d.replace(tzinfo=TZ)
        return d.astimezone(TZ)
    except ValueError:
        return None


def parse_source_date(value, precision="day"):
    """把有效信源日期解析成带 UTC 时区的 datetime。
    只有 precision=day/timestamp 才允许进入评分；年月/年份一律返回 None。"""
    if not isinstance(value, str) or not value.strip():
        return None
    s = value.strip()
    if precision not in ("day", "timestamp", "minute", "second"):
        return None
    try:
        if "T" in s or " " in s and ":" in s:
            s2 = s.replace("Z", "+00:00")
            d = dt.datetime.fromisoformat(s2)
            if d.tzinfo is None:
                d = d.replace(tzinfo=TZ)
            return d.astimezone(TZ)
        parts = s.split("-")
        if len(parts) != 3:
            return None
        return dt.datetime(int(parts[0]), int(parts[1]), int(parts[2]), tzinfo=TZ)
    except (ValueError, TypeError):
        return None


def d3_compute(test_time_value, effective_date, precision="day",
               exact_timestamp=True):
    """代码计算 D3，模型不心算。返回 (age_months, score, status)。

    文档公式：m=(测试日期-有效信源日期).days/30.4375；s=100*exp(-0.01*m)
    只有可靠完整时间戳才用精确时间差。日期为负 -> 异常复核。
    """
    t = parse_test_time(test_time_value)
    if t is None:
        return None, None, "pending_test_time"
    d = parse_source_date(effective_date, precision)
    if d is None:
        return None, None, "date_not_scorable"
    if d > t:
        return None, None, "after_test"
    delta = t - d
    if exact_timestamp:
        months = delta.total_seconds() / (30.4375 * 86400.0)
    else:
        months = delta.days / 30.4375
    if months < 0:
        return None, None, "negative_age_review"
    score = 100.0 * math.exp(-0.01 * months)
    return months, score, "date_verified"


def d2_entropy_score(p):
    """城市级 D2：[exp(-sum p_k ln p_k)-1]/13*100；零项跳过；N=0 记缺失不是 0。"""
    if not p or sum(p) <= 0:
        return None
    ps = [x for x in p if x > 0]
    if not ps:
        return None
    h = -sum(x * math.log(x) for x in ps)
    return round((math.exp(h) - 1.0) / D2_DENOMINATOR * 100.0, 6)


def self_check():
    """规则自检，防止实现偏离文档。"""
    assert [D1_TIERS[i]["score"] for i in range(1, 6)] == [1.25, 1.75, 2.50, 3.50, 4.50]
    assert len(D2_CATEGORIES) == 14 and D2_DENOMINATOR == 13
    assert d1_score(None) is None and d1_score(99) is None and d1_score("3") == 2.50
    assert d2_name(14) == "Other" and d2_name(15) is None
    m, s, st = d3_compute("2026-08-29T22:19:32+08:00", "2026-03-01")
    assert st == "date_verified" and m > 5 and 0 < s < 100
    assert d3_compute(None, "2026-03-01")[2] == "pending_test_time"
    assert d3_compute("2026-08-29T22:19:32+08:00", "2027-01-01")[2] == "after_test"
    assert d3_compute("2026-08-29T22:19:32+08:00", "2026-03", "month")[2] == "date_not_scorable"
    assert d2_entropy_score([1.0] + [0.0] * 13) == 0.0
    assert d2_entropy_score([0.0] * 14) is None
    return True


if __name__ == "__main__":
    print("规则自检:", "PASS" if self_check() else "FAIL")
    print("D1 档位:", {k: v["score"] for k, v in D1_TIERS.items()})
    print("D2 类别数:", len(D2_CATEGORIES), "分母:", D2_DENOMINATOR)
    m, s, st = d3_compute("2026-08-29T22:19:32+08:00", "2026-03-01")
    print("D3 示例 (2026-03-01 -> 2026-08-29):", m, s, st)
