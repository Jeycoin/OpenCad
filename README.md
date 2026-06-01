# CadAgent — 智能 CAD 图纸解析与参数查询系统

基于大模型的智能 Agent 系统，支持 `.dwg` 格式 CAD 图纸深度解析与自然语言参数查询。

## 特性

- **图纸解析** — 通过 AutoCAD COM 接口解析 `.dwg`，提取全部图元结构化信息
- **自然语言查询** — 口语化提问，Agent 自动匹配数据并返回精准参数
- **工具驱动架构** — LLM 决策 + Python 工具检索，3604 图元仅需 291 字符上下文
- **交互式控制台** — `run.py` 支持运行时动态调整温度/Token/模型
- **8 个内置工具** — `search_text` / `query_parameter` / `get_statistics` 等
- **多轮对话** — 保留对话历史，支持连续追问

```
用户: "过滤网的高度是多少？"
  → Agent: search_text("过滤网") → 7 条匹配
  → Agent: "高度 = 2.5, 来源: 序号 3344, 图层 HHLayerMingxilan"
```

## 项目结构

```
CadInterpreter/
├── cadagent/                # Python 包
│   ├── __init__.py           # 统一导出
│   ├── agent.py              # CadAgent 主控类
│   ├── parser.py             # CadParser CAD 解析器
│   ├── llm.py                # LLMClient MIMO API 封装
│   └── tools.py              # 8 个工具的注册中心
├── docs/                     # 设计文档
│   ├── agents.md             # Agent 角色/能力/工作流
│   └── tools.md              # 工具清单/入参出参
├── examples/
│   └── test.py               # 简易测试
├── run.py                    # 交互式控制台入口
├── requirements.txt
├── README.md
└── .gitignore
```

## 环境要求

- **Python** ≥ 3.10
- **AutoCAD** (需安装并支持 COM 接口)
- **Windows** (AutoCAD COM 仅 Windows 可用)

### 安装依赖

```bash
pip install -r requirements.txt
```

## 快速开始

### 1. 设置 API Key

```powershell
# PowerShell
$env:MIMO_API_KEY = "your_api_key"

# CMD
set MIMO_API_KEY=your_api_key
```

> 使用 [MiMo API](https://platform.xiaomimimo.com) (OpenAI 兼容)，默认 Base URL: `https://api.xiaomimimo.com/v1`

### 2. 启动控制台

```bash
python run.py --dwg ./1.dwg/1.dwg
```

### 3. 开始提问

```
>>> 过滤网的高度是多少？
>>> 图纸里有哪些图层？
>>> 最大的圆半径是多少？
>>> /config
>>> /top 20
```

## 使用方式

### 交互式控制台 (`run.py`)

```bash
python run.py --dwg <图纸路径> [--temp 0.3] [--tokens 4096] [--model mimo-v2.5-pro]
```

| 参数 | 简写 | 默认值 | 说明 |
|------|------|--------|------|
| `--dwg` | `-d` | — | DWG 图纸路径 |
| `--temp` | `-t` | 0.1 | Temperature |
| `--tokens` | `-k` | 2048 | MaxTokens |
| `--model` | `-m` | mimo-v2.5-pro | 模型名称 |
| `--api-key` | — | 环境变量 | API Key |
| `--top` | `-n` | 10 | `/top` 默认行数 |

### Python API

```python
from cadagent import CadAgent

agent = CadAgent(api_key="your_key")
agent.load_dwg("./1.dwg/1.dwg")
print(agent.ask("设备的宽度是多少？"))
```

### 命令行单次查询

```bash
python -m cadagent.agent --dwg ./1.dwg/1.dwg --query "过滤网的高度是多少？"
```

## 控制台命令

输入 `/help` 查看全部：

| 命令 | 说明 |
|------|------|
| `/dwg <路径>` | 加载 DWG 图纸 |
| `/temp 0.5` | 动态调整 Temperature |
| `/tokens 4096` | 动态调整 MaxTokens |
| `/model <名称>` | 切换模型 |
| `/config` | 查看当前超参数 |
| `/top 20` | 查看前 20 个图元 |
| `/tools` | 列出所有工具 |
| `/tool <名> <JSON>` | 直接调用工具 |
| `/export [路径]` | 导出图纸 JSON |
| `/clear` | 清空对话历史 |
| `/history` | 查看对话历史 |

## 工具清单

| 工具 | 功能 | 必填参数 |
|------|------|----------|
| `get_statistics` | 图纸统计（类型分布、图层分布） | — |
| `get_layers` | 列出所有图层 | — |
| `search_text` | 全文搜索（最常用） | `keyword` |
| `search_by_layer` | 按图层搜索 | `layer` |
| `get_entities_by_type` | 按类型筛选 | `entity_type` |
| `get_entity_detail` | 图元完整属性 | `index` |
| `query_parameter` | 精准参数查询 | `entity_name` |
| `parse_dwg` | 解析 DWG 图纸 | `file_path` |

详见 [docs/tools.md](docs/tools.md)

## 配置

| 参数 | 环境变量 | 默认值 |
|------|----------|--------|
| API Key | `MIMO_API_KEY` | — |
| Base URL | `MIMO_BASE_URL` | `https://api.xiaomimimo.com/v1` |
| Model | `MIMO_MODEL` | `mimo-v2.5-pro` |

## 设计文档

- [Agent 设计](docs/agents.md) — 角色定位、核心能力、工作流
- [工具清单](docs/tools.md) — 8 个工具的入参出参和调用逻辑

## License

MIT
