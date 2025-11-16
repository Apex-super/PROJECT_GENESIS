#!/usr/bin/env python3
"""
最小化测试：创建一个简单的任务，不依赖任何外部服务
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

def create_minimal_job():
    """创建最小化测试作业"""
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
            'minimal-test-fragment',
            'pending',
            datetime.utcnow().isoformat() + "Z"
        ))
        
        conn.commit()
        conn.close()
        
        logger.info(f"Created minimal test job: {job_id}")
        return job_id
        
    except Exception as e:
        logger.error(f"Error creating minimal test job: {e}")
        return None

def dispatch_minimal_job(job_id):
    """发送最小化测试任务"""
    try:
        logger.info(f"Dispatching minimal test job: {job_id}")
        
        # 使用 celery_app.send_task() 发送任务
        task_result = celery_app.send_task(
            'enrichment_worker.process_fragment',
            args=[job_id, 'minimal-test-fragment']
        )
        
        logger.info(f"Successfully dispatched minimal test job: {job_id}")
        return True
        
    except Exception as e:
        logger.error(f"Error dispatching minimal test job: {e}")
        return False

def monitor_job_status(job_id, max_wait=30):
    """监控作业状态变化"""
    try:
        import time
        wait_time = 0
        
        while wait_time < max_wait:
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
                logger.info(f"Job {job_id} status: {status} (after {wait_time}s)")
                
                if status != 'pending':
                    if error_message:
                        logger.info(f"Job {job_id} error: {error_message}")
                    return status
            
            time.sleep(2)
            wait_time += 2
        
        logger.warning(f"Job {job_id} still pending after {max_wait}s")
        return 'pending'
        
    except Exception as e:
        logger.error(f"Error monitoring job status: {e}")
        return None

def main():
    """主测试函数"""
    logger.info("=== Minimal Celery Test ===")
    
    # 创建最小化测试作业
    job_id = create_minimal_job()
    if not job_id:
        logger.error("Failed to create minimal test job")
        return
    
    # 发送最小化测试任务
    if not dispatch_minimal_job(job_id):
        logger.error("Failed to dispatch minimal test job")
        return
    
    # 监控作业状态
    logger.info("Monitoring job status...")
    final_status = monitor_job_status(job_id)
    
    logger.info("=== Minimal Test Complete ===")
    logger.info(f"Final status: {final_status}")

if __name__ == "__main__":
    main()
