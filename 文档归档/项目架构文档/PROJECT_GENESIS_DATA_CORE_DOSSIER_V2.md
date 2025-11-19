# 《Project Genesis: 数据核心档案 v2.0》

## 前言：档案版本
本文档描述的是项目创世纪的数据核心架构，Schema 版本: v2.0.0。

---

## 第一部分：知识库物理清单 (Knowledge Base Physical Inventory)

此部分旨在记录我们数据存储的物理层。

### 1.1 KB-1 (配置库)
**技术实现**: SQLite  
**物理文件路径**: `database/persona.db` (settings.py中的PERSONA_DB_PATH)  
**核心使命**: 存储系统配置、API凭证、作业状态和核心系统事实。

### 1.2 KB-2 (图谱库)
**技术实现**: Neo4j 5.18  
**服务地址**: `neo4j:7687` (docker-compose.yml中定义的服务名和端口)  
**核心使命**: 存储实体、概念、洞察节点及其相互关系的知识图谱。

### 1.3 KB-3 (向量库)
**技术实现**: Weaviate 1.24.1  
**服务地址**: `localhost:8080` (docker-compose.yml中定义的服务名和端口)  
**核心使命**: 存储记忆片段的语义向量和情感向量，以实现高效的相似性搜索。

---

## 第二部分：数据逻辑结构 (Data Logical Schemas)

对于此部分中的每一个数据库实体（每一张表、每一种节点、每一个类），必须强制性地追加以下内容：

### 2.1 KB-1 (SQLite) 表结构

#### 2.1.1 core_facts 表 (核心事实表)
**描述**: 存储系统核心配置和基础事实

**属性列表**:
- `key`: TEXT PRIMARY KEY - 配置项键名
- `value`: TEXT - 配置项值

**审计元数据 (强制要求)**:
- `created_at`: TIMESTAMP - 记录创建时间戳
- `updated_at`: TIMESTAMP - 记录最后修改时间戳
- `source_component`: TEXT - 写入或修改此记录的组件名称 (e.g., 'System Init', 'Admin UI')
- `trace_id`: TEXT - 用于全链路追踪的唯一ID

**数据主权字段 (强制要求)**:
- `user_visibility`: TEXT - 用户可见性 ('visible', 'hidden')
- `is_locked`: BOOLEAN - 用户锁定状态，防止AI自动修改

**索引策略**:
```sql
CREATE INDEX idx_core_facts_key ON core_facts(key);
CREATE INDEX idx_core_facts_visibility ON core_facts(user_visibility);
CREATE INDEX idx_core_facts_created_at ON core_facts(created_at);
```

#### 2.1.2 api_keys 表 (API密钥表)
**描述**: 存储外部服务的API凭证

**属性列表**:
- `service_name`: TEXT PRIMARY KEY - 服务名称 (e.g., 'openai', 'google', 'imentiv')
- `api_key`: TEXT NOT NULL - API密钥
- `target_url`: TEXT NOT NULL - 服务端点URL

**审计元数据 (强制要求)**:
- `created_at`: TIMESTAMP - 记录创建时间戳
- `updated_at`: TIMESTAMP - 记录最后修改时间戳
- `source_component`: TEXT - 写入或修改此记录的组件名称
- `trace_id`: TEXT - 用于全链路追踪的唯一ID

**数据主权字段 (强制要求)**:
- `user_visibility`: TEXT - 用户可见性 ('visible', 'hidden')
- `is_locked`: BOOLEAN - 用户锁定状态

**索引策略**:
```sql
CREATE INDEX idx_api_keys_service ON api_keys(service_name);
CREATE INDEX idx_api_keys_visibility ON api_keys(user_visibility);
```

#### 2.1.3 api_tiering_strategy 表 (API分层策略表)
**描述**: 定义不同任务的API使用策略

**属性列表**:
- `task_name`: TEXT PRIMARY KEY - 任务名称 (e.g., 'synthesis', 'enrichment', 'query_analysis')
- `service_name`: TEXT NOT NULL - 服务名称
- `model_id`: TEXT NOT NULL - 模型ID
- `priority`: INTEGER DEFAULT 10 - 优先级 (数字越小优先级越高)

