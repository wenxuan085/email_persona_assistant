# 排队与打断功能设计文档

## 概述
为邮件助手添加排队与打断功能，实现智能延迟回复、多邮件合并处理、催促识别与响应。

## 功能需求
1. **延迟回复**：收到邮件后不立即回复，由AI根据人设和邮件内容动态决定最佳回复时间
2. **队列管理**：待回复邮件进入队列，按计划时间发送
3. **打断机制**：等待期间收到新邮件时，AI判断是否催促并相应调整回复策略
4. **临时回复**：对催促邮件可发送临时回复（如“稍后回复”）
5. **合并回复**：AI判断多封邮件是否应合并回复
6. **持久化存储**：队列状态持久化到数据库，服务重启后恢复

## 系统架构

### 新增模块
1. **QueueManager** - 队列管理（增删改查、状态维护）
2. **ReplyScheduler** - 回复时间决策（调用AI决定回复时间）
3. **InterruptionHandler** - 打断处理（催促判断、队列调整）
4. **QueueProcessor** - 队列处理（定时检查并发送到期回复）

### 数据流
```mermaid
graph TD
    A[收到邮件] --> B{是否白名单?}
    B -->|否| C[忽略]
    B -->|是| D[调用ReplyScheduler决定回复时间]
    D --> E[邮件加入队列]
    F[定时检查队列] --> G{是否有到期邮件?}
    G -->|是| H[生成回复并发送]
    G -->|否| F
    I[收到新邮件] --> J{同一发件人有待回复邮件?}
    J -->|是| K[调用InterruptionHandler判断催促]
    J -->|否| D
    K --> L{是否催促?}
    L -->|是| M[调整回复时间或发送临时回复]
    L -->|否| N[新邮件独立加入队列]
```

## 详细设计

### 1. 数据模型

#### 队列表 (reply_queue)
```sql
CREATE TABLE IF NOT EXISTS reply_queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id TEXT NOT NULL,                    -- 账户标识（用于多账户）
    email_id TEXT NOT NULL,                      -- Outlook邮件ID
    sender_email TEXT NOT NULL,                  -- 发件人邮箱
    subject TEXT,                                -- 邮件主题
    body TEXT,                                   -- 邮件正文（摘要或完整内容）
    received_time DATETIME,                      -- 邮件接收时间
    scheduled_reply_time DATETIME,               -- 计划回复时间（由AI决定）
    actual_reply_time DATETIME,                  -- 实际回复时间
    status TEXT DEFAULT 'pending',               -- 状态：pending, processing, sent, cancelled, urgent_pending
    priority INTEGER DEFAULT 2,                  -- 优先级：1低, 2正常, 3高
    reply_content TEXT,                          -- 生成的回复内容（可为空）
    temp_reply_sent BOOLEAN DEFAULT 0,           -- 是否已发送临时回复
    merge_group_id TEXT,                         -- 合并回复分组ID
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 索引
CREATE INDEX idx_status ON reply_queue(status);
CREATE INDEX idx_scheduled_time ON reply_queue(scheduled_reply_time);
CREATE INDEX idx_sender ON reply_queue(sender_email);
CREATE INDEX idx_account ON reply_queue(account_id);
```

### 2. 回复时间决策 (ReplyScheduler)

#### 决策流程
1. 输入：邮件数据（发件人、主题、正文）、人设信息、当前时间
2. 调用DeepSeek API，提供以下提示词：
```
你是一个{人设名称}的邮件助手。你收到了一封来自{发件人}的邮件。

邮件主题：{主题}
邮件内容：{正文}

当前时间：{当前时间}
你的身份特征：{人设描述}

请根据以下因素决定一个合适的回复时间：
- 你的日程安排（如学生上课时间、上班族工作时间）
- 邮件的紧急程度和内容
- 当前时间和日期（工作日/周末）
- 你希望维持的回复形象

输出格式必须是JSON：
{
  "scheduled_reply_time": "YYYY-MM-DD HH:MM:SS",
  "reason": "解释原因，例如：'因为是周末，所以安排在周一上午回复'",
  "priority": "normal"  // 可选：normal, high, urgent
}
```
3. 解析AI返回的JSON，验证时间格式，设置计划回复时间

