# WSL 2容器化迁移指南

## 概述

本指南将指导您完成Project Genesis从Windows原生环境到WSL 2容器化环境的强制性迁移。此迁移是解决当前Windows权限错误和确保项目长期架构完整性的必要步骤。

## 阶段1：环境验证

### 1.1 验证WSL 2安装

打开PowerShell并运行以下命令：

```powershell
wsl --status
```

**预期输出应显示：**
- 默认发行版：Ubuntu（或其他Linux发行版）
- 版本：2
- WSL 2已启用

**如果未安装或版本不是2，请运行：**
```powershell
wsl --install
```

### 1.2 验证Docker Desktop配置

1. 打开Docker Desktop
2. 导航到 Settings > General
3. 确认"Use the WSL 2 based engine"复选框已启用
4. 如果未启用，请勾选并重启Docker Desktop

## 阶段2：项目文件系统迁移

### 2.1 打开WSL 2终端

在PowerShell中运行：
```powershell
wsl
```

### 2.2 迁移项目目录

在WSL 2终端中执行以下命令，将整个项目目录从Windows文件系统移动到Linux主目录：

```bash
# 创建项目目录
mkdir -p ~/projects

# 移动项目（根据您的实际路径调整源路径）
mv /mnt/d/Projects/My_AI_Projects ~/projects/genesis

# 进入新目录
cd ~/projects/genesis

# 验证文件完整性
ls -la
```

**重要说明：**
- 所有未来的工作必须在WSL 2文件系统（`~/projects/genesis`）中进行
- 跨Windows挂载点（`/mnt/...`）访问文件会导致严重的性能下降和关键的文件权限错误
- 迁移后，Windows中的VSCode应通过WSL扩展打开此目录

## 阶段3：容器化系统启动

### 3.1 验证Docker Compose配置

确保您在新目录中有以下文件：
- `docker-compose.yml`（已更新为完整的容器化配置）
- `.dockerignore`（防止镜像污染）
- 各服务的Dockerfile：
  - `orchestrator/Dockerfile`
  - `security_proxy/Dockerfile`
  - `enrichment_worker/Dockerfile`
  - `admin_ui/Dockerfile`

### 3.2 启动容器化系统

```bash
# 在项目根目录（~/projects/genesis）中执行
docker-compose up --build -d
```

### 3.3 验证服务状态

```bash
# 检查所有容器状态
docker-compose ps

# 查看服务日志
docker-compose logs orchestrator
docker-compose logs security_proxy
docker-compose logs enrichment_worker
docker-compose logs admin_ui
```

## 阶段4：新操作协议

### 4.1 系统启动

**唯一启动命令：**
```bash
docker-compose up --build -d
```

### 4.2 脚本执行

**所有脚本必须通过docker-compose exec在相应运行容器的上下文中执行：**

**Genesis迁移示例：**
```bash
docker-compose exec orchestrator python scripts/genesis_migration.py --path /app/data/source_material
```

**健康检查示例：**
```bash
docker-compose exec orchestrator python scripts/health_check.py
```

**测试执行示例：**
```bash
# 测试Worker
docker-compose exec enrichment_worker pytest

# 测试其他服务
docker-compose exec orchestrator pytest tests/
```

### 4.3 依赖管理

**禁止在主机或运行容器的shell中直接运行pip install！**

**正确流程：**
1. 手动将库名称添加到`requirements.txt`
2. 重建特定容器镜像以安装新依赖：
```bash
docker-compose build <service_name>
```
3. 重启服务：
```bash
docker-compose up -d
```

### 4.4 容器调试访问

获取交互式shell：
```bash
docker-compose exec <service_name> /bin/bash
```

示例：
```bash
docker-compose exec orchestrator /bin/bash
docker-compose exec enrichment_worker /bin/bash
```

## 服务访问端点

容器化系统启动后，您可以通过以下端点访问服务：

- **Orchestrator API**: http://localhost:8000
- **Security Proxy**: http://localhost:8001
- **Admin UI**: http://localhost:8501
- **Neo4j Browser**: http://localhost:7474
- **Weaviate**: http://localhost:8080

## 故障排除

### 常见问题

1. **端口冲突**
   - 确保端口8000、8001、8501、7474、7687、8080、6379未被占用
   - 使用`netstat -tulpn | grep <port>`检查

2. **构建失败**
   - 检查Dockerfile中的复制路径是否正确
   - 确认requirements.txt在项目根目录

3. **服务启动失败**
   - 检查环境变量配置（.env文件）
   - 查看容器日志：`docker-compose logs <service>`

4. **权限问题**
   - 确保项目在WSL 2文件系统中（不在/mnt/下）
   - 检查文件权限：`ls -la`

### 数据迁移

如果您有现有的数据库数据：

```bash
# 停止容器
docker-compose down

# 备份现有数据（如果有）
cp -r /path/to/old/data ./data/

# 重启容器
docker-compose up -d
```

## 验证清单

完成迁移后，请验证：

- [ ] WSL 2正常运行
- [ ] Docker Desktop使用WSL 2引擎
- [ ] 项目已移动到`~/projects/genesis`
- [ ] 所有容器成功构建
- [ ] 所有服务正常运行
- [ ] 可以访问所有服务端点
- [ ] 可以执行脚本和测试
- [ ] 健康检查通过

## 后续步骤

迁移完成后，请：
1. 删除或备份原始Windows项目目录
2. 更新所有开发工作流程以使用新的容器化协议
3. 将此文档作为团队标准操作程序

## 技术支持

如果遇到问题：
1. 检查容器日志：`docker-compose logs <service>`
2. 验证Docker网络：`docker network ls`
3. 重置环境：`docker-compose down -v && docker-compose up --build -d`

---

**此迁移是强制性的。所有后续开发工作必须在此容器化环境中进行。**