**审计元数据 (强制要求)**:
- `created_at`: TIMESTAMP - 记录创建时间戳
- `updated_at`: TIMESTAMP - 记录最后修改时间戳
- `source_component`: TEXT - 写入或修改此记录的组件名称
- `trace_id`: TEXT - 用于全链路追踪的唯一ID

**索引策略**:
```sql
CREATE INDEX idx_api_tiering_task ON api_tiering_strategy(task_name);
CREATE INDEX idx_api_tiering_priority ON api_tiering_strategy(priority);
```

#### 2.1.4 enrichment_queue 表 (丰富化作业队列表)
**描述**: 管理异步丰富化作业的状态

**属性列表**:
- `job_id`: TEXT PRIMARY KEY - UUIDv4作业标识符
- `weaviate_fragment_id`: TEXT NOT NULL - Weaviate中MemoryFragment的UUID
- `status`: TEXT NOT NULL DEFAULT 'pending' - 作业状态
- `created_at`: TEXT NOT NULL - ISO 8601 UTC时间戳
- `last_attempt_at`: TEXT - 最后尝试时间 (ISO 8601 UTC)
- `error_message`: TEXT - 错误信息日志
- `job_status_details`: TEXT - JSON格式的详细状态信息

**审计元数据 (强制要求)**:
- `source_component`: TEXT - 写入或修改此记录的组件名称
- `trace_id`: TEXT - 用于全链路追踪的唯一ID

**索引策略**:
```sql
CREATE INDEX idx_enrichment_status ON enrichment_queue(status);
CREATE INDEX idx_enrichment_created_at ON enrichment_queue(created_at);
CREATE INDEX idx_enrichment_fragment_id ON enrichment_queue(weaviate_fragment_id);
```

#### 2.1.5 dead_letter_queue 表 (死信队列表)
**描述**: 存储失败的API调用，用于重试和错误分析

**属性列表**:
- `id`: INTEGER PRIMARY KEY AUTOINCREMENT - 自增主键
- `job_id`: TEXT NOT NULL - 关联的作业ID
- `failed_api_service`: TEXT NOT NULL - 失败的API服务 (e.g., 'embedding', 'erv', 'ner', 'concepts')
- `error_message`: TEXT NOT NULL - 错误信息
- `retry_count`: INTEGER DEFAULT 0 - 重试次数
- `max_retries`: INTEGER DEFAULT 3 - 最大重试次数
- `status`: TEXT NOT NULL DEFAULT 'pending' - 死信状态 ('pending', 'retrying', 'failed_permanently')
- `created_at`: TEXT NOT NULL - 创建时间 (ISO 8601 UTC)
- `last_retry_at`: TEXT - 最后重试时间 (ISO 8601 UTC)
- `payload`: TEXT - 原始请求载荷的JSON字符串

**审计元数据 (强制要求)**:
- `source_component`: TEXT - 写入或修改此记录的组件名称
- `trace_id`: TEXT - 用于全链路追踪的唯一ID

**索引策略**:
```sql
CREATE INDEX idx_dead_letter_job_id ON dead_letter_queue(job_id);
CREATE INDEX idx_dead_letter_status ON dead_letter_queue(status);
CREATE INDEX idx_dead_letter_service ON dead_letter_queue(failed_api_service);
CREATE INDEX idx_dead_letter_created_at ON dead_letter_queue(created_at);
```

### 2.2 KB-2 (Neo4j) 节点结构

#### 2.2.1 MemoryFragment 节点 (记忆片段节点)
**描述**: Weaviate中MemoryFragment在Neo4j中的代理节点

**属性列表**:
- `weaviate_id`: TEXT UNIQUE - Weaviate中的UUID
- `timestamp`: TIMESTAMP - 片段时间戳

**审计元数据 (强制要求)**:
- `created_at`: TIMESTAMP - 记录创建时间戳
- `updated_at`: TIMESTAMP - 记录最后修改时间戳
- `source_component`: TEXT - 写入或修改此记录的组件名称
- `trace_id`: TEXT - 用于全链路追踪的唯一ID

