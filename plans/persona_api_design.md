# 人设管理API接口设计

## 1. API概览

### 1.1 设计原则
1. **RESTful风格**：遵循RESTful API设计规范
2. **版本控制**：API版本通过URL路径控制
3. **统一响应格式**：所有API返回统一格式的响应
4. **错误处理**：标准化的错误码和错误信息
5. **向后兼容**：保持现有API的兼容性

### 1.2 API版本
- **v1**：现有API，保持兼容
- **v2**：新设计的统一人设管理API

### 1.3 基础URL
```
http://localhost:5000/api/v2/personas
```

## 2. 响应格式规范

### 2.1 成功响应
```json
{
  "success": true,
  "data": {
    // 响应数据
  },
  "meta": {
    "timestamp": "2025-12-24T15:30:00Z",
    "version": "2.0",
    "request_id": "req_123456"
  }
}
```

### 2.2 错误响应
```json
{
  "success": false,
  "error": {
    "code": "FILE_NOT_FOUND",
    "message": "文件不存在",
    "details": "文件路径: personas/不存在.md",
    "field": "filepath"
  },
  "meta": {
    "timestamp": "2025-12-24T15:30:00Z",
    "version": "2.0",
    "request_id": "req_123456"
  }
}
```

### 2.3 分页响应
```json
{
  "success": true,
  "data": {
    "items": [],
    "pagination": {
      "total": 100,
      "page": 1,
      "per_page": 20,
      "total_pages": 5
    }
  }
}
```

## 3. 文件管理API

### 3.1 获取文件列表
**端点**：`GET /api/v2/personas/files`

**查询参数**：
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `dir` | string | 否 | 子目录路径，默认为空（根目录） |
| `format` | string | 否 | 文件格式过滤：`json`, `markdown`, `all` |
| `search` | string | 否 | 搜索关键词 |
| `page` | number | 否 | 页码，默认为1 |
| `per_page` | number | 否 | 每页数量，默认为20 |

**响应示例**：
```json
{
  "success": true,
  "data": {
    "files": [
      {
        "name": "白露.md",
        "path": "personas/白露.md",
        "format": "markdown",
        "size": 2560,
        "size_human": "2.5 KB",
        "modified": "2025-12-24T10:30:00Z",
        "created": "2025-12-20T14:25:00Z",
        "metadata": {
          "name": "白露",
          "description": "《崩坏：星穹铁道》中的治疗角色",
          "tags": ["游戏", "角色扮演"]
        },
        "is_selected": true
      }
    ],
    "directory": {
      "path": "personas",
      "total_files": 15,
      "total_size": 45000,
      "formats": {
        "json": 5,
        "markdown": 10
      }
    }
  }
}
```

### 3.2 获取单个文件
**端点**：`GET /api/v2/personas/files/{filepath}`

**路径参数**：
- `filepath`：文件相对路径，如 `personas/白露.md`

**查询参数**：
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `include_content` | boolean | 否 | 是否包含文件内容，默认为true |
| `parse_metadata` | boolean | 否 | 是否解析元数据，默认为true |

**响应示例**：
```json
{
  "success": true,
  "data": {
    "file": {
      "name": "白露.md",
      "path": "personas/白露.md",
      "format": "markdown",
      "size": 2560,
      "modified": "2025-12-24T10:30:00Z"
    },
    "content": {
      "raw": "---\nname: 白露\n---\n\n# 人设描述...",
      "parsed": {
        "metadata": {
          "name": "白露"
        },
        "body": "# 人设描述..."
      }
    },
    "analysis": {
      "has_frontmatter": true,
      "line_count": 64,
      "word_count": 1200
    }
  }
}
```

### 3.3 创建新文件
**端点**：`POST /api/v2/personas/files`

**请求体**：
```json
{
  "name": "新人设.md",
  "path": "personas/新人设.md",
  "format": "markdown",
  "content": {
    "metadata": {
      "name": "新人设",
      "version": "1.0"
    },
    "body": "# 新人设描述"
  },
  "options": {
    "overwrite": false,
    "template": "default"
  }
}
```

**响应示例**：
```json
{
  "success": true,
  "data": {
    "file": {
      "name": "新人设.md",
      "path": "personas/新人设.md",
      "format": "markdown",
      "size": 120
    },
    "created": true,
    "message": "文件创建成功"
  }
}
```

### 3.4 更新文件
**端点**：`PUT /api/v2/personas/files/{filepath}`

