# MCP记忆存储位置和机制详细说明

## 概述

本文档详细说明电子邮件人设助手中MCP（Model Context Protocol）记忆系统的存储位置、存储机制以及不同存储层级的隔离策略。基于对当前项目代码的分析，系统采用**双重写入机制**，结合本地SQLite存储和MCP服务器存储，确保数据的高可用性和用户隔离。

## 1. 整体架构图

```mermaid
graph TB
    subgraph "客户端应用"
        A[电子邮件处理] --> B[MemoryManager]
        B --> C[本地SQLite存储]
        B --> D[MCPMemoryService]
    end
    
    subgraph "存储层"
        C --> E[data/email_history*.db]
        D --> F[MCP服务器]
        F --> G[内存存储/持久化存储]
    end
    
    subgraph "隔离机制"
        H[用户账户] --> I[命名空间隔离]
        I --> J[数据库文件隔离]
        I --> K[服务器命名空间隔离]
    end
    
    B --> H
    G --> I
```

## 2. 存储层级说明

### 2.1 本地存储层
- **位置**: `c:/Users/14266/Desktop/email_persona_assistant/data/`
- **类型**: SQLite数据库文件
- **目的**: 作为缓存和降级后备存储
- **特点**: 快速访问、离线可用、用户隔离

### 2.2 MCP服务器存储层
- **位置**: `http://localhost:8000`（模拟服务器）
- **类型**: 内存存储（可配置为持久化）
- **目的**: 长期记忆存储、跨设备同步
- **特点**: 集中管理、支持复杂查询、命名空间隔离

## 3. 具体存储位置说明

### 3.1 本地存储位置

#### 3.1.1 SQLite数据库文件
```
c:/Users/14266/Desktop/email_persona_assistant/data/
├── email_history.db                    # 默认数据库
├── email_history_default.db           # 默认用户数据库
├── email_history_mingwu_yingxing.db   # 明梧-应星账户数据库
└── memory_snapshots/                  # 记忆快照目录（预留）
```

**命名规则**:
- `email_history.db` - 主数据库（兼容旧版本）
- `email_history_{account_suffix}.db` - 按账户隔离的数据库
- 账户后缀来自`account_suffix`参数，如`mingwu_yingxing`

#### 3.1.2 数据库表结构
```sql
-- 对话历史表
CREATE TABLE conversation_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sender_email TEXT NOT NULL,
    conversation_type TEXT NOT NULL,  -- incoming, proactive, festival
    content_summary TEXT,
    ai_response TEXT,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    mcp_id TEXT  -- MCP服务器中的记录ID
);

-- 用户偏好表
CREATE TABLE user_preferences (
    email TEXT PRIMARY KEY,
    preferences_json TEXT,
    last_updated DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 人设状态表
CREATE TABLE persona_state (
    key TEXT PRIMARY KEY,
    value_json TEXT,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 回复队列表
CREATE TABLE reply_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL,
    email_id TEXT NOT NULL,
    sender_email TEXT NOT NULL,
    subject TEXT,
    body TEXT,
    received_time DATETIME,
    scheduled_reply_time DATETIME,
    actual_reply_time DATETIME,
    status TEXT DEFAULT 'pending',
    priority INTEGER DEFAULT 2,
    reply_content TEXT,
    temp_reply_sent BOOLEAN DEFAULT 0,
    merge_group_id TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

#### 3.1.3 配置文件存储位置
```
c:/Users/14266/Desktop/email_persona_assistant/config/
├── users.json                         # 用户配置（包含MCP命名空间）
├── accounts.json                      # 账户配置
└── users/                            # 用户专属配置目录
    ├── default/
    │   └── mailboxes/
    ├── mingwu/
    │   └── mailboxes/
    └── work/
        └── mailboxes/
```

### 3.2 MCP服务器存储位置

#### 3.2.1 模拟服务器存储机制
当前项目使用`mock_mcp_server.py`作为模拟服务器：

```python
# 内存存储，按命名空间隔离
memories: Dict[str, List[Dict[str, Any]]] = {}

def get_namespace(data: Dict[str, Any]) -> str:
    """从请求数据中获取命名空间"""
    return data.get("namespace", "default")
```

**存储特点**:
- 内存存储：数据存储在Python字典中，服务器重启后丢失
- 命名空间隔离：每个命名空间有独立的内存列表
- RESTful API：通过HTTP端点提供存储和查询功能

#### 3.2.2 命名空间隔离实现
```python
# 存储记忆时自动隔离
namespace = data.get("namespace", "default")
if namespace not in memories:
    memories[namespace] = []

# 查询时只返回对应命名空间的记忆
if namespace not in memories:
    return jsonify({"memories": []})