**数据主权字段 (强制要求)**:
- `user_visibility`: TEXT - 用户可见性 ('visible', 'hidden')
- `is_locked`: BOOLEAN - 用户锁定状态

**索引策略**:
```cypher
CREATE CONSTRAINT memory_fragment_id IF NOT EXISTS FOR (m:MemoryFragment) REQUIRE m.weaviate_id IS UNIQUE;
CREATE INDEX memory_fragment_timestamp IF NOT EXISTS FOR (m:MemoryFragment) ON (m.timestamp);
CREATE INDEX memory_fragment_created_at IF NOT EXISTS FOR (m:MemoryFragment) ON (m.created_at);
```

#### 2.2.2 EntityNode 节点 (实体节点)
**描述**: 命名实体的图表示

**属性列表**:
- `id`: TEXT UNIQUE - 实体唯一标识符
- `name`: TEXT - 实体名称
- `type`: TEXT - 实体类型 ('PERSON', 'PLACE', 'ORG')

**审计元数据 (强制要求)**:
- `created_at`: TIMESTAMP - 记录创建时间戳
- `updated_at`: TIMESTAMP - 记录最后修改时间戳
- `source_component`: TEXT - 写入或修改此记录的组件名称
- `trace_id`: TEXT - 用于全链路追踪的唯一ID

**索引策略**:
```cypher
CREATE CONSTRAINT entity_node_id IF NOT EXISTS FOR (e:EntityNode) REQUIRE e.id IS UNIQUE;
CREATE INDEX entity_node_name IF NOT EXISTS FOR (e:EntityNode) ON (e.name);
CREATE INDEX entity_node_type IF NOT EXISTS FOR (e:EntityNode) ON (e.type);
```

#### 2.2.3 ConceptNode 节点 (概念节点)
**描述**: 抽象概念的图表示

**属性列表**:
- `id`: TEXT UNIQUE - 概念唯一标识符
- `name`: TEXT - 概念名称
- `description`: TEXT - 概念描述

**审计元数据 (强制要求)**:
- `created_at`: TIMESTAMP - 记录创建时间戳
- `updated_at`: TIMESTAMP - 记录最后修改时间戳
- `source_component`: TEXT - 写入或修改此记录的组件名称
- `trace_id`: TEXT - 用于全链路追踪的唯一ID

**索引策略**:
```cypher
CREATE CONSTRAINT concept_node_id IF NOT EXISTS FOR (c:ConceptNode) REQUIRE c.id IS UNIQUE;
CREATE INDEX concept_node_name IF NOT EXISTS FOR (c:ConceptNode) ON (c.name);
```

#### 2.2.4 InsightNode 节点 (洞察节点)
**描述**: 深度分析生成的洞察

**属性列表**:
- `id`: TEXT UNIQUE - 洞察唯一标识符
- `synthesis_text`: TEXT - 合成文本内容
- `semantic_hash`: TEXT - 语义哈希值，用于缓存去重

**审计元数据 (强制要求)**:
- `created_at`: TIMESTAMP - 记录创建时间戳
- `updated_at`: TIMESTAMP - 记录最后修改时间戳
- `source_component`: TEXT - 写入或修改此记录的组件名称
- `trace_id`: TEXT - 用于全链路追踪的唯一ID

**数据主权字段 (强制要求)**:
- `user_visibility`: TEXT - 用户可见性 ('visible', 'hidden')
- `is_locked`: BOOLEAN - 用户锁定状态

**索引策略**:
```cypher
CREATE CONSTRAINT insight_node_id IF NOT EXISTS FOR (i:InsightNode) REQUIRE i.id IS UNIQUE;
CREATE INDEX insight_node_created_at IF NOT EXISTS FOR (i:InsightNode) ON (i.created_at);
CREATE INDEX insight_node_semantic_hash IF NOT EXISTS FOR (i:InsightNode) ON (i.semantic_hash);
```

