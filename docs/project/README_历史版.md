# 高考志愿约束规划与录取风险分析系统

> 离散数学 AI 综合工程项目 · **选题 6**（难度 ★★★ 提高型，硬件档 A，纯 CPU）

本项目统一使用 **Vue 3 + FastAPI**。前端提供历史志愿方案，以及院校、招生计划、专业录取和官方位次查询；后端统一负责数据读取、约束筛选和方案生成。现有数据包含模拟数据、历史参考数据及官方原件提取结果，完整性和使用范围分别标注，不能视为已完成全国商用数据覆盖。

Windows双击 `start.bat` 或 `start_ui.bat`，访问 **http://127.0.0.1:8000**。默认推荐读取 `data/legacy_gaokao.db`，招生数据查询读取 `data_external/platform.db`；默认入口不依赖MySQL服务。原MySQL库保留，未删除。

## 一、核心功能（对应指导书）

1. **数据层**：院校库、专业组库、历年最低分与最低位次、一分一段表。
2. **硬约束过滤**：选科要求（物理+化学 / 物理+化学+生物 / 历史 / 不限 等）、
   体检限制、批次（本科批 / 提前批）、单科成绩要求。
3. **位次匹配**：按一分一段表做“位次 ↔ 分数”换算与同位次跨年等效分。
4. **概率估计**：对历年最低位次拟合对数正态分布，给出录取概率点估计与区间，
   并标注样本量与异常年份。
5. **方案生成**：带多样性约束的贪心 + 随机重启动，生成多套“冲 / 稳 / 保”志愿方案。
6. **风险审查**：集中度风险、梯度断层、退档风险、滑档风险。
7. **可视化与导出**：历年最低分趋势图、位次-录取概率曲线（SVG），志愿表导出 CSV/Markdown/HTML。

## 二、目录结构

```
gaokao-volunteer-system/
├── run.py                 # 入口
├── requirements.txt
├── README.md
├── schema.sql             # MySQL 建表脚本
├── docker-compose.yml     # 一键起 MySQL 8
├── frontend/              # Vue3 + ECharts 前端（Vite）
│   ├── src/
│   └── dist/              # 构建产物，由 FastAPI 托管
├── data/                  # 模拟数据
│   ├── secnotes/          # 20 省官方清洗数据（2024–2026）
│   ├── gaokao_cn/         # 掌上高考抓取（湖北/湖南/广东）
│   └── real/              # 早期公开数据集
├── src/
│   ├── models.py          # 数据模型
│   ├── config.py          # 冲稳保阈值 / 方案生成配置
│   ├── data_generator.py  # 模拟数据生成器
│   ├── data_loader.py     # 数据加载（CSV / MySQL）
│   ├── db.py              # MySQL / SQLite 数据层（SQLAlchemy）
│   ├── constraints.py     # 硬约束过滤
│   ├── rank_matching.py   # 位次匹配 / 等效分
│   ├── probability.py     # 概率估计 / 异常检测 / 分级（scipy）
│   ├── solver.py          # 贪心求解（兜底）
│   ├── solver_ortools.py  # OR-Tools CP-SAT 约束求解
│   ├── collaborative.py   # 自实现 item-based 协同过滤
│   ├── risk.py            # 风险审查
│   ├── visualization.py   # 纯 Python SVG 图表
│   ├── report.py          # Markdown / HTML / CSV 导出
│   ├── api.py             # FastAPI 接口（方案/图表/相似组）
│   └── cli.py             # 命令行入口
├── tests/                 # 单元测试（unittest）
└── outputs/               # 演示报告输出
```

## 三、安装与运行

后端依赖：`numpy`、`pandas`、`scipy`、`ortools`、`sqlalchemy`、`pymysql`、`fastapi`、`uvicorn`。
前端：Vue3 + TypeScript + Vite + ECharts。

```bash
pip install -r requirements.txt
```

首次运行会自动生成模拟数据到 `data/`。

**运行指导书三个测试场景并导出报告：**

```bash
python run.py --demo --out-dir outputs
```

**交互式生成志愿方案：**

```bash
python run.py --rank 18000 --score 570 --subjects 物理+化学+生物 \
  --rush 6 --stable 12 --safe 8 --schemes 3
```

常用参数：`--rank`（位次）、`--score`（总分）、`--subjects`（选科，用 `+` 连接）、
`--batch`（批次）、`--physical`（体检受限项，如“色盲”）、
`--single-scores '{"数学":120,"外语":120}'`（单科成绩）。

**启动 Vue 界面与 FastAPI：**

