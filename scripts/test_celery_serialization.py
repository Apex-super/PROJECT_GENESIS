#!/usr/bin/env python3
"""
测试 Celery 序列化协议的脚本
用于验证任务生产者和消费者之间的序列化兼容性
"""

import sqlite3
import uuid
import time
from datetime import datetime
from celery import Celery

# 创建与 Worker 配置完全相同的 Celery App 实例
celery_app = Celery(
    'enrichment_worker',
    broker='redis://localhost:6379/0',
    task_serializer='json',
    result_serializer='json',
    accept_content=['json'],
    result_backend='redis://localhost:6379/1'  # 添加结果后端配置
)

def create_test_job():
    """
    创建一个测试作业到 enrichment_queue 表中
    """
    try:
        # 连接到 SQLite 数据库
        conn = sqlite3.connect('persona.db')
        cursor = conn.cursor()
        
        # 生成测试数据
        job_id = str(uuid.uuid4())
        test_weaviate_id = str(uuid.uuid4())
        current_time = datetime.utcnow().isoformat() + "Z"
        
        # 插入测试作业
        cursor.execute("""
            INSERT INTO enrichment_queue 
            (job_id, weaviate_fragment_id, status, created_at)
            VALUES (?, ?, ?, ?)
        """, (job_id, test_weaviate_id, 'pending', current_time))
        
        conn.commit()
        conn.close()
        
        print(f"✅ 创建测试作业成功:")
        print(f"   Job ID: {job_id}")
        print(f"   Weaviate ID: {test_weaviate_id}")
        
        return job_id, test_weaviate_id
        
    except Exception as e:
        print(f"❌ 创建测试作业失败: {e}")
        return None, None

def send_test_task(job_id: str, weaviate_id: str):
    """
    发送测试任务到 Celery Worker
    """
    try:
        print(f"📤 发送任务: {job_id}")
        
        # 使用与 dispatch_enrichment_tasks.py 相同的方法发送任务
        task_result = celery_app.send_task(
            'enrichment_worker.process_fragment',  # 任务名称
            args=[job_id, weaviate_id]         # 参数列表
        )
        
        print(f"✅ 任务发送成功:")
        print(f"   Task ID: {task_result.id}")
        print(f"   Task State: {task_result.state}")
        
        return task_result
        
    except Exception as e:
        print(f"❌ 发送任务失败: {e}")
        return None

def check_task_status(task_result, timeout=30):
    """
    检查任务执行状态
    """
    if not task_result:
        return False
        
    print(f"⏳ 监控任务状态 (最多等待 {timeout} 秒)...")
    
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        try:
            # 获取任务状态
            result = task_result.get(timeout=1)
            
            if result:
                print(f"✅ 任务执行成功!")
                print(f"   Result: {result}")
                return True
                
        except Exception as e:
            # 检查是否是超时异常
            if "TimeoutError" in str(type(e).__name__) or "timeout" in str(e).lower():
                print(f"⏳ 等待任务完成... ({int(time.time() - start_time)}s)")
                time.sleep(2)
                continue
            else:
                print(f"❌ 任务执行出错: {e}")
                return False
    
    print(f"⏰ 任务执行超时 ({timeout}s)")
    return False

def check_queue_status():
    """
    检查 Redis 队列状态
    """
    try:
        # 获取队列信息
        inspect = celery_app.control.inspect()
        
        # 检查活跃任务
        active = inspect.active()
        if active:
            print(f"📊 活跃任务: {len(active)} 个")
            for worker, tasks in active.items():
                print(f"   Worker {worker}: {len(tasks)} 个任务")
        else:
            print("📊 没有活跃任务")
        
        # 检查预定任务
        scheduled = inspect.scheduled()
        if scheduled:
            print(f"📅 预定任务: {len(scheduled)} 个")
        else:
            print("📅 没有预定任务")
        
        # 检查保留任务
        reserved = inspect.reserved()
        if reserved:
            print(f"🔒 保留任务: {len(reserved)} 个")
        else:
            print("🔒 没有保留任务")
            
    except Exception as e:
        print(f"❌ 检查队列状态失败: {e}")

def main():
    """
    主测试函数
    """
    print("🧪 Celery 序列化协议测试")
    print("=" * 50)
    
    # 1. 创建测试作业
    print("\n📝 步骤 1: 创建测试作业")
    job_id, weaviate_id = create_test_job()
    
    if not job_id:
        print("❌ 无法创建测试作业，测试终止")
        return
    
    # 2. 发送任务
    print(f"\n🚀 步骤 2: 发送任务到 Worker")
    task_result = send_test_task(job_id, weaviate_id)
    
    if not task_result:
        print("❌ 无法发送任务，测试终止")
        return
    
    # 3. 检查队列状态
    print(f"\n📊 步骤 3: 检查队列状态")
    check_queue_status()
    
    # 4. 监控任务执行
    print(f"\n⏱️  步骤 4: 监控任务执行")
    success = check_task_status(task_result)
    
    # 5. 最终状态检查
    print(f"\n🏁 步骤 5: 最终状态检查")
    check_queue_status()
    
    # 6. 总结
    print("\n" + "=" * 50)
    if success:
        print("🎉 序列化协议测试通过!")
        print("   任务生产者和消费者之间的通信正常")
        print("   Worker 可以正常接收和处理任务")
    else:
        print("❌ 序列化协议测试失败!")
        print("   可能的问题:")
        print("   1. 序列化协议不匹配")
        print("   2. Worker 未运行")
        print("   3. 网络连接问题")
        print("   4. 任务执行错误")

if __name__ == "__main__":
    main()