#### 2.2.5 关系定义 (Relationship Definitions)
**MENTIONS关系**: (:MemoryFragment)-[:MENTIONS]->(:EntityNode)
**EXEMPLIFIES关系**: (:MemoryFragment)-[:EXEMPLIFIES]->(:ConceptNode)
**GENERATED_FROM关系**: (:InsightNode)-[:GENERATED_FROM]->(:MemoryFragment)
**SYNTHESIZES关系**: (:InsightNode)-[:SYNTHESIZES]->(:ConceptNode)

### 2.3 KB-3 (Weaviate) 类结构

#### 2.3.1 MemoryFragment 类 (记忆片段类)
**描述**: 对话记录和日记条目的原子单位

**属性列表**:
- `raw_text`: text - 原始文本内容
- `speaker`: text - 发言者 ('user' 或 'ai')
- `timestamp`: date - 记忆时间戳 (ISO 8601 UTC)
- `source_file`: text - 原始markdown文件名
- `enrichment_status`: text - 丰富化状态 ('pending', 'complete', 'failed', 'partially_completed')

**审计元数据 (强制要求)**:
- `created_at`: timestamp - 记录创建时间戳
- `updated_at`: timestamp - 记录最后修改时间戳
- `source_component`: text - 写入或修改此记录的组件名称
- `trace_id`: text - 用于全链路追踪的唯一ID

**数据主权字段 (强制要求)**:
- `user_visibility`: text - 用户可见性 ('visible', 'hidden')
- `is_locked`: boolean - 用户锁定状态

**索引策略**:
- 启用 `raw_text`, `speaker`, `timestamp`, `source_file`, `enrichment_status` 的倒排索引以支持过滤查询
- 启用 `created_at`, `updated_at`, `source_component` 的倒排索引

**向量化配置规范 (Vectorization Spec)**:
- **Embedding Model Fingerprint**: `text-embedding-ada-002@1.0.0`
- **Dimensions**: `1536`
- **Distance Metric**: `cosine`

**警告**: 更改上述任何配置均需要执行全量重建索引 (Re-indexing) 流程。

**向量配置**:
- `content_vector`: HNSW索引，cosine距离，用于语义相似性搜索
- `emotional_resonance_vector`: HNSW索引，cosine距离，用于情感共鸣分析

---

## 第三部分：数据生命周期与业务逻辑 (Data Lifecycle & Business Logic)

### 3.1 异步丰富化管道 (Asynchronous Enrichment Pipeline)

**流程描述**:
1. 数据摄入 → Weaviate存储 (status: pending) → SQLite作业入队
2. Celery Worker从Redis队列获取作业
3. 记忆巩固检查 → 防重复处理
4. 并行API调用 → 向量生成、实体识别、概念提取
5. 结果更新 → Weaviate向量 + Neo4j图结构
6. 状态更新 → SQLite作业完成

### 3.2 记忆巩固系统 (Memory Consolidation System)

**决策逻辑**:
- **IDENTICAL**: 标记为重复，跳过处理
- **SUPERSET**: 更新现有片段内容，继续处理
- **SUBSET**: 标记为重复，跳过处理
- **RELATED**: 创建新记忆片段
- **UNRELATED**: 创建新记忆片段

### 3.3 深度洞察引擎 (Deep Path Insight Engine)

**执行流程**:
1. **Phase I - 数据检索**: Weaviate向量搜索 (N=50) + Neo4j图查询
2. **重排序处理**: 轻量级LLM筛选 (N=50 → K=10)
3. **Phase II - 三阶段推理**: Distill → Synthesize → Formulate
4. **洞察缓存**: 语义哈希 + Neo4j存储

### 3.X 分布式一致性策略 (Distributed Consistency Strategy)

**一致性模型**: 系统遵循**最终一致性 (Eventual Consistency)**模型，接受并容忍在异步处理过程中的短暂数据不一致。

**事务边界**: 明确指出Async Enrichment Worker中，对Weaviate和Neo4j的写入操作是非事务性的。

**孤儿数据策略**: 明确当前系统缺乏自动清理机制。孤儿数据（例如，只有Weaviate中有，Neo4j中没有的记录）需要通过离线或定期的补偿任务来清理。