```bash
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

界面支持选择历史数据源、输入位次、选科和单科成绩、生成冲稳保方案、查看历史趋势与风险、下载CSV，并通过“院校与招生数据”查询platform中的已接入数据及来源。

Windows 用户也可双击 `start.bat`。启动前需安装后端依赖并完成Vue构建；脚本不再自动联网安装依赖，默认端口为8000。

## 三·补　真实数据抓取

系统可抓取公开的**真实投档数据**（来源：GitHub `rootazero/xiaoya-gaokao`，
其标注的原始来源为各省教育考试院/掌上高考）：

```bash
python -m src.real_data --provinces 湖北 四川 河南 广东
```

脚本会把数据清洗为系统口径，写入 `data/real/<省>/`，供FastAPI与CLI读取。

**数据口径与限制（重要）**：

- 原始数据为“院校 × 批次 × 科类 × 年份”的投档线，本系统聚合为 (院校, 科类) 口径，
  批次统一为“本科批”；
- 原始数据中仅有部分年份给出最低位次（如湖北仅 2025 年），其余年份的位次由
  “投档分 → 位次”参考映射换算得到，属近似换算；
- 院校层次由投档分分位近似推导；院校所在省由名称关键词启发式推断；
- 因此真实数据模式下“集中度/地区”类风险为近似结果，仅供参考。

### 掌上高考（gaokao.cn）数据

```bash
python -m src.gaokao_cn --province 湖北 --years 2022 2023 2024 2025
```

调用站点前端同一接口（`api.eol.cn/gkcx/api/`）抓取：

- 院校库（`apidata/api/gk/school/lists`）—— 名称、所在省/市、985/211/双一流、类型；
- 专业组投档线（`apidata/api/gk/score/province`，参数 `local_province_id` = 考生生源省）
  —— 含**选科要求、最低分、最低位次、省控线、批次**。

产出到 `data/gaokao_cn/<省>/`（字段比公开数据集更全，尤其是选科要求与位次）。
院校库全国一致，缓存**跨省共用**（`data/gaokao_cn/_raw/_schools`），
因此换省只抓该省的投档线；原始分页可断点续抓，重跑已抓年份只需数秒。

已知限制：

- 接口每页上限 20 条、单次查询最多约 200 页（约 4000 条），分数最低的一段可能被截断；
- 原始缓存实际含物理、历史及个别其他科类，应逐条保留分类；旧四表结构尚不适合作为全国正式数据模型；
- 一分一段表无公开接口，`score_rank` 由该省投档分-位次对重构，属近似映射；
- 站点为第三方商业网站，请控制抓取频率、遵守其服务条款；数据版权归原站点所有，
  仅供学习研究，**不得二次分发**。

## 三·补一　多省官方清洗数据（secnotes）

```bash
python -m src.secnotes                        # 抓取全部省份（本科）
python -m src.secnotes --provinces 湖北 广东 江苏
```

来源：GitHub `secnotes/gaokao`，由各省教育考试院公开的 PDF / Excel / HTML 清洗而来，
专业组级，含最低分、最低位次、985/211/双一流 标签。

已覆盖 **20 个省**（新疆暂缺，待掌上高考补）：上海、内蒙古、北京、安徽、山东、山西、
广东、广西、江苏、河北、河南、浙江、海南、湖北、湖南、福建、贵州、辽宁、重庆、黑龙江。

**两种概率模式（自动选择）**：

- **位次模式**：该省公开最低位次（如广东、山东、安徽、河南、浙江、贵州），按位次估计；
- **总分模式**：该省不公开位次（如湖北、北京、上海、江苏、湖南），
  按 `P(历年最低分 ≤ 考生总分)` 估计，界面会给出提示。

产出在 `data/secnotes/<省>/`，界面侧栏可直接切换省份。

## 三·补二　MySQL 数据层

```bash
# 方式一：Docker（推荐，密码见 docker-compose.yml）
docker compose up -d mysql
python -m src.db --url "mysql+pymysql://root:gaokao_dev_2026@127.0.0.1:3307/gaokao?charset=utf8mb4" \
  --csv data/gaokao_cn/湖北 --create

# 方式二：本机 MySQL（把密码换成你自己的）
python -m src.db --url "mysql+pymysql://root:你的密码@127.0.0.1:3306/gaokao?charset=utf8mb4" \
  --csv data/gaokao_cn/湖北 --create

# 没有 MySQL 时用 SQLite 验证（同一套 SQLAlchemy 代码）
python -m src.db --url "sqlite:///data/gaokao.db" --csv data/gaokao_cn/湖北 --create
```

用数据库跑方案 / 界面：

```bash
python run.py --db-url "mysql+pymysql://root:密码@127.0.0.1:3306/gaokao" \
  --rank 18000 --subjects 物理+化学+生物 --solver ortools
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

