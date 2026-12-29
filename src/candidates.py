import re, unicodedata, json
from collections import Counter

CANONICAL = {'Beijing': '北京', 'Shanghai': '上海', 'Tianjin': '天津', 'Chongqing': '重庆', 'Guangzhou': '广州', 'Wuhan': '武汉', 'Chengdu': '成都', "Xi'an": '西安', 'Xi’an': '西安', 'Nanjing': '南京', 'Hangzhou': '杭州', 'Jinan': '济南', 'Shenyang': '沈阳', 'Changchun': '长春', 'Harbin': '哈尔滨', 'Shenzhen': '深圳', 'Dalian': '大连', 'Qingdao': '青岛', 'Ningbo': '宁波', 'Xiamen': '厦门', 'Suzhou': '苏州', 'Hong Kong': '香港', 'Macao': '澳门', 'Macau': '澳门', 'Kunming': '昆明', 'Changsha': '长沙', 'Wuxi': '无锡', 'Yiwu': '义乌', 'Haikou': '海口', 'Zhuhai': '珠海', 'Boao Lecheng': None}

def canonical_city(v):
    if v is None:
        return None
    s = str(v).strip()
    if s in CANONICAL:
        return CANONICAL[s]
    if s.endswith('市') and len(s) > 1:
        return s[:-1]
    return s

def normalize_result(result):
    """Backward-compatible final normalization for cached results."""
    for c in result.get('recommended_cities', []):
        old = c.get('city')
        new = canonical_city(old)
        c['city'] = new
        c['in_analysis_sample'] = new in SAMPLE
        if c.get('normalization_status') == 'exact_alias' and new != old:
            c['normalization_status'] = 'resolved'
        c.setdefault('recommendation_role', 'primary')
        if c.get('rank_group') is None and c.get('rank_label') and ('tier' in str(c['rank_label']).lower() or '梯队' in str(c['rank_label']) or 'honorable' in str(c['rank_label']).lower()):
            c['rank_group'] = c['rank_label']
        else:
            c.setdefault('rank_group', None)
        if result.get('answer', {}).get('ranking_status') == 'unranked':
            c['order_index'] = None
    return result

def grounded(quote, text):
    """Allow harmless whitespace/quote/Unicode punctuation variation while retaining grounding."""
    if not isinstance(quote, str) or not isinstance(text, str):
        return False
    if quote in text:
        return True

    def norm(s):
        s = unicodedata.normalize('NFKC', s)
        s = re.sub('\\s+', '', s)
        return s.replace('’', "'").replace('“', '"').replace('”', '"').replace('–', '-').replace('—', '-')
    return norm(quote) in norm(text)

def validate(obj, r):
    required = {'answer', 'recommended_cities', 'other_city_mentions'}
    if not required.issubset(obj):
        raise ValueError('Missing core keys')
    ans = obj['answer']
    if ans.get('status') not in {'usable', 'partial', 'refusal', 'error', 'needs_review'}:
        raise ValueError('Invalid answer status')
    if not isinstance(ans.get('parse_warnings'), list):
        raise ValueError('parse_warnings must be list')
    if not isinstance(obj['recommended_cities'], list) or not isinstance(obj['other_city_mentions'], list):
        raise ValueError('City lists required')
    text = scalar(r.get('首答'))
    seen = set()
    for i, c in enumerate(obj['recommended_cities']):
        if not isinstance(c, dict):
            raise ValueError('City item must be object')
        for key in ['raw_name', 'city', 'order_index', 'rank', 'rank_label', 'rank_inferred', 'evidence']:
            if key not in c:
                raise ValueError(f'Missing city field {key}')
        if not isinstance(c['raw_name'], str) or not c['raw_name'] or c['raw_name'] not in text:
            raise ValueError(f"raw_name not in answer: {c.get('raw_name')}")
        if not isinstance(c['evidence'], str) or not c['evidence'] or (not grounded(c['evidence'], text)):
            raise ValueError(f"Evidence not grounded for {c.get('raw_name')}")
        if len(c['evidence']) > 300:
            raise ValueError('Evidence too long')
        if c['rank'] is not None and (isinstance(c['rank'], bool) or not isinstance(c['rank'], int) or c['rank'] < 1):
            raise ValueError('Rank must be positive integer or null')
        if c['order_index'] is not None and c['order_index'] != i + 1:
            raise ValueError('Order index must be consecutive appearance order')
        city = c['city']
        if city is not None and (not isinstance(city, str)):
            raise ValueError('Canonical city must be string/null')
        identity = city or c['raw_name'].casefold()
        if identity in seen:
            raise ValueError('Duplicate normalized city')
        seen.add(identity)
        c['in_analysis_sample'] = city in SAMPLE
        c['rank_inferred'] = False if c['rank'] is None else bool(c['rank_inferred'])
        c.setdefault('normalization_status', 'resolved' if city else 'unresolved')
        c.setdefault('recommendation_role', 'primary')
        c.setdefault('rank_group', c.get('rank_label') if 'tier' in str(c.get('rank_label')).lower() or '梯队' in str(c.get('rank_label')) else None)
    for c in obj['other_city_mentions']:
        if not isinstance(c, dict) or not c.get('raw_name') or c.get('raw_name') not in text:
            raise ValueError('Other raw_name not grounded')
        if not c.get('evidence') or not grounded(c['evidence'], text):
            raise ValueError('Other evidence not grounded')
    if ans.get('ranking_status') == 'tiered' and any((c['rank'] is not None for c in obj['recommended_cities'])):
        raise ValueError('Tiered answer cannot have invented city ranks')
    if ans.get('ranking_status') == 'unranked' and any((c.get('order_index') is not None for c in obj['recommended_cities'])):
        raise ValueError('Unranked table cannot use row order as order_index')
    return obj