**请求体**：
```json
{
  "content": {
    "metadata": {
      "name": "更新后的人设",
      "version": "1.1"
    },
    "body": "# 更新后的描述"
  },
  "options": {
    "backup": true,
    "validate": true
  }
}
```

**响应示例**：
```json
{
  "success": true,
  "data": {
    "file": {
      "name": "白露.md",
      "path": "personas/白露.md",
      "size": 2600,
      "modified": "2025-12-24T15:35:00Z"
    },
    "backup": {
      "path": "personas/backups/白露_202512241535.md",
      "created": true
    },
    "message": "文件更新成功"
  }
}
```

### 3.5 删除文件
**端点**：`DELETE /api/v2/personas/files/{filepath}`

**查询参数**：
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `backup` | boolean | 否 | 是否备份，默认为true |
| `permanent` | boolean | 否 | 是否永久删除，默认为false |

**响应示例**：
```json
{
  "success": true,
  "data": {
    "deleted": true,
    "file": {
      "name": "旧人设.md",
      "path": "personas/旧人设.md"
    },
    "backup": {
      "path": "personas/trash/旧人设_202512241535.md",
      "expires": "2026-01-24T15:35:00Z"
    },
    "message": "文件已移动到回收站"
  }
}
```

### 3.6 重命名/移动文件
**端点**：`PATCH /api/v2/personas/files/{filepath}`

**请求体**：
```json
{
  "action": "rename",
  "new_path": "personas/新名称.md",
  "options": {
    "overwrite": false
  }
}
```

**支持的操作**：
- `rename`：重命名文件
- `move`：移动文件到其他目录
- `copy`：复制文件

## 4. 人设选择API（向后兼容）

### 4.1 获取当前选择
**端点**：`GET /api/v2/personas/selection`

**响应示例**：
```json
{
  "success": true,
  "data": {
    "selected": {
      "file": "白露.md",
      "path": "personas/白露.md",
      "format": "markdown",
      "metadata": {
        "name": "白露"
      }
    },
    "config": {
      "personas_dir": "personas",
      "auto_refresh": true,
      "version": "2.0"
    }
  }
}
```

### 4.2 更新人设选择
**端点**：`POST /api/v2/personas/selection`

**请求体**：
```json
{
  "selected_persona": "personas/白露.md",
  "options": {
    "notify": true,
    "reload_engine": true
  }
}
```

### 4.3 获取可用人设列表
**端点**：`GET /api/v2/personas/available`

**查询参数**：
| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `format` | string | 否 | 格式过滤 |
| `include_metadata` | boolean | 否 | 包含元数据 |

## 5. 格式转换API

### 5.1 转换格式
**端点**：`POST /api/v2/personas/convert`

**请求体**：
```json
{
  "source_file": "personas/default.json",
  "target_format": "markdown",
  "options": {
    "output_path": "personas/default_converted.md",
    "preserve_original": true,
    "validate_result": true,
    "open_after_convert": true
  }
}
```

**响应示例**：
```json
{
  "success": true,
  "data": {
    "conversion": {
      "source": {
        "file": "personas/default.json",
        "format": "json",
        "size": 1800
      },
      "target": {
        "file": "personas/default_converted.md",
        "format": "markdown",
        "size": 2200
      },
      "stats": {
        "fields_converted": 25,
        "fields_skipped": 0,
        "conversion_time": "0.45s"
      }
    },
    "validation": {
      "valid": true,
      "warnings": []
    }
  }
}
```

### 5.2 预览转换
**端点**：`POST /api/v2/personas/convert/preview`

**请求体**：
```json
{
  "source_content": "{\"name\": \"测试\"}",
  "source_format": "json",
  "target_format": "markdown"
}
```

**响应示例**：
```json
{
  "success": true,
  "data": {
    "preview": {
      "source": "{\"name\": \"测试\"}",
      "target": "---\nname: 测试\n---",
      "differences": [
        {
          "type": "format_change",
          "description": "JSON转换为YAML front matter"
        }
      ]
    },
    "estimated_size": {
      "source": 20,
      "target": 25
    }
  }
}
```

## 6. 验证与检查API

### 6.1 验证文件格式
**端点**：`POST /api/v2/personas/validate`

**请求体**：
```json
{
  "filepath": "personas/白露.md",
  "checks": ["syntax", "structure", "business_rules"]
}
```

