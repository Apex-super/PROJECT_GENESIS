# 《Project Genesis: 架构意图白皮书》

## 1.0 项目愿景与核心使命 (Project Vision & Core Mission)

### 项目愿景
Project Genesis 的最终目标是构建一个"自我实现之镜"（Self-Realization Mirror）——一个能够通过深度分析和综合用户的对话记录、日记和个人数据，为用户提供深刻自我洞察和成长指导的智能系统。该系统旨在成为用户理解自己思维模式、情感轨迹和行为驱动力的一面镜子。

### 核心使命
系统的核心使命是通过深度分析个人数据，为用户提供自我洞察。具体而言，系统能够：
- 分析用户的对话记录和个人数据
- 识别思维模式和情感轨迹
- 发现行为驱动力和潜在关联
- 提供个性化的成长建议和指导

## 2.0 核心架构哲学 (Core Architectural Philosophy)

### 原则一：API中心化推理 (API-Centric Inference)

#### 阐述 (What)
系统的核心认知与推理任务（如语言理解、向量生成、实体识别）被设计为通过定义良好的API委托给外部专业化服务。所有AI模型的调用都通过统一的安全代理网关进行，而不是在系统内部直接实现这些功能。

#### 基本原理 (Why)
采用API中心化架构的根本原因包括：
1. **专注核心价值**：使项目能专注于核心的业务逻辑、数据编排和用户体验，而不是陷入维护和追赶快速演进的AI模型的军备竞赛中
2. **技术敏捷性**：确保系统能够快速切换到更先进的AI模型，而无需重构核心系统
3. **资源优化**：将计算密集型任务外部化，降低本地硬件要求和维护成本
4. **风险分散**：避免对单一AI技术的深度依赖，提供技术选择的灵活性

### 原则二：数据优先，异步富化 (Data-First, Asynchronous Enrichment)

#### 阐述 (What)
数据的摄入与处理流程被完全解耦。原始数据（MemoryFragment）被立即捕获并存储，其深度加工和元数据"富化"过程则通过一个异步任务队列在后台执行。系统采用"立即存储，后台处理"的模式。

#### 基本原理 (Why)
异步富化架构的设计考量：
1. **系统弹性**：保证系统在高负载下的弹性和响应速度，即使用户在短时间内输入大量数据，系统也能立即接收
2. **用户体验**：用户可以立即开始使用系统，而不会因为等待耗时良久的AI API调用而被阻塞
3. **容错能力**：处理过程中的失败不会影响已存储数据的完整性，支持重试和恢复机制
4. **可扩展性**：数据摄入和处理能力可以独立扩展，适应不同的负载模式

### 原则三：安全设计 (Security by Design)

#### 阐述 (What)
所有对外部世界的网络调用，都必须通过一个名为"安全代理 (Security Proxy)"的强制性网关。此网关负责API密钥的集中管理、个人可识别信息（PII）的清理、以及统一的安全策略实施。

#### 基本原理 (Why)
安全代理设计的核心原因：
1. **数据保护**：通过单一出口点统一实施和审计安全策略，最大限度地降低敏感数据泄露的风险
2. **密钥管理**：简化API凭证的管理，集中存储和轮换外部服务的访问密钥
3. **合规要求**：满足数据保护法规要求，确保个人信息在传输前得到适当处理
4. **运维简化**：通过统一的网关简化安全策略的更新、监控和故障排查

### 原则四：用户即管理员 (User-as-Admin)

#### 阐述 (What)
系统通过一个管理界面（Admin UI）向用户完全透明地展示其内部数据状态（如配置、知识图谱），并提供直接的控制权。用户可以查看、编辑、删除自己的数据，以及配置系统参数。

#### 基本原理 (Why)
用户即管理员架构的考虑因素：
1. **建立信任**：通过让用户看到并能够管理自己的数据，将系统从一个神秘的"黑箱"转变为用户可以理解和信赖的工具
2. **数据主权**：确保用户对自己的数据拥有完全的控制权，包括查看、修改和删除的权利
3. **透明度**：提供系统内部状态的可见性，让用户了解数据如何被处理和使用
4. **个性化定制**：允许用户根据需要调整系统配置和参数，实现个性化体验

