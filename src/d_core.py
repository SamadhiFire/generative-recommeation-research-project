"""从信源原始字段提取、去重和判别链接。在线抓取及账户配置不在此模块中。"""
import hashlib, html, json, re, urllib.parse
import date_extract, d_rules

URL_RE = re.compile(r'https?://[^\s<>"\'\)\]\}、，；。！？）】]+', re.I)

TRAIL = ".,;:!?，。；！？、'>\"）】]}"

NUMBER_RE = re.compile(r'[\[\(【]?\s*(\d{1,3})\s*[\]\)】.、]\s*$')

def clean_url(u):
    return u.rstrip(TRAIL)

def normalize_url(u):
    """仅处理协议/域名大小写、末尾标点、明确跟踪参数；保留可能改变页面内容的 query。"""
    u = clean_url(u)
    try:
        p = urllib.parse.urlsplit(u)
        scheme = (p.scheme or "https").lower()
        netloc = p.netloc.lower()
        q = []
        for k, v in urllib.parse.parse_qsl(p.query, keep_blank_values=True):
            if not d_rules.TRACKING_PARAMS.match(k):
                q.append((k, v))
        query = urllib.parse.urlencode(q, doseq=True)
        return urllib.parse.urlunsplit((scheme, netloc, p.path, query, p.fragment))
    except Exception:
        return u.lower()

def source_id(u):
    return "u_" + hashlib.sha256(normalize_url(u).encode("utf-8")).hexdigest()[:12]

def extract_occurrences(source_text, answer_text=""):
    """逐次解析 URL 和引用编号，保留出现顺序、原始 URL 和原信源标签。"""
    if not isinstance(source_text, str):
        return [], []
    occ = []
    for idx, m in enumerate(URL_RE.finditer(source_text), 1):
        raw = clean_url(m.group())
        if not raw:
            continue
        prefix = source_text[max(0, m.start() - 40):m.start()]
        nm = NUMBER_RE.search(prefix)
        label = (nm.group(1) if nm else str(idx))
        # 原信源标签：URL 同行前后有限文本，避免塞入整段正文
        line_start = source_text.rfind("\n", 0, m.start()) + 1
        line_end = source_text.find("\n", m.end())
        if line_end < 0:
            line_end = min(len(source_text), m.end() + 160)
        label_text = source_text[line_start:line_end].strip()[:240]
        occ.append({"source_number": label, "raw_url": raw,
                    "source_id": source_id(raw), "source_label": label_text})
    uniq = []
    seen = set()
    for o in occ:
        if o["source_id"] not in seen:
            seen.add(o["source_id"])
            uniq.append(o)
    return occ, uniq

def link_kind_of(u, status, title):
    low = u.lower()
    if status and status >= 400:
        return "broken"
    if "google." in low and "/maps/" in low:
        return "search_or_map_query"
    if any(k in low for k in ("/maps/search", "google.com/search", "bing.com/search",
                              "/search?q=", "baidu.com/s?")):
        return "search_or_map_query"
    if low.endswith(".pdf") or ".pdf?" in low:
        return "file_pdf"
    p = urllib.parse.urlsplit(u)
    if p.path in ("", "/", "/index.html", "/index.htm"):
        return "homepage_or_index"
    if any(k in low for k in ("youtube.com", "youtu.be", "weibo.com", "x.com",
                              "twitter.com", "zhihu.com", "xiaohongshu.com")):
        return "platform_native_content"
    return "content_page"

def include_in_d(kind, status):
    if kind == "search_or_map_query":
        return False
    if status is None or status >= 400:
        return None  # 未知，交给复核，不计入也不自动低分
    return True

def evidence_snippets(raw, title):
    """从页面原文切出可作逐字证据的短句：标题、署名、来源、日期、发布主体。"""
    text = date_extract.decode_html(raw)
    text = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", text, flags=re.I)
    plain = html.unescape(re.sub(r"<[^>]+>", " ", text))
    plain = re.sub(r"\s+", " ", plain).strip()
    pats = [
        r'.{0,40}(?:发布[日时]间|发布日期|更新时间|发表于|发布时间|来源[:：]|转载自|作者[:：]|编辑[:：]|记者\s*\S{1,8}).{0,60}',
        r'.{0,30}(?:20\d{2}[-/年]\d{1,2}[-/月]\d{1,2}|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+20\d{2}).{0,40}',
        r'.{0,30}(?:Published|Updated|Last modified|By\s+\S)[: ]?.{0,60}',
    ]
    out = []
    if title:
        out.append("页面标题：" + title)
    for pat in pats:
        for m in re.finditer(pat, plain, re.I):
            s = m.group(0).strip()[:140]
            if s and s not in out:
                out.append(s)
            if len(out) >= 8:
                return out
    return out[:8]

