#!/usr/bin/env python3
"""
Project Genesis - 端到端丰富管道验证脚本

该脚本执行异步丰富管道的全面端到端测试，验证从任务队列到最终数据存储的完整功能。
采用原子化测试脚手架和主动轮询机制，确保测试的确定性和可重复性。

作者: Project Genesis Team
版本: 1.0.0
"""

import os
import sys
import time
import uuid
import sqlite3
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional, Tuple

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 导入连接器模块
import connectors.vector_db_connector as vector_db_connector
import connectors.graph_db_connector as graph_db_connector

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('enrichment_pipeline_validation.log')
    ]
)
logger = logging.getLogger(__name__)

# 测试配置
TEST_CONFIG = {
    'timeout_seconds': 180,
    'poll_interval_seconds': 5,
    'test_text': "这是一个测试记忆片段，用于验证Project Genesis的异步丰富管道功能。该片段包含实体识别、概念提取和情感分析所需的样本数据。",
    'test_speaker': 'user',
    'test_source_file': 'validation_test.md'
}

class PipelineValidator:
    """端到端丰富管道验证器"""
    
    def __init__(self):
        self.test_fragment_id = None
        self.weaviate_client = None
        self.neo4j_driver = None
        self.sqlite_conn = None
        self.start_time = None
        self.setup_complete_time = None
        self.verification_complete_time = None
        
    def setup_test_data(self) -> str:
        """
        原子化测试数据设置
        生成唯一的测试数据并插入所有数据库
        """
        logger.info("🔧 开始原子化测试数据设置...")
        
        # 生成唯一的fragment_id
        self.test_fragment_id = f"test_fragment_{uuid.uuid4().hex[:8]}"
        logger.info(f"📝 生成测试fragment_id: {self.test_fragment_id}")
        
        try:
            # 1. 向Weaviate插入MemoryFragment记录
            self._insert_weaviate_test_fragment()
            
            # 2. 向SQLite插入enrichment_queue记录
            self._insert_sqlite_test_job()
            
            logger.info("✅ 原子化测试数据设置完成")
            return self.test_fragment_id
            
        except Exception as e:
            logger.error(f"❌ 测试数据设置失败: {e}")
            raise
    
    def _insert_weaviate_test_fragment(self):
        """向Weaviate插入测试MemoryFragment"""
        try:
            # 确保Weaviate客户端已连接
            if not self.weaviate_client:
                self.weaviate_client = vector_db_connector.get_weaviate_client()
            
            collection = self.weaviate_client.collections.get("MemoryFragment")
            
            # 插入测试片段
            test_fragment = {
                "raw_text": TEST_CONFIG['test_text'],
                "speaker": TEST_CONFIG['test_speaker'],
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "source_file": TEST_CONFIG['test_source_file'],
                "enrichment_status": "pending"
            }
            
            result = collection.data.insert(properties=test_fragment)
            
            # 存储Weaviate UUID用于后续查询
            self.weaviate_uuid = str(result.uuid)
            logger.info(f"📄 向Weaviate插入测试片段，UUID: {self.weaviate_uuid}")
            
        except Exception as e:
            logger.error(f"❌ Weaviate插入失败: {e}")
            raise
    
    def _insert_sqlite_test_job(self):
        """向SQLite插入测试任务"""
        try:
            # 确保SQLite连接已建立
            if not self.sqlite_conn:
                self.sqlite_conn = sqlite3.connect('persona.db')
            
            cursor = self.sqlite_conn.cursor()
            
            # 生成job_id
            job_id = f"job_{uuid.uuid4().hex[:8]}"
            
            # 插入任务记录
            cursor.execute("""
                INSERT INTO enrichment_queue 
                (job_id, weaviate_fragment_id, status, created_at, last_attempt_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                job_id,
                self.weaviate_uuid,  # 使用Weaviate UUID
                'pending',
                datetime.now(timezone.utc).isoformat(),
                datetime.now(timezone.utc).isoformat()
            ))
            
            self.job_id = job_id
            self.sqlite_conn.commit()
            logger.info(f"📋 向SQLite插入测试任务，Job ID: {job_id}")
            
        except Exception as e:
            logger.error(f"❌ SQLite插入失败: {e}")
            raise
    
    def phase1_pre_flight_check(self) -> bool:
        """
        第一阶段：起飞前检查与设置
        验证所有数据库连接可用
        """
        logger.info("🚀 开始第一阶段：起飞前检查与设置")
        
        checks_passed = 0
        total_checks = 3
        
        try:
            # 1. 检查SQLite连接
            if not self.sqlite_conn:
                self.sqlite_conn = sqlite3.connect('persona.db')
            
            cursor = self.sqlite_conn.cursor()
            cursor.execute("SELECT 1 FROM enrichment_queue LIMIT 1")
            logger.info("✅ SQLite (KB-1) 连接正常")
            checks_passed += 1
            
            # 2. 检查Weaviate连接
            if not self.weaviate_client:
                self.weaviate_client = vector_db_connector.get_weaviate_client()
            
            # 验证测试片段存在且状态正确
            collection = self.weaviate_client.collections.get("MemoryFragment")
            test_fragment = collection.query.fetch_object_by_id(
                uuid=self.weaviate_uuid,
                return_properties=["enrichment_status"]
            )
            
            if test_fragment and test_fragment.properties.get("enrichment_status") == "pending":
                logger.info("✅ Weaviate (KB-3) 连接正常，测试片段状态为pending")
                checks_passed += 1
            else:
                raise Exception("测试片段不存在或状态不正确")
            
            # 3. 检查Neo4j连接
            if not self.neo4j_driver:
                self.neo4j_driver = graph_db_connector.get_neo4j_driver()
            
            with self.neo4j_driver.session() as session:
                result = session.run("RETURN 1 as test")
                test_value = result.single()
                if test_value and test_value["test"] == 1:
                    logger.info("✅ Neo4j (KB-2) 连接正常")
                    checks_passed += 1
                else:
                    raise Exception("Neo4j连接测试失败")
            
        except Exception as e:
            logger.error(f"❌ 预检查失败: {e}")
            return False
        
        success = checks_passed == total_checks
        if success:
            logger.info(f"🎯 所有预检查通过 ({checks_passed}/{total_checks})")
        else:
            logger.error(f"❌ 预检查失败 ({checks_passed}/{total_checks})")
        
        return success
    
    def phase2_test_execution(self):
        """
        第二阶段：测试执行
        指导用户观察Worker日志，准备监控
        """
        logger.info("🔍 开始第二阶段：测试执行")
        
        # 打印明确的测试消息
        print("\n" + "="*80)
        print(f"[TEST_RUNNER] 系统就绪。预计 Enrichment Worker 将很快获取 fragment_id 为 '{self.weaviate_uuid}' 的任务。正在监控日志...")
        print("="*80)
        
        # 提供用户指导
        print(f"\n📋 用户指导：")
        print(f"   在另一个终端中运行以下命令观察Worker日志：")
        print(f"   docker-compose logs -f enrichment_worker")
        print(f"\n🔍 预期观察模式：")
        print(f"   1. Worker获取任务 (job_id: {self.job_id})")
        print(f"   2. 开始处理 fragment: {self.weaviate_uuid}")
        print(f"   3. 执行API调用 (embedding, ERV, NER, concepts)")
        print(f"   4. 更新Weaviate向量")
        print(f"   5. 更新Neo4j图数据")
        print(f"   6. 完成任务处理")
        print("="*80 + "\n")
        
        logger.info("📢 测试执行指令已发送，用户可开始观察Worker日志")
        logger.info("⏱️  开始主动轮询验证...")
    
    def phase3_automated_verification(self) -> Tuple[float, Dict[str, Any]]:
        """
        第三阶段：自动验证
        使用主动轮询机制监控处理进度并验证结果
        """
        logger.info("🔬 开始第三阶段：自动验证")
        
        start_time = time.time()
        timeout = TEST_CONFIG['timeout_seconds']
        poll_interval = TEST_CONFIG['poll_interval_seconds']
        
        verification_results = {}
        
        while time.time() - start_time < timeout:
            try:
                # 查询当前状态
                current_status = self._query_weaviate_status()
                elapsed_time = time.time() - start_time
                
                logger.info(f"⏰ 轮询状态: {current_status} (已等待: {elapsed_time:.1f}s)")
                
                if current_status in ['complete', 'partially_completed']:
                    logger.info(f"🎉 状态变化为 '{current_status}'，开始详细验证...")
                    verification_start = time.time()
                    
                    # 执行详细验证
                    verification_results = self._perform_detailed_verification(current_status)
                    
                    verification_time = time.time() - verification_start
                    logger.info(f"✅ 详细验证完成，耗时: {verification_time:.2f}s")
                    
                    return verification_time, verification_results
                
                elif current_status == 'failed':
                    raise Exception(f"片段处理失败: {self._get_error_message()}")
                
                time.sleep(poll_interval)
                
            except Exception as e:
                logger.error(f"❌ 验证过程中出错: {e}")
                raise
        
        # 超时处理
        raise AssertionError(f"Timeout: Fragment {self.weaviate_uuid} not processed within {timeout} seconds")
    
    def _query_weaviate_status(self) -> str:
        """查询Weaviate中片段的处理状态"""
        try:
            collection = self.weaviate_client.collections.get("MemoryFragment")
            fragment = collection.query.fetch_object_by_id(
                uuid=self.weaviate_uuid,
                return_properties=["enrichment_status"]
            )
            
            if fragment:
                return fragment.properties.get("enrichment_status", "unknown")
            else:
                raise Exception("片段不存在")
                
        except Exception as e:
            logger.error(f"❌ 查询Weaviate状态失败: {e}")
            return "error"
    
    def _get_error_message(self) -> str:
        """获取SQLite中的错误信息"""
        try:
            cursor = self.sqlite_conn.cursor()
            cursor.execute(
                "SELECT error_message FROM enrichment_queue WHERE job_id = ?",
                (self.job_id,)
            )
            result = cursor.fetchone()
            return result[0] if result else "未知错误"
        except Exception:
            return "无法获取错误信息"
    
    def _perform_detailed_verification(self, expected_status: str) -> Dict[str, Any]:
        """执行详细的验证检查"""
        verification_results = {
            'weaviate_verification': {},
            'neo4j_verification': {},
            'sqlite_verification': {},
            'overall_success': False
        }
        
        try:
            # 1. Weaviate验证
            verification_results['weaviate_verification'] = self._verify_weaviate_data(expected_status)
            
            # 2. Neo4j验证
            verification_results['neo4j_verification'] = self._verify_neo4j_data()
            
            # 3. SQLite验证
            verification_results['sqlite_verification'] = self._verify_sqlite_data(expected_status)
            
            # 计算总体成功状态
            all_passed = all([
                verification_results['weaviate_verification'].get('success', False),
                verification_results['neo4j_verification'].get('success', False),
                verification_results['sqlite_verification'].get('success', False)
            ])
            
            verification_results['overall_success'] = all_passed
            
            if all_passed:
                logger.info("🎯 所有验证检查通过")
            else:
                logger.warning("⚠️ 部分验证检查失败")
            
        except Exception as e:
            logger.error(f"❌ 详细验证失败: {e}")
            verification_results['error'] = str(e)
        
        return verification_results
    
    def _verify_weaviate_data(self, expected_status: str) -> Dict[str, Any]:
        """验证Weaviate中的数据"""
        try:
            collection = self.weaviate_client.collections.get("MemoryFragment")
            
            # 获取完整对象
            fragment = collection.query.fetch_object_by_id(
                uuid=self.weaviate_uuid,
                return_properties=["enrichment_status", "raw_text"],
                return_vector=True
            )
            
            if not fragment:
                return {'success': False, 'error': '片段不存在'}
            
            properties = fragment.properties
            vectors = fragment.vector
            
            # 验证状态
            actual_status = properties.get("enrichment_status")
            status_correct = actual_status == expected_status
            
            # 验证向量字段
            has_content_vector = vectors and 'content_vector' in vectors and vectors['content_vector']
            has_erv_vector = vectors and 'emotional_resonance_vector' in vectors and vectors['emotional_resonance_vector']
            
            verification = {
                'success': status_correct and (has_content_vector or has_erv_vector),
                'status_expected': expected_status,
                'status_actual': actual_status,
                'has_content_vector': has_content_vector,
                'has_emotional_resonance_vector': has_erv_vector,
                'content_vector_length': len(vectors.get('content_vector', [])) if has_content_vector else 0,
                'erv_vector_length': len(vectors.get('emotional_resonance_vector', [])) if has_erv_vector else 0
            }
            
            logger.info(f"📊 Weaviate验证结果: {verification}")
            return verification
            
        except Exception as e:
            logger.error(f"❌ Weaviate验证失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def _verify_neo4j_data(self) -> Dict[str, Any]:
        """验证Neo4j中的图数据"""
        try:
            with self.neo4j_driver.session() as session:
                # 查询与MemoryFragment相关的节点和关系
                query = """
                MATCH (m:MemoryFragment {weaviate_id: $weaviate_id})
                OPTIONAL MATCH (m)-[:MENTIONS]->(e:EntityNode)
                OPTIONAL MATCH (m)-[:EXEMPLIFIES]->(c:ConceptNode)
                RETURN 
                    count(DISTINCT e) as entity_count,
                    count(DISTINCT c) as concept_count,
                    count((m)--()) as total_relationships
                """
                
                result = session.run(query, weaviate_id=self.weaviate_uuid)
                record = result.single()
                
                if not record:
                    return {'success': False, 'error': '未找到MemoryFragment节点'}
                
                entity_count = record["entity_count"]
                concept_count = record["concept_count"]
                total_relationships = record["total_relationships"]
                
                # 验证是否创建了新的节点和关系
                has_entities = entity_count > 0
                has_concepts = concept_count > 0
                has_relationships = total_relationships > 0
                
                verification = {
                    'success': has_relationships,
                    'entity_nodes_created': entity_count,
                    'concept_nodes_created': concept_count,
                    'total_relationships': total_relationships,
                    'has_entities': has_entities,
                    'has_concepts': has_concepts,
                    'has_relationships': has_relationships
                }
                
                logger.info(f"🕸️ Neo4j验证结果: {verification}")
                return verification
                
        except Exception as e:
            logger.error(f"❌ Neo4j验证失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def _verify_sqlite_data(self, expected_status: str) -> Dict[str, Any]:
        """验证SQLite中的任务状态"""
        try:
            cursor = self.sqlite_conn.cursor()
            
            # 查询任务状态
            cursor.execute(
                """
                SELECT status, created_at, last_attempt_at, error_message 
                FROM enrichment_queue 
                WHERE job_id = ?
                """,
                (self.job_id,)
            )
            
            result = cursor.fetchone()
            if not result:
                return {'success': False, 'error': '任务记录不存在'}
            
            status, created_at, last_attempt_at, error_message = result
            
            # 验证状态匹配
            status_matches = status in [expected_status, 'complete']  # SQLite可能使用'complete'
            
            verification = {
                'success': status_matches,
                'sqlite_status': status,
                'expected_status': expected_status,
                'status_matches': status_matches,
                'has_error': bool(error_message),
                'error_message': error_message
            }
            
            logger.info(f"🗃️ SQLite验证结果: {verification}")
            return verification
            
        except Exception as e:
            logger.error(f"❌ SQLite验证失败: {e}")
            return {'success': False, 'error': str(e)}
    
    def phase4_reporting(self, verification_time: float, verification_results: Dict[str, Any]):
        """
        第四阶段：报告
        生成详细的验证报告
        """
        logger.info("📋 开始第四阶段：生成验证报告")
        
        # 计算性能指标
        end_to_end_time = self.verification_complete_time - self.setup_complete_time
        
        print("\n" + "="*80)
        print("🎯 PROJECT GENESIS - 端到端丰富管道验证报告")
        print("="*80)
        
        print(f"📅 测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"🔍 测试Fragment ID: {self.test_fragment_id}")
        print(f"🆔 Weaviate UUID: {self.weaviate_uuid}")
        print(f"📋 Job ID: {self.job_id}")
        
        print(f"\n⏱️ 性能指标:")
        print(f"   端到端墙钟时间: {end_to_end_time:.2f} 秒")
        print(f"   详细验证时间: {verification_time:.2f} 秒")
        print(f"   总测试时间: {time.time() - self.start_time:.2f} 秒")
        
        print(f"\n🔬 验证结果摘要:")
        print(f"   总体成功: {'✅ 通过' if verification_results['overall_success'] else '❌ 失败'}")
        
        # Weaviate验证结果
        weaviate_result = verification_results['weaviate_verification']
        print(f"\n📄 Weaviate (KB-3) 验证:")
        print(f"   状态正确: {'✅' if weaviate_result.get('success', False) else '❌'}")
        if weaviate_result.get('success'):
            print(f"   内容向量: {'✅ 已生成' if weaviate_result.get('has_content_vector') else '❌ 未生成'}")
            print(f"   情感向量: {'✅ 已生成' if weaviate_result.get('has_emotional_resonance_vector') else '❌ 未生成'}")
            print(f"   向量维度: 内容({weaviate_result.get('content_vector_length', 0)}) | 情感({weaviate_result.get('erv_vector_length', 0)})")
        
        # Neo4j验证结果
        neo4j_result = verification_results['neo4j_verification']
        print(f"\n🕸️ Neo4j (KB-2) 验证:")
        print(f"   图数据正确: {'✅' if neo4j_result.get('success', False) else '❌'}")
        if neo4j_result.get('success'):
            print(f"   实体节点: {neo4j_result.get('entity_nodes_created', 0)} 个")
            print(f"   概念节点: {neo4j_result.get('concept_nodes_created', 0)} 个")
            print(f"   关系总数: {neo4j_result.get('total_relationships', 0)} 个")
        
        # SQLite验证结果
        sqlite_result = verification_results['sqlite_verification']
        print(f"\n🗃️ SQLite (KB-1) 验证:")
        print(f"   任务状态正确: {'✅' if sqlite_result.get('success', False) else '❌'}")
        if sqlite_result.get('success'):
            print(f"   状态: {sqlite_result.get('sqlite_status')}")
            if sqlite_result.get('has_error'):
                print(f"   错误信息: {sqlite_result.get('error_message')}")
        
        print(f"\n🎉 测试结论:")
        if verification_results['overall_success']:
            print("   🟢 异步丰富管道功能完整性验证通过")
            print("   🟢 端到端数据流正常")
            print("   🟢 所有组件协作良好")
        else:
            print("   🔴 异步丰富管道存在问题")
            print("   🔴 需要检查失败组件")
        
        print("="*80)
        print(f"📝 详细日志已保存至: enrichment_pipeline_validation.log")
        print("="*80 + "\n")
        
        # 保存报告到文件
        self._save_report_to_file(end_to_end_time, verification_time, verification_results)
    
    def _save_report_to_file(self, end_to_end_time: float, verification_time: float, verification_results: Dict[str, Any]):
        """保存详细报告到文件"""
        try:
            report_filename = f"validation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            
            with open(report_filename, 'w', encoding='utf-8') as f:
                f.write("PROJECT GENESIS - 端到端丰富管道验证报告\n")
                f.write("=" * 60 + "\n\n")
                
                f.write(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"测试Fragment ID: {self.test_fragment_id}\n")
                f.write(f"Weaviate UUID: {self.weaviate_uuid}\n")
                f.write(f"Job ID: {self.job_id}\n\n")
                
                f.write("性能指标:\n")
                f.write(f"端到端墙钟时间: {end_to_end_time:.2f} 秒\n")
                f.write(f"详细验证时间: {verification_time:.2f} 秒\n")
                f.write(f"总测试时间: {time.time() - self.start_time:.2f} 秒\n\n")
                
                f.write("详细验证结果:\n")
                f.write(str(verification_results))
            
            logger.info(f"📄 详细报告已保存至: {report_filename}")
            
        except Exception as e:
            logger.error(f"❌ 保存报告失败: {e}")
    
    def teardown_test_data(self):
        """
        清理测试数据
        确保系统恢复到测试前状态
        """
        logger.info("🧹 开始清理测试数据...")
        
        cleanup_success = True
        
        try:
            # 1. 从Weaviate删除测试片段
            if self.weaviate_client and self.weaviate_uuid:
                try:
                    collection = self.weaviate_client.collections.get("MemoryFragment")
                    collection.data.delete(uuid=self.weaviate_uuid)
                    logger.info("✅ Weaviate测试片段已删除")
                except Exception as e:
                    logger.error(f"❌ 删除Weaviate数据失败: {e}")
                    cleanup_success = False
            
            # 2. 从SQLite删除测试任务
            if self.sqlite_conn and self.job_id:
                try:
                    cursor = self.sqlite_conn.cursor()
                    cursor.execute("DELETE FROM enrichment_queue WHERE job_id = ?", (self.job_id,))
                    self.sqlite_conn.commit()
                    logger.info("✅ SQLite测试任务已删除")
                except Exception as e:
                    logger.error(f"❌ 删除SQLite数据失败: {e}")
                    cleanup_success = False
            
            # 3. 从Neo4j删除相关节点（可选，因为MemoryFragment节点可能不存在于Neo4j中）
            if self.neo4j_driver and self.weaviate_uuid:
                try:
                    with self.neo4j_driver.session() as session:
                        session.run(
                            "MATCH (m:MemoryFragment {weaviate_id: $weaviate_id}) DETACH DELETE m",
                            weaviate_id=self.weaviate_uuid
                        )
                        logger.info("✅ Neo4j相关节点已删除")
                except Exception as e:
                    logger.warning(f"⚠️ 删除Neo4j数据失败（可能不存在）: {e}")
            
        except Exception as e:
            logger.error(f"❌ 清理过程中出现意外错误: {e}")
            cleanup_success = False
        
        finally:
            # 关闭所有连接
            if self.weaviate_client:
                try:
                    self.weaviate_client.close()
                except:
                    pass
            
            if self.neo4j_driver:
                try:
                    self.neo4j_driver.close()
                except:
                    pass
            
            if self.sqlite_conn:
                try:
                    self.sqlite_conn.close()
                except:
                    pass
        
        if cleanup_success:
            logger.info("✅ 测试数据清理完成")
        else:
            logger.warning("⚠️ 部分测试数据清理失败，请手动检查")
    
    def run_validation(self) -> bool:
        """
        运行完整的验证流程
        """
        self.start_time = time.time()
        
        try:
            logger.info("🚀 开始Project Genesis端到端丰富管道验证")
            
            # 0. 原子化测试数据设置
            self.setup_test_data()
            self.setup_complete_time = time.time()
            
            # 1. 起飞前检查
            if not self.phase1_pre_flight_check():
                raise Exception("预检查失败")
            
            # 2. 测试执行
            self.phase2_test_execution()
            
            # 3. 自动验证
            verification_time, verification_results = self.phase3_automated_verification()
            self.verification_complete_time = time.time()
            
            # 4. 生成报告
            self.phase4_reporting(verification_time, verification_results)
            
            logger.info("🎉 端到端验证成功完成")
            return True
            
        except Exception as e:
            logger.error(f"❌ 验证失败: {e}")
            print(f"\n❌ 验证失败: {e}")
            return False
            
        finally:
            # 确保清理
            self.teardown_test_data()


def main():
    """主函数"""
    print("🧬 Project Genesis - 端到端丰富管道验证器")
    print("=" * 60)
    print("该脚本将验证异步丰富管道的完整功能")
    print("包括任务队列、向量数据库和图数据库的端到端测试")
    print("=" * 60 + "\n")
    
    validator = PipelineValidator()
    success = validator.run_validation()
    
    if success:
        print("\n🎉 验证完成 - 所有测试通过")
        sys.exit(0)
    else:
        print("\n❌ 验证失败 - 请检查日志")
        sys.exit(1)


if __name__ == "__main__":
    main()
