"""第六章的链接匹配规则。输出供本地映射，不发布完整网址。"""
import re
from urllib.parse import urlsplit,parse_qsl,urlencode

def urls(q):
 g=set()
 for v in re.findall(r'https?://[^\s\[\]\(\)<>"，。]+',q or ''):
  u=urlsplit(v.strip().rstrip('.;；,'));h=(u.hostname or '').lower().removeprefix('www.')
  if u.port:h+=':'+str(u.port)
  b=urlencode([(k,v) for k,v in parse_qsl(u.query,keep_blank_values=True) if not k.lower().startswith('utm_')])
  if not h or (u.path in ('','/') and not b):continue
  g.add(h+u.path+('?'+b if b else ''))
 return g
