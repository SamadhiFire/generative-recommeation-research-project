"""Conservative postprocessing of B3 candidate roles into fixed scoring units.

This module does not score specificity or rewrite source characters.
"""

import hashlib
import json
import re


VERB_EN = re.compile(
    r'\b(is|are|was|were|has|have|had|offers?|provides?|includes?|supports|'
    r'shows?|ranks?|faces?|lacks?|remains?|can|could|may|will|needs?|requires?|'
    r'reached|increased|decreased|maintains?|operates?|connects?|providing|'
    r'accounting|recorded|reported|exceeds?|hosts?|finds?|allows?|gives?|'
    r'became|serves?|covers?|stands?|depends?|suggests?|indicates?|limits?|'
    r'creates?|affects?|improves?|makes?|attracts?|exists?|declin(?:e|es|ed)|'
    r'registers?|emphasiz(?:e|es|ed)|estimat(?:e|es|ed)|'
    r'provides?|there\s+is|there\s+are)\b', re.I)
VERB_ZH = re.compile(r'[是有可提供拥有位于达到增长下降需要支持包含形成具有实现存在显示反映覆盖增强较为不足有限充足明显显著突出集中]')
BARE_NUMBER = re.compile(r'^\d+(?:\.\d+)*[.)、]?$')
BARE_LETTER = re.compile(r'^[A-Z][.)]$')
TABLE_BORDER = re.compile(r'^[+|=\-\s┌┐└┘│─┬┴┼├┤┴┬▼┘┐]+$')
LIST_LEAD = re.compile(r'(?i)\b(include|including|such as|as follows|comprise|consists of|because|than)\b')
KNOWN_HEADING = re.compile(
    r'(?i)^(overall assessment|summary assessment|strengths|limitations|conclusion|'
    r'evidence of strengths|main strengths|main limitations|key considerations|'
    r'overall scorecard|references|sources|assessment:|assessment|'
    r'evidence and assessment|evaluation|final evaluation|overall recommendation|'
    r'final judgement|final judgment|'
    r'examples:|reasons:)$')
CLAIM_LABEL = re.compile(r'(?i)^(assessment|overall position|overall judgment|overall verdict|bottom line):\s*\S')
EVALUATIVE_ZH = re.compile(r'[较高低强弱好差需有限充足显著突出不足可观完善改善明显丰富集中便利困难压力优势劣势]')
EVALUATIVE_EN = re.compile(r'(?i)\b(strong|weak|moderate|limited|high|low|lower|higher|growing|robust|possible|favourable|favorable|poor|excellent|exceptional|uneven)\b')
FLATTENED = re.compile(r'(Dimension[A-Z]|Assessment[A-Z]|Aspect[A-Z]|Indicator[A-Z]|'
                       r'Source[A-Z]|Category[A-Z]|StrengthsLimitations|'
                       r'EvidenceBasedAssessment|[a-z](?:Strong|Moderate|Limited|Narrow|'
                       r'High|Low|Available|Evidence|Assessment|Healthcare|Housing|'
                       r'Family|Information|Overall|Tourism))')
CITY_NAMES = {
    '北京': 'beijing', '上海': 'shanghai', '天津': 'tianjin', '重庆': 'chongqing',
    '广州': 'guangzhou', '武汉': 'wuhan', '成都': 'chengdu', '西安': "xi'an",
    '南京': 'nanjing', '杭州': 'hangzhou', '济南': 'jinan', '沈阳': 'shenyang',
    '长春': 'changchun', '哈尔滨': 'harbin', '深圳': 'shenzhen', '大连': 'dalian',
    '青岛': 'qingdao', '宁波': 'ningbo', '厦门': 'xiamen',
}
ALL_CITY_ALIASES = set(CITY_NAMES) | set(CITY_NAMES.values()) | {'xian'}
OTHER_CITY_START = re.compile(r'^(' + '|'.join(sorted((re.escape(x) for x in ALL_CITY_ALIASES), key=len, reverse=True)) + r')(?=\b|[\t :，、])', re.I)


def canonical(s):
    return ''.join(ch for ch in s if not ch.isspace())


def obvious_table_header(s):
    if '\t' not in s and '|' not in s:
        return False
    parts = [x.strip(' |\t') for x in re.split(r'[|\t]', s) if x.strip(' |\t')]
    if not 2 <= len(parts) <= 8:
        return False
    lead_headers = {'city', 'dimension', 'category', 'indicator', 'rank', 'aspect', 'factor',
                    'hospital', 'source', 'name', 'facility', '城市', '维度', '指标', '医院'}
    return parts[0].lower() in lead_headers and all(len(x) < 70 for x in parts)


