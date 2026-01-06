# 前端管理方式用户导向改造计划

## 项目概述

### 目标
将现有的扁平化账户管理结构改造为层次化的用户-邮箱-人设三层架构，实现更灵活、更用户中心化的管理方式。

### 当前问题
- 现有系统使用扁平化的账户管理，所有账户平级排列
- 缺乏用户层级的概念，难以管理多个客户的邮箱
- 配置分散，难以实现配置继承和共享
- 记忆隔离不够清晰，可能存在记忆混淆风险

### 解决方案
引入三层架构：
1. **用户层**：管理不同的客户或团队成员
2. **邮箱层**：每个用户可以拥有多个被监控的Outlook邮箱
3. **人设层**：每个邮箱对应一个人设文件（.md格式）

## 技术架构设计

### 新的数据结构

```mermaid
graph TB
    subgraph "用户层"
        U1[用户A<br/>API配置 + 节日配置]
        U2[用户B<br/>独立的API和记忆空间]
    end
    
    subgraph "邮箱层"
        M1[邮箱A1<br/>userA@outlook.com]
        M2[邮箱A2<br/>userA_work@outlook.com]
        M3[邮箱B1<br/>userB@outlook.com]
    end
    
    subgraph "人设层"
        P1[人设A1.md]
        P2[人设A2.md]
        P3[人设B1.md]
    end
    
    U1 --> M1
    U1 --> M2
    U2 --> M3
    
    M1 --> P1
    M2 --> P2
    M3 --> P3
```

### 新的配置文件结构

#### 1. `users.json` - 用户主配置
```json
{
  "users": [
    {
      "id": "user1",
      "name": "张三",
      "enabled": true,
      "api_config": {
        "deepseek_api_key": "sk-xxx",
        "deepseek_base_url": "https://api.deepseek.com",
        "mcp_server_url": "http://localhost:8000",
        "mcp_namespace": "user1_memory"
      },
      "festivals_config": "users/user1/festivals.json",
      "global_settings": {
        "log_level": "INFO",
        "max_retries": 3
      }
    }
  ],
  "default_user": "user1"
}
```

#### 2. `mailboxes.json` - 邮箱配置
```json
{
  "mailboxes": [
    {
      "id": "mailbox1",
      "user_id": "user1",
      "name": "张三个人邮箱",
      "email": "zhangsan@outlook.com",
      "enabled": true,
      "outlook_config": "users/user1/mailboxes/mailbox1/outlook_config.json",
      "persona_file": "users/user1/mailboxes/mailbox1/persona.md",
      "senders_file": "users/user1/mailboxes/mailbox1/senders.txt",
      "triggers_config": "users/user1/mailboxes/mailbox1/triggers.json",
      "memory_db_suffix": "user1_mailbox1"
    }
  ]
}
```

### 新的目录结构
```
config/
├── users.json                    # 用户主配置
├── mailboxes.json               # 邮箱配置
├── users/                       # 用户专属目录
│   ├── user1/
│   │   ├── festivals.json       # 用户专属节日配置
│   │   └── mailboxes/
│   │       ├── mailbox1/
│   │       │   ├── outlook_config.json
│   │       │   ├── persona.md
│   │       │   ├── senders.txt
│   │       │   └── triggers.json
│   │       └── mailbox2/
│   │           └── ...
│   └── user2/
│       └── ...
└── shared/                      # 共享配置（可选）
```

## 前端界面改造

### 新的导航结构
```
仪表板
├── 用户管理
│   ├── 用户列表
│   ├── 添加用户
│   └── 用户详情
├── 邮箱管理
│   ├── 所有邮箱
│   ├── 按用户筛选
│   └── 邮箱详情
├── 人设管理
│   ├── 所有人设
│   ├── 按邮箱筛选
│   └── 人设编辑器
└── 配置管理
    ├── API配置
    ├── 节日配置
    └── 全局设置
```

