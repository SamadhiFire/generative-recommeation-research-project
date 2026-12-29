#!/usr/bin/env python3
"""按文档第 7 节 schema 组装单行 JSON，全部数值由代码计算。"""
import datetime as dt
import re
import time

import d_rules
from d_core import sha256_text, entity_key

# ---------------------------------------------------------------- 主体名 sanity check
# 修复：垃圾主体名（如 ") in 2024"）和网站栏目名（Others/In Focus/Stories…）
# 曾被当作发布主体拿到档位。命中即置 null 并打复核标记，不再静默给值。
_IMPLAUSIBLE_PUB_RE = re.compile(
    r"^[\)\(\[\] ,.;:—\-–'\"]*(\d{4}|in \d{4}|up to \d+|[\)\(\[\] ,.;:—\-–'\"]+)$",
    re.I)
_SECTION_NAMES = {"others", "in focus", "stories", "business", "work", "news",
                  "more", "home", "video", "photos", "culture", "travel",
                  "sports", "opinion", "world", "china", "tech", "life"}

# 判定树强制路径标记：这些取值是 host 级规则行为、允许空证据，不参与
# 「空证据⇒应为 null」的一致性审计。
TREE_FORCED_FLAGS = {"tree_forced_gov", "tree_forced_acad", "tree_forced_edu",
                     "gov_category_forced_3", "academic_publisher_forced_8",
                     "educational_inst_forced_9", "wikipedia_needs_review",
                     "wikipedia_category_forced_4", "discovery_only_tree"}


def publisher_implausible(name):
    n = (name or "").strip()
    if not n:
        return False
    if _IMPLAUSIBLE_PUB_RE.match(n):
        return True
    if n.lower() in _SECTION_NAMES:
        return True
    return False


def find_library_entry(lib, publisher_name, raw_url=None, final_url=None):
    """实体名归一化命中优先；未命中再按域名最长后缀命中 domains 索引。"""
    entities = (lib or {}).get("entities", {})
    ek = entity_key(publisher_name or "")
    if ek and ek in entities:
        return entities[ek]
    domains = (lib or {}).get("domains", {})
    if domains:
        import urllib.parse
        for u in (final_url, raw_url):
            try:
                host = urllib.parse.urlsplit(u or "").netloc.lower().split(":")[0]
            except Exception:
                host = ""
            if not host:
                continue
            best = None
            for suffix, key in domains.items():
                if host == suffix or host.endswith("." + suffix):
                    if best is None or len(suffix) > len(best[0]):
                        best = (suffix, key)
            if best and best[1] in entities:
                return entities[best[1]]
    return None


def _publisher_obj(cand, lib_entry):
    return {
        "originating_entity": (cand or {}).get("publisher") or None,
        "hosting_entity": (cand or {}).get("hosting_entity") or None,
        "entity_id": (lib_entry or {}).get("entity_id") or None,
        "verification_status": (lib_entry or {}).get("verification_status", "provisional"),
        "evidence": (cand or {}).get("d2_evidence") or "",
    }


def _effective_date(cand):
    """实质更新日期优先，其次首次发布日期；仅取截至测试时已存在的日期。"""
    u = (cand or {}).get("substantive_updated_date")
    p = (cand or {}).get("published_date")
    return u or p or None


def normalize_temporal(v):
    """文档第 6 节：temporal_relevance 只表示「内容是否时间敏感」。

    旧提示词误让模型把「日期在测试时间前后」填进这个字段
    （before_test / after_test / unknown），语义与枚举都不对。
    这些旧值不含时间敏感性信息，按「缺证据不猜测」归 unknown，
    绝不据此算分；新枚举只认 time_sensitive / not_time_sensitive。
    """
    if v in ("time_sensitive", "not_time_sensitive"):
        return v
    return "unknown"