GOV_REPOST_RE = re.compile(
    r"转载自|来源[:：]\s*[^\s，。]{0,12}(报|社|网|新闻|传媒|电视台|通讯社)"
    r"|(?:Source|Credited|From|By)\s*[:：]?\s*[A-Za-z][A-Za-z0-9 &·\-.']{1,40}?"
    r"(?:Daily|News|Post|Times|Journal|Xinhua|Reuters|Media|Press|Agency|Radio|TV|Herald)", re.I)

ACADEMIC_HOSTS = ("mdpi.com", "sciencedirect.com", "springer.com", "springerlink.com",
                  "aclanthology.org", "tandfonline.com", "wiley.com", "nature.com",
                  "pmc.ncbi.nlm.nih.gov", "jstor.org", "sagepub.com")

EDU_HOSTS = (".edu.cn", ".edu", ".ac.cn", ".ac.uk")

def tree_override(url, page, kind, cand):
    """返回 (修正后的 cand, 新增 review_flags)。只处理文档明确的特例。"""
    if cand is None:
        return None, []
    c = dict(cand)
    flags = []
    try:
        host = urllib.parse.urlsplit(url).netloc.lower().split(":")[0]
    except Exception:
        host = ""
    ev = " ".join((page or {}).get("evidence", []) or [])

    if kind == "search_or_map_query":
        # 纯地图/搜索发现入口：留在 JSON 但不计入 D1/D2/D3
        c["d1_tier"] = None
        c["d2_category"] = None
        c["include_in_d"] = False
        flags.append("discovery_only_tree")
        return c, flags

    if host == "en.wikipedia.org" or host.endswith(".wikipedia.org"):
        # 文档：Wikipedia 协作条目暂按 4 并打复核标记
        if c.get("d2_category") != 4:
            flags.append("wikipedia_category_forced_4")
        c["d2_category"] = 4
        flags.append("wikipedia_needs_review")
        return c, flags

    if host.endswith(".gov.cn") or host.endswith(".gov"):
        if GOV_REPOST_RE.search(ev):
            # 政府站转载且明确标注媒体原稿：保留原稿主体判断，交人工复核
            flags.append("gov_repost_news_manual_check")
            return c, flags
        # 政府自己撰写的通告归 3；地方公共机构正式发布对应 D1 档 4
        if c.get("d2_category") != 3:
            flags.append("gov_category_forced_3")
        c["d2_category"] = 3
        c["d1_tier"] = 4
        flags.append("tree_forced_gov")  # 标记：该取值来自判定树强制路径
        return c, flags

    if any(host.endswith(h) or h in host for h in ACADEMIC_HOSTS):
        if c.get("d2_category") != 8:
            flags.append("academic_publisher_forced_8")
        c["d2_category"] = 8
        flags.append("tree_forced_acad")
        return c, flags

    if any(host.endswith(h) for h in EDU_HOSTS):
        if c.get("d2_category") != 9:
            flags.append("educational_inst_forced_9")
        c["d2_category"] = 9
        flags.append("tree_forced_edu")
        return c, flags

    return c, flags

def entity_key(name):
    return re.sub(r"\s+", "", (name or "").strip().lower())

def cohen_kappa(a, b):
    """两轮独立判定的一致性（校准报告用，不冒充人工双人编码）。"""
    if len(a) != len(b) or not a:
        return None
    labels = sorted(set(x for x in a + b if x is not None), key=str)
    n = len(a)
    agree = sum(1 for x, y in zip(a, b) if x == y)
    po = agree / n
    ca = {l: a.count(l) for l in labels}
    cb = {l: b.count(l) for l in labels}
    pe = sum((ca[l] / n) * (cb[l] / n) for l in labels)
    if pe >= 1:
        return 1.0
    return round((po - pe) / (1 - pe), 4)

def sha256_text(s):
    return hashlib.sha256((s or "").encode("utf-8")).hexdigest()