namespace_memories = memories[namespace]
```

#### 3.2.3 实际MCP服务器存储位置
根据MCP官方服务器实现，实际部署时：
- **开发环境**: 内存存储或SQLite数据库
- **生产环境**: PostgreSQL、MySQL等关系数据库
- **云部署**: 云数据库服务（如AWS RDS、Google Cloud SQL）

## 4. 存储机制详细说明

### 4.1 双重写入机制

#### 4.1.1 写入流程
```mermaid
sequenceDiagram
    participant Client as 客户端
    participant LocalDB as 本地数据库
    participant MCP as MCP服务器
    
    Client->>LocalDB: 1. 写入本地SQLite
    LocalDB-->>Client: 返回本地记录ID
    
    alt MCP服务器可用
        Client->>MCP: 2. 同步到MCP服务器
        MCP-->>Client: 返回MCP记录ID
        Client->>LocalDB: 3. 更新本地记录的MCP_ID
    else MCP服务器不可用
        Client->>Client: 记录日志，仅本地存储
    end
```

#### 4.1.2 代码实现（MemoryManager.record_conversation）
```python
def record_conversation(self, sender_email: str, conversation_type: str, 
                       content_summary: str, ai_response: str) -> str:
    # 1. 本地数据库记录
    cursor.execute('INSERT INTO conversation_history ...')
    record_id = cursor.lastrowid
    
    # 2. 如果MCP可用，同步到MCP服务器
    if self.mcp_available:
        mcp_record = {...}
        response = requests.post(f"{self.mcp_url}/memory", json=mcp_record)
        if response.status_code == 200:
            mcp_id = response.json().get("id")
            # 3. 更新本地记录的MCP ID
            cursor.execute("UPDATE conversation_history SET mcp_id = ? WHERE id = ?")
    
    return str(record_id)
```

### 4.2 降级机制

#### 4.2.1 连接检查
```python
def _check_mcp_connection(self) -> bool:
    """检查MCP服务器连接"""
    try:
        response = requests.get(f"{self.mcp_url}/health", timeout=5)
        return response.status_code == 200
    except requests.RequestException:
        return False
```

#### 4.2.2 降级处理策略
1. **连接失败时**: 自动降级到本地存储
2. **写入失败时**: 记录错误日志，继续使用本地存储
3. **读取失败时**: 从本地数据库获取数据
4. **恢复连接时**: 可手动触发数据同步

### 4.3 隔离机制

#### 4.3.1 三级隔离策略
1. **文件级隔离**: 不同用户的数据库文件分离
2. **表级隔离**: 通过`sender_email`字段区分用户
3. **命名空间隔离**: MCP服务器中的命名空间隔离

#### 4.3.2 用户到存储位置的映射
```
用户 "mingwu" (邮箱: wm141@duke.edu)
├── 本地数据库: email_history_mingwu_yingxing.db
├── MCP命名空间: "mingwu_memory" (配置在users.json)
└── 配置目录: config/users/mingwu/

