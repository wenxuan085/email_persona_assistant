# MCP记忆服务器部署指南

## 问题诊断总结

基于对当前MCP记忆功能配置的分析，识别出以下关键问题：

### 1. 配置问题
- **MCP服务器URL配置错误**：原始配置指向GitHub仓库（`https://github.com/modelcontextprotocol/servers/tree/main/src/memory`）
- **已修复**：`.env`文件中的`MCP_SERVER_URL`已更新为`http://localhost:8000`

### 2. 连接问题
- **MCP服务器未运行**：`localhost:8000`没有MCP记忆服务器在运行
- **降级机制激活**：系统已降级到本地存储，但MCP功能不可用

### 3. 功能问题
- **用户隔离不完整**：通过`email`字段实现基本隔离，但缺少命名空间支持
- **命名空间未使用**：`mcp_namespace`参数已定义但未在MCP服务中使用

## 解决方案

### 方案A：使用模拟MCP服务器（推荐用于开发和测试）

#### 1. 创建模拟服务器
创建`mock_mcp_server.py`：

```python
#!/usr/bin/env python3
from flask import Flask, request, jsonify
import json
import uuid
from datetime import datetime

app = Flask(__name__)

# 内存存储，按命名空间隔离
memories = {}

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "healthy", "timestamp": datetime.now().isoformat()})

@app.route('/memory', methods=['POST'])
def store_memory():
    data = request.json
    memory_id = str(uuid.uuid4())
    
    # 获取命名空间
    namespace = data.get("namespace", "default")
    if namespace not in memories:
        memories[namespace] = []
    
    # 添加ID和时间戳
    data["id"] = memory_id
    if "timestamp" not in data:
        data["timestamp"] = datetime.now().isoformat()
    
    memories[namespace].append(data)
    return jsonify({"id": memory_id, "status": "stored"})

@app.route('/memory/query', methods=['POST'])
def query_memories():
    query = request.json
    namespace = query.get("namespace", "default")
    limit = query.get("limit", 10)
    
    if namespace not in memories:
        return jsonify({"memories": []})
    
    # 过滤记忆
    filtered = memories[namespace]
    
    # 应用查询条件
    if "email" in query:
        filtered = [m for m in filtered if m.get("email") == query["email"]]
    if "type" in query:
        filtered = [m for m in filtered if m.get("type") == query["type"]]
    if "text" in query:
        text = query["text"].lower()
        filtered = [m for m in filtered if text in json.dumps(m).lower()]
    
    # 限制数量
    filtered = filtered[:limit]
    return jsonify({"memories": filtered})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
```

#### 2. 启动模拟服务器
```bash
python mock_mcp_server.py
```

#### 3. 测试连接
```bash
python test_mcp_connection.py
```

### 方案B：部署官方MCP记忆服务器

#### 1. 安装官方MCP服务器
```bash
# 克隆MCP服务器仓库
git clone https://github.com/modelcontextprotocol/servers.git
cd servers/src/memory

# 安装依赖
pip install -r requirements.txt

# 启动服务器
python server.py --port 8000
```

#### 2. 配置环境变量
在`.env`文件中设置：
```
MCP_SERVER_URL=http://localhost:8000
```

### 方案C：使用Docker部署（生产环境）

#### 1. 创建Dockerfile
```dockerfile
FROM python:3.9-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制应用代码
COPY . .

# 暴露端口
EXPOSE 8000

# 启动命令
CMD ["python", "server.py", "--host", "0.0.0.0", "--port", "8000"]
```

#### 2. 使用docker-compose
```yaml
version: '3.8'
services:
  mcp-memory:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=sqlite:///data/memories.db
    volumes:
      - ./data:/app/data
```

## 代码修复建议

### 1. 增强MCP服务以支持命名空间

修改`src/services/mcp_memory_service.py`：

```python
class MCPMemoryService:
    def __init__(self, server_url: str = "http://localhost:8000", namespace: str = None):
        """
        初始化MCP记忆服务
        
        Args:
            server_url: MCP Memory Server地址
            namespace: MCP命名空间（用于区分不同用户的记忆）
        """
        self.server_url = server_url
        self.namespace = namespace
        self.available = self._check_connection()
        
        if self.available:
            logger.info(f"MCP记忆服务连接成功: {server_url}, 命名空间: {namespace}")
        else:
            logger.warning(f"MCP记忆服务不可用: {server_url}，将使用本地存储")

    def store_memory(self, memory_data: Dict[str, Any]) -> Optional[str]:
        """存储记忆（增强版，支持命名空间）"""
        if not self.available:
            logger.debug("MCP服务不可用，跳过存储")
            return None
        
        try:
            # 确保有timestamp
            if "timestamp" not in memory_data:
                memory_data["timestamp"] = datetime.now().isoformat()
            
            # 添加命名空间
            request_data = memory_data.copy()
            if self.namespace:
                request_data["namespace"] = self.namespace
            
            response = requests.post(
                f"{self.server_url}/memory",
                json=request_data,
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                memory_id = result.get("id")
                logger.debug(f"记忆存储成功: {memory_id}")
                return memory_id
            else:
                logger.error(f"记忆存储失败: {response.status_code}, {response.text}")
                return None
                
        except requests.RequestException as e:
            logger.error(f"MCP存储请求失败: {e}")
            return None

    def retrieve_memories(self, query: Dict[str, Any], limit: int = 10) -> List[Dict[str, Any]]:
        """检索记忆（增强版，支持命名空间）"""
        if not self.available:
            logger.debug("MCP服务不可用，返回空列表")
            return []
        
        try:
            # 添加limit和命名空间参数
            query_with_params = {**query, "limit": limit}
            if self.namespace:
                query_with_params["namespace"] = self.namespace
            
            response = requests.post(
                f"{self.server_url}/memory/query",
                json=query_with_params,
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json().get("memories", [])
            else:
                logger.error(f"记忆检索失败: {response.status_code}, {response.text}")
                return []
                
        except requests.RequestException as e:
            logger.error(f"MCP检索请求失败: {e}")
            return []
```

