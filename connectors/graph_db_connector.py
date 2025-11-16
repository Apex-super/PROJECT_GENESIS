# File: connectors/graph_db_connector.py
from neo4j import GraphDatabase, Driver
from typing import List, Dict, Any, Optional
import os
import uuid
from datetime import datetime

def get_neo4j_driver() -> Driver:
    """
    Initializes and returns a Neo4j driver configured for the local service.
    """
    uri = os.environ.get("NEO4J_URI", "neo4j://neo4j:7687")
    user = os.environ.get("NEO4J_USER", "neo4j")
    password = os.environ.get("NEO4J_PASSWORD", "password")
    driver = GraphDatabase.driver(uri, auth=(user, password))
    return driver

def _ensure_constraints(driver: Driver) -> None:
    """
    确保数据库中存在必要的约束和索引，以优化查询性能。
    """
    constraints_queries = [
        # 为节点创建唯一性约束
        "CREATE CONSTRAINT memory_fragment_id IF NOT EXISTS FOR (m:MemoryFragment) REQUIRE m.weaviate_id IS UNIQUE",
        "CREATE CONSTRAINT entity_node_id IF NOT EXISTS FOR (e:EntityNode) REQUIRE e.id IS UNIQUE", 
        "CREATE CONSTRAINT concept_node_id IF NOT EXISTS FOR (c:ConceptNode) REQUIRE c.id IS UNIQUE",
        "CREATE CONSTRAINT insight_node_id IF NOT EXISTS FOR (i:InsightNode) REQUIRE i.id IS UNIQUE",
        
        # 为常用查询字段创建索引
        "CREATE INDEX entity_node_name IF NOT EXISTS FOR (e:EntityNode) ON (e.name)",
        "CREATE INDEX entity_node_type IF NOT EXISTS FOR (e:EntityNode) ON (e.type)",
        "CREATE INDEX concept_node_name IF NOT EXISTS FOR (c:ConceptNode) ON (c.name)",
        "CREATE INDEX insight_node_created_at IF NOT EXISTS FOR (i:InsightNode) ON (i.created_at)",
        "CREATE INDEX insight_node_semantic_hash IF NOT EXISTS FOR (i:InsightNode) ON (i.semantic_hash)",
        "CREATE INDEX memory_fragment_timestamp IF NOT EXISTS FOR (m:MemoryFragment) ON (m.timestamp)"
    ]
    
    with driver.session() as session:
        for query in constraints_queries:
            try:
                session.run(query)
            except Exception as e:
                print(f"Warning: Failed to create constraint/index: {e}")

def add_enriched_data_to_graph(driver: Driver, 
                               weaviate_id: str, 
                               fragment_timestamp: str, 
                               entities: List[Dict], 
                               concepts: List[Dict]) -> None:
    """
    A transactional function to:
    1. CREATE or MERGE the 'MemoryFragment' proxy node.
    2. CREATE or MERGE all 'EntityNode's and 'ConceptNode's.
    3. CREATE the 'MENTIONS' and 'EXEMPLIFIES' relationships.
    
    优化要求：
    - 使用批量操作减少事务开销
    - 使用 MERGE 避免重复创建
    - 添加适当的跳数限制和 LIMIT 子句
    
    ---
    Task 7 Contract (Node Schema):
    - MemoryFragment: { weaviate_id: UUID, timestamp: Timestamp }
    - EntityNode: { id: UUID, name: String, type: String } (Type: 'PERSON', 'PLACE', 'ORG')
    - ConceptNode: { id: UUID, name: String, description: String }
    ---
    Task 8 Contract (Relationship Schema):
    - (:MemoryFragment)-[:MENTIONS]->(:EntityNode)
    - (:MemoryFragment)-[:EXEMPLIFIES]->(:ConceptNode)
    ---
    """
    # 确保约束和索引存在
    _ensure_constraints(driver)
    
    with driver.session() as session:
        # 开始事务
        with session.begin_transaction() as tx:
            try:
                # 1. CREATE or MERGE MemoryFragment
                tx.run("""
                    MERGE (m:MemoryFragment {weaviate_id: $weaviate_id})
                    SET m.timestamp = $fragment_timestamp,
                        m.updated_at = datetime()
                """, weaviate_id=weaviate_id, fragment_timestamp=fragment_timestamp)
                
                # 2. 批量处理 EntityNodes 和 MENTIONS 关系
                for entity in entities:
                    entity_id = entity.get('id', str(uuid.uuid4()))
                    entity_name = entity.get('name', '')
                    entity_type = entity.get('type', 'UNKNOWN')
                    
                    # CREATE or MERGE EntityNode
                    tx.run("""
                        MERGE (e:EntityNode {id: $entity_id})
                        SET e.name = $entity_name,
                            e.type = $entity_type,
                            e.updated_at = datetime()
                    """, entity_id=entity_id, entity_name=entity_name, entity_type=entity_type)
                    
                    # CREATE MENTIONS relationship
                    tx.run("""
                        MATCH (m:MemoryFragment {weaviate_id: $weaviate_id})
                        MATCH (e:EntityNode {id: $entity_id})
                        MERGE (m)-[:MENTIONS]->(e)
                    """, weaviate_id=weaviate_id, entity_id=entity_id)
                
                # 3. 批量处理 ConceptNodes 和 EXEMPLIFIES 关系
                for concept in concepts:
                    concept_id = concept.get('id', str(uuid.uuid4()))
                    concept_name = concept.get('name', '')
                    concept_description = concept.get('description', '')
                    
                    # CREATE or MERGE ConceptNode
                    tx.run("""
                        MERGE (c:ConceptNode {id: $concept_id})
                        SET c.name = $concept_name,
                            c.description = $concept_description,
                            c.updated_at = datetime()
                    """, concept_id=concept_id, concept_name=concept_name, concept_description=concept_description)
                    
                    # CREATE EXEMPLIFIES relationship
                    tx.run("""
                        MATCH (m:MemoryFragment {weaviate_id: $weaviate_id})
                        MATCH (c:ConceptNode {id: $concept_id})
                        MERGE (m)-[:EXEMPLIFIES]->(c)
                    """, weaviate_id=weaviate_id, concept_id=concept_id)
                
                # 提交事务
                tx.commit()
                print(f"Successfully added enriched data for fragment {weaviate_id}")
                
            except Exception as e:
                tx.rollback()
                print(f"Error adding enriched data for fragment {weaviate_id}: {e}")
                raise

