#!/usr/bin/env python3
"""
任务调度器脚本：从 enrichment_queue 表中读取待处理的作业并发送给 Celery Worker
使用 JSON 序列化器确保与 Worker 的通信协议一致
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

def get_pending_jobs(limit: int = 100) -> list:
    """
    从 enrichment_queue 表中获取待处理的作业
    
    Args:
        limit: 每次获取的作业数量限制
    
    Returns:
        作业列表，每个作业包含 job_id 和 weaviate_fragment_id
    """
    try:
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT job_id, weaviate_fragment_id 
            FROM enrichment_queue 
            WHERE status = 'pending' 
            ORDER BY created_at ASC 
            LIMIT ?
        """, (limit,))
        
        jobs = cursor.fetchall()
        conn.close()
        
        return [{'job_id': row[0], 'weaviate_fragment_id': row[1]} for row in jobs]
        
    except Exception as e:
        logger.error(f"Error getting pending jobs: {e}")
        return []

def update_job_status(job_id: str, status: str, error_message: str = None) -> bool:
    """
    更新作业状态
    
    Args:
        job_id: 作业 ID
        status: 新状态
        error_message: 错误信息（可选）
    
    Returns:
        更新是否成功
    """
    try:
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        update_data = {
            "status": status,
            "last_attempt_at": datetime.utcnow().isoformat() + "Z"
        }
        
        if error_message:
            update_data["error_message"] = error_message
            
        # 构建动态更新查询
        set_clauses = []
        values = []
        
        for key, value in update_data.items():
            set_clauses.append(f"{key} = ?")
            values.append(value)
        
        values.append(job_id)
        
        query = f"UPDATE enrichment_queue SET {', '.join(set_clauses)} WHERE job_id = ?"
        cursor.execute(query, values)
        
        conn.commit()
        conn.close()
        
        logger.info(f"Updated job {job_id} status to {status}")
        return True
        
    except Exception as e:
        logger.error(f"Error updating job status: {e}")
        return False

def dispatch_jobs():
    """
    主调度函数：获取待处理作业并发送给 Celery Worker
    """
    logger.info("Starting task dispatcher...")
    
    # 获取待处理的作业
    pending_jobs = get_pending_jobs()
    
    if not pending_jobs:
        logger.info("No pending jobs found")
        return
    
    logger.info(f"Found {len(pending_jobs)} pending jobs")
    
    dispatched_count = 0
    failed_count = 0
    
    for job in pending_jobs:
        job_id = job['job_id']
        weaviate_fragment_id = job['weaviate_fragment_id']
        
        try:
            logger.info(f"Dispatching job {job_id} for fragment {weaviate_fragment_id}")
            
            # 使用 celery_app.send_task() 发送任务
            # 这确保使用 App 实例上定义的序列化器
            task_result = celery_app.send_task(
                'enrichment_worker.process_fragment',  # 任务名称作为字符串
                args=[job_id, weaviate_fragment_id]
            )
            
            # 更新作业状态为 'dispatched'
            if update_job_status(job_id, 'dispatched'):
                logger.info(f"Successfully dispatched job {job_id}")
                dispatched_count += 1
            else:
                logger.error(f"Failed to update status for job {job_id}")
                failed_count += 1
                
        except Exception as e:
            logger.error(f"Error dispatching job {job_id}: {e}")
            update_job_status(job_id, 'failed', f"Dispatch error: {str(e)}")
            failed_count += 1
    
    logger.info(f"Dispatch complete: {dispatched_count} successful, {failed_count} failed")

def main():
    """
    主函数
    """
    try:
        logger.info("=== Enrichment Task Dispatcher ===")
        dispatch_jobs()
        logger.info("=== Dispatcher finished ===")
        
    except KeyboardInterrupt:
        logger.info("Dispatcher interrupted by user")
    except Exception as e:
        logger.error(f"Unexpected error in dispatcher: {e}")

if __name__ == "__main__":
    main()