**响应示例**：
```json
{
  "success": true,
  "data": {
    "valid": true,
    "checks": [
      {
        "name": "syntax",
        "passed": true,
        "message": "YAML语法正确"
      },
      {
        "name": "structure",
        "passed": true,
        "message": "必需字段完整"
      },
      {
        "name": "business_rules",
        "passed": true,
        "message": "符合业务规则"
      }
    ],
    "warnings": [
      {
        "code": "MISSING_DESCRIPTION",
        "message": "建议添加description字段",
        "severity": "low"
      }
    ]
  }
}
```

### 6.2 批量验证
**端点**：`POST /api/v2/personas/validate/batch`

**请求体**：
```json
{
  "files": ["personas/白露.md", "personas/default.json"],
  "checks": ["syntax"]
}
```

## 7. 模板与示例API

### 7.1 获取模板列表
**端点**：`GET /api/v2/personas/templates`

**响应示例**：
```json
{
  "success": true,
  "data": {
    "templates": [
      {
        "id": "default_assistant",
        "name": "默认助手",
        "description": "通用AI助手配置",
        "format": "json",
        "preview": {
          "name": "个性化助手",
          "personality": {
            "tone": "友好、温暖、自然"
          }
        }
      },
      {
        "id": "roleplay_character",
        "name": "角色扮演",
        "description": "游戏角色人设模板",
        "format": "markdown",
        "preview": "---\nname: 角色名称\n---\n\n# 角色描述..."
      }
    ]
  }
}
```

### 7.2 应用模板
**端点**：`POST /api/v2/personas/templates/{template_id}/apply`

**请求体**：
```json
{
  "target_path": "personas/新人设.md",
  "customizations": {
    "name": "自定义名称",
    "personality.tone": "自定义语气"
  }
}
```

## 8. 批量操作API

### 8.1 批量导出
**端点**：`POST /api/v2/personas/batch/export`

**请求体**：
```json
{
  "files": ["personas/白露.md", "personas/应星.md"],
  "format": "zip",
  "include_metadata": true
}
```

**响应**：返回ZIP文件下载

### 8.2 批量导入
**端点**：`POST /api/v2/personas/batch/import`

**请求格式**：`multipart/form-data`

**表单字段**：
- `file`：ZIP文件
- `options`：JSON字符串，包含导入选项

### 8.3 批量删除
**端点**：`POST /api/v2/personas/batch/delete`

**请求体**：
```json
{
  "files": ["personas/旧文件1.md", "personas/旧文件2.json"],
  "options": {
    "backup": true,
    "confirm": false
  }
}
```

## 9. 系统状态API

### 9.1 获取系统信息
**端点**：`GET /api/v2/personas/system/info`

**响应示例**：
```json
{
  "success": true,
  "data": {
    "directories": {
      "config": "/path/to/config",
      "personas": "/path/to/config/personas",
      "backups": "/path/to/config/personas/backups",
      "trash": "/path/to/config/personas/trash"
    },
    "stats": {
      "total_files": 15,
      "json_files": 5,
      "markdown_files": 10,
      "total_size": "45 KB",
      "last_cleanup": "2025-12-23T03:00:00Z"
    },
    "limits": {
      "max_file_size": 10485760,
      "max_files_per_dir": 1000,
      "backup_retention_days": 30
    }
  }
}
```

### 9.2 清理操作
**端点**：`POST /api/v2/personas/system/cleanup`

**请求体**：
```json
{
  "operations": [
    "empty_trash",
    "clean_old_backups",
    "optimize_index"
  ],
  "options": {
    "dry_run": true
  }
}
```

## 10. WebSocket实时更新API

### 10.1 连接WebSocket
**端点**：`ws://localhost:5000/api/v2/personas/ws`

**消息类型**：
```json
{
  "type": "file_updated",
  "data": {
    "filepath": "personas/白露.md",
    "action": "modified",
    "timestamp": "2025-12-24T15:40:00Z"
  }
}
```

**支持的事件**：
- `file_created`：文件创建
- `file_updated`：文件更新
- `file_deleted`：文件删除
- `selection_changed`：人设选择变更
- `system_notification`：系统通知

## 11. 错误码定义

### 11.1 文件相关错误
| 错误码 | HTTP状态码 | 描述 |
|--------|------------|------|
| `FILE_NOT_FOUND` | 404 | 文件不存在 |
| `FILE_ALREADY_EXISTS` | 409 | 文件已存在 |
| `FILE_PERMISSION_DENIED` | 403 | 文件权限不足 |
| `FILE_TOO_LARGE` | 413 | 文件大小超过限制 |
| `INVALID_FILE_FORMAT` | 400 | 文件格式无效 |
| `DIRECTORY_NOT_FOUND` | 404 | 目录不存在 |