方案求解默认走 **OR-Tools CP-SAT**（`--solver ortools`），候选不足或约束不可行时自动回退贪心；
`--solver greedy` 可强制使用贪心做对照。

## 三·补三　Vue3 + ECharts 前端

```bash
cd frontend
npm install
npm run build            # 产物写入 frontend/dist
cd ..
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

浏览器打开 http://127.0.0.1:8000 。FastAPI 同时提供 `/api/*` 与前端静态文件，单端口即可；
也可以直接双击 `start_ui.bat`。

开发模式（热更新）：

```bash
cd frontend
npm run dev              # http://localhost:5173，/api 代理到 8000
```

接口：

- `GET /api/meta`：数据源与数据规模；
- `POST /api/plan`：生成方案，返回志愿表、风险、趋势与概率曲线；
- `GET /api/similar/{group_id}`：相似专业组（协同过滤）；
- `GET /api/probability/{group_id}?rank=`：位次-录取概率曲线。

界面包含：考生档案输入、梯度阶梯志愿表、历年最低分趋势、位次-概率曲线、
冲稳保结构、相似专业组、风险审查、志愿表 CSV 下载。

## 四、测试

```bash
python -m unittest discover -s tests -v
```

测试覆盖选科/体检/批次/单科过滤、位次换算、异常值检测、
概率估计、方案生成数量与多样性约束、冲稳保排序、风险审查等。

## 五、三个测试用例（对应指导书）

1. **用例 1**：考生位次 18000、选科 物化生 → 生成“冲 6 / 稳 12 / 保 8”，
   每所标注录取概率、概率区间、依据年份与样本量。
2. **用例 2**：选科改为 物生地 → 7 个“临床医学类”专业组因选科要求不匹配被过滤，
   候选专业组数量下降，并给出被过滤清单与原因。
3. **用例 3（杀手用例）**：将某院校一年投档位次人为“提高 20000 位”，
   系统识别为异常年份并剔除，提示该样本不可靠，未直接据此给出概率。

## 六、简化假设与口径说明（务必阅读）

1. **数据为模拟数据**：院校名称/层次/类别用于演示，历年最低分与最低位次均由
   程序按层次设定基准位次后叠加噪声生成，**不来源于任何真实院校或考生**。
   真实投档数据需向各省教育考试院公开渠道采集，并注明年份与来源。
2. **省份口径**：所有投档数据统一按单一“示例省”口径生成（新高考各省口径不同）。
   未处理新高考改革前后的口径变化；真实系统需在报告中说明口径限制。
3. **约束求解简化**：未引入 OR-Tools 的 CP-SAT，改用
   “带多样性约束（同省/同城/同层次上限）的贪心 + 随机重启动”近似求解。
4. **概率估计**：对历年最低位次取对数后拟合正态分布，区间为均值 95% 近似置信区间
   换算得到；样本量（正常年份数）显式标注，样本不足时降级为区间并提示。
5. **冲稳保阈值**（`src/config.py` 可调）：冲 = 0.15～0.45，稳 = 0.45～0.85，
   保 = 0.85 以上，低于 0.15 判为“过高风险不建议填报”。阈值依据“冲=可接受的较低概率
   博取、稳=约五成以上、保=极大概率”三段划分，非拍脑袋定值，可论证与调整。
6. **院校规模**：本演示约 81 所院校、226 个专业组，低于指导书“300 所院校”的降级目标，
   但已覆盖双一流A/B、211、普通一本/二本各层次与多学科专业组，足以演示完整链路。

## 七、免责声明

本系统仅供课程学习与演示，**所有结论仅供参考，不构成志愿填报建议，不承担录取结果**。

## 八、小组分工

（按指导书要求在 README 中写明每位成员负责的模块，此处待小组协商后补充。）

## 九、提交物清单

按指导书“每次实验需提交”要求，本项目包含：

1. **源代码**：`data/`、`src/`、`tests/`（含依赖文件 `requirements.txt`）。
2. **README**：即本文件（安装、运行、数据口径与简化说明）。
3. **实验报告**：`实验报告.md`（含依赖建模、算法设计、测试、评分维度自评、八轮理论覆盖对照）。
4. **AI 使用记录**：`AI使用记录.md`（AI 原始提问、结论、错误验证与纠正，含 5 个真实纠错案例）。
5. **演示产出**：`outputs/`（演示报告 HTML/Markdown 与志愿表 CSV）。
6. **交互界面**：`frontend/`（Vue），通过FastAPI查询数据与生成方案。
   （已抓取湖北、四川、河南、广东四省）。