def assemble_row(row_meta, occ, uniq, judgments, sources, lib=None,
                 model_name="openai/gpt-6.1-sol", frozen=False):
    """judgments: {source_id: candidate dict}，缺失表示该 URL 判定失败。"""
    lib = lib or {"entities": {}}
    test_time = row_meta.get("test_time")
    tt = d_rules.parse_test_time(test_time)
    source_list = []
    d1_scores, d2_counts, d3_scores = [], [0] * 14, []
    d1_scorable = d2_classifiable = d3_time_sensitive = d3_scorable = 0
    included = 0
    review = 0
    d3_pending = False
    missing_judgment = 0

    for o in uniq:
        sid = o["source_id"]
        s = sources[sid]
        page = s.get("page") or {}
        cand0 = judgments.get(sid)
        flags = list((cand0 or {}).get("review_flags") or [])
        if cand0 is None:
            missing_judgment += 1
            flags.append("judgment_failed")
        cand = dict(cand0 or {})
        kind = s.get("link_kind") or "uncertain"
        inc = s.get("include_in_d")
        if inc is True:
            included += 1

        # 只有指向稳定内容条目且成功取证的 URL 才计入 D1/D2/D3。
        # 纯搜索/地图检索入口标 discovery_only；404/抓取失败标未知，绝不自动给低分。
        countable = (inc is True)
        if not countable:
            flags.append("discovery_only" if kind == "search_or_map_query"
                         else "not_verifiable_excluded")

        tree_forced = bool(TREE_FORCED_FLAGS & set(flags))

        # ---- 映射库覆盖（frozen 条目）：同一主体跨行必须复用同一结论。
        # 只覆盖 D1/D2 取值，不改规则本身；命中即解除「主体未知」复核。
        lib_entry = find_library_entry(lib, cand.get("publisher"),
                                       o["raw_url"], page.get("final_url"))
        lib_enforced = False
        if countable and lib_entry and lib_entry.get("frozen"):
            lt = lib_entry.get("d1_tier")
            lc = lib_entry.get("d2_category")
            if lt is not None:
                cand["d1_tier"] = lt
                if not (cand.get("d1_evidence") or "").strip():
                    cand["d1_evidence"] = (lib_entry.get("evidence") or "")[:200]
            if lc is not None:
                cand["d2_category"] = lc
                if not (cand.get("d2_evidence") or "").strip():
                    cand["d2_evidence"] = (lib_entry.get("evidence") or "")[:200]
            lib_enforced = lt is not None or lc is not None
            if lib_enforced:
                flags = [f for f in flags if f != "publisher_unknown"]
                flags.append("library_enforced")

        # ---- 主体名 sanity check：垃圾/栏目名不允许静默拿档位
        pubname = (cand.get("publisher") or "").strip()
        if (pubname and publisher_implausible(pubname)
                and not tree_forced and not lib_enforced):
            if cand.get("d1_tier") is not None or cand.get("d2_category") is not None:
                cand["d1_tier"] = None
                cand["d2_category"] = None
                flags.append("publisher_name_implausible")

        # ---- D1：模型提档，代码映射分数；未知一律 null
        tier = cand.get("d1_tier")
        tier = int(tier) if tier is not None and str(tier).isdigit() else None
        d1sc = d_rules.d1_score(tier) if countable else None
        if not countable:
            d1_status = "excluded"
        elif d1sc is None:
            d1_status = "needs_review"
            if tier is None:
                flags.append("publisher_unknown")
            review += 1
        else:
            d1_scorable += 1
            d1_scores.append(d1sc)
            d1_status = "verified" if frozen else "provisional"
        d1 = {"tier": tier, "band": d_rules.d1_band(tier) if countable else None,
              "score": d1sc, "status": d1_status,
              "evidence": (cand or {}).get("d1_evidence") or ""}

        # ---- D2：严格 14 类
        cat = cand.get("d2_category")
        cat = int(cat) if cat is not None and str(cat).isdigit() else None
        name = d_rules.d2_name(cat)
        if not countable:
            d2_status = "excluded"
        elif name:
            d2_counts[cat - 1] += 1
            d2_classifiable += 1
            d2_status = "classified"
        else:
            d2_status = "needs_review"
            flags.append("publisher_unknown")
            review += 1
        d2 = {"category_id": cat, "category": name, "status": d2_status,
              "evidence": (cand or {}).get("d2_evidence") or ""}

        # ---- 一致性审计（只标记、不改取值）：有值但证据为空且非判定树强制路径
        if countable and not tree_forced:
            if d1["tier"] is not None and not d1["evidence"].strip():
                flags.append("value_without_evidence_d1")
            if d2["category_id"] is not None and not d2["evidence"].strip():
                flags.append("value_without_evidence_d2")

        # ---- D3：只由代码算分数；被排除的 URL 不参与
        temporal = normalize_temporal((cand or {}).get("temporal_relevance"))
        eff = _effective_date(cand)
        precision = (cand or {}).get("date_precision") or "unknown"
        # 「被判为时间敏感的信源数」独立于是否算得出分数，按文档分别报告
        if countable and temporal == "time_sensitive":
            d3_time_sensitive += 1
        if not countable:
            m, sc, st = None, None, "excluded"
        elif temporal == "not_time_sensitive":
            # 文档：纯历史沿革、地理常识等稳定内容不适用，不记 0
            m, sc, st = None, None, "not_time_sensitive"
        elif temporal != "time_sensitive":
            # 证据不足，禁止猜测；留明确状态，不记 0
            m, sc, st = None, None, "time_sensitivity_unknown"
        elif tt is None:
            m, sc, st = None, None, "pending_test_time"
            d3_pending = True
        else:
            m, sc, st = d_rules.d3_compute(test_time, eff, precision)
            if st == "after_test":
                flags.append("date_after_test")
            elif st == "date_verified":
                d3_scorable += 1
                d3_scores.append(sc)
            elif st == "pending_test_time":
                d3_pending = True
        # 文档：实质更新日晚于测试时间 → 页面可能已覆盖当时的版本
        upd = (cand or {}).get("substantive_updated_date")
        if countable and upd and tt is not None:
            du = d_rules.parse_source_date(upd, "day")
            if du is not None and du > tt:
                flags.append("historical_version_uncertain")
        d3 = {"temporal_relevance": temporal,
              "published_date": (cand or {}).get("published_date"),
              "substantive_updated_date": (cand or {}).get("substantive_updated_date"),
              "effective_date": eff, "date_precision": precision,
              "data_period": (cand or {}).get("data_period"),
              "date_evidence": (cand or {}).get("date_evidence") or "",
              "status": st, "age_months": m, "score": sc}

        ek = (cand or {}).get("publisher") or ""
        # 修复：旧版 D1 和 D2 两处各自追加 publisher_unknown 导致重复标记
        flags = list(dict.fromkeys(flags))
        source_list.append({
            "source_id": sid, "raw_url": o["raw_url"],
            "canonical_url": s.get("canonical_url"),
            "final_url": page.get("final_url"),
            "source_label": o.get("source_label", ""),
            "page_title": page.get("page_title", ""),
            "http_status": page.get("http_status"), "link_kind": kind,
            "include_in_d": inc, "platform": s.get("platform"),
            "publisher": _publisher_obj(cand, lib_entry),
            "d1": d1, "d2": d2, "d3": d3, "review_flags": flags,
        })

    def avg(xs):
        return round(sum(xs) / len(xs), 4) if xs else None

    obj = {
        "schema_version": d_rules.SCHEMA_VERSION,
        "source": {"table": row_meta.get("table"),
                   "record_id": row_meta.get("record_id"),
                   "record_no": row_meta.get("record_no"),
                   "question_type": row_meta.get("question_type"),
                   "city": row_meta.get("city"),
                   "dimension": row_meta.get("dimension"),
                   "test_time": test_time},
        "inputs": {"answer_hash": row_meta.get("answer_hash"),
                   "source_text_hash": row_meta.get("source_text_hash"),
                   "test_time_value": test_time},
        "source_status": "has_urls" if uniq else "no_sources",
        "occurrences": [{"source_number": o["source_number"],
                         "raw_url": o["raw_url"], "source_id": o["source_id"]}
                        for o in occ],
        "sources": source_list,
        "row_summary": {
            "raw_url_count": len(occ), "unique_urls": len(uniq),
            "included_urls": included,
            "d1_scorable": d1_scorable, "d1_mean": avg(d1_scores),
            "d2_classifiable": d2_classifiable, "d2_counts": d2_counts,
            "d3_time_sensitive": d3_time_sensitive,
            "d3_scorable": d3_scorable, "d3_mean": avg(d3_scores),
        },
        "processing": {"rules_version": d_rules.RULES_VERSION,
                       "prompt_version": d_rules.PROMPT_VERSION,
                       "model": model_name,
                       "processed_at": dt.datetime.now(d_rules.TZ).isoformat(),
                       "needs_review": review > 0 or missing_judgment > 0},
        "review_flags": ([] if not missing_judgment else
                         ["judgment_failed:%d" % missing_judgment]),
    }

    d2_rev = sum(1 for s in source_list if s["d2"]["status"] == "needs_review")
    d1_rev = sum(1 for s in source_list if s["d1"]["status"] == "needs_review")
    parts = [
        "D1=" + ("完成" if d1_rev == 0 else "需复核(%d)" % d1_rev),
        "D2=" + ("完成" if d2_rev == 0 else "需复核(%d)" % d2_rev),
        "D3=" + ("待测试时间" if d3_pending else
                 ("完成" if d3_scorable else "不可评分")),
    ]
    if missing_judgment:
        parts.append("判定失败(%d)" % missing_judgment)
    return obj, ";".join(parts)
