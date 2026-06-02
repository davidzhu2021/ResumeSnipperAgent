# ResumeSnipper

ResumeSnipper 是一个面向求职场景的智能辅助项目，当前聚焦两个核心任务：

- 根据用户画像检索并匹配岗位，输出推荐理由、能力缺口和投递建议
- 根据目标 JD 和简历内容做匹配诊断，生成结构化优化建议

项目使用 `Streamlit` 搭建交互界面，使用 `LangGraph` 组织多节点流程，调用兼容 OpenAI 接口的大模型完成画像收集、意图判断、岗位分析和结果总结，并通过 `Tavily` 做岗位搜索。

## 功能概览

### 1. 用户画像采集

系统会通过多轮对话逐步收集求职者信息，包括：

- 教育背景
- 技能栈
- 实习 / 项目经历
- 求职意向

当信息足够完整后，会提取为结构化 `JSON`，存入运行状态中供后续节点使用。

### 2. 岗位匹配

在已有用户画像的前提下，系统会：

1. 组合目标岗位和目标城市，生成搜索关键词
2. 使用 `Tavily` 检索岗位信息
3. 让大模型对检索结果进行逐条评估
4. 输出岗位推荐列表、匹配分数、匹配原因、能力缺口和投递建议

### 3. 简历诊断

当用户提供目标 JD 和简历内容后，系统会输出：

- 总体匹配分
- 各维度评分
- 已匹配亮点
- 能力缺口分析
- 简历改写建议
- 缺失关键词

### 4. 优化建议汇总

无论进入岗位匹配还是简历诊断链路，最后都会进入优化节点，生成一份可执行的 Markdown 行动计划。

## 技术栈

- `Python`
- `Streamlit`
- `LangGraph`
- `LangChain Core`
- `OpenAI Python SDK`
- `Tavily`
- `pdfplumber`

## 项目结构

```text
ResumeSnipper/
|-- app.py                   # Streamlit 入口
|-- requirements.txt         # 依赖列表
|-- graph/
|   |-- graph.py             # LangGraph 编排与路由
|   |-- nodes.py             # 各节点实现
|   `-- state.py             # AgentState 定义
|-- prompts/
|   `-- templates.py         # 全部提示词模板
|-- tools/
|   |-- job_search.py        # Tavily 搜索封装
|   `-- resume_parser.py     # TXT / PDF 简历解析
|-- PROGRESS.md              # 项目进度记录
`-- CLAUDE.md                # 代码协作说明
```

## 运行流程

当前图结构大致如下：

```text
entry_router
  -> profile_collector
  -> intent_router
      -> job_matcher
      -> resume_analyzer
          -> optimizer
```

更准确地说：

- 如果用户画像还没收集完整，先进入 `profile_collector`
- 画像完整后进入 `intent_router`
- `intent_router` 根据用户最新输入判断模式：
  - `match` -> `job_matcher`
  - `diagnose` -> `resume_analyzer`
  - 其他 -> 结束本轮
- `job_matcher` 和 `resume_analyzer` 都会流入 `optimizer`

## 安装与启动

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

在项目根目录创建 `.env` 文件，至少配置以下变量：

```env
DASHSCOPE_API_KEY=your_api_key
TAVILY_API_KEY=your_api_key
```

可选变量：

```env
DASHSCOPE_MODEL=qwen-plus
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
LLM_TIMEOUT_SECONDS=30
LLM_MAX_RETRIES=0
```

说明：

- 当前代码默认使用阿里云 DashScope 的 OpenAI 兼容接口
- 如果你有其他兼容 OpenAI Chat Completions 的模型服务，也可以通过 `DASHSCOPE_BASE_URL` 和 `DASHSCOPE_MODEL` 覆盖

### 3. 启动应用

```bash
streamlit run app.py
```

启动后在浏览器打开 Streamlit 提示的本地地址即可使用。

## 使用方式

### 岗位匹配

1. 打开应用
2. 在对话中补充个人背景和求职意向
3. 当系统识别到用户画像完成后，输入想找的岗位方向
4. 系统会返回岗位推荐和行动建议

### 简历诊断

1. 在侧边栏上传简历，支持 `PDF` 或 `TXT`
2. 在侧边栏粘贴目标岗位 JD
3. 在对话框中表达希望做简历诊断
4. 系统会输出结构化诊断结果，并给出优化建议

## 核心模块说明

### `app.py`

- 初始化 `Streamlit` 页面和会话状态
- 接收用户对话输入
- 处理简历上传和 JD 输入
- 调用编译后的 LangGraph
- 展示对话结果和结构化匹配数据

### `graph/state.py`

定义全局状态 `AgentState`，核心字段包括：

- `messages`: 对话历史
- `user_profile`: 用户画像
- `target_jd`: 目标 JD 文本
- `resume_text`: 简历纯文本
- `match_result`: 岗位匹配或简历诊断结果
- `mode`: 当前模式，取值为 `collect` / `match` / `diagnose`
- `search_results`: Tavily 原始搜索结果

### `graph/nodes.py`

封装了主要业务节点：

- `profile_collector`: 采集用户画像
- `intent_router`: 判断本轮意图
- `job_matcher`: 搜索岗位并分析匹配度
- `resume_analyzer`: 分析简历与 JD 的匹配情况
- `optimizer`: 汇总输出行动建议

### `tools/resume_parser.py`

支持三种输入：

- 本地文本文件路径
- PDF 二进制数据
- 原始文本

PDF 解析依赖 `pdfplumber`。

### `tools/job_search.py`

通过 `Tavily` 搜索岗位信息，并根据 `score_threshold` 过滤低质量结果，减少无关内容传给大模型。

## 当前实现特点

- 采用多轮对话方式收集画像，而不是一次性表单输入
- 提示词统一集中在 `prompts/templates.py`
- 节点职责相对单一，便于后续替换模型或扩展节点
- 支持将 PDF 简历解析为纯文本后参与诊断

## 已知问题与注意事项

- `app.py`、`PROGRESS.md`、`CLAUDE.md` 中存在明显的中文乱码，说明部分文件很可能经历过编码不一致的问题；如果界面标题显示异常，建议统一检查文件编码为 UTF-8
- 当前项目里没有提供 `.env.example`
- `job_search.py` 返回的是搜索结果，不保证一定是标准化招聘网站职位卡片，结果质量依赖 Tavily 检索命中情况
- 大模型返回 JSON 时如果格式不稳定，代码会降级为原始文本结果
- 当前文档以现有代码实现为准，与旧说明里提到的 `Groq` / `Llama` 配置并不一致

## 后续可扩展方向

- 增加 `.env.example` 和更完整的初始化脚本
- 为节点补充单元测试和集成测试
- 增强岗位结果去重、公司名提取和链接清洗
- 增加简历优化结果的导出能力
- 修复界面中文乱码并统一文案

## 适合谁看这份文档

- 想快速跑起来项目的人
- 想接手继续开发的人
- 想了解当前架构和数据流的人

如果你准备把这个项目继续完善成对外可用版本，建议下一步先处理编码问题和环境变量样例文件，这两件事对接手体验影响最大。
