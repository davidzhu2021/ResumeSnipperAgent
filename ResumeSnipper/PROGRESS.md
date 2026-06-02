# PROGRESS · 迭代记录

## 当前状态

🟟 项目初始化中

-----

## 迭代记录

### v0.1 · 项目初始化

- [x] 确定技术栈：LangGraph + LangChain + Streamlit
- [x] 创建项目结构
- [x] 编写 CLAUDE.md
- [ ] 生成 requirements.txt
- [ ] 完成 state.py

-----

## 下一步

1. 完成 `graph/state.py` 的 AgentState 定义
1. 搭建 `graph/graph.py` 基础骨架并跑通
1. 实现 `profile_collector` 多轮采集节点

-----

## 已知问题 / 待决策

- Tavily 搜索结果需要过滤质量，考虑加评分阈值
- 简历解析是否支持PDF上传（需要 pdfplumber）