## 3.0 特色组件深度剖析 (Deep Dive into Feature Components)

### 组件名称: Security Proxy (安全代理)

#### 核心使命 (Core Mandate)
作为所有外部API调用的强制性网关，提供PII清理、密钥管理和统一的安全策略实施。

#### 所服务的架构原则 (Architectural Principle Served)
安全设计 (Security by Design)

#### 关键职责 (Key Responsibilities)
- 接收内部服务的外部API请求并验证授权
- 从配置数据库获取目标服务的API密钥和端点URL
- 对请求负载进行PII（个人可识别信息）清理，使用正则表达式和NER模型
- 转发清理后的请求到外部服务并返回响应
- 记录所有外部调用用于审计和监控
- 管理API调用频率和错误重试机制

#### 当前技术实现 (Current Technical Implementation)
- Python, FastAPI, httpx
- SQLite (API密钥存储)
- 正则表达式模式匹配
- 外部NER API集成
- 异步HTTP客户端

#### 关键接口与数据契约 (Key Interfaces & Data Contracts)
输入: POST /proxy/v1/{service_name}，包含endpoint_path和payload的JSON对象
输出: 包含status和data字段的JSON响应，或错误信息

### 组件名称: Async Enrichment Worker (异步富化工作器)

#### 核心使命 (Core Mandate)
从作业队列中获取待处理的记忆片段，并通过调用外部API为其添加丰富的元数据。

#### 所服务的架构原则 (Architectural Principle Served)
数据优先，异步富化 (Data-First, Asynchronous Enrichment)

#### 关键职责 (Key Responsibilities)
- 从Redis队列中获取富化作业任务
- 执行记忆巩固去重检查，使用LLM比较新旧记忆片段
- 通过安全代理并行调用多个外部API（嵌入向量、情感向量、实体识别、概念提取）
- 处理API调用成功和失败的情况，支持部分成功模式
- 将富化结果更新至向量数据库（Weaviate）和图数据库（Neo4j）
- 管理死信队列，处理无法恢复的失败任务
- 更新作业状态和错误信息

#### 当前技术实现 (Current Technical Implementation)
- Python, Celery, Redis (作为消息代理)
- SQLite (作业状态管理)
- 并行异步API调用
- 记忆巩固算法

#### 关键接口与数据契约 (Key Interfaces & Data Contracts)
输入: fragment_id, job_id字符串
输出: 在Weaviate中更新content_vector和emotional_resonance_vector字段，在Neo4j中创建实体和概念节点及关系，在SQLite中更新job状态

### 组件名称: Orchestrator (查询协调器)

#### 核心使命 (Core Mandate)
协调深度路径查询的执行流程，整合向量搜索、图遍历和LLM合成为用户洞察。

#### 所服务的架构原则 (Architectural Principle Served)
API中心化推理 (API-Centric Inference)

#### 关键职责 (Key Responsibilities)
- 接收用户的洞察查询请求并创建请求上下文
- 执行查询分析，提取查询参数和检索策略
- 并行执行第一阶段数据检索：Weaviate向量相似性搜索和Neo4j图查询
- 执行重排序过程，使用轻量级LLM从N=50个候选片段中筛选K=10个最相关片段
- 构建工作记忆负载，整合检索到的片段、实体和概念
- 执行第二阶段三阶段推理链：Distill、Synthesize、Formulate
- 生成洞察的语义哈希并缓存结果到Neo4j
- 提供洞察缓存机制，避免重复计算

#### 当前技术实现 (Current Technical Implementation)
- Python, FastAPI, httpx
- 语义哈希生成（SHA256）
- 重排序算法
- 三阶段推理链
- 洞察缓存机制

#### 关键接口与数据契约 (Key Interfaces & Data Contracts)
输入: POST /query/v1/insight，包含query_text和force_regenerate的JSON对象
输出: 包含synthesis_text、相关元数据和缓存状态的结构化洞察响应

