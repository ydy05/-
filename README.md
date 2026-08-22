# 地扫扫智能客服（SweepMate AI）

地扫扫智能客服是一款面向扫地、扫拖机器人的中文智能客服应用。项目使用 Streamlit 提供聊天界面，通过 LangChain Agent 组织工具调用，并结合 RAG 知识库、实时天气、IP 城市定位、网络时间和用户使用记录，完成产品问答、故障排查与个性化报告生成。

## 主要功能

- **产品知识问答**：从 TXT、PDF 产品资料中检索相关内容并生成回答。
- **故障排查与使用指导**：覆盖常见故障、维护保养和选购建议。
- **实时天气查询**：返回天气状况、温湿度、风向风速、AQI 和未来 6 小时降雨概率。
- **用户城市定位**：根据 Streamlit 获取的客户端公网 IP 进行城市级近似定位。
- **当前月份查询**：通过网络时间接口获取真实年月，接口异常时使用指定时区的本地时间降级。
- **个性化使用报告**：根据固定演示用户 ID 和月份读取使用记录，生成 Markdown 报告。
- **流式对话体验**：支持回答流式输出和当前会话历史展示。

## 工作流程

```mermaid
flowchart LR
    A[Streamlit 聊天界面] --> B[LangChain Agent]
    B --> C[RAG 知识检索]
    B --> D[天气、定位与时间 API]
    B --> E[用户使用记录]
    C --> F[通义千问]
    D --> F
    E --> F
    F --> A
```

## 技术栈

- Python 3.12
- Streamlit
- LangChain / LangChain Agent
- 通义千问 `qwen3-max`
- DashScope `text-embedding-v4`
- Chroma 向量数据库
- Open-Meteo、IPWhoIs、TimeAPI.io

## 项目结构

```text
.
├── app.py                       # Streamlit 应用入口
├── requirements.txt              # Python 运行依赖及版本
├── agent/
│   ├── react_agent.py           # Agent 创建与流式执行
│   └── tools/                   # RAG、报告与实时 API 工具
├── model/                       # 对话模型和嵌入模型
├── rag/                         # 文档切分、向量存储与检索总结
├── utils/                       # 配置、日志、文件和路径工具
├── config/                      # Agent、模型、提示词和 Chroma 配置
├── prompts/                     # 普通问答、RAG 和报告提示词
├── data/                        # 产品知识资料与演示使用记录
└── API_SETUP.md                 # 外部 API 配置说明
```

`chroma_db/`、`md5.text`、`logs/` 等运行时生成内容不会提交到 Git。

## 快速开始

### 1. 创建 Conda 环境

```powershell
conda create -n sweepmate-ai python=3.12 -y
conda activate sweepmate-ai
```

### 2. 安装依赖

```powershell
python -m pip install -r requirements.txt
```

`requirements.txt` 锁定了在 Python 3.12 环境中验证通过的依赖版本，便于复现运行环境。

### 3. 配置模型密钥

对话模型和向量嵌入模型需要 DashScope API Key。在当前 PowerShell 会话中设置：

```powershell
$env:DASHSCOPE_API_KEY = "你的-DashScope-API-Key"
```

请勿将真实密钥写入 Python、YAML 或提交到 Git。

### 4. 构建本地知识库

首次运行或知识资料更新后，在项目根目录执行：

```powershell
python -m rag.vector_store
```

程序会读取 `data/` 中的 TXT、PDF 文件，在本地生成 Chroma 向量库，并使用 `md5.text` 避免重复导入。

### 5. 启动应用

```powershell
python -m streamlit run app.py
```

启动后，根据终端提示在浏览器中打开应用，默认地址通常为 `http://localhost:8501`。

## 配置说明

- `config/rag.yml`：对话模型、嵌入模型和模型服务地址。
- `config/chroma.yml`：知识目录、向量库目录、检索数量和文档切分参数。
- `config/prompts.yml`：各类提示词文件路径。
- `config/agent.yml`：演示用户 ID、使用记录路径、超时、重试、时区和外部 API 地址。

天气、定位和时间服务当前不需要 API Key。更详细的配置与数据来源见 [API_SETUP.md](API_SETUP.md)。

## 示例问题

- 扫地机器人经常迷路应该怎么办？
- 深圳今天的天气怎么样？
- 如何清洁和更换扫地机器人的耗材？
- 生成我2025年10月的使用报告。

## 数据与隐私说明

- `data/external/records.csv` 是演示数据，目前只包含 `2025-01` 至 `2025-12` 的记录。查询其他月份时可能返回无记录。
- IP 定位结果只能作为城市级近似信息，不能用于身份认证或安全判断。
- 部署到公网前，请确认代理服务器传递的客户端 IP 可信，并向用户说明 IP 会被发送至第三方定位服务。
- 商用前请检查各外部服务的许可、调用额度、隐私政策和密钥要求。
