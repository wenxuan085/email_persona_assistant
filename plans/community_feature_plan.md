# 社区功能实现计划

## 概述
为基于人设的自动邮件助手新增“社区”功能，允许用户选择不同人设构成社区，社区中不同人设会以随机频率或特殊时间发生交互，AI生成交互日志，并体现在人设与用户的交流中。

## 功能需求
1. **跨账户社区**：不同账户的人设可以组成社区。
2. **多种交互形式**：
   - 模拟对话：AI生成人设之间的对话内容。
   - 事件：AI生成简短事件描述。
   - 协作任务：AI生成任务完成情况。
3. **智能调度**：
   - 随机频率：每1-3天随机触发。
   - 特殊时间：节日、周末等特殊日期触发。
   - AI生成具体时间点：由AI决定交互发生的时间。
4. **日志记录**：
   - 存储交互日志（参与者、类型、内容、时间）。
   - 日志可查询，用于后续邮件生成。
5. **邮件集成**：
   - 在生成邮件回复时，自动将最近的社区互动作为上下文加入提示词。
   - 人设可在邮件中提及与其他社区成员的互动。

## 系统架构

```mermaid
graph TB
    subgraph "配置层"
        C[communities.json]
        T[triggers.json]
    end

    subgraph "核心层"
        CM[CommunityManager]
        IG[InteractionGenerator]
        MM[MemoryManager]
        EH[EmailHandler]
    end

    subgraph "调度层"
        S[Scheduler]
        CT[Community Task]
    end

    subgraph "数据层"
        DB[(SQLite数据库)]
    end

    C --> CM
    T --> S
    CM --> IG
    IG --> DB
    CM --> S
    S --> CT
    CT --> CM
    MM --> DB
    EH --> MM
    EH --> CM
```

## 文件变更清单

### 新增文件
1. `config/communities.json` – 社区配置文件
2. `src/core/community_manager.py` – 社区管理器
3. `src/core/interaction_generator.py` – 交互生成器
4. `src/utils/community_scheduler.py` – 社区调度器（可选，可集成到现有调度器）

### 修改文件
1. `src/core/memory_manager.py` – 增加社区交互表和相关方法
2. `src/core/email_handler.py` – 在构建提示词时加入社区交互上下文
3. `src/main.py` – 初始化社区管理器并注册任务
4. `src/utils/scheduler.py` – 添加社区交互任务类型和调度逻辑
5. `config/triggers.json` – 新增社区交互触发配置项
6. `README.md` – 更新文档，描述新功能

## 详细设计

### 1. 社区配置 (communities.json)
```json
{
  "communities": [
    {
      "id": "tech_enthusiasts",
      "name": "科技爱好者",
      "description": "喜欢讨论科技话题的人设",
      "members": [
        {"account_id": "default", "persona": "default.json"},
        {"account_id": "work", "persona": "work.json"}
      ],
      "interaction_rules": {
        "frequency": {"min_days": 1, "max_days": 3},
        "special_times": ["festival", "weekend"],
        "interaction_types": ["dialogue", "event", "task"]
      }
    }
  ]
}
```

### 2. 社区管理器 (CommunityManager)
- 加载社区配置
- 管理社区成员映射
- 协调交互生成
- 存储和检索交互日志
- 提供最近交互查询接口

### 3. 交互生成器 (InteractionGenerator)
- 使用DeepSeek API生成交互内容
- 支持三种交互类型
- 生成自然、符合人设的交互内容
- 返回结构化日志

### 4. 记忆管理器扩展
在 `conversation_history` 表旁新增 `community_interactions` 表：
```sql
CREATE TABLE community_interactions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    community_id TEXT NOT NULL,
    interaction_type TEXT NOT NULL,
    participants JSON NOT NULL,
    content TEXT NOT NULL,
    generated_time DATETIME DEFAULT CURRENT_TIMESTAMP,
    executed_time DATETIME,
    metadata JSON
);
```
新增方法：
- `record_community_interaction()`
- `get_recent_community_interactions()`

### 5. 邮件处理器集成
在 `EmailHandler._build_reply_prompt()` 和 `_build_proactive_prompt()` 中，调用社区管理器获取收件人相关的最近交互，并添加到提示词中。

### 6. 调度器集成
在 `TaskScheduler` 中新增社区交互任务：
- 每天随机时间触发1-3次（可配置）
- 特殊日期（节日、周末）额外触发
- 任务执行时调用社区管理器生成交互

### 7. 主程序集成
在 `EmailPersonaAssistant._init_components()` 中初始化社区管理器，并注册任务处理器。

## 实施步骤
1. 创建社区配置文件模板
2. 实现数据库表变更
3. 实现社区管理器核心逻辑
4. 实现交互生成器
5. 集成到调度系统
6. 集成到邮件处理器
7. 测试与调试
8. 更新文档

## 预期效果
- 人设之间产生逼真的互动，增加系统拟真度
- 用户收到的邮件中可能会提及“昨天我和XX聊了关于...”等内容
- 社区互动日志可通过数据库查询，便于分析

## 待确认事项
1. 调度频率和特殊时间的具体定义是否满足需求？
2. 交互内容是否需要用户审核或可配置过滤？
3. 是否需要限制交互长度或主题？

请审阅以上计划，如无异议，我将切换到代码模式开始实施。