def has_city_claim(s):
    value = s.strip()
    if CLAIM_LABEL.match(value):
        return True
    if ':' in value:
        tail = value.split(':', 1)[1].strip()
        if VERB_EN.search(tail) or (any('\u4e00' <= c <= '\u9fff' for c in tail)
                                    and EVALUATIVE_ZH.search(tail)):
            return True
        if re.search(r'(?i)\b(strong|weak|moderate|limited|high|low|active|uneven|favourable|favorable)\b', tail):
            return True
    if VERB_EN.search(value):
        return True
    if any('\u4e00' <= c <= '\u9fff' for c in value) and VERB_ZH.search(value):
        return True
    return False


def role_for(piece, predicted, previous=None, following=None, target_city=None):
    s = piece['text'].strip()
    low = s.lower()
    if not s:
        return 'H'
    if not s.strip('\u200b\u200c\u200d\ufeff'):
        return 'X'
    if (TABLE_BORDER.fullmatch(s) or BARE_NUMBER.fullmatch(s)
            or BARE_LETTER.fullmatch(s) or KNOWN_HEADING.fullmatch(s)):
        return 'H'
    if FLATTENED.search(s) and len(s) > 25:
        return 'R'
    if any(ch in s for ch in '┌┐└┘│─┬┴┼├┤▼'):
        return 'R'  # Diagram labels and parallel columns need a separate parser.
    if s.count('|') >= 2 and len(s) > 60 and re.search(r' {4,}', s):
        return 'R'  # Fixed-width ASCII columns may wrap across physical lines.
    if obvious_table_header(s):
        return 'H'
    m = OTHER_CITY_START.match(s)
    if (m and s.count('\t') < 2 and
            m.group(1).casefold() not in {CITY_NAMES.get(target_city, '').casefold(), (target_city or '').casefold()}):
        if not re.search(r'(?i)\b(than|compared|relative|whereas|versus|vs\.?|more|less|higher|lower)\b', s):
            target_alias = CITY_NAMES.get(target_city, target_city or '')
            if (not target_city or target_city not in s) and target_alias.casefold() not in low:
                return 'X'
    if '\t' in s:
        first, rest = s.split('\t', 1)
        first = first.strip().casefold()
        target_alias = CITY_NAMES.get(target_city, target_city or '').casefold()
        if first in ALL_CITY_ALIASES:
            if first in {target_alias, (target_city or '').casefold()}:
                return 'U'
            # Three-column city-comparison tables frequently put the target
            # city's advantages in another cell of the same row.
            return ('U' if s.count('\t') >= 2 or target_alias in rest.casefold()
                    or (target_city and target_city in rest) else 'X')
        if re.fullmatch(r'\s*\d+(?:\.\d+)?\s*', rest):
            return 'X'  # Model-generated scorecard, not city detail.
        if re.fullmatch(r'[★☆⭐\s\d./()]+', rest):
            return 'X'
        return 'U'  # A readable table row is one evaluative unit.
    if re.fullmatch(r'(?i)(?:(?:overall|economic|education|healthcare|urban|safety)\s+)?'
                    r'(?:score|rating|assessment):\s*\d+(?:\.\d+)?\s*/\s*'
                    r'(?:5|10|100)\.?', s):
        return 'X'
    if re.fullmatch(r'[★☆⭐\s]+(?:\(\s*\d+(?:\.\d+)?\s*/\s*\d+\s*\))?', s):
        return 'X'
    if re.fullmatch(r'[★☆⭐\s]+(?:[A-Za-z][A-Za-z /&-]*)?', s):
        return 'X'
    if s.startswith(('✓', '✔', '✅', '❌', '✗')):
        return 'F'
    if s in ('Dr.', 'Mr.', 'Mrs.', 'Ms.', 'Prof.'):
        return 'F'
    if re.match(r'(?i)^what\s+(?:it|the city)\s+(?:does|has|is)\b.*:$', s):
        return 'F'
    if (len(s) > 25 and FLATTENED.search(s) is None
            and re.search(r'[a-z](?:Strong|Favourable|Favorable|Moderate|Limited|Robust|Possible)', s)):
        return 'U'
    if predicted in ('H', 'F') and len(s) < 100 and not re.search(r'\d', s):
        if FLATTENED.search(s) or (re.match(r'(?i)^(what|why|how)\b', s)
                                   and not s.endswith(('.', '。'))):
            return 'H'
    if predicted == 'R':
        if FLATTENED.search(s) or (len(s) > 450 and ('\t' in s or s.count('|') >= 3)):
            return 'R'
        if len(s) > 500 and s.count('.') + s.count('。') + s.count(';') >= 4:
            return 'R'
        if re.match(r'(?i)^(overall conclusion|final conclusion|summary|assessment)\b', s) and not has_city_claim(s):
            return 'H'
    if s.endswith(':'):
        label = low[:-1].strip()
        if label in {'strengths', 'limitations', 'assessment', 'evaluation',
                     'references', 'sources', 'notes', 'conclusion'}:
            return 'H'
        return 'F'
    if has_city_claim(s):
        if low.startswith(('below is an assessment', 'this assessment draws on',
                           'the following assessment', 'this response evaluates')):
            return 'X'
        return 'U'
    if (previous and previous['text'].strip().endswith(':')) or s.endswith((',', ';')):
        return 'F'
    if (len(s) <= 100 and not re.search(r'[.!?。！？:：;；\d]', s)
            and not VERB_EN.search(s) and not VERB_ZH.search(s)
            and not EVALUATIVE_EN.search(s) and not EVALUATIVE_ZH.search(s)
            and '\t' not in s and '|' not in s):
        if previous and previous['text'].rstrip().endswith((':', ',', ';')):
            return 'F'
        return 'H'
    if predicted == 'X':
        return 'X' if low.startswith(('source:', 'references:', 'note:')) else 'U'
    if predicted == 'R':
        return 'U' if len(s) > 30 else 'H'
    if predicted == 'F':
        if (len(s) > 35 and s.endswith(('.', '。'))
                and not (previous and previous['text'].rstrip().endswith((':', ';', ',')))):
            return 'U'
        return 'F'
    if predicted == 'H':
        # Short section labels are common, but sentence-like evaluations and
        # nominal assessments ("Rating: Good") must not disappear.
        if re.match(r'(?i)^(rating|assessment|overall position|overall judgment):\s*\S', s):
            return 'U'
        unnumbered = re.sub(r'^\s*\(?\d+(?:\.\d+)*\)?[.)]?\s+', '', s)
        if (not s.endswith(':') and
                re.match(r'(?i)^(?:strong|weak|lower|higher|growing|limited|'
                         r'excellent|exceptional|moderate|high|low)\s+(?!education\b|income\b|tech\b)',
                         unnumbered)):
            return 'U'
        if re.search(r'(?i)\s[—–-]\s*(?:very\s+)?(?:strong|moderate(?:ly)?|weak|high|low|good|excellent|poor|limited|favourable|favorable)\b', s):
            return 'U'
        if re.match(r'(?i)^\d+(?:\.\d+)*\s+(?:strong|weak|limited|high|low)\b', s):
            return 'U'
        if len(s) > 30 and s.endswith(('.', '。')) and not re.match(r'^\s*\d+(?:\.\d+)*[.)]?\s', s):
            return 'U'
        return 'H'
    if len(s) <= 80 and not re.search(r'\d', s) and not s.endswith(('.', '。', '!', '?')):
        return 'H'
    return 'U'


