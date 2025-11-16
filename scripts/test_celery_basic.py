#!/usr/bin/env python3
"""
基础 Celery 测试脚本：不依赖外部 API，验证 Worker 能否正常接收和处理任务
"""

import sqlite3
import logging
from datetime import datetime
from celery import Celery

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建与 Worker 配置相同的 Celery App 实例
celery_app = Celery(
    'enrichment_worker',
    broker='redis://localhost:6379/0',
    task_serializer='json',
    result_serializer='json',
    accept_content=['json']
)

def create_test_job():
    """创建一个简单的测试作业"""
    try:
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        # 生成唯一的作业 ID
        import uuid
        job_id = str(uuid.uuid4())
        
        cursor.execute("""
            INSERT INTO enrichment_queue 
            (job_id, weaviate_fragment_id, status, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            job_id,
            'test-simple-fragment',
            'pending',
            datetime.utcnow().isoformat() + "Z"
        ))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Created test job: {job_id}")
        return job_id
        
    except Exception as e:
        logger.error(f"Error creating test job: {e}")
        return None

def dispatch_test_job(job_id):
    """发送测试任务"""
    try:
        logger.info(f"Dispatching test job: {job_id}")
        
        # 使用 celery_app.send_task() 发送任务
        task_result = celery_app.send_task(
            'enrichment_worker.process_fragment',
            args=[job_id, 'test-simple-fragment']
        )
        
        logger.info(f"Successfully dispatched test job: {job_id}")
        return True
        
    except Exception as e:
        logger.error(f"Error dispatching test job: {e}")
        return False

def check_job_status(job_id):
    """检查作业状态"""
    try:
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT status, error_message 
            FROM enrichment_queue 
            WHERE job_id = ?
        """, (job_id,))
        
        result = cursor.fetchone()
        conn.close()
        
        if result:
            status, error_message = result
            logger.info(f"Job {job_id} status: {status}")
            if error_message:
                logger.info(f"Job {job_id} error: {error_message}")
            return status
        else:
            logger.warning(f"Job {job_id} not found")
            return None
            
    except Exception as e:
        logger.error(f"Error checking job status: {e}")
        return None

def main():
    """主测试函数"""
    logger.info("=== Basic Celery Test ===")
    
    # 创建测试作业
    job_id = create_test_job()
    if not job_id:
        logger.error("Failed to create test job")
        return
    
    # 发送测试任务
    if not dispatch_test_job(job_id):
        logger.error("Failed to dispatch test job")
        return
    
    # 等待几秒让 Worker 处理
    import time
    logger.info("Waiting 5 seconds for worker to process...")
    time.sleep(5)
    
    # 检查作业状态
    final_status = check_job_status(job_id)
    
    logger.info("=== Test Complete ===")
    logger.info(f"Final status: {final_status}")

if __name__ == "__main__":
    main()
