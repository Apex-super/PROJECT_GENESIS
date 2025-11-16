# Project Genesis - 从零到运行完整指南

## 📖 这是什么？

Project Genesis 是一个智能对话管理和数据处理系统，能够帮助您将对话记录转换为结构化的知识库，并提供强大的数据分析和可视化功能。

## 🚀 首次运行前的准备

在开始使用 Project Genesis 之前，您需要安装以下两个软件：

### 1. 安装 Docker Desktop

Docker Desktop 是一个容器化平台，Project Genesis 使用它来运行数据库服务。

**安装步骤：**
1. 访问 [Docker Desktop 官网](https://www.docker.com/products/docker-desktop/)
2. 下载适合您操作系统的版本（Windows 或 macOS）
3. 运行安装程序，按照提示完成安装
4. 启动 Docker Desktop，确保它正在运行（您会在系统托盘看到 Docker 图标）

### 2. 安装 Python

Project Genesis 需要 Python 3.8 或更高版本。

**安装步骤：**
1. 访问 [Python 官网](https://www.python.org/downloads/)
2. 下载最新的 Python 版本
3. 运行安装程序，**重要：勾选"Add Python to PATH"选项**
4. 完成安装后，打开终端（Windows 按 Win+R，输入 cmd；macOS 按 Cmd+Space，输入 terminal）
5. 输入 `python --version` 检查是否安装成功

## 🔧 启动项目

### 启动步骤

1. **打开你的终端**
   - **Windows**: 按 `Win + R`，输入 `cmd`，按回车
   - **macOS**: 按 `Cmd + Space`，输入 `terminal`，按回车

2. **进入项目文件夹**
   ```bash
   cd d:\Projects\My_AI_Projects
   ```
   *（如果您的项目在不同位置，请修改路径）*

3. **创建并激活 Python 环境 (只需做一次)**
   ```bash
   python -m venv .venv
   
   # Windows:
   .\.venv\Scripts\activate
   
   # macOS/Linux:
   # source .venv/bin/activate
   ```
   
   *成功激活后，您会看到命令行前面出现 `(.venv)`*

4. **安装所有依赖 (只需做一次)**
   ```bash
   pip install -r requirements.txt
   ```
   
   *这个过程可能需要几分钟，请耐心等待*

5. **启动后端服务 (每次运行时都需要)**
   ```bash
   docker-compose up -d
   ```
   
   *这会启动 Neo4j 和 Weaviate 数据库服务，第一次启动可能需要下载镜像，请耐心等待*

6. **运行系统健康检查 (推荐)**
   
   在启动核心的富化引擎之前，请先运行我们的自动健康检查脚本，确保所有服务都已就绪：
   
   ```bash
   python -m scripts.health_check
   ```
   
   只有当您看到"✅ 所有系统检查通过"的消息时，才继续下一步。如果出现任何错误或警告，请根据提示进行修复。

7. **启动管理界面 (在这里配置 API Key)**
   ```bash
   streamlit run admin_ui/app.py
   ```
   
   *启动成功后，浏览器会自动打开管理界面页面*

## 🔑 如何配置你的 API 密钥

执行完上一步的 `streamlit run` 命令后，浏览器会自动打开一个页面。

### 配置步骤：

1. **找到配置页面**
   - 在浏览器页面中，点击 "⚙️ Configuration" 标签页

2. **添加您的第一个 API 密钥**
   
   在左侧的 "🔑 API 密钥管理" 部分：
   
   - **服务名称 (service_name)**: 填入 `openai_main`
   - **API 密钥**: 填入您自己的 OpenAI API 密钥（格式通常是 `sk-xxxx...`）
   - **目标 URL**: 填入 `https://api.openai.com/v1`
   
   然后点击 **"添加/更新密钥"** 按钮

3. **配置 API 策略**
   
   在右侧的 "📋 API 策略管理" 部分：
   
   - **任务名称 (task_name)**: 填入 `enrichment_synthesis`
   - **服务名称**: 选择 `openai_main`（您刚才添加的服务）
   - **模型 ID**: 填入 `gpt-4-turbo`
   - **优先级**: 保持默认值 `10`
   
   然后点击 **"添加/更新策略"** 按钮

4. **验证配置**
   - 您应该能在两个表格中看到刚才添加的配置
   - 左侧表格显示 API 密钥（为了安全，密钥本身不会显示）
   - 右侧表格显示 API 策略

## 🎯 如何运行核心功能（例如，创世纪迁移）

配置完 API 密钥后，您就可以运行 Project Genesis 的核心功能了。

### 运行创世纪迁移：

1. **回到你的终端**
   - 保持管理界面的浏览器页面开着
   - 切换到运行管理界面的那个终端窗口

2. **暂时停止管理界面**
   - 在终端中按 `Ctrl+C` 停止管理界面

3. **运行创世纪迁移命令**
   ```bash
   python -m scripts.genesis_migration --input genesis_final_transcript.md
   ```

4. **观察运行结果**
   - 您会看到迁移过程的详细输出
   - 成功完成后，显示迁移的文件数量和片段数量

### 重新启动管理界面

迁移完成后，您可以重新启动管理界面查看结果：
```bash
streamlit run admin_ui/app.py
```

## 🛠️ 常见问题解答

### Q: Docker 启动失败怎么办？
**A:** 确保 Docker Desktop 正在运行，并且没有被防火墙阻止。您可以尝试重启 Docker Desktop。

### Q: Python 环境激活失败？
**A:** 确保您在正确的项目目录下，并且 Python 已正确安装并添加到系统 PATH。

### Q: 管理界面无法打开？
**A:** 检查端口 8501 是否被其他程序占用。您也可以尝试使用 `streamlit run admin_ui/app.py --server.port 8502` 使用不同端口。

### Q: API 密钥配置错误？
**A:** 检查密钥格式是否正确，确保服务名称和 URL 准确无误。可以删除错误的配置后重新添加。

### Q: 迁移过程出现错误？
**A:** 检查输入文件是否存在且格式正确，确保数据库服务正常运行。

## 📞 获取帮助

如果您在安装或使用过程中遇到问题：

1. 仔细检查本指南中的每一步
2. 确保所有依赖都已正确安装
3. 检查终端中的错误信息，它们通常包含有用的提示
4. 确保 Docker Desktop 和数据库服务正在运行

## 🎉 恭喜！

如果您已经按照本指南完成了所有步骤，那么 Project Genesis 已经成功运行在您的系统上了！您现在可以：

- 通过管理界面配置 API 密钥和策略
- 处理和分析对话数据
- 使用系统的各种高级功能

开始探索 Project Genesis 的强大功能吧！
