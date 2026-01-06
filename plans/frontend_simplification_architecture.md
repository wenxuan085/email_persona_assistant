# 前端简化架构设计

## 当前问题分析

### 功能重复识别
1. **人设配置重复**
   - `persona.html`：编辑JSON格式的人设配置
   - `persona_selection.html`：选择激活的人设文件
   - 邮箱配置中的`persona_file`字段：指定邮箱使用的人设文件
   - **问题**：三个地方管理人设，功能分散

2. **白名单功能冗余**
   - `whitelist.html`：管理允许自动回复的邮箱地址列表
   - 邮箱配置中的`所属用户`字段：指定邮箱所属的用户
   - **问题**：单个自动回复邮箱只回复一个用户邮箱地址，白名单功能多余

3. **用户-邮箱关系复杂**
   - `users.html`：管理用户配置
   - `mailboxes.html`：管理邮箱配置，包含`user_id`字段
   - **问题**：用户和邮箱的配置分离，但实际使用中邮箱是用户的核心组成部分

## 简化设计原则

### 核心模型：一个自动回复邮箱对应一个人设md文件，并对应一个用户邮箱

1. **邮箱（Mailbox）作为核心实体**
   - 每个邮箱对应一个人设MD文件
   - 每个邮箱对应一个用户邮箱地址（收件人）
   - 每个邮箱有自己的Outlook配置

2. **简化数据模型**
   ```json
   {
     "mailboxes": [
       {
         "id": "yingxing",
         "name": "应星",
         "email": "x_ying2024@outlook.com",  // 发件邮箱
         "user_email": "wenxuan.mu@dukekunshan.edu.cn",  // 收件邮箱（原白名单功能）
         "enabled": true,
         "persona_file": "personas/应星.md",  // 人设文件
         "outlook_config": "users/mingwu/mailboxes/yingxing/outlook_config.json",
         "reply_strategy": { ... },  // 原users.json中的reply_strategy
         "description": ""
       }
     ]
   }
   ```

3. **移除的组件**
   - `senders.txt` 白名单文件
   - `persona_selection.json` 人设选择配置
   - `users.json` 中的重复配置

## 新前端架构

### 页面结构
```mermaid
graph TB
    A[首页 Dashboard] --> B[邮箱管理 Mailboxes]
    A --> C[配置管理 Config]
    A --> D[延时回复 Delayed Reply]
    A --> E[诊断 Diagnostics]
    
    B --> B1[邮箱列表]
    B --> B2[添加/编辑邮箱]
    B2 --> B2a[人设文件选择]
    B2 --> B2b[Outlook配置]
    B2 --> B2c[回复策略配置]
    
    C --> C1[节日配置]
    C --> C2[触发器配置]
    C --> C3[服务配置]
    C --> C4[DeepSeek配置]
    
    subgraph "移除的页面"
        F[人设配置 Persona]
        G[人设选择 Persona Selection]
        H[白名单管理 Whitelist]
        I[用户管理 Users - 简化]
    end
```

### 邮箱管理页面 (`mailboxes.html`) 增强功能
1. **人设文件选择**：直接选择`personas/`目录下的MD文件
2. **收件邮箱配置**：单个邮箱地址，替代白名单
3. **回复策略配置**：集成原users.json中的reply_strategy
4. **Outlook配置**：保持不变

### API接口调整
1. **移除的API**：
   - `/api/text/senders.txt` 相关接口
   - `/api/config/persona_selection.json` 相关接口
   - `/api/users` 中的部分冗余字段

2. **新增/修改的API**：
   - `/api/mailboxes`：增加`user_email`字段，移除`senders_file`
   - `/api/personas/list`：列出可用的人设MD文件
   - `/api/mailboxes/{id}/persona`：获取邮箱的人设配置

## 数据迁移策略

### 迁移步骤
1. **白名单迁移**：将`senders.txt`中的第一个邮箱地址作为`user_email`
2. **人设选择迁移**：将`persona_selection.json`中的`selected_persona`应用到对应邮箱
3. **用户配置迁移**：将`users.json`中的`reply_strategy`合并到邮箱配置

### 迁移脚本
```python
# 伪代码
def migrate():
    # 1. 读取现有配置
    mailboxes = read_json('config/mailboxes.json')
    users = read_json('config/users.json')
    senders = read_txt('config/senders.txt')
    persona_selection = read_json('config/persona_selection.json')
    
    # 2. 为每个邮箱添加user_email
    for mailbox in mailboxes['mailboxes']:
        # 从senders.txt获取第一个邮箱
        if senders:
            mailbox['user_email'] = senders[0]
        # 从users.json获取对应用户的邮箱
        user_id = mailbox['user_id']
        user = find_user(users, user_id)
        if user:
            mailbox['user_email'] = user.get('email', '')
            # 合并reply_strategy
            mailbox['reply_strategy'] = user.get('reply_strategy', {})
    
    # 3. 移除冗余字段
    remove_fields(mailboxes, ['senders_file', 'triggers_config'])
    
    # 4. 保存新配置
    write_json('config/mailboxes_v2.json', mailboxes)
```

## 前端组件变更

### 需要修改的模板文件
1. `mailboxes.html`：
   - 添加`user_email`字段
   - 添加人设文件选择器
   - 添加回复策略配置表单
   - 移除`senders_file`字段

2. `layout.html`：
   - 更新导航菜单，移除"人设配置"、"人设选择"、"白名单管理"
   - 简化"用户管理"菜单项

3. `users.html`：
   - 移除与邮箱重复的配置字段
   - 只保留用户基本信息

### 需要删除的模板文件
1. `persona.html`
2. `persona_selection.html`
3. `whitelist.html`

## 后端代码调整

### 需要修改的文件
1. `src/web/app.py`：
   - 移除白名单相关API
   - 修改邮箱API，支持新字段
   - 添加人设文件列表API

2. `src/core/email_handler.py`：
   - 修改白名单检查逻辑，改为检查`user_email`
   - 调整人设加载逻辑

3. 配置文件验证器：
   - 更新配置验证规则

## 实施优先级

### 第一阶段：数据模型迁移
1. 设计新的数据模型
2. 创建迁移脚本
3. 备份现有配置

### 第二阶段：后端API调整
1. 修改邮箱API
2. 移除冗余API
3. 更新业务逻辑

### 第三阶段：前端页面重构
1. 修改`mailboxes.html`
2. 删除冗余页面
3. 更新导航菜单

### 第四阶段：测试验证
1. 功能测试
2. 数据迁移验证
3. 回滚方案测试

## 预期收益

1. **功能简化**：页面数量减少3个，配置项减少30%
2. **用户体验提升**：配置更集中，操作更直观
3. **维护成本降低**：代码量减少，逻辑更清晰
4. **数据一致性**：消除配置重复，减少错误

## 风险与缓解

### 风险1：数据迁移丢失
- **缓解**：完整备份现有配置，提供回滚脚本

### 风险2：用户习惯改变
- **缓解**：提供清晰的用户引导，逐步过渡

### 风险3：兼容性问题
- **缓解**：保持API向后兼容一段时间，提供迁移指南

---

**下一步**：制定详细的重构计划，包括具体的时间安排、任务分配和测试方案。