# 容器化操作协议快速参考

## 🚀 系统启动
```bash
docker-compose up --build -d
```

## 📋 脚本执行
### Genesis迁移
```bash
docker-compose exec orchestrator python scripts/genesis_migration.py --path /app/data/source_material
```

### 健康检查
```bash
docker-compose exec orchestrator python scripts/health_check.py
```

### 数据库内容查看
```bash
docker-compose exec orchestrator python scripts/view_database_content.py
```

## 🧪 测试执行
### 测试Worker
```bash
docker-compose exec enrichment_worker pytest
```

### 测试系统完整性
```bash
docker-compose exec orchestrator pytest tests/test_system_integrity.py
```

### 测试特定组件
```bash
docker-compose exec orchestrator pytest test_orchestrator.py
docker-compose exec security_proxy pytest test_security_proxy.py
docker-compose exec enrichment_worker pytest test_enrichment_worker.py
```

## 🔧 依赖管理
### 添加新依赖
1. 编辑 `requirements.txt` 添加库
2. 重建特定服务：
```bash
docker-compose build <service_name>
```
3. 重启服务：
```bash
docker-compose up -d
```

### 重建所有服务
```bash
docker-compose build
docker-compose up -d
```

## 🐛 调试访问
### 获取容器Shell
```bash
docker-compose exec orchestrator /bin/bash
docker-compose exec security_proxy /bin/bash
docker-compose exec enrichment_worker /bin/bash
docker-compose exec admin_ui /bin/bash
```

### 查看日志
```bash
# 查看所有服务日志
docker-compose logs

# 查看特定服务日志
docker-compose logs orchestrator
docker-compose logs security_proxy
docker-compose logs enrichment_worker
docker-compose logs admin_ui

# 实时跟踪日志
docker-compose logs -f orchestrator
```

## 📊 系统状态
### 检查容器状态
```bash
docker-compose ps
```

### 停止系统
```bash
docker-compose down
```

### 完全重置（包括数据）
```bash
docker-compose down -v
docker-compose up --build -d
```

## 🌐 服务端点
- **Orchestrator API**: http://localhost:8000
- **Security Proxy**: http://localhost:8001
- **Admin UI**: http://localhost:8501
- **Neo4j Browser**: http://localhost:7474 (neo4j/password)
- **Weaviate**: http://localhost:8080
- **Redis**: localhost:6379

## 📁 数据持久化
### 数据备份
```bash
# 备份命名卷
docker run --rm -v genesis_neo4j_data:/data -v $(pwd):/backup ubuntu tar czf /backup/neo4j_backup.tar.gz -C /data .
docker run --rm -v genesis_weaviate_data:/data -v $(pwd):/backup ubuntu tar czf /backup/weaviate_backup.tar.gz -C /data .
docker run --rm -v genesis_redis_data:/data -v $(pwd):/backup ubuntu tar czf /backup/redis_backup.tar.gz -C /data .
```

### 数据恢复
```bash
# 恢复命名卷
docker run --rm -v genesis_neo4j_data:/data -v $(pwd):/backup ubuntu tar xzf /backup/neo4j_backup.tar.gz -C /data
docker run --rm -v genesis_weaviate_data:/data -v $(pwd):/backup ubuntu tar xzf /backup/weaviate_backup.tar.gz -C /data
docker run --rm -v genesis_redis_data:/data -v $(pwd):/backup ubuntu tar xzf /backup/redis_backup.tar.gz -C /data
```

## ⚠️ 重要提醒

### 🚫 禁止操作
- ❌ 在主机上运行 `pip install`
- ❌ 在运行容器中直接 `pip install`
- ❌ 从 Windows 文件系统 (`/mnt/...`) 访问项目文件
- ❌ 直接编辑容器内的文件

### ✅ 强制操作
- ✅ 所有依赖通过 `requirements.txt` 管理
- ✅ 所有脚本通过 `docker-compose exec` 执行
- ✅ 项目文件必须在 WSL 2 文件系统中
- ✅ 使用 `docker-compose build` 更新依赖

### 🔍 故障排除命令
```bash
# 检查网络连接
docker network ls

# 检查容器资源使用
docker stats

# 进入容器进行深度调试
docker run -it --rm --volumes-from genesis_orchestrator_1 ubuntu /bin/bash

# 清理未使用的镜像和容器
docker system prune -f
```

---
**记住：所有操作都必须在WSL 2环境中的项目目录（`~/projects/genesis`）内进行！**