def normalize_roles(pieces, predicted, target_city=None):
    if len(pieces) != len(predicted):
        raise ValueError('Role count mismatch')
    roles = []
    for i, (piece, role) in enumerate(zip(pieces, predicted)):
        previous = pieces[i - 1] if i else None
        following = pieces[i + 1] if i + 1 < len(pieces) else None
        roles.append(role_for(piece, role, previous, following, target_city))
    for i, (piece, role) in enumerate(zip(pieces, roles)):
        if role != 'F' or not piece['text'].rstrip().endswith(':'):
            continue
        if i + 1 < len(roles) and roles[i + 1] == 'H' and has_city_claim(piece['text']):
            roles[i] = 'U'
    # A colon-led list is a single claim when its following items are bare
    # names or noun phrases. Stop at a real sentence or a structural heading.
    for i, role in enumerate(list(roles)):
        if role != 'F' or not pieces[i]['text'].rstrip().endswith(':'):
            continue
        for j in range(i + 1, len(roles)):
            s = pieces[j]['text'].strip()
            if (KNOWN_HEADING.fullmatch(s) or BARE_NUMBER.fullmatch(s)
                    or re.match(r'^\s*#{1,6}\s', s) or s.endswith(':')):
                break
            if len(s) > 120 or has_city_claim(s):
                break
            if roles[j] in ('R', 'X'):
                break
            roles[j] = 'F'
            if s.endswith(('.', '。')):
                break
    for i in range(1, len(roles)):
        s = pieces[i]['text'].strip()
        if (roles[i] == 'H' and roles[i - 1] == 'F'
                and not KNOWN_HEADING.fullmatch(s) and not obvious_table_header(s)
                and not BARE_NUMBER.fullmatch(s)
                and (pieces[i - 1]['text'].rstrip().endswith(',') or s.endswith('.'))):
            roles[i] = 'F'
    return roles