**补偿机制 (Compensation Mechanism)**: 定义一个名为`consistency_check()`的理论机制。该机制应被设计为在Async Worker启动时或定期执行，其职责是：

```python
def consistency_check():
    """
    跨数据库一致性检查和修复机制
    
    检查项目：
    1. Weaviate中的MemoryFragment vs Neo4j中的MemoryFragment代理节点
    2. enrichment_queue状态 vs 实际处理状态
    3. 死信队列中的永久失败项清理
    
    修复策略：
    1. 创建缺失的Neo4j节点
    2. 更新不一致的状态
    3. 标记永久失败的作业
    """
    pass
```

### 3.X+1 死信队列复活策略 (Dead Letter Queue Resurrection Strategy)

**自动重试 (Auto-Retry)**:
- 系统每日凌晨2:00自动执行死信队列重试任务
- 重试次数：最多3次 (基于`max_retries`字段)
- 指数退避：每次重试间隔递增 (1小时 → 4小时 → 24小时)

**人工干预 (Manual Intervention)**:
- Admin UI提供"死信队列管理"界面
- 支持手动重试、查看详情、强制标记为永久失败
- 提供批量操作功能

**永久墓碑 (Tombstoned)**:
- 3次重试失败后，状态标记为`failed_permanently`
- 永久失败的记录保留30天后自动清理
- 生成失败报告供管理员审查

### 3.X+2 部分完成状态精确定义 (Partial Completion State Specification)

**状态存储结构**:
```json
{
  "neo4j": "success",
  "weaviate_content": "success", 
  "weaviate_emotion": "failed",
  "embedding": "success",
  "erv": "failed",
  "ner": "success",
  "concepts": "success"
}
```

**补偿机制读取逻辑**:
```python
def read_job_status_details(job_id: str) -> dict:
    """读取作业详细状态并决定重试策略"""
    # 从job_status_details字段解析JSON
    # 识别失败的API服务
    # 生成针对性的重试任务
    pass
```

---

## 第四部分：跨组件数据契约 (Cross-Component Data Contracts)

### 4.1 Security Proxy

**作为数据出口的PII清理逻辑**:

**输入数据结构**:
```json
{
  "endpoint_path": "/v1/chat/completions",
  "payload": {
    "model": "gpt-3.5-turbo",
    "messages": [
      {
        "role": "user", 
        "content": "包含PII的原始文本内容"
      }
    ]
  }
}
```

**处理后传出结构**:
```json
{
  "status": "success",
  "data": {
    "choices": [
      {
        "message": {
          "content": "PII已清理的响应内容，[REDACTED_PERSON]等占位符"
        }
      }
    ]
  }
}
```

**PII清理规则**:
- 邮箱地址 → `[REDACTED_EMAIL]`
- UUID → `[REDACTED_UUID]`
- ISO8601时间戳 → `[REDACTED_TIMESTAMP]`
- NER识别的PERSON → `[REDACTED_PERSON]`
- NER识别的ORG → `[REDACTED_ORG]`
- NER识别的GPE → `[REDACTED_LOCATION]`

### 4.2 Orchestrator

**输入数据契约** - `/query/v1/insight`端点:

**请求体结构**:
```json
{
  "query_text": "用户的深度查询内容",
  "force_regenerate": false
}
```

**输出数据契约** - 响应体结构:
```json
{
  "status": "success",
  "cached": false,
  "insight_id": "uuid-v4",
  "synthesis_text": "深度洞察合成结果",
  "created_at": "2024-01-01T00:00:00Z",
  "semantic_hash": "sha256-hash",
  "source_fragments": [
    {
      "id": "fragment-uuid",
      "relevance_score": 0.95
    }
  ]
}
```

**内部查询结构**:

**Weaviate典型查询**:
```python
# 向量相似性搜索 (N=50)
results = collection.query.near_vector(
    near_vector=query_embedding,
    limit=50,
    return_metadata=["score", "id"]
)
```

