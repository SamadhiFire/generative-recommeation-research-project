#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""页面时间提取：只从页面原文里找「确实存在」的时间，找不到才允许 null。

抽取源（按可靠度排序）：
  1. <meta> 结构化标签：article:published_time / date / PubDate / DC.date / itemprop=datePublished ...
  2. JSON-LD：datePublished / uploadDate / dateModified / dateCreated
  3. <time datetime="...">
  4. 页面可见文字里的中英文日期短语：发布时间：… / Published: … / 更新时间：… / … 来源：…

严格排除（文档硬约束，只记 excluded_reason 不生成日期）：
  HTTP Last-Modified 头、版权年、URL 中的年份、"30 天前"等相对时间、预订/入住日期。

每条候选都带逐字证据（原文片段），精度 day/month/year。
"""
import html
import json
import re

# ---------------------------------------------------------------- 编码解码
# 修复：老版一律按 UTF-8 硬解码，GBK/GB2312 页面（央广网、老政府站等）
# 整段乱码，证据失去意义但仍被判分。先读 <meta charset>，缺失时 UTF-8 严格
# 解码失败再回退 GB18030（覆盖 GBK/GB2312 超集）。
_META_CHARSET_RE = re.compile(
    rb'<meta[^>]+charset\s*=\s*["\']?\s*([A-Za-z0-9_\-]+)', re.I)
_META_CONTENT_CHARSET_RE = re.compile(
    rb'<meta[^>]+content\s*=\s*["\'][^"\']*charset\s*=\s*([A-Za-z0-9_\-]+)', re.I)


def decode_html(raw):
    """bytes -> str，按页面声明编码解码；无声明时 UTF-8 优先、GB18030 回退。"""
    if isinstance(raw, str):
        return raw
    enc = None
    head = raw[:8192]
    for pat in (_META_CHARSET_RE, _META_CONTENT_CHARSET_RE):
        m = pat.search(head)
        if m:
            try:
                enc = m.group(1).decode("ascii", "ignore").lower()
            except Exception:
                enc = None
            break
    if enc:
        enc = {"gb2312": "gb18030", "gbk": "gb18030",
               "iso-8859-1": "utf-8"}.get(enc, enc)
        try:
            return raw.decode(enc, "replace")
        except Exception:
            pass
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return raw.decode("gb18030", "replace")
        except Exception:
            return raw.decode("utf-8", "replace")

MONTHS = {m.lower(): i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}
MONTHS.update({m.lower(): i for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"], 1)})
MONTH_RE = r"(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?"

PUBLISH_META = {
    "article:published_time", "og:article:published_time", "date", "pubdate",
    "publishdate", "publish_date", "dc.date", "dcterms.created", "dc.date.issued",
    "datepublished", "itemprop:datepublished", "sailthru.date", "parsely-pub-date",
    "weibo:article:create_at", "post_date", "created",
}
UPDATE_META = {
    "article:modified_time", "og:updated_time", "last-modified", "datemodified",
    "itemprop:datemodified", "dc.date.modified", "dcterms.modified", "revised",
    "update", "updated", "lastmod",
}
# 明确不可当作发布日期的来源
BANNED_META = {"copyright", "dc.rights", "last-modified-http"}
RELATIVE_RE = re.compile(
    r"\d+\s*(?:天|小时|分钟|秒|日|周|个?月|年)前|\b(?:ago|yesterday|today|just now)\b", re.I)
COPYRIGHT_RE = re.compile(r"(?:©|\(c\)|copyright|版权所有)\s*[\s:：]*(20\d{2})", re.I)
BOOKING_RE = re.compile(r"(?:入住|退房|预订|check[- ]?in|check[- ]?out|departure|arrival)", re.I)


def normalize_date(s):
    """返回 (ISO 字符串或原文, 精度)。日级才能当发布日期。"""
    s = (s or "").strip()
    if not s or RELATIVE_RE.search(s):
        return None, None
    # ISO datetime / YYYY-MM-DD
    m = re.search(r"(20\d{2})-(\d{1,2})-(\d{1,2})"
                  r"(?:[T\s]\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return "%04d-%02d-%02d" % (y, mo, d), "day"
    # 中文 2026年05月10日 / 2026年5月10日
    m = re.search(r"(20\d{2})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日?", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return "%04d-%02d-%02d" % (y, mo, d), "day"
    # 2026/05/10 或 2026.05.10
    m = re.search(r"(20\d{2})[/.](\d{1,2})[/.](\d{1,2})", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return "%04d-%02d-%02d" % (y, mo, d), "day"
    # 30 Sep 2025 / 30 September 2025
    m = re.search(r"(\d{1,2})\s+(%s)\s+(20\d{2})" % MONTH_RE, s, re.I)
    if m and m.group(2).lower().rstrip(".")[:3] in MONTHS:
        mo = MONTHS[m.group(2).lower().rstrip(".")[:3]]
        y, d = int(m.group(3)), int(m.group(1))
        if 1 <= d <= 31:
            return "%04d-%02d-%02d" % (y, mo, d), "day"
    # Sep 30, 2025 / September 30 2025
    m = re.search(r"(%s)\s+(\d{1,2}),?\s+(20\d{2})" % MONTH_RE, s, re.I)
    if m and m.group(1).lower().rstrip(".")[:3] in MONTHS:
        mo = MONTHS[m.group(1).lower().rstrip(".")[:3]]
        y, d = int(m.group(3)), int(m.group(2))
        if 1 <= d <= 31:
            return "%04d-%02d-%02d" % (y, mo, d), "day"
    # 年月：2026-05 / 2026年05月 / May 2026
    m = re.search(r"(20\d{2})[-/.年]\s*(\d{1,2})\s*月?", s)
    if m and 1 <= int(m.group(2)) <= 12:
        return "%04d-%02d" % (int(m.group(1)), int(m.group(2))), "month"
    m = re.search(r"(%s)\s+(20\d{2})" % MONTH_RE, s, re.I)
    if m and m.group(1).lower().rstrip(".")[:3] in MONTHS:
        return "%04d-%02d" % (int(m.group(2)),
                              MONTHS[m.group(1).lower().rstrip(".")[:3]]), "month"
    # 仅年份：只可用于 data_period
    m = re.fullmatch(r"\s*(20\d{2})\s*年?\s*", s)
    if m:
        return m.group(1), "year"
    return None, None


def _cand(kind, value, precision, evidence, source, priority):
    return {"kind": kind, "value": value, "precision": precision,
            "evidence": evidence[:220], "source": source, "priority": priority}


def _phrase_candidates(plain):
    """从可见正文里切出带逐字证据的日期短语。"""
    out = []
    # 日期 token（尽量宽松，交给 normalize_date 判定）
    d = (r"(?:20\d{2}[-/.年]\d{1,2}[-/.月]\d{1,2}\s*日?"
         r"|20\d{2}[-/.年]\d{1,2}\s*月?"
         r"|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+20\d{2}"
         r"|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+\d{1,2},?\s+20\d{2}"
         r"|20\d{2}\s*年?)")
    patterns = [
        ("published", 90, r"(?:发布时间|发布日期|发表于|发布：|发布日|刊发日期|出版日期| Issued|Published|Posted|Date published|Published on)\s*[:：]?\s*(" + d + r")"),
        ("updated", 70, r"(?:更新时间|更新日期|最后更新|更新于|更新：|修订日期|Updated|Last updated|Last modified|Update|Revised)\s*[:：]?\s*(" + d + r")"),
        ("data_period", 40, r"(?:数据期|统计年度|数据年份|报告期|数据所属期|统计期|Period|Data year)\s*[:：]?\s*(" + d + r")"),
        # "2025-03-19 来源：广州日报" 这类日期在前、来源在后的政府站模板
        ("published", 85, r"(" + d + r")\s*(?:来源[:：]|Source[:：]|发布[:：])"),
        # 裸日期（无关键词）：优先级最低，只作兜底线索
        ("ambiguous", 10, r"(" + d + r")"),
    ]
    for kind, prio, pat in patterns:
        for m in re.finditer(pat, plain, re.I):
            seg = m.group(0).strip()
            if len(seg) > 200:
                seg = seg[:200]
            if COPYRIGHT_RE.search(seg) or BOOKING_RE.search(seg) or RELATIVE_RE.search(seg):
                continue
            # 逐字证据取匹配片段前后各 20 字，保证可在原文找到
            a = max(0, m.start() - 20)
            b = min(len(plain), m.end() + 20)
            ev = plain[a:b].strip()
            val, prec = normalize_date(m.group(1))
            if val:
                out.append(_cand(kind, val, prec, ev, "visible_text", prio))
        if len(out) > 60:
            break
    return out


def _meta_candidates(raw):
    out = []
    for m in re.finditer(r"<meta\b[^>]*>", raw, re.I):
        tag = m.group(0)
        nm = re.search(r"(?:name|property|itemprop)\s*=\s*[\"']?([^\"'\s>]+)", tag, re.I)
        ct = re.search(r"content\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
        if not (nm and ct):
            continue
        key = nm.group(1).strip().lower()
        rawval = html.unescape(ct.group(1).strip())
        if key in BANNED_META or COPYRIGHT_RE.search(rawval):
            continue
        val, prec = normalize_date(rawval)
        if not val:
            continue
        if key in PUBLISH_META:
            kind, prio = "published", 100
        elif key in UPDATE_META:
            kind, prio = "updated", 75
        else:
            continue
        out.append(_cand(kind, val, prec, tag.strip(), "meta:" + key, prio))
    return out


def _jsonld_candidates(raw):
    out = []

    def walk(obj):
        if isinstance(obj, dict):
            for k, v in obj.items():
                kl = str(k).lower()
                if isinstance(v, str) and kl in (
                        "datepublished", "uploaddate", "datemodified",
                        "datecreated", "datemodified", "publishedat", "createdat"):
                    val, prec = normalize_date(v)
                    if val:
                        kind = "updated" if "modified" in kl else "published"
                        out.append(_cand(kind, val, prec,
                                         '"%s": "%s"' % (k, v),
                                         "jsonld:" + kl,
                                         95 if kind == "published" else 72))
                else:
                    walk(v)
        elif isinstance(obj, list):
            for x in obj:
                walk(x)

    for m in re.finditer(
            r"<script\b[^>]*type\s*=\s*[\"']application/ld\+json[\"'][^>]*>([\s\S]*?)</script>",
            raw, re.I):
        try:
            walk(json.loads(html.unescape(m.group(1).strip())))
        except Exception:
            continue
    return out


def _time_candidates(raw):
    out = []
    for m in re.finditer(r"<time\b[^>]*>([\s\S]*?)</time>", raw, re.I):
        tag = m.group(0)
        dt = re.search(r"datetime\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
        txt = re.sub(r"<[^>]+>", " ", m.group(1)).strip()
        val, prec = normalize_date(dt.group(1) if dt else txt)
        if val:
            out.append(_cand("published", val, prec, tag.strip()[:220],
                             "time_tag", 80))
    return out


def extract_from_html(raw, title=""):
    """原始 HTML -> 候选日期列表 + 排除记录。"""
    raw = decode_html(raw)
    cands = (_meta_candidates(raw) + _jsonld_candidates(raw) +
             _time_candidates(raw))
    plain = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(
        r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", raw, flags=re.I)))
    plain = re.sub(r"\s+", " ", plain).strip()
    cands += _phrase_candidates(plain)
    excluded = []
    for pat, why in ((COPYRIGHT_RE, "版权年"), (BOOKING_RE, "预订/入住日期"),
                     (RELATIVE_RE, "相对时间（如 30 天前）")):
        if pat.search(plain):
            excluded.append(why)
    return {"candidates": cands, "excluded": excluded, "plain_len": len(plain),
            "page_title": title or ""}


def extract_from_evidence(evidence_list):
    """离线阶段：从缓存里已存的逐字短句重提日期（无原始 HTML 时用）。"""
    plain = "  ".join(str(x) for x in (evidence_list or [])
                      if not str(x).startswith("页面标题："))
    return {"candidates": _phrase_candidates(plain), "excluded": [],
            "plain_len": len(plain), "page_title": ""}


def pick(cands, kinds, day_only=False):
    """按优先级挑一条；day_only 时只接受日级精度。"""
    xs = [c for c in cands if c["kind"] in kinds]
    if day_only:
        xs = [c for c in xs if c["precision"] in ("day", "minute", "second")]
    if not xs:
        return None
    return sorted(xs, key=lambda c: (-c["priority"], -len(c["evidence"])))[0]


def merge_into_d3(d3, extracted, test_time=None):
    """把候选日期填进 d3 的时间字段；已有合法值不覆盖；只动时间字段。

    返回 (新 d3, 填充说明列表)。不动 D1/D2/publisher/review_flags。
    """
    import datetime as _dt
    d3 = dict(d3 or {})
    cands = extracted.get("candidates", [])
    filled = []

    pub = d3.get("published_date")
    if not pub:
        c = pick(cands, {"published"}, day_only=True)
        if c:
            d3["published_date"] = c["value"]
            d3["date_precision"] = c["precision"]
            d3["date_evidence"] = c["evidence"]
            pub = c["value"]
            filled.append("published_date<-" + c["source"])
    upd = d3.get("substantive_updated_date")
    if not upd:
        c = pick(cands, {"updated"}, day_only=True)
        # 不与首次发布日期重复
        if c and c["value"] != pub:
            d3["substantive_updated_date"] = c["value"]
            if not d3.get("date_evidence"):
                d3["date_evidence"] = c["evidence"]
                d3["date_precision"] = c["precision"]
            filled.append("substantive_updated_date<-" + c["source"])
    if not d3.get("data_period"):
        c = pick(cands, {"data_period"}) or pick(cands, {"ambiguous", "published", "updated"})
        if c and c["precision"] in ("year", "month"):
            d3["data_period"] = c["value"]
            filled.append("data_period<-" + c["source"])
    if not d3.get("date_evidence") and cands:
        c = pick(cands, {"published", "updated", "ambiguous"})
        if c:
            d3["date_evidence"] = c["evidence"]
            if not d3.get("date_precision") or d3.get("date_precision") == "unknown":
                d3["date_precision"] = c["precision"]
            filled.append("date_evidence<-" + c["source"])

    # 有效日期：实质更新日优先，否则首次发布日
    eff = d3.get("substantive_updated_date") or d3.get("published_date")
    d3["effective_date"] = eff
    if not d3.get("date_precision") or d3.get("date_precision") == "unknown":
        if eff:
            d3["date_precision"] = "day"
        elif d3.get("data_period"):
            d3["date_precision"] = ("year" if len(str(d3["data_period"])) == 4
                                    else "month")
        else:
            d3["date_precision"] = "unknown"

    # temporal_relevance = 日期相对测试时间（不属于「内容是否时间敏感」）
    d3["temporal_relevance"] = "unknown"
    if eff and test_time:
        try:
            t = _dt.datetime.fromisoformat(str(test_time).replace("Z", "+00:00"))
            e = _dt.datetime.fromisoformat(eff + "T00:00:00+08:00")
            if t.tzinfo is None:
                t = t.replace(tzinfo=_dt.timezone(_dt.timedelta(hours=8)))
            d3["temporal_relevance"] = ("after_test" if e.date() > t.date()
                                        else "before_test")
        except Exception:
            pass
    return d3, filled