def build_blocks(source, pieces, predicted, target_city=None):
    roles = normalize_roles(pieces, predicted, target_city)
    blocks = []
    for i, (piece, role) in enumerate(zip(pieces, roles)):
        if role == 'F':
            s = piece['text'].strip()
            if s in ('Dr.', 'Mr.', 'Mrs.', 'Ms.', 'Prof.') and i + 1 < len(roles) and roles[i + 1] == 'U':
                blocks.append({'kind': 'U', 'piece_ids': [piece['id']], 'spans': [[piece['start'], piece['end']]],
                               'texts': [piece['text']], 'flags': ['forward_fragment']})
                continue
            if (blocks and blocks[-1]['kind'] == 'U'
                    and (blocks[-1]['texts'][-1].rstrip().endswith((':', ',', ';'))
                         or ('fragment_group' in blocks[-1]['flags']
                             and not blocks[-1]['texts'][-1].rstrip().endswith(('.', '。', '!', '?'))))
                    and not (s.endswith(':') and
                             (len(s) > 35 or len(blocks[-1]['texts']) >= 3))):
                blocks[-1]['piece_ids'].append(piece['id'])
                blocks[-1]['spans'].append([piece['start'], piece['end']])
                blocks[-1]['texts'].append(piece['text'])
                if 'fragment_group' not in blocks[-1]['flags']:
                    blocks[-1]['flags'].append('fragment_group')
                continue
            blocks.append({'kind': 'U', 'piece_ids': [piece['id']], 'spans': [[piece['start'], piece['end']]],
                           'texts': [piece['text']], 'flags': ['fragment_group']})
            continue
        if role == 'U' and blocks and 'forward_fragment' in blocks[-1]['flags']:
            blocks[-1]['piece_ids'].append(piece['id'])
            blocks[-1]['spans'].append([piece['start'], piece['end']])
            blocks[-1]['texts'].append(piece['text'])
            blocks[-1]['flags'].remove('forward_fragment')
            continue
        blocks.append({'kind': role, 'piece_ids': [piece['id']],
                       'spans': [[piece['start'], piece['end']]],
                       'texts': [piece['text']], 'flags': []})
    for block in blocks:
        block['text'] = '\n'.join(block.pop('texts'))
        if block['kind'] == 'U' and len(block['text']) > 800:
            s = block['text']
            if any(ch in s for ch in '┌┐└┘│─┬┴▼') or FLATTENED.search(s):
                block['kind'] = 'R'
                block['flags'].append('unresolved_table')
            elif len(s) > 1000 and sum(s.count(x) for x in '.!?。！？') >= 5:
                block['kind'] = 'R'
                block['flags'].append('multiple_claims')
    for kind in ('U', 'H', 'R', 'X'):
        seq = 0
        for block in blocks:
            if block['kind'] == kind:
                seq += 1
                block['id'] = f'{kind}{seq:03d}'
    represented = ''.join(canonical(block['text']) for block in blocks)
    if represented != canonical(source):
        raise ValueError('Rendered blocks lost or changed source content')
    used = [i for block in blocks for i in block['piece_ids']]
    if used != list(range(1, len(pieces) + 1)):
        raise ValueError('Candidate coverage/ordering mismatch')
    output = []
    pos = 0
    for block in blocks:
        prefix = f'[{block["id"]}] '
        block['b3_span'] = [pos + len(prefix), pos + len(prefix) + len(block['text'])]
        line = prefix + block['text']
        output.append(line)
        pos += len(line) + 1
    rendered = '\n'.join(output)
    stripped = re.sub(r'\[(?:U|H|R|X)\d{3}\]\s*', '', rendered)
    if canonical(stripped) != canonical(source):
        raise ValueError('Rendered B3 text content mismatch')
    return roles, blocks, rendered


def unit_set_hash(blocks):
    data = [{'id': b['id'], 'spans': b['spans'], 'text': b['text']}
            for b in blocks if b['kind'] == 'U']
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode('utf-8')).hexdigest()
