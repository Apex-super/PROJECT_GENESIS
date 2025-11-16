#!/usr/bin/env python3
"""
简化的 Worker 启动脚本：使用单线程模式避免 Windows 权限问题
"""

import os
import sys
import subprocess
import time
import logging

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def start_worker():
    """启动简化的 Celery Worker"""
    try:
        logger.info("Starting simplified Celery Worker...")
        
        # 使用单线程模式避免 Windows 权限问题
        cmd = [
            'celery',
            '-A', 'enrichment_worker.tasks',
            'worker',
            '--loglevel=info',
            '--concurrency=1',  # 使用单线程
            '--pool=solo',     # 使用 solo pool 避免多进程问题
            '--without-gossip',
            '--without-mingle',
            '--without-heartbeat'
        ]
        
        logger.info(f"Running command: {' '.join(cmd)}")
        
        # 启动 Worker
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            cwd=os.getcwd()
        )
        
        logger.info("Worker started successfully")
        
        # 实时输出日志
        while True:
            output = process.stdout.readline()
            if output == '' and process.poll() is not None:
                break
            if output:
                print(output.strip())
            
            error = process.stderr.readline()
            if error == '' and process.poll() is not None:
                break
            if error:
                print(f"ERROR: {error.strip()}")
        
        return_code = process.poll()
        logger.info(f"Worker exited with return code: {return_code}")
        
    except KeyboardInterrupt:
        logger.info("Worker stopped by user")
    except Exception as e:
        logger.error(f"Error starting worker: {e}")

if __name__ == "__main__":
    start_worker()
