# 📊 大数据分析 · 交互看板

> **轻量级高性能数据栈 + 大语言模型 API 驱动的数据分析系统**
>
> 高校课程实验交付项目 · 覆盖 4 个里程碑：千万级 ETL → 流式管道 → LLM 特征提取 → 多维可视化看板

---

## ✨ 核心技术特色

| # | 特色 | 说明 |
|---|------|------|
| 1 | **千万级脱敏日志极速 ETL** | 基于 DuckDB / Polars 列式引擎，对千万级用户行为数据进行惰性清洗与分区存储 (Parquet) |
| 2 | **流式背压管道与 ML/LLM 实时特征预测** | Producer-Consumer 模式 + `queue.Queue` 背压控制 + RandomForest 购买意向预测 + LLM 情感/分类特征抽取 |
| 3 | **高并发大模型调用容错设计** | `asyncio` + `Semaphore` 信号量 + `tenacity` 指数退避重试，支持 20 路并发 LLM 调用，含死信降级机制 |
| 4 | **前后端解耦的动态可视化看板** | FastAPI 后端 + ECharts 前端，支持多维联动筛选、维度下钻 (Drill-down)、刷选 (Brush) 与词云渲染 |

---

## 🏗️ 系统架构

### 端到端数据流拓扑

```mermaid
flowchart TB
    subgraph Data_Source["数据源层 (Data Source)"]
        CSV[("CSV 原始日志<br/>user_behavior_100M.csv")]
        GEN[("合成数据生成器<br/>SyntheticProducer")]
    end

    subgraph ETL["清洗与存储层 (ETL)"]
        DP["DuckDB / Polars<br/>惰性清洗 · 列式引擎"]
        PQ[("Parquet 列式存储<br/>clean_data.parquet")]
        PART[("分区存储<br/>behavior_type=buy/cart/fav/pv")]
    end

    subgraph Stream["流式管道层 (Stream Pipeline)"]
        PROD["Producer<br/>长尾分布 · 会话管理"]
        Q[("queue.Queue<br/>maxsize=N · 背压控制")]
        CONS["Consumer<br/>Micro-Batch 攒批"]
        FE["特征提取<br/>extract_features_batch()"]
        ML[("RandomForest<br/>购买意向预测")]
        DL[("死信队列<br/>Dead-Letter")]
    end

    subgraph LLM_Layer["LLM 非结构化处理层"]
        LLM["LLM API 调用<br/>asyncio + Semaphore"]
        RETRY["指数退避重试<br/>tenacity 10次"]
        FEATURES[("特征数据集<br/>batch_1000_features.csv")]
    end

    subgraph API["API 服务层 (FastAPI)"]
        REST["RESTful API<br/>8 个端点"]
        STATUS["/api/system-status<br/>降级状态透传"]
        HEALTH["/api/health<br/>健康检查"]
    end

    subgraph Frontend["前端可视化层 (ECharts)"]
        OVERVIEW["情感概览<br/>堆叠柱状图"]
        DRILL["下钻分析<br/>柱线组合图"]
        SCATTER["特征散点图<br/>Brush 刷选"]
        CLOUD["词云<br/>Word Cloud"]
        REVIEWS["评价列表<br/>搜索防抖"]
    end

    %% 数据流连接
    CSV --> DP
    GEN --> DP
    DP --> PQ
    PQ --> PART

    PART --> PROD
    PROD -->|"put()"| Q
    Q -->|"get()"| CONS
    CONS --> FE
    FE -->|"正常"| ML
    FE -->|"异常"| DL
    ML -->|"结果"| DL

    PART --> LLM
    LLM --> RETRY
    RETRY --> FEATURES

    PQ --> API
    FEATURES --> API
    Q -.->|"背压监控"| API

    API --> OVERVIEW
    API --> DRILL
    API --> SCATTER
    API --> CLOUD
    API --> REVIEWS

    STATUS -.->|"降级横幅"| Frontend
    HEALTH -.->|"系统状态"| Frontend
```

### 架构说明

| 层次 | 组件 | 关键技术 | 职责 |
|------|------|----------|------|
| **数据源层** | CSV 文件 / 合成数据生成器 | Pandas, Faker | 提供原始日志数据 |
| **ETL 层** | DuckDB / Polars 清洗引擎 | DuckDB, Polars, PyArrow | 千万级数据惰性清洗与 Parquet 分区存储 |
| **流式管道层** | Producer / Queue / Consumer | threading, queue, sklearn | 实时数据生产、背压控制、ML 推理打标 |
| **LLM 层** | 异步特征提取 | openai, tenacity, asyncio | 高并发 LLM 调用，情感/分类/摘要提取 |
| **API 服务层** | FastAPI | FastAPI, uvicorn, pandas | 8 个 RESTful 端点，含系统状态与降级透传 |
| **前端可视化层** | ECharts 仪表盘 | ECharts 5, JavaScript | 6 个联动图表组件，含下钻/刷选/搜索防抖 |