用户 "default"
├── 本地数据库: email_history_default.db
├── MCP命名空间: "default"
└── 配置目录: config/users/default/
```

#### 4.3.3 配置示例
```json
{
  "users": [
    {
      "id": "mingwu",
      "name": "明梧",
      "email": "wm141@duke.edu",
      "api_config": {
        "mcp_server_url": "http://localhost:8000",
        "mcp_namespace": "mingwu_memory"
      }
    }
  ]
}
```

### 4.4 备份机制

#### 4.4.1 自动备份
- **数据库备份**: SQLite数据库文件可定期复制
- **配置备份**: 配置文件版本控制
- **记忆快照**: `data/memory_snapshots/`目录预留

#### 4.4.2 恢复策略
1. **数据库损坏**: 从备份文件恢复
2. **配置丢失**: 从版本控制恢复
3. **MCP数据丢失**: 从本地数据库重新同步

## 5. 存储位置可视化

### 5.1 完整目录结构图
```
c:/Users/14266/Desktop/email_persona_assistant/
├── data/                              # 数据存储目录
│   ├── email_history.db              # 主数据库（兼容）
│   ├── email_history_default.db      # 默认用户数据库
│   ├── email_history_mingwu_yingxing.db  # 用户隔离数据库
│   └── memory_snapshots/             # 记忆快照（预留）
├── config/                           # 配置目录
│   ├── users.json                    # 用户配置（MCP命名空间）
│   ├── accounts.json                 # 账户配置
│   └── users/                        # 用户专属配置
│       ├── default/
│       ├── mingwu/
│       └── work/
├── src/                              # 源代码
│   ├── core/memory_manager.py        # 记忆管理器
│   └── services/mcp_memory_service.py # MCP服务
├── mock_mcp_server.py                # MCP模拟服务器
└── .env                              # 环境配置（MCP_SERVER_URL）
```

### 5.2 数据库关系图
```mermaid
erDiagram
    CONVERSATION_HISTORY {
        int id PK
        string sender_email
        string conversation_type
        string content_summary
        string ai_response
        datetime timestamp
        string mcp_id
    }
    
    USER_PREFERENCES {
        string email PK
        string preferences_json
        datetime last_updated
    }
    
    PERSONA_STATE {
        string key PK
        string value_json
        datetime updated_at
    }
    
    REPLY_QUEUE {
        int id PK
        string account_id
        string email_id
        string sender_email
        string subject
        string body
        datetime received_time
        datetime scheduled_reply_time
        datetime actual_reply_time
        string status
        int priority
        string reply_content
        boolean temp_reply_sent
        string merge_group_id
        datetime created_at
        datetime updated_at
    }
    
    CONVERSATION_HISTORY ||--o{ USER_PREFERENCES : "references"
```

### 5.3 数据存储和检索流程图
```mermaid
flowchart TD
    Start[开始存储/检索] --> CheckMCP{MCP服务器可用?}
    
    CheckMCP -->|是| UseMCP[使用MCP服务器]
    CheckMCP -->|否| UseLocal[使用本地数据库]
    
    UseMCP --> StoreMCP[存储到MCP服务器]
    StoreMCP --> SyncLocal[同步到本地数据库]
    SyncLocal --> End[完成]
    
    UseLocal --> StoreLocal[存储到本地数据库]
    StoreLocal --> LogError[记录MCP不可用日志]
    LogError --> End
    
    subgraph "检索流程"
        Retrieve[检索请求] --> CheckMCP2{MCP可用?}
        CheckMCP2 -->|是| QueryMCP[从MCP查询]
        CheckMCP2 -->|否| QueryLocal[从本地查询]
        QueryMCP --> MergeResults[合并结果]
        QueryLocal --> MergeResults
        MergeResults --> Return[返回结果]
    end
```

## 6. 重点说明

### 6.1 安全性
- **用户隔离**: 通过命名空间和数据库文件实现硬隔离
- **数据加密**: SQLite数据库可配置加密（需额外库）
- **访问控制**: MCP服务器可配置认证机制
- **网络安全**: HTTPS支持（生产环境）

### 6.2 可靠性
- **双重写入**: 确保数据不丢失
- **自动降级**: MCP故障时无缝切换到本地存储
- **数据验证**: 写入前后数据完整性检查
- **错误恢复**: 连接恢复后可重新同步

### 6.3 性能
- **本地缓存**: 频繁访问的数据缓存在内存中
- **异步写入**: MCP写入可配置为异步操作
- **批量操作**: 支持批量存储和查询
- **索引优化**: 数据库表已建立关键索引

### 6.4 扩展性
- **多用户支持**: 通过命名空间轻松扩展
- **存储后端**: 可切换不同数据库后端
- **分布式部署**: MCP服务器支持集群部署
- **插件架构**: 可添加新的记忆类型和存储策略

## 7. 配置示例

### 7.1 环境配置 (.env)
```env
MCP_SERVER_URL=http://localhost:8000
TIMEZONE=Asia/Shanghai
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxx
```

### 7.2 用户配置 (config/users.json)
```json
{
  "users": [
    {
      "id": "mingwu",
      "name": "明梧",
      "email": "wm141@duke.edu",
      "api_config": {
        "mcp_server_url": "http://localhost:8000",
        "mcp_namespace": "mingwu_memory"
      }
    },
    {
      "id": "work",
      "name": "工作账户",
      "email": "work@example.com",
      "api_config": {
        "mcp_server_url": "http://localhost:8000",
        "mcp_namespace": "work_memory"
      }
    }
  ]
}
```

### 7.3 MCP服务器配置
```python
# mock_mcp_server.py 启动参数
python mock_mcp_server.py --host 0.0.0.0 --port 8000 --debug
```

## 8. 监控和维护

### 8.1 健康检查
- **本地数据库**: 定期检查文件完整性和连接
- **MCP服务器**: `/health`端点监控
- **存储空间**: 监控数据库文件大小增长

### 8.2 日志记录
- **连接日志**: MCP服务器连接状态
- **同步日志**: 数据同步成功/失败记录
- **性能日志**: 存储和检索操作耗时

### 8.3 维护操作
1. **数据库清理**: 定期清理旧记录（默认90天）
2. **备份执行**: 定时备份数据库文件
3. **数据迁移**: 用户数据迁移工具
4. **性能优化**: 数据库索引重建

## 总结

MCP记忆存储系统采用**双重写入+降级备用**的架构设计，通过**三级隔离策略**确保用户数据安全。本地SQLite数据库提供快速访问和离线支持，MCP服务器提供集中管理和长期存储。系统具有高可用性、可扩展性和良好的故障恢复能力。

**关键特点**:
1. **位置透明**: 应用层无需关心具体存储位置
2. **自动降级**: MCP不可用时无缝切换到本地存储
3. **用户隔离**: 多级隔离确保数据安全
4. **易于扩展**: 支持更多用户和存储后端
5. **监控完善**: 全面的健康检查和日志记录

此架构平衡了性能、可靠性和安全性，适合电子邮件人设助手的长期记忆管理需求。