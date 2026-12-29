"""Exact source-number protection and Chinese quantity equivalence checks."""
from decimal import Decimal
import re
import hashlib

NUMBER = re.compile(r'\d[\d,]*(?:\.\d+)?')
SCALE = re.compile(r'(\d[\d,]*(?:\.\d+)?)[ \t]*(万亿|千亿|亿|万)(?=[元美欧英日澳港人平公立吨亩辆个户套件名所家床台册项位公里千余多\s，。；、：,.!?;:)\]）]|$)')
FACTORS = {'万': Decimal(10000), '亿': Decimal(100000000), '万亿': Decimal(1000000000000), '千亿': Decimal(100000000000)}
EN_FACTORS = [('hundred million', Decimal(100000000)), ('ten thousand', Decimal(10000)),
              ('trillion', Decimal(1000000000000)), ('billion', Decimal(1000000000)),
              ('million', Decimal(1000000)), ('thousand', Decimal(1000)), ('bn', Decimal(1000000000))]
ENTITIES = {
    '俄罗斯': r'\b(russia|russian)\b', '美国': r'\b(american|united[ -]?states|usa)\b|\bU\.?S\.?\b',
    '英国': r'\b(british|britain|united[ -]?kingdom|uk)\b|\bU\.?K\.?\b',
    '德国': r'\b(germany|german)\b', '法国': r'\b(france|french)\b', '日本': r'\b(japan|japanese)\b',
    '马来西亚': r'\b(malaysia|malaysian)\b', '印度': r'\b(india|indian)\b', '巴西': r'\b(brazil|brazilian)\b',
    '南非': r'\bsouth[ -]?africa[n]?\b', '尼日利亚': r'\b(nigeria|nigerian)\b',
    '北京': r'\b(beijing|peking)\b', '上海': r'\bshanghai\b', '天津': r'\b(tianjin|tientsin)\b',
    '重庆': r'\b(chongqing|chungking)\b', '广州': r'\b(guangzhou|canton)\b', '武汉': r'\bwuhan\b',
    '成都': r'\bchengdu\b', '西安': r"\bxi['’‘` -]?an\b", '南京': r'\b(nanjing|nanking)\b',
    '杭州': r'\bhangzhou\b', '济南': r'\b(jinan|tsinan)\b', '沈阳': r'\bshenyang\b',
    '长春': r'\bchangchun\b', '哈尔滨': r'\bharbin\b', '深圳': r'\bshenzhen\b',
    '大连': r'\bdalian\b', '青岛': r'\b(qingdao|tsingtao)\b', '宁波': r'\bningbo\b', '厦门': r'\b(xiamen|amoy)\b',
}


def entity_errors(source, english):
    # A substring in prose is NOT an entity mention: 猎德|国际 and 以上|海外
    # otherwise look like 德国 and 上海. Only enforce standalone source terms.
    standalone = source.strip(' \t\r\n.,。！？!?;；:：()（）[]【】\"\'“”‘’')
    if standalone not in ENTITIES and standalone not in ['印度尼西亚','白俄罗斯','巴西利亚','西安大略']:
        return []
    source = standalone
    exceptions = {'俄罗斯': r'(?<!白)俄罗斯', '印度': r'印度(?!尼西亚)',
                  '巴西': r'巴西(?!利亚)', '西安': r'西安(?!大略)', '南非': r'(?<!西)南非'}
    aliases = dict(ENTITIES)
    aliases.update({
        '俄罗斯': r'\b(russia|russians?)\b', '美国': r'\b(americans?|united[ -]?states|usa)\b|\bU\.?S\.?\b',
        '德国': r'\b(germany|germans?)\b', '法国': r'\b(france|french(?:man|men|woman|women)?)\b',
        '印度': r'\b(india|indians?)\b', '巴西': r'\b(brazil|brazilians?)\b',
        '马来西亚': r'\b(malaysia|malaysians?)\b', '尼日利亚': r'\b(nigeria|nigerians?)\b',
        '南非': r'\bsouth[ -]?africa(?:ns?)?\b',
        '印度尼西亚': r'\b(indonesia|indonesians?)\b', '白俄罗斯': r'\b(belarus|belarusians?)\b',
        '巴西利亚': r'\b(brasilia|brasília|brazilia)\b',
        '西安大略': r'western[ -]?ontario|western university',
    })
    city_names = ['北京','上海','天津','重庆','广州','武汉','成都','南京','杭州','济南','沈阳','长春','哈尔滨','深圳','大连','青岛','宁波','厦门']
    for city in city_names:
        aliases[city] = aliases[city].replace(r'\b','')  # valid demonyms and attached institution names
    errors = []
    for name, pattern in aliases.items():
        if re.search(exceptions.get(name, re.escape(name)), source) and not re.search(pattern, english, re.I):
            errors.append(name)
    return errors


def value(s):
    return Decimal(s.replace(',', ''))


def printed(v):
    return format(v, ',f').rstrip('0').rstrip('.') if v % 1 else format(v.quantize(Decimal(1)), ',f')


def quantities(source):
    return [value(m.group(1)) * FACTORS[m.group(2)] for m in SCALE.finditer(source)]


def compatible(source, english):
    if entity_errors(source, english):
        return False
    expected = quantities(source)
    if not expected:
        return True
    candidates = []
    for m in NUMBER.finditer(english):
        try:
            base = value(m.group())
        except Exception:
            continue
        choices = {base}
        tail = english[m.end():m.end()+40].lower().lstrip(' -')
        for name, factor in EN_FACTORS:
            if tail.startswith(name):
                choices.add(base * factor)
        if tail.startswith('hectare'):
            choices.add(base * 10000)
        candidates.append(choices)
    used = set()
    for target in expected:
        matched = next((i for i, c in enumerate(candidates) if i not in used and target in c), None)
        if matched is None:
            return False
        used.add(matched)
    return True


def protect(source):
    scaled = {m.start(): m for m in SCALE.finditer(source)}
    spans, cursor = [], 0
    for m in NUMBER.finditer(source):
        if m.start() < cursor:
            continue
        q = scaled.get(m.start())
        if q:
            end, replacement = q.end(), printed(value(q.group(1)) * FACTORS[q.group(2)])
        else:
            end, replacement = m.end(), m.group()
        spans.append((m.start(), end, replacement)); cursor = end
    prefix = '__B4N' + hashlib.sha256(source.encode()).hexdigest()[:7] + '_'
    tokens, pieces, cursor = {}, [], 0
    for i, (start, end, replacement) in enumerate(spans):
        marker = prefix + str(i) + '__'
        pieces += [source[cursor:start], marker]
        tokens[marker] = replacement
        cursor = end
    pieces.append(source[cursor:])
    return ''.join(pieces), tokens


def restore(text, tokens):
    for marker, number in tokens.items():
        if text.count(marker) != 1:
            raise ValueError('A protected source number was omitted or duplicated')
        text = text.replace(marker, number)
    return text


def normalized_source(source):
    prepared, tokens = protect(source)
    return restore(prepared, tokens)
