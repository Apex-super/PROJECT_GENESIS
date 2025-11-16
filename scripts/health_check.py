#!/usr/bin/env python3
"""
Project Genesis 系统预启动健康检查脚本

在启动核心的 Enrichment Worker 之前，此脚本会检查所有依赖服务和配置
是否处于健康、可用的状态，并提供清晰的报告。
"""

import sqlite3
import sys
import redis
from python_on_whales import DockerClient
from pathlib import Path

# 颜色代码用于输出格式化
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    BOLD = '\033[1m'
    ENDC = '\033[0m'

# 需要检查的 Docker 服务
REQUIRED_SERVICES = ['neo4j-db', 'weaviate-db', 'redis-broker']

def check_docker_services():
    """
    检查 Docker 服务状态
    
    Returns:
        tuple: (success: bool, messages: list)
    """
    success = True
    messages = []
    
    try:
        docker = DockerClient()
        running_containers = docker.container.list()
        running_container_names = [container.name for container in running_containers]
        
        for service_name in REQUIRED_SERVICES:
            if service_name in running_container_names:
                messages.append(f"{Colors.GREEN}✅{Colors.ENDC} {service_name}: Running")
            else:
                success = False
                messages.append(f"{Colors.RED}❌{Colors.ENDC} 错误： {service_name} 容器未在运行。请先执行 `docker-compose up -d`。")
                
    except Exception as e:
        success = False
        messages.append(f"{Colors.RED}❌{Colors.ENDC} 无法连接到 Docker：{str(e)}")
    
    return success, messages

def check_sqlite_database():
    """
    检查 SQLite 数据库和核心表
    
    Returns:
        tuple: (success: bool, messages: list)
    """
    success = True
    messages = []
    db_path = "persona.db"
    
    try:
        # 检查数据库文件是否存在
        if not Path(db_path).exists():
            success = False
            messages.append(f"{Colors.RED}❌{Colors.ENDC} 错误： {db_path} 文件不存在。请先运行初始化脚本。")
            return success, messages
        
        # 连接到数据库
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 检查数据库连接
        messages.append(f"{Colors.GREEN}✅{Colors.ENDC} {db_path}: 可访问")
        
        # 检查 api_keys 表
        try:
            cursor.execute("SELECT COUNT(*) FROM api_keys")
            api_keys_count = cursor.fetchone()[0]
            
            if api_keys_count == 0:
                success = False
                messages.append(f"{Colors.YELLOW}⚠️{Colors.ENDC} 警告： api_keys 表为空。在 Worker 运行前，请通过 Admin UI 配置至少一个 API 密钥。")
            else:
                messages.append(f"{Colors.GREEN}✅{Colors.ENDC} api_keys: 存在 (包含 {api_keys_count} 个条目)")
                
        except sqlite3.OperationalError:
            success = False
            messages.append(f"{Colors.RED}❌{Colors.ENDC} 错误： api_keys 表不存在。请先运行初始化脚本。")
        
        # 检查 api_tiering_strategy 表
        try:
            cursor.execute("SELECT COUNT(*) FROM api_tiering_strategy")
            tiering_count = cursor.fetchone()[0]
            
            if tiering_count == 0:
                success = False
                messages.append(f"{Colors.YELLOW}⚠️{Colors.ENDC} 警告： api_tiering_strategy 表为空。请配置 API 策略以确保 Worker 能为任务找到正确的模型。")
            else:
                messages.append(f"{Colors.GREEN}✅{Colors.ENDC} api_tiering_strategy: 存在 (包含 {tiering_count} 个条目)")
                
        except sqlite3.OperationalError:
            success = False
            messages.append(f"{Colors.RED}❌{Colors.ENDC} 错误： api_tiering_strategy 表不存在。请先运行初始化脚本。")
        
        conn.close()
        
    except sqlite3.Error as e:
        success = False
        messages.append(f"{Colors.RED}❌{Colors.ENDC} 无法连接到 SQLite 数据库：{str(e)}")
    
    return success, messages

def check_celery_broker_connection():
    """
    检查 Celery Broker (Redis) 连接
    
    Returns:
        tuple: (success: bool, messages: list)
    """
    success = True
    messages = []
    redis_url = "redis://localhost:6379"
    
    try:
        r = redis.Redis.from_url(redis_url)
        # 尝试 PING 命令测试连接
        if r.ping():
            messages.append(f"{Colors.GREEN}✅{Colors.ENDC} Redis at {redis_url}: 连接成功")
        else:
            success = False
            messages.append(f"{Colors.RED}❌{Colors.ENDC} 错误： 无法连接到 Redis Broker。请确保 Redis 容器正在运行，并且端口 6379 可访问。")
            
    except redis.ConnectionError as e:
        success = False
        messages.append(f"{Colors.RED}❌{Colors.ENDC} 错误： 无法连接到 Redis Broker：{str(e)}")
    except Exception as e:
        success = False
        messages.append(f"{Colors.RED}❌{Colors.ENDC} 错误： Redis 连接测试失败：{str(e)}")
    
    return success, messages

def main():
    """
    主函数：执行所有健康检查并生成报告
    """
    print(f"{Colors.BOLD}{Colors.BLUE}[ Project Genesis System Health Check ]{Colors.ENDC}")
    print()
    
    all_checks_passed = True
    
    # 1. 检查 Docker 服务
    print(f"{Colors.BOLD}- 检查 Docker 服务...{Colors.ENDC}")
    docker_success, docker_messages = check_docker_services()
    for message in docker_messages:
        print(f"  {message}")
    if not docker_success:
        all_checks_passed = False
    print()
    
    # 2. 检查 SQLite 数据库
    print(f"{Colors.BOLD}- 检查 SQLite 数据库...{Colors.ENDC}")
    db_success, db_messages = check_sqlite_database()
    for message in db_messages:
        print(f"  {message}")
    if not db_success:
        all_checks_passed = False
    print()
    
    # 3. 检查 Celery Broker 连接
    print(f"{Colors.BOLD}- 检查 Celery Broker 连接...{Colors.ENDC}")
    redis_success, redis_messages = check_celery_broker_connection()
    for message in redis_messages:
        print(f"  {message}")
    if not redis_success:
        all_checks_passed = False
    print()
    
    # 最终结果
    print(f"{Colors.BOLD}---{Colors.ENDC}")
    if all_checks_passed:
        print(f"{Colors.GREEN}{Colors.BOLD}✅ 所有系统检查通过。Project Genesis 已准备就绪。{Colors.ENDC}")
        print()
        return 0
    else:
        print(f"{Colors.RED}{Colors.BOLD}❌ 系统检查发现问题。请根据上述提示修复问题后重新运行检查。{Colors.ENDC}")
        print()
        return 1

if __name__ == "__main__":
    sys.exit(main())
