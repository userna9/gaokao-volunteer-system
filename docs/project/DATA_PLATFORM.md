# 全国普通本科数据平台

本次升级针对数据审计、来源证据和真实官方数据补充，不代表全国商业产品已经完成。旧CSV与推荐算法保持可复现；新数据在独立证据库中管理，逐省发布前需满足验收条件。

用户界面现已统一为Vue：双击`start.bat`或`start_ui.bat`，打开`http://127.0.0.1:8000`。在“院校与招生数据”中查询本库；历史方案默认读取`data/legacy_gaokao.db`，保持与官方专业计划、专业录取分开解释。Streamlit入口已移除。

## 数据位置

- `data_external/platform.db`：本地SQLite数据证据库，含原始投档观察、官方院校/专业目录、官方分数段和高校公开计划。当前用于清洗与查询，正式多用户产品应将已验收的数据发布到MySQL等服务数据库。
- `data_external/official/`：官方原始附件、下载清单及SHA-256。
- `data_external/discovery/`：31省门户访问结果及候选公开链接；候选链接不代表已采集的数据。
- `reports/legacy_audit.md`：按实际CSV统计的原数据审计。
- `reports/national_coverage.md`：全国31省缺口与发布条件。
- `reports/official_import.json`：官方附件逐个解析结果与范围限制。
- `reports/reference_import.json`：原始记录保留、隔离与冲突统计。

## 运行

在项目根目录执行。下载命令需要网络；其他命令可以离线运行。

```powershell
python -m pip install -r requirements-data.txt
python -m data_platform audit --project .
python -m data_platform import-reference --project .
python -m data_platform fetch-official
python -m data_platform import-official
python tools/collect_whu.py
python -m data_platform import-round2
python -m data_platform discover
python -m data_platform status
python -m unittest data_platform.test_platform data_platform.test_round2 data_platform.test_api data_platform.test_segments -v
```

`--project`可以指向其他旧项目目录；`--root`可以指定本次数据平台产物根目录。重复导入同一个源文件不增加观察记录；不同版本原始证据保留，当前接口面向本次已导入的快照。升级到多版本正式服务前，应增加显式发布版本选择。

## 新增只读接口

- `GET /api/data/status`：31省覆盖矩阵及上线阻断项。
- `GET /api/data/options`：可查询的省份、年份、科类和院校范围。
- `GET /api/data/institutions?q=北京&undergraduate_only=true`：官方高校基础库，支持分页。
- `GET /api/data/majors?q=计算机`：本科专业目录，保留专业代码和门类。
- `GET /api/data/plans?province=湖北&year=2026`：已接入高校的官方分省专业计划，显式标记不完整覆盖。
- `GET /api/data/admissions?province=北京&year=2025&institution=武汉大学`：高校公布的专业录取明细，不能视为专业组投档线。
- `GET /api/data/offerings?institution=武汉科技大学&year=2026`：学校专业、收费及全校计划总数，不能当作某省招生名额。
- `GET /api/data/score-rank?province=北京&year=2026&category=综合&score=600`：官方同分/合并分数段位次区间；缺失年份或范围返回404，不用近似数据补齐。

接口通过`src.api`中的`app.include_router`接入；在FastAPI静态文件挂载前注册。新接口不会自动让旧预测算法使用未验收的数据。

本机已将读取依赖独立安装到`.dependencies`。其他环境可执行上述requirements安装，或使用`python -m pip install --target .dependencies -r requirements-data.txt`保持旧应用环境独立。

## 不可省略的数据含义

1. “院校所在省”与“招生生源省”是两个不同维度。
2. 不同年份、科类、批次及专业组成员不能直接混为同一个历史样本。
3. 官方专业目录只是国家专业分类，不代表某校当年在某省开设该专业。
4. 华中科技大学公开计划是一个高校覆盖31省的样本，不代表全国高校的招生计划已齐全。
5. 官方分数段有合并头部、缺零人数档、仅公布本科线上等情况。保留发布边界和同分区间，不伪造未公布排名。
6. 招生计划、专业代码、组代码、校区、学费、选科、单科、体检、语种、性别等未知值保留为空。0不被自动解释为不存在限制。
7. `secnotes`原始文件按参考数据保存；README的非商业说明与MIT仓库元数据并存，数据使用范围仍需确认。
8. 丽水学院及广西科技大学的942条省级计划未拆分科类，保留为“来源未分科”，不能直接用于物理/历史可报筛选。武汉大学专业录取与专业组投档分别存储。

第二轮新增和未完成项见[第二轮采集结果](reports/第二轮数据采集结果.md)。再次运行采集器会优先复用通过校验的原始文件；遇到验证码或访问拒绝时保留访问状态，不计入已获取数据。

## 全国发布门槛

每个省均须独立验收：当年官方计划与组内专业、可比历史录取、官方年度分科分数段、完整章程限制、省级年度投档规则、来源使用范围、原始证据复核及按真实历史时间切分的回测。商业产品不能以数据条数替代这些条件。

当前时间为2026年10月。2026为已发生的招生年度；2027年计划及规则未发布的部分只能标注待发布，不能把2026字段改成年份2027。