### 关键界面功能
1. **用户管理页面**：树状视图显示用户和其邮箱的层次关系
2. **邮箱添加向导**：引导式添加新邮箱，自动创建目录结构
3. **配置继承可视化**：显示用户级配置如何继承到邮箱
4. **记忆隔离管理**：清晰显示每个用户的MCP命名空间

## 后端API改造

### 新的API端点
```
# 用户管理
GET    /api/users                    # 获取所有用户
POST   /api/users                    # 创建新用户
GET    /api/users/<user_id>/mailboxes # 获取用户的所有邮箱

# 邮箱管理
GET    /api/mailboxes                # 获取所有邮箱（支持筛选）
POST   /api/mailboxes                # 创建新邮箱
PUT    /api/mailboxes/<mailbox_id>   # 更新邮箱

# 配置管理
GET    /api/config/migration         # 获取迁移状态
POST   /api/config/migrate           # 执行迁移
```

### 数据模型类
- `User`：用户数据模型，包含API配置和全局设置
- `Mailbox`：邮箱数据模型，关联到特定用户
- `UserManager`：用户和邮箱管理类
- `AccountMigrator`：账户迁移工具类

## 数据迁移策略

### 迁移方案
1. **自动迁移工具**：将现有的`accounts.json`转换为新的三层结构
2. **多种迁移策略**：
   - `one_user_per_account`：每个旧账户创建一个新用户
   - `single_user`：所有旧账户合并到一个用户
   - `custom`：自定义映射关系
3. **完整的备份和回滚机制**

### 迁移步骤
1. 备份现有配置
2. 运行迁移工具（试运行）
3. 验证迁移结果
4. 执行实际迁移
5. 测试系统功能
6. 提供回滚选项

## 实施计划

### 阶段一：基础设施准备（3-5天）
1. 创建新的配置文件格式和目录结构
2. 实现新的数据模型类
3. 扩展后端API框架

### 阶段二：迁移工具开发（2-3天）
1. 开发账户迁移工具
2. 创建迁移向导（命令行和Web界面）
3. 测试迁移过程

### 阶段三：前端界面改造（4-6天）
1. 设计新的导航结构
2. 实现用户管理功能
3. 实现邮箱管理功能
4. 更新现有功能适配新结构

### 阶段四：系统集成和测试（3-4天）
1. 系统集成测试
2. 性能和安全测试
3. 文档更新和部署准备

### 总时间：12-18天

## 关键里程碑
1. **里程碑1**（2025-12-25）：基础设施完成
2. **里程碑2**（2025-12-28）：迁移工具就绪
3. **里程碑3**（2026-01-03）：前端界面完成
4. **里程碑4**（2026-01-07）：项目交付

## 风险管理和缓解措施

### 技术风险
1. **API兼容性问题**：保持向后兼容，提供兼容模式
2. **数据迁移失败**：完善的备份和回滚机制
3. **性能影响**：优化数据加载，实现缓存机制

### 项目风险
1. **时间估计不准确**：设置缓冲区，优先实现核心功能
2. **需求变更**：定期沟通，迭代开发

## 成功标准

### 功能成功标准
- [ ] 成功从旧结构迁移到新结构
- [ ] 用户管理功能正常工作
- [ ] 邮箱管理功能正常工作
- [ ] 所有现有功能保持可用
- [ ] 记忆隔离机制正常工作

### 质量成功标准
- [ ] 迁移过程100%可回滚
- [ ] 系统性能无明显下降
- [ ] 测试覆盖率保持或提高
- [ ] 用户文档完整更新

### 用户成功标准
- [ ] 用户能够理解新的三层结构
- [ ] 迁移过程对用户透明
- [ ] 新界面易于使用
- [ ] 用户反馈积极

## 下一步行动

### 立即行动
1. 评审本计划，获取批准
2. 设置开发分支
3. 开始阶段一实施

### 需要确认的事项
1. 迁移策略选择（推荐使用`one_user_per_account`）
2. 是否需要在第一阶段保持双模式运行
3. 对现有用户的影响评估

---

*计划制定日期：2025-12-21*
*版本：1.0*
*状态：待批准*