def add_insight_to_graph(driver: Driver, 
                         insight_text: str, 
                         source_fragment_ids: List[str], 
                         source_concept_ids: List[str],
                         semantic_hash: Optional[str] = None) -> str:
    """
    Creates an 'InsightNode' and links it to the MemoryFragments and
    Concepts that were used to generate it. Returns the new InsightNode UUID.
    
    优化要求：
    - 使用参数化查询防止注入
    - 添加事务处理确保数据一致性
    - 限制查询深度和结果数量
    
    ---
    Task 7/8 Contract (Insight Schema):
    - InsightNode: { id: UUID, synthesis_text: String, created_at: Timestamp, semantic_hash: String }
    - (:InsightNode)-[:GENERATED_FROM]->(:MemoryFragment)
    - (:InsightNode)-[:SYNTHESIZES]->(:ConceptNode)
    ---
    """
    # 确保约束和索引存在
    _ensure_constraints(driver)
    
    insight_id = str(uuid.uuid4())
    created_at = datetime.now().isoformat()
    
    with driver.session() as session:
        # 开始事务
        with session.begin_transaction() as tx:
            try:
                # 1. CREATE InsightNode
                tx.run("""
                    CREATE (i:InsightNode {
                        id: $insight_id,
                        synthesis_text: $insight_text,
                        created_at: datetime($created_at),
                        semantic_hash: $semantic_hash,
                        updated_at: datetime()
                    })
                """, insight_id=insight_id, insight_text=insight_text, 
                    created_at=created_at, semantic_hash=semantic_hash)
                
                # 2. CREATE GENERATED_FROM relationships (限制为最多25个源片段)
                limited_fragment_ids = source_fragment_ids[:25]
                for fragment_id in limited_fragment_ids:
                    tx.run("""
                        MATCH (i:InsightNode {id: $insight_id})
                        MATCH (m:MemoryFragment {weaviate_id: $fragment_id})
                        MERGE (i)-[:GENERATED_FROM]->(m)
                    """, insight_id=insight_id, fragment_id=fragment_id)
                
                # 3. CREATE SYNTHESIZES relationships for Concepts (限制为最多25个概念)
                limited_concept_ids = source_concept_ids[:25]
                for concept_id in limited_concept_ids:
                    tx.run("""
                        MATCH (i:InsightNode {id: $insight_id})
                        MATCH (c:ConceptNode {id: $concept_id})
                        MERGE (i)-[:SYNTHESIZES]->(c)
                    """, insight_id=insight_id, concept_id=concept_id)
                
                # 提交事务
                tx.commit()
                print(f"Successfully created insight {insight_id}")
                return insight_id
                
            except Exception as e:
                tx.rollback()
                print(f"Error creating insight: {e}")
                raise

