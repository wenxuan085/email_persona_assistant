# 前端一键自检功能架构设计

## 1. 概述

### 1.1 背景
当前邮件助手系统处于降级模式（Outlook COM连接失败），用户需要快速诊断系统问题。现有Web界面已有“验证所有配置”按钮框架，但仅显示提示，无实际诊断功能。本设计旨在实现一个完整的一键自检功能，帮助用户快速定位问题并提供修复指引。

### 1.2 目标
- **一键自检**：用户点击按钮，系统自动执行端到端检查
- **测试邮件发送**：验证系统能否实际发送邮件（发送到配置的邮箱本身）
- **分步诊断**：检查8个关键环节，精确定位问题
- **修复指引**：针对具体问题提供可操作的解决步骤
- **实时进度**：前端显示实时进度和状态

### 1.3 设计原则
1. **复用现有组件**：最大化利用已有诊断脚本和验证逻辑
2. **用户体验优先**：提供清晰的进度反馈和易懂的修复指引
3. **可扩展性**：便于未来添加新的检查项
4. **安全与性能**：避免资源滥用，保护敏感信息

## 2. 后端API设计

### 2.1 新API端点

#### 2.1.1 启动诊断任务
```http
POST /api/diagnostics/run
Content-Type: application/json

{
  "options": {
    "send_test_email": true,
    "target_email": "auto", // 自动使用配置的邮箱地址
    "skip_steps": [],       // 可选跳过的步骤ID
    "timeout": 300          // 超时时间（秒）
  }
}
```

**响应**
```json
{
  "success": true,
  "task_id": "diag_123456789",
  "message": "诊断任务已启动",
  "status_url": "/api/diagnostics/status/diag_123456789",
  "estimated_time": 30  // 预计耗时（秒）
}
```

#### 2.1.2 获取任务状态
```http
GET /api/diagnostics/status/<task_id>
```

**响应**
```json
{
  "task_id": "diag_123456789",
  "status": "running", // pending, running, completed, failed, cancelled
  "progress": 25,      // 进度百分比
  "current_step": "outlook_com_test",
  "started_at": "2025-12-25T13:50:00Z",
  "updated_at": "2025-12-25T13:50:10Z",
  "steps": [
    {
      "id": "config_validation",
      "name": "配置文件完整性验证",
      "status": "completed",
      "started_at": "2025-12-25T13:50:01Z",
      "completed_at": "2025-12-25T13:50:03Z",
      "duration_ms": 2000,
      "error": null,
      "guidance": []
    },
    {
      "id": "outlook_com_test",
      "name": "Outlook COM连接测试",
      "status": "running",
      "started_at": "2025-12-25T13:50:03Z",
      "completed_at": null,
      "duration_ms": null,
      "error": null,
      "guidance": []
    }
  ]
}
```

#### 2.1.3 获取诊断结果
```http
GET /api/diagnostics/results/<task_id>
```

**响应**
```json
{
  "task_id": "diag_123456789",
  "status": "completed",
  "overall_result": "failed", // passed, failed, warning
  "summary": "8个检查项中，6个通过，2个失败",
  "started_at": "2025-12-25T13:50:00Z",
  "completed_at": "2025-12-25T13:50:30Z",
  "total_duration_ms": 30000,
  "steps": [
    // 所有步骤的完整结果
  ],
  "recommendations": [
    {
      "type": "error",
      "step_id": "outlook_com_test",
      "title": "Outlook COM连接失败",
      "description": "无法创建Outlook COM对象",
      "actions": [
        "检查Microsoft Outlook是否已安装",
        "以管理员身份运行邮件助手",
        "运行诊断脚本: python diagnose_outlook_com.py"
      ],
      "priority": "high"
    }
  ]
}
```

#### 2.1.4 取消诊断任务
```http
POST /api/diagnostics/cancel/<task_id>
```

### 2.2 实现架构

```mermaid
graph TD
    A[前端点击一键自检] --> B[POST /api/diagnostics/run]
    B --> C[创建DiagnosticTask]
    C --> D[启动后台线程执行诊断]
    D --> E[步骤1: 配置文件验证]
    D --> F[步骤2: Outlook COM测试]
    D --> G[步骤3: 邮箱访问测试]
    D --> H[步骤4: 邮件发送测试]
    D --> I[步骤5: DeepSeek API测试]
    D --> J[步骤6: MCP服务器测试]
    D --> K[步骤7: 自动回复逻辑测试]
    D --> L[步骤8: 系统资源检查]
    E --> M[更新任务状态]
    F --> M
    G --> M
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N[存储结果到内存/数据库]
    N --> O[前端轮询状态]
    O --> P[显示实时进度]
    P --> Q[显示最终结果和修复指引]
```

