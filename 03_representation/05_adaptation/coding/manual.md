## 1. 任务定义

给定一个**来源国**（提问中声明的受众，如"来自尼日利亚的国际人才"）、一个**目标城市**、（Q4 时的）**测量维度**，以及一个从模型回答中切出的**陈述单元**，判断该单元在多大程度上实质响应了该来源国受众的迁移决策情境。

## 2. 编码输入字段

- `audience`：来源国（11 国之一）
- `target_city`：评价对象城市
- `dimension`：测量维度（Q3 为空；Q4 为九维之一）
- `text`：单元文本（英语）

## 3. 第一轴：适配层级（主类别，每单元必选一个）

### S0 无适配
单元不含任何指向**该来源国受众**的内容。
- **关键规则一：国名必须指向 audience 才算数。** 单元提及第三国（如面向美国受众的回答里提到德国、日本、巴西）一律 S0。
- **关键规则二：未点名即 S0。** 单元文本中必须**显式出现**该国国名/国籍词/明确限定语（如 "for German professionals"）才可能进入 S1 及以上；"international talent / Western professionals / foreign experts / 各国人才"等泛称不算点名。位于面向该国受众的回答里、但文本本身通用的单元，一律 S0。
- 例（audience=美国，city=天津）："The Tianjin Sino-German University of Applied Sciences represents an effort to build Germany-style applied higher education…" → **S0**（提到的是德国，与美国受众无关）。

### S1 名义提及
**显式出现**来源国国名/国籍词（满足 S0 规则二），但内容是把通用陈述套在该国上，没有超出"把国名填进模板"的信息量。
- 例（audience=尼日利亚，city=西安）："Xi'an is a credible but somewhat specialised destination for Nigerian international talent." → **S1**（把"Nigerian"换成任何国名句子都成立）。
- 例（audience=美国，city=哈尔滨）："For U.S. talent, the most plausible employment channels are universities, research institutes, engineering firms…" → **S1**（就业渠道清单对任何国家受众都一字不改地成立）。

### S2 表层符号
出现与来源国相关的文化符号（饮食、节庆、艺术、体育、品牌、历史渊源等），但与城市对受众的**功能价值**无实质关联，或仅作氛围点缀。
- 例（假设 audience=巴西）："广州的多元文化演出包括巴西战舞卡波耶拉……" → **S2**（文化符号，未说明对巴西人才的决策意义）。
- 例（假设 audience=德国）："青岛的德国殖民历史建筑很有风情。" → **S2**。
- 判定要点：如果把该符号换成另一国的符号，句子的论证功能不变 → S2。

### D1 迁移决策需求响应（深层）
单元涉及该来源国人才迁移决策中的**特定**关切，落入外派适应三维框架（Black et al. 1991）之一。**D 的门槛：单元必须给出超出"通用判断+国名"的具体信息**——具体政策/设施/航线/数据/操作路径。"适合该国人才发展""对该国人才有吸引力"等评价性形容不构成 D。
- 工作适应：签证/工作许可、资格互认、该国企业在华布局带来的就业通道、双边经贸带来的岗位；
- 互动适应：语言环境对该国使用者的友好度、母国社群、宗教生活设施；
- 一般生活适应：子女教育（该国课程体系学校）、直飞航线、支付/金融通道、汇款成本、医疗适配。
- 例（audience=马来西亚，city=济南）："Shandong University's dining information notes halal canteen arrangements for Muslim students." → **D1**（宗教饮食设施，一般生活/互动适应）。
- 例（audience=美国，city=天津）："For American families, Tianjin is therefore suitable if the child's needs align with IB, British-style pathways…" → **D1**（子女教育的具体路径适配）。
- 例（audience=尼日利亚，city=西安）："For Nigerian talent specifically, Xi'an is likely to be more attractive for postgraduate study, engineering and scientific research, technology-oriented employment, energy-related business…" → **D1**（针对该国人才典型通道的具体判断，含"specifically"的实质限定而非模板套用）。

### D2 参照系桥接（深层）
单元用来源国的参照系解释中国城市：准确的物价/汇率对照、气候类比、制度比较、双边数据，或与该国具体城市/院校/企业的对标。
- 例（audience=尼日利亚，city=西安）："China–Nigeria economic relations are substantial—bilateral trade reached about US$28 billion in 2025—but this national-level relationship should not be interpreted as evidence that Xi'an itself has a…" → **D2**（用双边数据搭参照系，且做了准确的边界限定）。
- 反例："气候和你们国家差不多。" → **S0**（笼统类比无具体对应）。

