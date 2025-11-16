#!/usr/bin/env python3
"""
最终修复验证脚本：测试序列化问题是否已解决
"""

import sqlite3
import uuid
from datetime import datetime
from celery import Celery

# 创建与 Worker 配置相同的 Celery App 实例
celery_app = Celery(
    'enrichment_worker',
    broker='redis://localhost:6379/0',
    task_serializer='json',
    result_serializer='json',
    accept_content=['json']
)

def create_simple_test_job():
    """创建一个简单的测试作业，用于验证序列化修复"""
    try:
        # 生成唯一 ID
        job_id = f"fix-test-{str(uuid.uuid4())}"
        weaviate_fragment_id = "fix-test-fragment"
        
        # 连接到数据库
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        # 创建测试作业
        cursor.execute("""
            INSERT INTO enrichment_queue 
            (job_id, weaviate_fragment_id, status, created_at, last_attempt_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            job_id,
            weaviate_fragment_id,
            'pending',
            datetime.utcnow().isoformat() + "Z",
            datetime.utcnow().isoformat() + "Z"
        ))
        
        conn.commit()
        conn.close()
        
        print(f"✅ 创建测试作业: {job_id}")
        return job_id, weaviate_fragment_id
        
    except Exception as e:
        print(f"❌ 创建测试作业失败: {e}")
        return None, None

def send_test_task(job_id, weaviate_fragment_id):
    """发送测试任务到 Worker"""
    try:
        print(f"📤 发送任务: {job_id}")
        
        # 使用 celery_app.send_task() 发送任务
        task_result = celery_app.send_task(
            'enrichment_worker.process_fragment',
            args=[job_id, weaviate_fragment_id]
        )
        
        print(f"✅ 任务发送成功，任务 ID: {task_result.id}")
        return True
        
    except Exception as e:
        print(f"❌ 发送任务失败: {e}")
        return False

def check_job_status(job_id):
    """检查作业状态"""
    try:
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT job_id, status, error_message, last_attempt_at 
            FROM enrichment_queue 
            WHERE job_id = ?
        """, (job_id,))
        
        result = cursor.fetchone()
        conn.close()
        
        if result:
            print(f"📊 作业状态: {result[1]}")
            if result[2]:
                print(f"❌ 错误信息: {result[2]}")
            return result[1]
        else:
            print("❌ 未找到作业")
            return None
            
    except Exception as e:
        print(f"❌ 检查作业状态失败: {e}")
        return None

def main():
    """主测试函数"""
    print("=== 最终修复验证测试 ===")
    
    # 1. 创建测试作业
    job_id, weaviate_fragment_id = create_simple_test_job()
    if not job_id:
        print("❌ 测试失败：无法创建作业")
        return
    
    # 2. 发送任务
    if not send_test_task(job_id, weaviate_fragment_id):
        print("❌ 测试失败：无法发送任务")
        return
    
    # 3. 等待并检查状态
    print("⏳ 等待任务处理...")
    import time
    for i in range(10):  # 等待最多 10 秒
        time.sleep(1)
        status = check_job_status(job_id)
        if status == 'processing':
            print(f"🔄 第 {i+1} 秒：任务正在处理...")
        elif status == 'complete':
            print("🎉 测试成功！任务已完成处理")
            return
        elif status == 'failed':
            print("❌ 测试失败：任务处理失败")
            return
        elif status == 'dispatched':
            print(f"📤 第 {i+1} 秒：任务已发送，等待处理...")
    
    print("⚠️ 测试超时：任务未在预期时间内完成")
    
    # 最终检查
    final_status = check_job_status(job_id)
    if final_status == 'processing':
        print("❌ 序列化问题可能仍然存在：任务卡在 processing 状态")
    else:
        print(f"📊 最终状态：{final_status}")

if __name__ == "__main__":
    main()
