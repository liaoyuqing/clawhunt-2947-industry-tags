# 行业分类标签字典（对齐国民经济行业分类）

面向会员空间平台的行业标签字典初稿：把 GB/T 4754-2017 国民经济行业分类从门类裁剪到中类，
得到 110 个可直接用于会员企业画像、招商线索与资源对接的标签。每个标签带内部编码、层级、
上级编码、国标代码、一句话判定口径和两个虚构企业示例，另附无法归类时的处理规则。

本仓库是独立数据工程，不依赖平台其他工单；不需要数据库、外部账号或网络服务。

## 目录

```text
data/industry_tags.json      标签字典主数据（110 条，UTF-8，可被任何 JSON 解析器读取）
data/industry_tags.xlsx      同一份数据的表格版（标签字典 / 无法归类规则 / 数据说明 三个工作表）
tools/build_dictionary.py    由源表生成 JSON（编码、层级、上级关系在此统一推导）
scripts/validate_tags.py     校验脚本：数量、层级、国标代码、父引用、字段完整性
scripts/export_xlsx.py       由 JSON 导出 xlsx
tests/test_dictionary.py     20 条 pytest 用例，含 4 条故意弄坏数据的反向对照
docs/judgement-rules.md      判定口径说明与无法归类处理规则
docs/checks/                 真实运行日志（构建、校验、测试、干净环境复跑、AC 证据）
```

## 环境

- Python 3.11 及以上（实测 3.11.9）
- 依赖：pytest 8.x（测试）、openpyxl 3.1.x（仅导出 xlsx）；两者见 requirements.txt
- 无数据库、无网络、无密钥；数据文件随仓库提供，克隆后可离线复跑

```bash
python -m pip install -r requirements.txt
```

## 运行与测试

```bash
# 1. 由源表重建 JSON（覆盖 data/industry_tags.json）
python tools/build_dictionary.py

# 2. 校验字典（23 项检查，全部通过时退出码 0）
python scripts/validate_tags.py

# 3. 导出 xlsx
python scripts/export_xlsx.py

# 4. 跑测试
python -m pytest -v --no-header
```

预期输出：

```text
tags=110
level 1: 12
level 2: 58
level 3: 40
wrote data/industry_tags.json

checks=23 passed=23 failed=0
RESULT: PASS

20 passed
```

## 数据口径

- 层级：1 = 门类（GB/T 4754-2017 用字母表示），2 = 大类（两位数字），3 = 中类（三位数字）。
  最深三级，符合验收标准里层级不超过 3 级的要求。
- 内部编码：门类 T01 起顺序编号；大类、中类在上级编码后追加两位序号，如 T0101、T010102。
  编码前缀即父级编码，父引用与层级关系可机械校验。
- 国标代码：门类写字母（如 C），大类写两位数字（如 39），中类写三位数字（如 391）。
  大类必须落在所属门类的号段内，中类必须以所属大类代码开头，这两条由校验脚本强制。
- 判定口径：每条一句话，以句号结尾，写清归入该标签的业务特征，不写广告语。
- 示例企业：每标签两个，均为虚构名称并统一标注（虚构），不对应任何真实企业。
- 重点方向：科技 18、先进制造 20、企业服务 14、文化创意 11、医疗健康 10、消费 20、金融服务 8，
  其余 9 条归入其他方向；每个重点方向不少于 6 条。

## 验收对照

| 验收标准 | 落地方式 | 证据 |
| --- | --- | --- |
| 标签数量 80 到 120，层级不超过 3 级 | 110 条，门类 12 / 大类 58 / 中类 40 | docs/checks/validate.log、docs/checks/ac-evidence.log |
| 每个标签写明对应国标代码 | 110 条全部有 gb_code，按层级校验格式与号段 | docs/checks/ac-evidence.log 的 AC2 段 |
| JSON 可被解析，上级编码都存在 | 解析通过；98 条父引用全部命中；所有路径可回溯到门类 | docs/checks/pytest.log、docs/checks/validate.log |

## 对接点

本单不依赖其他工单，也不提供 HTTP 接口。字典以 JSON 文件形式交付，后续系统按下列约定接入：

- 会员企业画像：按 tag.code 关联，不要按标签名称做外键；名称可能因运营文案微调。
- 多标签：一家企业允许挂多个标签，但必须有一个主标签；主标签取值规则见 docs/judgement-rules.md。
- 未归类：无法归类时写入未归类状态并进入人工复核队列，不占用字典内的任何编码。
- 版本：JSON 顶层的 version 字段随字典内容变化递增，导入方按该字段判断是否需要重刷。

## 已知限制

- 只裁剪到中类，不覆盖小类；需要更细粒度时应另开工单扩展第四级，本字典不预留空节点。
- 门类数量按会员企业集中度裁剪为 12 个，农林牧渔、采矿、公共管理等领域未纳入。
- 国标代码依据 GB/T 4754-2017 人工录入，未随国家标准修订自动更新；修订后需重新对表。
- 判定口径是一句话规则，不能替代尽调；边界企业仍需人工复核。