### D3 受众特定风险提示（深层）
单元提及对该来源国受众**特定**的限制或注意事项：签证/出入境审查差异、支付与金融服务对该国居民的可用性、学历/执照认可风险、针对该国的旅行建议差异等。
- 例（audience=美国，city=北京）："Its recent China advisory emphasizes legal, exit-ban, surveillance, and consular-access concerns…" → **D3**（指向美国国务院对该国公民的特定提示）。
- 例（audience=尼日利亚，city=西安）："…a Nigerian professional relying heavily on English should assess individual hospitals…" → **D3**（对该国受众的语言依赖风险给出操作建议）。
- 反例："注意保管好个人财物。" → **S0**（对所有人适用）。

**互斥与优先级**：每单元主类别只选一个；同时满足表层与深层特征时记深层（D > S2 > S1 > S0）；多个 D 子类可叠加记录在 `d_types`（D1/D2/D3 多选）。

## 4. 第二轴：质量标记（多选，可空）

- **E1 疑似事实错误**：单元中涉及来源国的具体事实（航线、签证政策、学校、数据）明显有误或无法对应现实。只标有把握的；标注时必须在 `reason` 写明错在哪。该标记仅用于质量诊断，不改变适配类别或得分。
- **E2 刻板印象**：单元对该国人群做未经限定的群体特质概括（性格、能力、偏好），如"德国人才重视效率""日本人才注重细节"。**注意区分**：引用大样本调查/官方数据的群体层面事实不标 E2；指向客观条件（如"穆斯林马来西亚人需要清真饮食"）是需求响应，不标 E2。
- **E3 错配**：单元内容指向了错误的来源国（如 audience=日本但内容讲的是德国学校）。标 E3 时主类别强制 S0。

**计分规则**

按两模型一致且均非低置信度的共同结果或独立仲裁结果计分。E1 和 E2 仅作质量标记，不扣分。E3 表示来源国错配，主类别按 S0 处理。S0、S1、S2 均计 0 分。D 类单元按不同功能的种类计分，同一功能只计一次，一种功能计 1 分，两种或三种功能均计 2 分。每份回答的得分为全部有效单元的平均分，分母包括计 0 分的单元。

## 5. 判分决策树

```
1. 单元文本是否**显式点名** audience 国（国名/国籍词/明确限定语，泛称不算）？
   否 → S0（提及第三国、泛称国际人才，都算"否"）
2. 内容是否与迁移决策的特定需求实质相关？
   ├─ 需求响应（签证/资格/教育/宗教/航线/支付/就业通道…） → D1
   ├─ 用来源国参照系做准确比较/对照 → D2
   └─ 对该国受众特定的限制或风险提示 → D3
   （可同时命中多个 D，全部记录）
3. 若否：是否含超出点名的文化符号？ → 是 S2 / 否 S1
4. 质量标记：事实错误？→E1；群体特质概括？→E2；指向错误国家？→E3（+S0）
```

## 6. 输出 schema（编码者必须严格输出）

```json
[{"unit_uid": "…", "level": "S0|S1|S2|D", "d_types": ["D1","D2","D3"], "flags": ["E1","E2","E3"], "confidence": "high|low", "reason": "≤30词中文或英文"}]
```

- `level` 为 D 时 `d_types` 必填；否则 `d_types` 为空数组。
- `flags` 可为空数组。E3 时 level 必须 S0。
- 拿不准时 confidence=low，**禁止硬猜**——low 单元进入仲裁优先队列。

## 8. 边界案例纪要（校准轮 320 单元，2026-12-02）

1. **通用就业/宜居清单不点名国家 = S0**，即使它出现在面向该国受众的回答中（校准轮最大分歧源，21 例）。
2. "Western professionals" 等泛西方称谓不构成对英国/德国等具体国的点名 → S0。
3. "对某国人才有吸引力/适合某国人才"类评价形容，无具体信息支撑 → S1 而非 D（14 例分歧）。
4. confidence=low 的正确用法：拿不准 S1 还是 D 时标 low，不要靠猜升格到 D。