### 11.2 格式相关错误
| 错误码 | HTTP状态码 | 描述 |
|--------|------------|------|
| `INVALID_JSON` | 400 | JSON格式错误 |
| `INVALID_YAML` | 400 | YAML格式错误 |
| `CONVERSION_FAILED` | 500 | 格式转换失败 |
| `UNSUPPORTED_FORMAT` | 400 | 不支持的格式 |

### 11.3 验证相关错误
| 错误码 | HTTP状态码 | 描述 |
|--------|------------|------|
| `VALIDATION_FAILED` | 400 | 数据验证失败 |
| `MISSING_REQUIRED_FIELD` | 400 | 缺少必需字段 |
| `INVALID_FIELD_VALUE` | 400 | 字段值无效 |
| `BUSINESS_RULE_VIOLATION` | 400 | 违反业务规则 |

### 11.4 系统错误
| 错误码 | HTTP状态码 | 描述 |
|--------|------------|------|
| `INTERNAL_SERVER_ERROR` | 500 | 服务器内部错误 |
| `SERVICE_UNAVAILABLE` | 503 | 服务不可用 |
| `RATE_LIMIT_EXCEEDED` | 429 | 请求频率超限 |
| `MAINTENANCE_MODE` | 503 | 系统维护中 |

## 12. 安全性考虑

### 12.1 输入验证
1. **路径遍历防护**：验证文件路径，防止 `../` 攻击
2. **文件大小限制**：限制上传文件大小
3. **格式白名单**：只允许特定格式的文件
4. **内容过滤**：检查文件内容的安全性

### 12.2 权限控制
1. **文件操作权限**：检查文件读写权限
2. **目录访问控制**：限制对系统目录的访问
3. **操作审计**：记录所有文件操作日志
4. **用户隔离**：多用户环境下的数据隔离

### 12.3 数据保护
1. **备份机制**：重要操作前自动备份
2. **数据加密**：敏感数据加密存储
3. **访问日志**：记录所有API访问
4. **防重放攻击**：请求签名和时间戳验证

## 13. 性能优化

### 13.1 缓存策略
1. **文件列表缓存**：缓存目录列表，TTL 30秒
2. **文件内容缓存**：缓存最近访问的文件内容
3. **元数据缓存**：缓存文件元数据信息
4. **模板缓存**：缓存常用模板

### 13.2 批量操作优化
1. **并行处理**：多个文件操作并行执行
2. **增量更新**：只传输变化的部分
3. **流式处理**：大文件流式读取和写入
4. **内存优化**：控制内存使用，避免大文件内存溢出

### 13.3 数据库优化
1. **索引优化**：为常用查询字段建立索引
2. **查询优化**：使用分页和条件查询
3. **连接池**：数据库连接复用
4. **读写分离**：读操作和写操作分离

## 14. 监控与日志

### 14.1 监控指标
1. **API响应时间**：各端点平均响应时间
2. **错误率**：API错误请求比例
3. **文件操作统计**：各类文件操作数量
4. **系统资源使用**：CPU、内存、磁盘使用率

### 14.2 日志记录
```python
# 日志格式示例
{
  "timestamp": "2025-12-24T15:40:00Z",
  "level": "INFO",
  "request_id": "req_123456",
  "endpoint": "/api/v2/personas/files",
  "method": "GET",
  "status_code": 200,
  "response_time": 45,
  "user_agent": "Mozilla/5.0",
  "client_ip": "192.168.1.100",
  "params": {"dir": "personas"},
  "error": null
}
```

### 14.3 告警规则
1. **错误率告警**：错误率超过5%持续5分钟
2. **响应时间告警**：平均响应时间超过1秒
3. **磁盘空间告警**：磁盘使用率超过90%
4. **内存使用告警**：内存使用率超过80%

## 15. 测试策略

### 15.1 单元测试
```python
# 示例测试用例
def test_read_json_file():
    """测试读取JSON文件"""
    api = PersonaAPI(config_dir)
    result = api.read_file("personas/default.json")
    assert result["format"] == "json"
    assert "name" in result["content"]

def test_convert_json_to_markdown():
    """测试JSON转Markdown"""
    api = PersonaAPI(config_dir)
    json_content = {"name": "测试"}
    markdown = api.convert_format(json_content, "json", "markdown")
    assert "---" in markdown
    assert "name: 测试" in markdown
```