**Neo4j典型查询**:
```cypher
// 相关实体和概念查询 (深度限制2)
MATCH (m:MemoryFragment)-[:MENTIONS*1..2]->(e:EntityNode)
WHERE m.weaviate_id IN $fragment_ids
RETURN DISTINCT e.id, e.name, e.type
LIMIT 25
```

---

## 第五部分：版本控制与迁移 (Versioning & Migration)

### 5.1 Schema 版本控制

明确指出，任何对本文档第二部分（数据逻辑结构）的变更，都必须导致Schema版本号的提升（遵循语义化版本控制）：

- **主版本 (X.0.0)**: 破坏性变更，需要迁移脚本
- **次版本 (X.Y.0)**: 新增字段或索引，向后兼容
- **修订版本 (X.Y.Z)**: Bug修复或文档更新

### 5.2 迁移脚本要求

规定任何破坏性的Schema变更，都必须伴随一个独立的、经过测试的迁移脚本 (`migration_vX_to_vY.py`)。

**迁移脚本模板**:
```python
def migrate_database():
    """从vX.X.X迁移到vY.Y.Y"""
    # 1. 备份当前数据库
    # 2. 执行ALTER TABLE或CREATE TABLE
    # 3. 数据迁移和转换
    # 4. 验证数据完整性
    # 5. 更新版本标记
    pass
```

### 5.3 遗留数据策略 (Legacy Data Policy)

定义处理旧版本（例如v1.0）数据的策略。

**映射规则**:
- v1.0的`status`字段 → v2.0的`status` + `job_status_details`
- v1.0的`error_message` → v2.0的`job_status_details` JSON结构
- v1.0无审计字段 → v2.0添加默认审计信息

**默认值填充**:
- 新增加的字段（如`safety_context`）对于旧数据应填充默认值：
  - `created_at`: 迁移执行时间
  - `updated_at`: 迁移执行时间
  - `source_component`: `'migration_v1_to_v2'`
  - `trace_id`: 生成新的UUID
  - `user_visibility`: `'legacy_visible'`
  - `is_locked`: `false`

**标记**: 规定所有从旧版本迁移的数据，都必须被打上一个明确的标记：
- 在`source_component`字段中包含迁移版本信息
- 添加`is_legacy_data = true`标记（如果需要）

### 5.X+1 幽灵资产处置 (Ghost Asset Disposition)

**调查 (Investigate)**:
`core_facts`表用于存储系统基础配置，包括：
- AI身份信息 (`ai_name`, `user_name`)
- 核心指令 (`core_directive_1`, `core_directive_2`)
- 系统运行时配置

**判决 (Verdict)**: **收编 (Adopt)**
`core_facts`表是一个隐藏但核心的系统功能，必须被正式纳入v2.0架构。

**处置方案**:
1. **架构收编**: 将`core_facts`表正式纳入第二部分数据逻辑结构
2. **字段增强**: 添加完整的审计元数据和数据主权字段
3. **功能定义**: 明确其在系统配置管理中的正式角色
4. **API支持**: 为Admin UI提供完整的CRUD接口
5. **安全加固**: 实施字段级别的访问控制和加密存储

---

## 附录：关键配置参数

### A. 向量配置参数
```yaml
weaviate:
  vector_dimensions: 1536
  distance_metric: cosine
  embedding_model: text-embedding-ada-002@1.0.0
  hnsw:
    m: 16
    ef_construction: 64
```

### B. 一致性检查参数
```yaml
consistency:
  check_interval: "0 2 * * *"  # 每日凌晨2点
  max_retry_attempts: 3
  orphan_data_ttl: 2592000  # 30天
  batch_size: 100
```

### C. 死信队列参数
```yaml
dead_letter_queue:
  max_retries: 3
  retry_backoff: [3600, 14400, 86400]  # 1h, 4h, 24h
  permanent_failure_ttl: 2592000  # 30天
  auto_retry_enabled: true
```

---

**文档版本**: v2.0.0  
**最后更新**: 2024-01-17  
**审核状态**: 待审核  
**下一版本**: v2.1.0 (计划中的性能优化)