### 组件名称: Memory Consolidation System (记忆巩固系统)

#### 核心使命 (Core Mandate)
智能识别和合并重复或相似的记忆片段，避免信息冗余和重复处理。

#### 所服务的架构原则 (Architectural Principle Served)
数据优先，异步富化 (Data-First, Asynchronous Enrichment)

#### 关键职责 (Key Responsibilities)
- 为新记忆片段生成嵌入向量
- 在向量数据库中搜索相似的现有片段
- 使用LLM比较新旧记忆片段，识别关系类型
- 应用巩固决策逻辑：IDENTICAL/SUBSET标记为重复，SUPERSET更新现有内容
- 维护记忆的去重状态和关系链
- 提供记忆片段的版本管理和历史追踪

#### 当前技术实现 (Current Technical Implementation)
- Python, Celery Tasks
- 向量相似性搜索
- LLM比较算法
- 决策规则引擎
- 状态管理

#### 关键接口与数据契约 (Key Interfaces & Data Contracts)
输入: 新记忆片段的文本内容和Weaviate ID
输出: 巩固决策（create_new/consolidated_duplicate/update_and_continue）及相关的元数据

### 组件名称: Admin & Visualization UI (管理与可视化界面)

#### 核心使命 (Core Mandate)
提供用户数据管理、系统配置和知识图谱可视化的统一界面。

#### 所服务的架构原则 (Architectural Principle Served)
用户即管理员 (User-as-Admin)

#### 关键职责 (Key Responsibilities)
- 提供API密钥和策略的配置管理界面
- 显示系统状态和数据库连接信息
- 实现知识图谱的交互式可视化
- 提供节点搜索、编辑和删除功能
- 支持配置数据的CRUD操作
- 展示作业队列状态和处理统计
- 提供数据导入导出功能

#### 当前技术实现 (Current Technical Implementation)
- Python, Streamlit
- SQLite (配置存储)
- Neo4j连接器
- 图形可视化组件
- 表单和数据处理

#### 关键接口与数据契约 (Key Interfaces & Data Contracts)
输入: 用户界面交互（表单提交、按钮点击、搜索查询）
输出: 配置更新、数据展示、可视化渲染、操作确认消息

## 4.0 核心数据流 (Core Data Flows)

### 数据流一：异步富化管道 (Asynchronous Enrichment Pipeline)

```
用户输入/数据导入 → [Orchestrator] → Weaviate (status: pending) & SQLite (job_queued) 
     ↓
[Async Enrichment Worker] 从Redis队列获取作业 → 记忆巩固检查
     ↓
[Security Proxy] 清理PII并转发到外部API
     ↓
并行调用外部服务:
   - ContentVector (嵌入向量)
   - EmotionalResonanceVector (情感向量) 
   - Entities (命名实体识别)
   - Concepts & Causal Tags (概念提取)
     ↓
更新 Weaviate: content_vector, emotional_resonance_vector, enrichment_status: 'complete'
     ↓
更新 Neo4j: 创建MemoryFragment代理节点、EntityNode、ConceptNode及关系
     ↓
更新 SQLite: enrichment_queue.status = 'complete'
```

### 数据流二：深度洞察引擎 (Deep Path Insight Engine)

```
用户查询 → [Orchestrator] 创建请求上下文 → 检查洞察缓存
     ↓
Phase I - 并行数据检索:
   - Weaviate: 向量相似性搜索 (N=50候选)
   - Neo4j: 图查询和关系遍历
     ↓
重排序处理: 轻量级LLM从N=50筛选K=10最相关片段
     ↓
Phase II - 三阶段综合推理:
   1. Distill: 提取关键信息
   2. Synthesize: 综合分析
   3. Formulate: 生成洞察报告
     ↓
生成语义哈希 → 缓存结果到Neo4j (InsightNode)
     ↓
返回最终洞察结果给用户
```

---

*本文档严格遵循客观描述原则，专注于解释架构决策的技术原理和实现现状，为外部技术专家提供完整中立的技术理解基础。*
