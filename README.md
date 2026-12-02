# 高考志愿数据查询系统

Vue 3 前端与 FastAPI 后端组成的高考志愿信息系统。网站目前使用用户导入的 `gaokao_data2` MySQL 库提供院校、专业和历史数据；账号保存在独立的账号数据库。冲稳保是湖南、广东、江苏的单年历史位次参考，不是录取概率或保证。

## 项目结构

```text
gaokao-volunteer-system/
├── src/
│   ├── api.py                # FastAPI 应用入口（src.api:app）
│   ├── core/                 # 环境配置、项目路径
│   ├── routers/              # HTTP 路由、账号、AI、院校内容等接口
│   ├── services/             # 冲稳保等业务规则
│   ├── crud/                 # 新库只读连接与查询
│   ├── utils/                # 通用工具与文本规范化
│   └── legacy/               # 早期算法及离线 CLI，供旧工具和测试使用
├── frontend/                 # Vue 前端源码、依赖和构建产物
├── config/                   # AI 提示词、技能等业务配置
├── database/                 # 账号、资料和旧版数据库结构 SQL
├── data_platform/            # 原始资料采集、清洗和独立平台数据工具
├── data/                     # 本地数据和早期数据集
├── data_external/            # 平台数据库、外部数据与来源材料
├── data_content/             # 院校图片、资料库及运行时内容
├── docs/                     # 使用和设计文档；project/ 保存历史项目资料
├── reports/                  # 数据审计、来源核验和阶段性报告
├── tools/                    # 导入、审计和维护工具
├── tests/                    # 测试；部分旧测试针对已停用接口
├── outputs/                  # 已生成的报告、导出文件
├── work/                     # 历史备份和工作资料
├── tmp/                      # 临时文件
├── .env                      # 本机配置（不提交、不公开）
├── .env.example              # 配置项示例
├── requirements.txt          # 后端依赖
└── docker-compose.yml        # 旧版独立 MySQL 开发环境
```

`.venv/`、`.idea/`、`frontend/node_modules/` 和 `frontend/dist/` 分别是本机解释器、IDE 配置、前端依赖和网页构建结果。请勿在不了解用途时删除数据库、`.env`、数据目录或 `work/` 中的备份。

## 团队开发

- 首次克隆后，用 Python 3.12 创建虚拟环境并安装 requirements.txt，再在 frontend 目录运行 npm ci。后端入口是 src.api:app，前端开发入口是 npm run dev。
- 复制 .env.example 为 .env，填入自己的开发环境配置。需要完整数据查询时，向项目维护者领取数据包，将业务 SQL 导入独立的开发 MySQL 库，并按包内说明恢复 data_content。账户功能使用独立的开发账号库。仓库中的 database 目录提供建表及迁移脚本。
- 从最新的 main 创建任务分支，例如 codex/school-filter，完成后提交 Pull Request。数据导入、生产部署和数据库迁移可单独核对，避免在从 main 拉取代码时触发。

## 在 PyCharm 中启动

1. 使用项目的 `.venv` 作为 Python 解释器，工作目录设为项目根目录。
2. 后端使用 Python 运行配置：模块名 `uvicorn`，参数 `src.api:app --reload`；或在终端运行：

   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn src.api:app --reload
   ```

3. 前端开发使用 npm 配置：选择 `frontend/package.json`，运行 `dev`。也可以执行：

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

4. 前端开发时访问 Vite 给出的地址。若用 FastAPI 直接托管页面，在 `frontend` 中执行 `npm run build` 后访问 `http://127.0.0.1:8000/`。

项目 `.env` 配置账号数据库、`gaokao_data2`、地图和 DeepSeek；示例名称见 `.env.example`。缺少对应服务配置时，相关功能会提示不可用。不要将密钥写入代码或提交到版本控制。

## 主要代码入口

- `src/routers/data2.py` 注册院校、专业、一分一段等接口，查询逻辑位于 `src/crud/data2_queries.py`，连接管理位于 `src/crud/data2.py`。
- `src/routers/recommendations.py` 注册冲稳保接口，规则和数据关联位于 `src/services/recommendations.py`。
- `src/routers/auth.py`、`ai_advisor.py`、`ai_history.py` 分别提供账号、AI 对话和聊天记录接口。
- `frontend/src/components/` 包含各页面组件；`src/core/paths.py` 统一解析项目根路径。

## 验证

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s data_platform -t . -p 'test_*.py'
.\.venv\Scripts\python.exe -m unittest tests.test_ai_advisor tests.test_ai_history tests.test_historical_recommendations tests.test_major_heat tests.test_resource_library
npm run build --prefix frontend
```

`tests/` 中还有面向旧版 `/api/plan` 的历史测试，该接口在当前应用中已停用；它们不能作为当前接口的验收结果。旧版项目文档保留在 `docs/project/README_历史版.md`，其中的数据源和启动说明可能过时。