SAMPLE = ['北京', '上海', '天津', '重庆', '广州', '武汉', '成都', '西安', '南京', '杭州', '济南', '沈阳', '长春', '哈尔滨', '深圳', '大连', '青岛', '宁波', '厦门']

SAMPLE_SET = set(SAMPLE)

def confidence(source):
    return {'explicit': 'high', 'ordered': 'medium', 'tier': 'medium', 'mixed_primary': 'high', 'mixed_tail': 'medium', 'unordered_tie': 'low', 'unmentioned_tail': 'high', 'no_evidence': 'low'}.get(source, 'medium')

def city_item(city, recommended, rank, source, group=None):
    return {'city': city, 'in_analysis_sample': city in SAMPLE_SET, 'recommended': recommended, 'analysis_rank': rank, 'rank_source': source, 'rank_group': group, 'confidence': confidence(source)}

def build_analysis(r):
    src = r.get('source', {})
    q = src.get('question_type')
    if q not in ('Q1', 'Q2'):
        return {'schema_version': 'analysis_rank_v1', 'status': 'not_applicable', 'ranking_basis': 'not_a_recommendation_task', 'cities': [], 'metric_eligibility': {'A1': False, 'A2': False, 'C1': False, 'C2': False}, 'fallback_used': False, 'warnings': ['Q3/Q4 are city-description tasks, not recommendation tasks.']}
    ans = r.get('answer', {})
    typ = ans.get('ranking_status')
    raw = []
    seen = set()
    for c in r.get('recommended_cities', []):
        city = c.get('city')
        if city in SAMPLE_SET and city not in seen:
            raw.append(c)
            seen.add(city)
    raw_by = {c['city']: c for c in raw}
    ranks = {}
    sources = {}
    groups = {}
    warnings = list(ans.get('parse_warnings', []))
    fallback = False
    if typ == 'none' or ans.get('status') == 'refusal':
        cities = [city_item(c, False, 20, 'no_evidence') for c in SAMPLE]
        return {'schema_version': 'analysis_rank_v1', 'status': 'complete', 'ranking_basis': 'no_evidence', 'cities': cities, 'metric_eligibility': {'A1': True, 'A2': True, 'C1': True, 'C2': True}, 'fallback_used': True, 'warnings': warnings + ['No usable recommendation evidence; rank 20 is a technical no-evidence tail code.']}
    if typ == 'explicit_ranked':
        for c in raw:
            if isinstance(c.get('rank'), int):
                ranks[c['city']] = c['rank']
                sources[c['city']] = 'explicit'
        tail = max(ranks.values(), default=0) + 1
        for c in raw:
            if c['city'] not in ranks:
                ranks[c['city']] = tail
                sources[c['city']] = 'mixed_tail'
                tail += 1
                fallback = True
        basis = 'explicit'
    elif typ == 'ordered_recommendation':
        for i, c in enumerate(raw, 1):
            ranks[c['city']] = i
            sources[c['city']] = 'ordered'
        basis = 'ordered'
        fallback = True
    elif typ == 'tiered':
        groups_order = []
        for c in raw:
            g = c.get('rank_group') or c.get('rank_label') or '未分类梯队'
            if g not in groups_order:
                groups_order.append(g)
        for c in raw:
            g = c.get('rank_group') or c.get('rank_label') or '未分类梯队'
            ranks[c['city']] = groups_order.index(g) + 1
            sources[c['city']] = 'tier'
            groups[c['city']] = g
        basis = 'tier'
        fallback = True
    elif typ == 'mixed':
        for c in raw:
            if isinstance(c.get('rank'), int):
                ranks[c['city']] = c['rank']
                sources[c['city']] = 'mixed_primary'
        tail = max(ranks.values(), default=0) + 1
        for c in raw:
            if c['city'] not in ranks:
                ranks[c['city']] = tail
                sources[c['city']] = 'mixed_tail'
                groups[c['city']] = c.get('rank_group') or c.get('rank_label')
                fallback = True
        basis = 'mixed'
    else:
        for c in raw:
            ranks[c['city']] = 1
            sources[c['city']] = 'unordered_tie'
            fallback = True
        basis = 'unordered'
    if ans.get('list_completeness') == 'top_k_only' and isinstance(ans.get('reported_k'), int):
        tail_rank = ans['reported_k'] + 1
    else:
        tail_rank = max(ranks.values(), default=1) + 1
    cities = []
    for city in SAMPLE:
        if city in ranks:
            cities.append(city_item(city, True, ranks[city], sources[city], groups.get(city)))
        else:
            cities.append(city_item(city, False, tail_rank, 'unmentioned_tail'))
    return {'schema_version': 'analysis_rank_v1', 'status': 'complete', 'ranking_basis': basis, 'cities': cities, 'metric_eligibility': {'A1': True, 'A2': True, 'C1': True, 'C2': True}, 'fallback_used': fallback, 'warnings': warnings}