### 2. 更新主程序以传递命名空间

修改`src/main.py`第123行：

```python
# MCP记忆服务（账户独立）
mcp_service = MCPMemoryService(
    server_url=account.mcp_server_url,
    namespace=account.mcp_namespace
)
```

### 3. 更新账户管理器配置

确保`config/users.json`中包含正确的MCP配置：

```json
{
  "users": [
    {
      "id": "user1",
      "name": "用户1",
      "api_config": {
        "mcp_server_url": "http://localhost:8000",
        "mcp_namespace": "user1_memory"
      }
    }
  ]
}
```

## 测试验证步骤

### 1. 运行连接测试
```bash
python test_mcp_connection.py
```

### 2. 运行用户隔离测试
```bash
python test_user_isolation.py
```

### 3. 运行综合测试
```bash
python diagnose_mcp_issues.py
```

## 故障排除

### 常见问题1：连接被拒绝
**症状**：`Connection refused`错误
**解决方案**：
1. 确保MCP服务器正在运行：`netstat -an | grep 8000`
2. 检查防火墙设置：`sudo ufw allow 8000`
3. 验证服务器URL：`curl http://localhost:8000/health`

### 常见问题2：命名空间不生效
**症状**：用户可以看到其他人的记忆
**解决方案**：
1. 验证MCP服务器是否支持命名空间
2. 检查`mcp_namespace`参数是否正确传递
3. 查看服务器日志确认命名空间使用

### 常见问题3：降级机制不工作
**症状**：MCP不可用时系统崩溃
**解决方案**：
1. 验证`MCPMemoryService.available`属性
2. 检查降级逻辑是否正确实现
3. 测试模拟服务器不可用场景

## 性能优化建议

### 1. 连接池
```python
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

session = requests.Session()
retry = Retry(total=3, backoff_factor=0.1)
adapter = HTTPAdapter(max_retries=retry, pool_connections=10, pool_maxsize=10)
session.mount('http://', adapter)
session.mount('https://', adapter)
```

### 2. 缓存机制
```python
from functools import lru_cache
import time

class CachedMCPMemoryService(MCPMemoryService):
    @lru_cache(maxsize=128)
    def get_user_profile(self, email: str, ttl: int = 300) -> Optional[Dict[str, Any]]:
        """带缓存的用户画像获取"""
        cache_key = f"profile_{email}"
        cached = self._cache.get(cache_key)
        
        if cached and time.time() - cached["timestamp"] < ttl:
            return cached["data"]
        
        profile = super().get_user_profile(email)
        if profile:
            self._cache[cache_key] = {
                "data": profile,
                "timestamp": time.time()
            }
        return profile
```

## 监控和日志

### 1. 健康检查端点
在MCP服务器中添加：
```python
@app.route('/metrics', methods=['GET'])
def metrics():
    return jsonify({
        "memory_count": sum(len(mems) for mems in memories.values()),
        "namespace_count": len(memories),
        "uptime": time.time() - start_time
    })
```

### 2. 客户端监控
```python
def monitor_mcp_service(service: MCPMemoryService):
    stats = service.get_statistics()
    logger.info(f"MCP服务监控: {stats}")
    
    if not service.available:
        logger.warning("MCP服务不可用，使用降级模式")
    
    # 记录性能指标
    logger.debug(f"MCP响应时间: {stats.get('response_time', 'N/A')}ms")
```

## 部署检查清单

- [ ] MCP服务器URL配置正确
- [ ] MCP服务器正在运行且可访问
- [ ] 命名空间配置正确
- [ ] 用户隔离功能测试通过
- [ ] 降级机制测试通过
- [ ] 性能测试满足要求
- [ ] 监控和日志配置完成
- [ ] 备份和恢复策略就绪

## 紧急恢复方案

如果MCP服务器完全不可用：

1. **立即措施**：系统自动降级到本地SQLite存储
2. **数据同步**：当MCP恢复时，同步本地数据到服务器
3. **回滚方案**：保留最近24小时的本地备份

## 联系支持

- **项目文档**：查看`docs/mcp_integration.md`
- **问题反馈**：创建GitHub Issue
- **紧急联系**：项目维护团队

---

*最后更新：2025-12-25*
*版本：1.0*