### 15.2 集成测试
1. **完整工作流测试**：从创建到删除的完整流程
2. **格式转换测试**：JSON ↔ Markdown双向转换
3. **错误处理测试**：各种错误场景的处理
4. **并发测试**：多用户同时操作的场景

### 15.3 性能测试
1. **负载测试**：模拟多用户并发访问
2. **压力测试**：测试系统极限性能
3. **稳定性测试**：长时间运行测试
4. **容量测试**：大量文件操作的测试

## 16. 部署与维护

### 16.1 部署配置
```yaml
# config/api_config.yaml
server:
  host: "0.0.0.0"
  port: 5000
  debug: false
  
security:
  max_file_size: 10485760  # 10MB
  allowed_formats: [".json", ".md", ".txt"]
  enable_cors: true
  
performance:
  cache_ttl: 30
  max_concurrent_operations: 10
  enable_compression: true
  
logging:
  level: "INFO"
  file: "/var/log/persona_api.log"
  max_size: 104857600  # 100MB
```

### 16.2 健康检查
**端点**：`GET /api/v2/health`

**响应示例**：
```json
{
  "status": "healthy",
  "timestamp": "2025-12-24T15:45:00Z",
  "components": {
    "database": {"status": "healthy", "latency": 12},
    "filesystem": {"status": "healthy", "free_space": "85%"},
    "cache": {"status": "healthy", "hit_rate": "92%"}
  }
}
```

### 16.3 版本升级
1. **API版本迁移**：提供v1到v2的迁移指南
2. **数据迁移**：提供数据迁移工具
3. **兼容性保证**：v1 API至少维护6个月
4. **回滚计划**：出现问题时的回滚方案

## 17. 客户端SDK示例

### 17.1 Python SDK
```python
class PersonaClient:
    def __init__(self, base_url="http://localhost:5000"):
        self.base_url = base_url
        self.session = requests.Session()
    
    def list_files(self, directory="personas"):
        """列出文件"""
        response = self.session.get(
            f"{self.base_url}/api/v2/personas/files",
            params={"dir": directory}
        )
        return response.json()
    
    def create_file(self, filepath, content, format="markdown"):
        """创建文件"""
        data = {
            "path": filepath,
            "content": content,
            "format": format
        }
        response = self.session.post(
            f"{self.base_url}/api/v2/personas/files",
            json=data
        )
        return response.json()
    
    def convert_format(self, source_file, target_format):
        """转换格式"""
        data = {
            "source_file": source_file,
            "target_format": target_format
        }
        response = self.session.post(
            f"{self.base_url}/api/v2/personas/convert",
            json=data
        )
        return response.json()
```

### 17.2 JavaScript SDK
```javascript
class PersonaClient {
  constructor(baseUrl = 'http://localhost:5000') {
    this.baseUrl = baseUrl;
  }
  
  async listFiles(directory = 'personas') {
    const response = await fetch(
      `${this.baseUrl}/api/v2/personas/files?dir=${directory}`
    );
    return response.json();
  }
  
  async createFile(filepath, content, format = 'markdown') {
    const response = await fetch(
      `${this.baseUrl}/api/v2/personas/files`,
      {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          path: filepath,
          content: content,
          format: format
        })
      }
    );
    return response.json();
  }
}
```

## 18. 总结

### 18.1 设计亮点
1. **完整的RESTful API**：遵循标准设计规范
2. **向后兼容**：确保现有系统平稳过渡
3. **安全性强**：多重安全防护措施
4. **性能优化**：缓存、批量操作等优化
5. **监控完善**：全面的监控和日志系统

### 18.2 实施建议
1. **分阶段实施**：先实现核心API，再逐步添加高级功能
2. **充分测试**：单元测试、集成测试、性能测试全覆盖
3. **监控先行**：部署前建立监控体系
4. **文档完善**：提供详细的API文档和使用示例

### 18.3 未来扩展
1. **更多格式支持**：支持XML、YAML等格式
2. **云存储集成**：集成云存储服务
3. **AI增强**：AI辅助人设创建和优化
4. **协作功能**：多人协作编辑人设

---

本API设计提供了完整的人设管理功能，既满足了当前需求，又为未来扩展预留了空间。通过标准化的接口设计和完善的安全措施，可以确保系统的稳定性和可维护性。