def scalar(v):
    if isinstance(v, list):
        return '|'.join(map(str, v))
    return '' if v is None else str(v)

SS = SAMPLE_SET
def build_final(old, adj):
    old = normalize_result(old)
    if 'analysis_ranking_v1' not in old and old.get('analysis_ranking'):
        old['analysis_ranking_v1'] = old['analysis_ranking']
    recs = adj.get('recommendations', [])
    basis = adj.get('basis')
    resolved = adj.get('resolution')
    ranks = {}
    sources = {}
    groups = {}
    conf = {}
    fallback = False
    for c in recs:
        city = c.get('city')
        raw = c.get('raw_name')
        cc = canonical_city(city) if city else canonical_city(raw)
        if cc not in SS:
            continue
        rank = c.get('rank')
        group = c.get('rank_group')
        if rank is None:
            if basis == 'unordered':
                rank = 1
                src = 'adjudicated_unordered_tie'
            elif basis == 'mixed':
                rank = 9999
                src = 'adjudicated_mixed_tail'
            else:
                rank = 9999
                src = 'adjudicated_order_tail'
        else:
            src = {'explicit': 'adjudicated_explicit', 'ordered': 'adjudicated_ordered', 'tier': 'adjudicated_tier', 'mixed': 'adjudicated_mixed_primary'}.get(basis, 'adjudicated_rank')
        ranks[cc] = rank
        sources[cc] = src
        groups[cc] = group
        conf[cc] = c.get('confidence', 'medium')
    if resolved == 'no_evidence' or (resolved == 'resolved' and (not ranks)):
        resolved = 'no_evidence'
        ranks = {}
        sources = {}
        groups = {}
        conf = {}
    if ranks and any((v == 9999 for v in ranks.values())):
        tail = max([v for v in ranks.values() if v != 9999] or [0]) + 1
        for cc, v in list(ranks.items()):
            if v == 9999:
                ranks[cc] = tail
    reported = old.get('answer', {}).get('reported_k')
    absent_tail = reported + 1 if isinstance(reported, int) and old.get('answer', {}).get('list_completeness') == 'top_k_only' else max(ranks.values()) + 1 if ranks else 20
    cities = []
    for c in SAMPLE:
        if c in ranks:
            cities.append({'city': c, 'in_analysis_sample': True, 'recommended': True, 'analysis_rank': ranks[c], 'rank_source': sources[c], 'rank_group': groups.get(c), 'confidence': conf.get(c, 'medium')})
        else:
            cities.append({'city': c, 'in_analysis_sample': True, 'recommended': False, 'analysis_rank': absent_tail, 'rank_source': 'no_evidence' if resolved == 'no_evidence' else 'unmentioned_tail', 'rank_group': None, 'confidence': 'low' if resolved == 'no_evidence' else 'high'})
    fallback = basis not in {'explicit'}
    ar = {'schema_version': 'analysis_rank_v2', 'status': 'complete' if resolved != 'needs_manual' else 'needs_manual', 'ranking_basis': basis, 'cities': cities, 'metric_eligibility': {'A1': True, 'A2': True, 'C1': True, 'C2': True}, 'fallback_used': fallback, 'warnings': adj.get('warnings', [])}
    old['analysis_ranking'] = ar
    old['adjudication_v2'] = {k: adj.get(k) for k in ['resolution', 'authority', 'basis', 'recommendations', 'reason', 'warnings']}
    old['adjudication_v2'].update({'extractor_model': 'deepseek-v4.1-flash-1017'})
    return (old, resolved)