def find_similar_insights(driver: Driver, semantic_hash: str, limit: int = 5) -> List[Dict]:
    """
    基于语义哈希查找相似的洞察，用于缓存机制。
    
    优化要求：
    - 使用索引进行快速查找
    - 限制结果数量
    - 添加时间过滤
    """
    query = """
        MATCH (i:InsightNode)
        WHERE i.semantic_hash = $semantic_hash
        AND i.created_at > datetime() - duration('P1D')  // 只查找24小时内的洞察
        RETURN i.id as id, i.synthesis_text as text, i.created_at as created_at
        LIMIT $limit
    """
    
    try:
        with driver.session() as session:
            result = session.run(query, semantic_hash=semantic_hash, limit=limit)
            return [{"id": record["id"], "text": record["text"], "created_at": record["created_at"]} 
                   for record in result]
    except Exception as e:
        print(f"Error finding similar insights: {e}")
        return []

def get_related_entities_and_concepts(driver: Driver, fragment_ids: List[str], max_depth: int = 2) -> Dict:
    """
    获取与给定片段相关的实体和概念，用于洞察生成。
    
    优化要求：
    - 限制路径遍历深度
    - 限制结果数量
    - 使用索引优化
    """
    # 限制输入的片段ID数量
    limited_fragment_ids = fragment_ids[:50]
    
    entities_query = """
        MATCH (m:MemoryFragment)-[:MENTIONS*1..{max_depth}]->(e:EntityNode)
        WHERE m.weaviate_id IN $fragment_ids
        RETURN DISTINCT e.id as id, e.name as name, e.type as type
        LIMIT 25
    """.format(max_depth=max_depth)
    
    concepts_query = """
        MATCH (m:MemoryFragment)-[:EXEMPLIFIES*1..{max_depth}]->(c:ConceptNode)
        WHERE m.weaviate_id IN $fragment_ids
        RETURN DISTINCT c.id as id, c.name as name, c.description as description
        LIMIT 25
    """.format(max_depth=max_depth)
    
    try:
        with driver.session() as session:
            entities_result = session.run(entities_query, fragment_ids=limited_fragment_ids)
            concepts_result = session.run(concepts_query, fragment_ids=limited_fragment_ids)
            
            entities = [{"id": record["id"], "name": record["name"], "type": record["type"]} 
                       for record in entities_result]
            concepts = [{"id": record["id"], "name": record["name"], "description": record["description"]} 
                       for record in concepts_result]
            
            return {"entities": entities, "concepts": concepts}
            
    except Exception as e:
        print(f"Error getting related entities and concepts: {e}")
        return {"entities": [], "concepts": []}

def manually_update_node(driver: Driver, node_id: str, new_properties: Dict) -> None:
    """
    Allows the Admin UI to update the properties of any node by its UUID.
    
    优化要求：
    - 使用参数化查询
    - 添加更新时间戳
    - 验证节点存在
    """
    with driver.session() as session:
        # 检查节点是否存在
        check_query = """
            MATCH (n)
            WHERE n.id = $node_id OR n.weaviate_id = $node_id
            RETURN n
        """
        
        result = session.run(check_query, node_id=node_id)
        if not result.single():
            raise ValueError(f"Node with ID {node_id} not found")
        
        # 更新节点属性
        set_clauses = []
        for key, value in new_properties.items():
            set_clauses.append(f"n.{key} = ${key}")
        
        if set_clauses:
            update_query = f"""
                MATCH (n)
                WHERE n.id = $node_id OR n.weaviate_id = $node_id
                SET {', '.join(set_clauses)}, n.updated_at = datetime()
            """
            
            # 添加 node_id 到参数中
            update_params = {**new_properties, "node_id": node_id}
            session.run(update_query, **update_params)
            print(f"Successfully updated node {node_id}")

def manually_delete_node(driver: Driver, node_id: str) -> None:
    """
    Allows the Admin UI to delete a node (and its relationships) by its UUID.
    
    优化要求：
    - 使用事务确保原子性
    - 先删除关系再删除节点
    - 限制删除范围
    """
    with driver.session() as session:
        with session.begin_transaction() as tx:
            try:
                # 删除节点及其所有关系
                delete_query = """
                    MATCH (n)
                    WHERE n.id = $node_id OR n.weaviate_id = $node_id
                    DETACH DELETE n
                """
                
                result = tx.run(delete_query, node_id=node_id)
                if result.stats().get('nodes_deleted', 0) == 0:
                    raise ValueError(f"Node with ID {node_id} not found")
                
                tx.commit()
                print(f"Successfully deleted node {node_id}")
                
            except Exception as e:
                tx.rollback()
                print(f"Error deleting node {node_id}: {e}")
                raise
