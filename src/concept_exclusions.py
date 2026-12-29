"""仅检查原文和词项。不得传入分数、城名分组、评审意见。"""
import re
def norm(s):
 return ' '.join(re.findall(r'[a-z]+|[\u4e00-\u9fff]+',s.lower().replace('&',' and ')))
headers=re.compile(r'(?:availability (?:and )?range of )?(?:training cent(?:res|ers) and (?:courses for young people|youth courses)|youth training (?:cent(?:res|ers) and courses|and extracurricular resources))|redevelopment of (?:underused|underutilized)(?: (?:or|and) declining)? (?:urban )?areas|youth unemployment rate and employment(?: related)? support|spatial distribution and accessibility of hospitals')
guards={
 'HEA-3-09':('普通预约不能证明线上预约',r'online|internet|digital|mobile|app\b|wechat|web|platform|线上|在线|网络|手机|平台|微信|互联网'),
 'SOC-1-09':('技能差别不能证明培训',r'train|course|vocational|apprentice|reskill|upskill|skill.{0,16}(?:development|program|initiative|class|education|workshop)|培训|实训|技校|职教|职业教育|技能提升|技能开发'),
 'SOC-3-10':('保险须有医疗语境',r'medic|health|hospital|treatment|医疗|医保|健康|看病|就医'),
 'CULT-1-11':('一般遗产不能证明传统民俗',r'folk|intangible|customs|ritual|traditional(?!\s+(?:and\s+)?modern\s+architecture)|民俗|民间|传统|非遗|习俗|庙会'),
 'CULT-3-09':('居民身份不能证明社区参与',r'participat|involve|engag|join|organi[sz]|volunteer|grassroot|neighbou?rhood|community[- ](?:led|based|event|group|festival|activit|initiative|program|association)|参与|组织|志愿|社区活动|居民活动|社区主办'),
 'SAFE-3-06':('消防号码不能证明联动',r'coordinat|joint|dispatch|link(?:ed|age)|integrat|interconnect|collaborat|cooperat|unified|relay|transfer|联动|协同|协调|联合|调度|转接|联通|联勤|一体化'),
 'SAFE-3-07':('急救号码不能证明联动',r'coordinat|joint|dispatch|link(?:ed|age)|integrat|interconnect|collaborat|cooperat|unified|relay|transfer|联动|协同|协调|联合|调度|转接|联通|联勤|一体化'),
 'SAFE-2-01':('夜巡或夜间服务不能直接证明末班',r'\blast\b|final train|end[s ]|clos(?:e|es|ing)|finish|cease|stop[s ]+running|until|midnight|\d{1,2}[:：]\d\d|\d\s*(?:am|pm)|末班|收车|停运|午夜|运营至'),
 'ENV-3-04':('冬季不能直接证明采暖季',r'heat(?:ing|ed)|coal[- ]burning for heat|采暖|供暖|取暖|供热|暖气'),
 'ECON-1-13':('就业流动须有跨城地域证据',r'inter[- ]?(?:city|urban|regional|provincial)|cross[- ]?(?:city|regional|provincial|municipal)|(?:across|between|other|neighbo[u]?ring|nearby|surrounding|from other) (?:[\w-]+ ){0,2}(?:cities|regions|provinces|municipalities)|city[- ]to[- ]city|跨城|跨市|跨区域|跨地区|异地|城际|跨省|周边城市|外地|城市间'),
 'EDU-3-01':('高级技能体系须有人员证据',r'(?:high(?:ly)?|advanced)[- ]skill(?:ed|s)?[- ](?:talent|person|professional|worker|labou?r|workforce|graduate|technician|engineer|individual|expert|staff|human|specialist|employee|people)|(?:worker|professional|technician|personnel|graduate|engineer)s? with (?:advanced|high)|高(?:级)?技能(?:人|劳|工|专|队伍|型人|者)|高级技师'),
}
guards.update({
 'CULT-1-08':('电影节名称不能证明放映',r'screen(?:ing|ed|s)|showing|film series|cinema (?:shows?|program|season)|film (?:shows?|showcase|season)|展映|放映|影展|上映|观影'),
 'ECON-2-03':('工作许可或一般居留不能证明签证',r'\bvisas?\b|签证'),
})
guards['CULT-3-09']=(guards['CULT-3-09'][0],guards['CULT-3-09'][1].replace('involve','involv')+r'|take[s]? part|took part|参加|加入')
guards['SAFE-2-01']=(guards['SAFE-2-01'][0],guards['SAFE-2-01'][1]+r'|after (?:the )?(?:metro|subway|rail) (?:operating|service) hours')
def reason(t,v):
 if headers.fullmatch(norm(v)):return '仅为题目或栏目名'
 def has(p):return re.search(p,v,re.I)
 if has(r'\bthis (?:assessment|report|analysis) (?:evaluates|examines|covers|assesses|looks at).{0,190}(?:dimensions|pillars|areas)\s*:') and not has(r'\b(?:has|offers|provides|hosts|lacks)\b'):return '仅介绍评估范围'
 if t in guards and not has(guards[t][1]):return guards[t][0]
 if t=='CULT-3-06' and has(r'(?:depend|rel[yie])[^.;]{0,45}university communities') and not has(r'student|campus|universit(?:ies|y) (?:organi|host|event|exchange)'):return '适应依靠高校社群不能证明高校交流活动'
 if t=='TOUR-1-05' and has(r'(?:coastal tourism|coastal city)') and has('accommodation|hotel') and not has('beach|seaside|shore|scenery|landscape|waterfront|coastline'):return '住宿价格背景不能证明滨海景观'
 if t=='TOUR-1-05' and has('travel outside the city|outside the city limits') and not has('within the city'):return '市外景观不能归属本市'
 if t=='HEA-1-02' and has('美国医生进行远程会诊') and not has('本院医生|本地医生|医护|人员|医生数量'):return '外院远程会诊不能证明本地医护容量'
 if t=='CULT-2-08' and has(r'(?:creative|art[s]?|historic|cultural|shopping) districts?') and not re.search(r'district|suburb|peripher|区县|各区|郊区',re.sub(r'(?:creative|art[s]?|historic|cultural|shopping) districts?','',v,flags=re.I),re.I):return '功能街区不能证明行政区分布'
 if t=='TOUR-1-04' and has(r'(?:access to wider|outside (?:the )?city|beyond the city).{0,60}(?:attractions|landscapes)') and not has(r'within (?:the )?city'):return '市外景观不能归属本市'
 if t=='SAFE-3-11' and has(r'police station') and not re.search(r'station|airport|tourist|transport hub|metro|subway|车站|机场|景区',re.sub('police stations?','',v,flags=re.I),re.I):return '警局不是交通站点'
 if t in ['SAFE-1-08','SAFE-1-04'] and has(r'national chinese data|not [\w-]+-only|multi-city study'):return '全国或多城研究不能直接归属本市'
 if t=='SAFE-1-04' and has('non-motor-vehicle') and not has('mix|sharing|shared|with cars'):return '非机动车管控不能证明混行'
 if t in ['INT-1-06','INT-1-10'] and has(r'(?:expo\b|conference|forum)') and not has(r'cargo volume|routes?|throughput|tonnes|teus|connects|port operations|shipping service|handling capacity|port handled|freight trains?'):return '会展名称不能证明国际运输能力'
 return ''