#### 配置支持
在 `persona.json` 中添加可选配置：
```json
"reply_time_rules": {
  "min_delay_hours": 0,          // 最小延迟小时数
  "max_delay_hours": 72,         // 最大延迟小时数
  "preferred_time_windows": [    // 偏好回复时间段
    {"weekday": "09:00-18:00"},
    {"weekend": "10:00-20:00"}
  ],
  "urgency_threshold": "3 hours", // 紧急阈值
  "allow_immediate_reply": false  // 是否允许立即回复
}
```

### 3. 打断机制 (InterruptionHandler)

#### 催促判断
当同一发件人在队列中有待回复邮件时，对新邮件进行催促判断：
```
这是一封后续邮件：
{新邮件内容}

之前已经有一封待回复邮件（主题：{原邮件主题}）。
请判断这封新邮件是否在催促回复，或者表达急迫情绪。

输出JSON：
{
  "is_urgent": true/false,
  "urgency_level": "low/medium/high",
  "suggested_action": "提前回复时间|发送临时回复|保持原计划",
  "reason": "判断依据"
}
```

#### 处理策略
- `is_urgent: true` 且 `urgency_level: high` → 立即发送临时回复，并大幅提前原计划回复时间
- `is_urgent: true` 且 `urgency_level: medium` → 提前原计划回复时间（如提前50%）
- `is_urgent: true` 且 `urgency_level: low` → 小幅提前原计划回复时间（如提前20%）
- `is_urgent: false` → 新邮件独立加入队列，不影响原计划

#### 临时回复模板
临时回复内容可由人设配置，或由AI生成：
```
{收件人}，你好！

看到你的邮件了，我现在有点忙，稍后会详细回复你。

祝好，
{人设名称}
```

### 4. 合并回复判断
当同一发件人在队列中有多封待回复邮件时，在发送前判断是否合并：
```
以下是来自同一发件人的多封待回复邮件：
1. 主题：{主题1}，内容：{内容摘要1}
2. 主题：{主题2}，内容：{内容摘要2}

请判断是否应该合并为一封回复，还是分开回复。
考虑因素：话题相关性、时间间隔、邮件重要性。

输出JSON：
{
  "should_merge": true/false,
  "merge_reason": "合并/分开的原因",
  "suggested_reply_structure": "合并回复时的结构建议"
}
```

### 5. 队列处理 (QueueProcessor)

#### 定时检查
- 使用现有调度器，新增队列检查任务（默认每1分钟一次）
- 检查条件：`status = 'pending' AND scheduled_reply_time <= CURRENT_TIMESTAMP`
- 对于到期的邮件，执行以下流程：
  1. 更新状态为 `processing`
  2. 调用 `EmailHandler.generate_reply()` 生成回复内容
  3. 发送邮件（通过 OutlookService）
  4. 更新状态为 `sent`，记录实际回复时间

#### 并发处理
- 支持多账户并发处理
- 每个账户顺序处理，避免重复发送

### 6. 配置更新

#### triggers.json 新增
```json
"queue_processing": {
  "enabled": true,
  "check_interval_minutes": 1,
  "max_retries": 3,
  "retry_delay_minutes": 5
}
```

#### persona.json 新增（可选）
```json
"reply_time_rules": { ... },
"interruption_handling": {
  "temp_reply_templates": {
    "busy": "我现在有点忙，{delay_time}后回复你。",
    "acknowledge": "收到你的邮件了，我会尽快处理。"
  },
  "merge_preference": "auto"  // auto, always_merge, never_merge
}
```

## 集成点

### 修改现有组件
1. **EmailHandler.process_incoming_email()**
   - 不再立即回复
   - 调用 ReplyScheduler 决定回复时间
   - 调用 QueueManager 加入队列
   - 返回 null（表示不立即回复）