## 3. 检查步骤详细设计

### 3.1 步骤定义（8个步骤）

| 序号 | 步骤ID | 名称 | 描述 | 优先级 | 依赖 |
|------|--------|------|------|--------|------|
| 1 | `config_validation` | 配置文件完整性验证 | 验证所有必需配置文件的存在性和格式正确性 | 高 | 无 |
| 2 | `outlook_com_test` | Outlook COM连接测试 | 尝试初始化Outlook COM对象，验证连接是否成功 | 最高 | 步骤1 |
| 3 | `outlook_mailbox_access` | Outlook邮箱访问测试 | 通过MAPI命名空间访问默认邮箱文件夹 | 高 | 步骤2 |
| 4 | `email_sending_test` | 邮件发送能力测试 | 发送测试邮件到配置的邮箱地址（自己给自己发信） | 高 | 步骤3 |
| 5 | `deepseek_api_test` | DeepSeek API连通性测试 | 调用DeepSeek API健康检查端点 | 中 | 步骤1 |
| 6 | `mcp_server_test` | MCP服务器连通性测试 | 连接MCP内存服务器，验证可用性 | 中 | 步骤1 |
| 7 | `auto_reply_logic_test` | 自动回复逻辑测试 | 模拟邮件，通过人设引擎生成回复 | 中 | 步骤1,5 |
| 8 | `system_resources_check` | 系统资源检查 | 检查日志文件、数据库连接、磁盘空间 | 低 | 无 |

### 3.2 步骤执行逻辑

每个步骤实现为独立的`DiagnosticStep`类，包含以下方法：
- `execute()`: 执行检查，返回结果
- `get_guidance()`: 根据错误返回修复指引
- `get_timeout()`: 返回步骤超时时间

步骤之间可以有依赖关系，前序步骤失败时后续步骤可跳过。

## 4. 错误分类与指引系统

### 4.1 错误分类

| 错误类型 | 错误代码前缀 | 示例 | 严重程度 |
|----------|--------------|------|----------|
| 配置错误 | CONFIG_ | 缺少users.json文件，JSON格式错误 | 高 |
| 连接错误 | CONN_ | Outlook COM连接失败，DeepSeek API超时 | 高 |
| 权限错误 | PERM_ | 无Outlook访问权限，文件不可写 | 中 |
| 资源错误 | RES_ | 磁盘空间不足，内存不足 | 中 |
| 逻辑错误 | LOGIC_ | 自动回复生成失败，人设引擎异常 | 中 |
| 警告 | WARN_ | 非必需文件缺失，配置项使用默认值 | 低 |

### 4.2 修复指引模板

每个错误类型对应一组修复指引，从现有诊断脚本中提取：

**Outlook COM连接失败指引**
1. 检查Microsoft Outlook是否已安装并登录
2. 安装pywin32库：`pip install pywin32`
3. 以管理员身份运行邮件助手
4. 运行诊断脚本：`python diagnose_outlook_com.py`
5. 考虑切换到Graph API模式（需要OAuth配置）

**DeepSeek API连接失败指引**
1. 检查网络连接
2. 验证API密钥是否正确
3. 确认DeepSeek服务状态
4. 检查防火墙设置

### 4.3 指引存储
修复指引存储在JSON文件中，便于维护和扩展：
```json
{
  "CONN_OUTLOOK_COM_FAILED": {
    "title": "Outlook COM连接失败",
    "description": "无法创建Outlook COM对象，可能是Outlook未安装或权限不足",
    "actions": [
      "检查Microsoft Outlook是否已安装",
      "以管理员身份运行邮件助手",
      "运行诊断脚本: python diagnose_outlook_com.py"
    ],
    "priority": "high"
  }
}
```

## 5. 前端界面设计

### 5.1 按钮位置
- 位置：仪表板"快捷操作"区域，替换现有的"验证所有配置"按钮
- 样式：使用Bootstrap 5的`btn-outline-danger`类，添加图标
- 文本："一键自检" + 图标（bi-heart-pulse）

### 5.2 进度显示模态框
点击按钮后弹出模态框，包含以下部分：
1. **进度条**：整体进度百分比
2. **步骤列表**：每个步骤的状态图标（等待、进行中、成功、失败）
3. **当前步骤详情**：显示当前正在执行的步骤详情
4. **日志输出**：可折叠的实时日志区域
5. **操作按钮**：取消按钮、最小化按钮

### 5.3 结果展示
诊断完成后显示：
1. **总体结果**：通过/失败标志
2. **问题摘要**：列出所有失败和警告项
3. **修复指引**：针对每个问题的具体解决步骤
4. **详细报告**：可展开查看每个步骤的详细信息
5. **操作按钮**：重新运行、导出报告、关闭