---

## 🚀 快速开始

### 环境要求

- Python 3.9+
- 操作系统: Windows / macOS / Linux

### 1. 克隆项目

```bash
git clone https://github.com/your-username/your-repo.git
cd your-repo
```

### 2. 创建虚拟环境

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS / Linux
python -m venv .venv
source .venv/bin/activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 一键启动

```bash
python run_app.py
```

启动后会自动:
- ✅ 检查文件完整性
- ✅ 检查端口占用 (默认 8000)
- ✅ 生成样本数据 (如需)
- ✅ 启动 FastAPI 后端服务
- ✅ 自动打开浏览器访问仪表盘

**命令行选项:**

| 选项 | 说明 |
|------|------|
| `--port PORT` | 指定监听端口 (默认: 8000) |
| `--no-browser` | 不自动打开浏览器 |
| `--generate-only` | 仅生成样本数据 |
| `--no-dep-check` | 跳过环境自检 |

---

## ⚙️ 配置说明

### 大语言模型 (LLM) API 配置

如需启用 LLM 特征提取功能，请设置以下任一环境变量:

```bash
# Windows (CMD)
set SILICONFLOW_API_KEY=your_key_here

# Windows (PowerShell)
$env:SILICONFLOW_API_KEY="your_key_here"

# macOS / Linux
export SILICONFLOW_API_KEY=your_key_here
```

支持的 API Key 环境变量:
- `SILICONFLOW_API_KEY` — 硅基流动 API
- `DASHSCOPE_API_KEY` — 阿里通义千问 API
- `OPENAI_API_KEY` — OpenAI API
- `DEEPSEEK_API_KEY` — DeepSeek API

> ⚠️ **API Key 缺失时系统不会崩溃**, 将自动降级为规则库模式运行，并在控制台和前端的显式降级横幅中提示。

### 端口配置

```bash
# 通过环境变量
set DASHBOARD_PORT=8080

# 或通过命令行参数
python run_app.py --port 8080
```

---

## 📁 项目目录结构

```
project048/
├── run_app.py                    # 一键启动脚本 (主入口)
├── requirements.txt              # 核心依赖清单
├── README.md                     # 项目文档 (本文件)
├── .gitignore                    # Git 忽略规则
│
├── dashboard/                    # Web 看板模块
│   ├── server.py                 # FastAPI 后端 (防御性增强版)
│   ├── generate_data.py          # 样本数据生成器 (自动降级)
│   └── frontend/
│       └── index.html            # ECharts 前端仪表盘
│
├── pipeline/                     # 流式数据管道 (可选)
│   └── run_pipeline.py           # M2 联调入口: Producer→Queue→ML
│
├── data/                         # 数据目录 (自动生成)
│   ├── online_shopping_10_cats.csv   # 电商评价样本数据
│   └── batch_1000_features.csv       # LLM 特征数据
│
└── docs/                         # 文档资源 (可选)
    └── architecture.png          # 架构图备选
```

---

## 🔧 防御性编程特性

| 场景 | 优化策略 | 实现方式 |
|------|----------|----------|
| **数据文件缺失** | 自动生成样本数据 | `generate_data.ensure_data_files()` 自动兜底 |
| **端口占用** | 启动前检测 + 友好提示 | `socket.connect_ex()` 端口扫描 |
| **LLM API Key 缺失** | 显式降级 + 前端横幅提示 | `/api/system-status` 端点 + 前端横幅组件 |
| **搜索正则异常** | try/except + re.escape 兜底 | 搜索 API 中的双重 fallback |
| **进程残留** | 优雅终止 + atexit 清理 | `atexit.register()` + SIGTERM 级联终止 |
| **Ctrl+C 中断** | 子进程树级联关闭 | 信号处理 + `process.terminate()` + `wait()` |

---

## 📚 里程碑溯源

| 里程碑 | 核心产出 | 来源目录 |
|--------|----------|----------|
| **M1** — 数据清洗与 ELT | DuckDB/Polars 惰性清洗、Parquet 分区存储 | `project016` |
| **M2** — 流批一体数据管道 | Producer→Queue→ML Pipeline、背压控制、死信降级 | `project026` |
| **M3** — LLM 非结构化处理 | 高并发 AI 特征抽取、指数退避重试 | `project030`, `project033` |
| **M4** — 数据看板 (Week 13) | FastAPI + ECharts 多维交互仪表盘 | `project043` |
| **M4** — 联调交付 (Week 14) | 一键启动、防御性编程、工程规范 | **`project048` (当前)** |

---

## 📜 开源许可

本项目为高校课程实验教学目的，仅供学习参考。

---

## 🤖 人机协同说明

本项目所有代码均在 AI 编程助手 (Claude Code) 的辅助下完成。关键技术决策（架构设计、防御性策略、前端交互方案）由人类工程师主导，AI 辅助实现编码细节、错误排查和文档生成。