2. **EmailHandler** 新增方法
   - `add_to_queue(email_data, scheduled_time)`
   - `process_queue()` - 处理到期邮件
   - `handle_interruption(new_email, existing_queue_items)`

3. **TaskScheduler** 新增任务
   - `check_reply_queue` - 定期检查队列

4. **MemoryManager** 扩展
   - 添加队列表初始化
   - 提供队列查询方法

## API 设计

### QueueManager 类
```python
class QueueManager:
    def __init__(self, db_path: str, account_id: str):
        pass
    
    def add_email(self, email_data: dict, scheduled_time: datetime) -> str:
        """添加邮件到队列，返回队列ID"""
    
    def get_pending_emails(self, limit: int = 100) -> List[dict]:
        """获取待处理邮件"""
    
    def get_emails_by_sender(self, sender_email: str) -> List[dict]:
        """获取发件人的所有队列邮件"""
    
    def update_status(self, queue_id: str, status: str, **kwargs):
        """更新邮件状态"""
    
    def remove_email(self, queue_id: str):
        """从队列移除"""
    
    def reschedule(self, queue_id: str, new_time: datetime):
        """重新安排回复时间"""
```

### ReplyScheduler 类
```python
class ReplyScheduler:
    def __init__(self, persona_engine, deepseek_service):
        pass
    
    def decide_reply_time(self, email_data: dict) -> dict:
        """决定回复时间，返回包含 scheduled_time 和 priority 的字典"""
    
    def should_merge_replies(self, emails: List[dict]) -> dict:
        """判断是否合并回复"""
```

### InterruptionHandler 类
```python
class InterruptionHandler:
    def __init__(self, deepseek_service, persona_engine):
        pass
    
    def assess_urgency(self, new_email: dict, existing_emails: List[dict]) -> dict:
        """评估新邮件的紧急程度"""
    
    def generate_temp_reply(self, email_data: dict) -> str:
        """生成临时回复"""
```

## 错误处理与恢复

### 错误场景
1. **AI服务不可用**：使用默认回复时间（如当前时间+2小时）
2. **队列处理失败**：重试机制，超过最大重试次数后标记为失败
3. **邮件发送失败**：保留在队列中，下次重试

### 监控指标
- 队列大小
- 平均等待时间
- 处理成功率
- 催促邮件比例

## 测试策略

### 单元测试
1. QueueManager 数据库操作
2. ReplyScheduler 时间决策逻辑
3. InterruptionHandler 催促判断

### 集成测试
1. 完整流程：收信 → 排队 → 到期发送
2. 打断流程：多邮件 → 催促识别 → 时间调整
3. 合并回复流程

### 模拟测试
- 模拟 OutlookService 和 DeepSeekService
- 测试各种人设场景（学生、上班族）

## 部署计划

### 阶段1：基础排队功能
1. 实现 QueueManager 和数据库表
2. 修改 EmailHandler 将邮件加入队列
3. 实现简单的固定延迟回复（如2小时）

### 阶段2：AI决策
1. 实现 ReplyScheduler 和 InterruptionHandler
2. 集成 AI 决策
3. 添加临时回复功能

### 阶段3：高级功能
1. 合并回复
2. 优先级队列
3. 监控和报表

## 风险评估与缓解

### 风险1：AI决策延迟增加响应时间
- 缓解：缓存决策结果，为相似邮件使用相同决策
- 缓解：提供超时回退机制

### 风险2：队列积压
- 缓解：设置最大队列长度，超过时自动提升优先级
- 缓解：监控报警机制

### 风险3：临时回复过于频繁
- 缓解：限制同一发件人临时回复频率（如每天最多1次）

## 后续优化

1. **学习用户习惯**：根据历史回复时间调整决策模型
2. **个性化规则**：允许用户自定义回复时间偏好
3. **队列可视化**：Web界面查看和管理队列
4. **智能合并**：基于话题相似性的自动合并

---

*文档版本：1.0*
*创建日期：2025-12-20*
*最后更新：2025-12-20*