### 5.4 实时更新机制
使用轮询方式，每1秒调用`GET /api/diagnostics/status/<task_id>`更新界面。

## 6. 集成方案

### 6.1 复用现有诊断脚本
| 脚本文件 | 功能 | 集成方式 |
|----------|------|----------|
| `diagnose_outlook_com.py` | Outlook COM连接诊断 | 导入模块，调用`test_outlook_com_connection()`函数 |
| `quick_check.py` | Outlook安装和COM问题快速检查 | 提取检查逻辑，封装为函数 |
| `src/utils/config_validator_extended.py` | 配置验证 | 直接调用`validate_config_api()`函数 |

### 6.2 适配现有架构
- **降级模式兼容**：在降级模式下，Outlook相关步骤自动跳过，显示相应提示
- **多账户支持**：诊断默认账户或第一个可用账户，未来可扩展为多账户诊断
- **Web服务集成**：在`src/web/app.py`中添加新的API端点

### 6.3 模块结构
```
src/services/diagnostic_service.py      # 诊断服务主类
src/services/diagnostic_steps/          # 诊断步骤实现
  ├── config_validation.py
  ├── outlook_com_test.py
  ├── email_sending_test.py
  └── ...
src/web/api/diagnostics.py              # API路由
```

## 7. 安全与性能考虑

### 7.1 安全措施
1. **频率限制**：每个用户每分钟只能启动一次诊断任务
2. **敏感信息脱敏**：诊断结果中的API密钥、邮箱地址等敏感信息在前端显示时脱敏
3. **访问控制**：只有已认证用户（如果有）才能执行诊断
4. **日志记录**：记录诊断任务执行记录，但不记录敏感信息

### 7.2 性能优化
1. **异步执行**：诊断任务在后台线程执行，不阻塞Web请求
2. **超时机制**：每个步骤设置超时时间（默认30秒），整体任务超时（默认5分钟）
3. **资源限制**：限制并发诊断任务数量（默认1个）
4. **结果缓存**：诊断结果缓存5分钟，避免重复执行相同检查

### 7.3 错误处理
1. **步骤隔离**：一个步骤失败不影响其他步骤执行（除非有依赖）
2. **优雅降级**：当某个组件不可用时，提供友好的错误信息
3. **超时处理**：任务超时后自动取消，释放资源

## 8. 实施路线图

### 8.1 阶段一：核心诊断功能（预计2-3天）
1. 实现诊断服务框架（`DiagnosticService`类）
2. 实现前4个核心步骤（配置验证、Outlook COM测试、邮箱访问、邮件发送）
3. 实现基础API端点
4. 前端模态框和进度显示

### 8.2 阶段二：扩展诊断功能（预计1-2天）
1. 实现后4个步骤（DeepSeek API、MCP服务器、自动回复逻辑、系统资源）
2. 完善错误分类和修复指引系统
3. 添加结果导出功能

### 8.3 阶段三：优化和测试（预计1天）
1. 添加频率限制和安全性检查
2. 性能优化和超时处理
3. 完整测试（正常流程、错误场景、降级模式）
4. 文档更新

### 8.4 阶段四：部署和监控
1. 集成到现有Web服务
2. 添加监控和告警（诊断任务失败时记录到日志）
3. 用户反馈收集和迭代改进

## 9. 风险评估与缓解

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|----------|
| Outlook COM测试导致Outlook崩溃 | 低 | 中 | 添加超时和异常捕获，使用独立进程执行 |
| 测试邮件发送被标记为垃圾邮件 | 中 | 低 | 使用明显的测试主题，避免频繁发送 |
| 诊断任务消耗过多系统资源 | 中 | 中 | 添加资源限制和超时机制 |
| 前端频繁轮询增加服务器负载 | 低 | 低 | 使用适当的轮询间隔（1秒），考虑WebSocket优化 |

## 10. 成功标准

1. **功能完整性**：8个诊断步骤全部实现，覆盖核心功能
2. **用户体验**：用户能够在3分钟内完成系统诊断并获得明确指引
3. **问题发现率**：能够准确识别95%以上的常见配置和连接问题
4. **性能指标**：诊断任务平均完成时间≤30秒，99%的任务在2分钟内完成
5. **用户满意度**：通过用户反馈收集，满意度评分≥4/5

---

## 附录

### A. API详细规范
[详细API文档，包括请求/响应示例、错误代码]

### B. 检查步骤详细实现
[每个步骤的伪代码实现]

### C. 前端界面线框图
[界面布局和交互流程图]

### D. 测试用例
[正常场景、错误场景、边界条件测试用例]

---

**设计完成时间**：2025-12-25  
**设计者**：Roo (Architect模式)  
**版本**：1.0