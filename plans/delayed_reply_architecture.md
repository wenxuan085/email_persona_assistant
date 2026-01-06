# 延时回复逻辑架构设计

## 1. 概述

本设计文档描述了邮件助手延时回复功能的架构修改方案，包括用户配置扩展、队列管理加急功能、AI回复时间判断算法、闹钟/定时任务机制等。

## 2. 需求分析

### 2.1 核心需求
1. **用户单独配置延时回复选项**
   - 选项1：收到后即时回复
   - 选项2：收到后交给AI判断回复时间（假设扮演角色在这个时间才看到邮件/有时间回复）并设定闹钟

2. **多封邮件排队/加急功能**
   - 在收到邮件到设定回复时间之间如果再次收到用户邮件，则重新进行回复时间的AI判定
   - AI需要判断用户情绪是否着急，是否需要提前回复
   - 邮件回复内容生成需要考虑排队状态

3. **架构要求**
   - 扩展现有的用户配置结构（users.json）
   - 修改queue_manager.py支持加急队列
   - 修改reply_scheduler.py支持动态策略选择
   - 设计AI判断回复时间的算法
   - 设计闹钟/定时任务机制

### 2.2 非功能性需求
- 向后兼容性
- 配置迁移方案
- 错误处理和回退策略
- 性能考虑

## 3. 当前架构分析

### 3.1 现有模块
1. **UserManager** (`src/core/user_manager.py`)
   - 管理用户-邮箱-人设三层架构
   - 支持用户配置加载和验证

2. **QueueManager** (`src/core/queue_manager.py`)
   - 管理待回复邮件的队列
   - 支持添加、查询、更新、删除操作
   - 数据库表：`reply_queue`

3. **ReplyScheduler** (`src/core/reply_scheduler.py`)
   - 根据邮件内容、人设和当前时间决定最佳回复时间
   - 使用AI进行决策

4. **InterruptionHandler** (`src/core/interruption_handler.py`)
   - 处理新邮件到达时的打断逻辑
   - 评估紧急程度，生成临时回复

5. **MemoryManager** (`src/core/memory_manager.py`)
   - 管理对话历史和用户偏好
   - 包含`reply_queue`表结构定义

### 3.2 数据库表结构（当前）
```sql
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
)
```

## 4. 架构设计

### 4.1 整体架构图

```mermaid
graph TB
    subgraph "输入层"
        A[新邮件到达]
        B[用户配置]
    end
    
    subgraph "决策层"
        C[延时回复策略选择器]
        D[AI回复时间判断器]
        E[紧急程度评估器]
    end
    
    subgraph "执行层"
        F[队列管理器]
        G[定时任务调度器]
        H[邮件回复生成器]
    end
    
    subgraph "存储层"
        I[用户配置数据库]
        J[邮件队列数据库]
        K[记忆数据库]
    end
    
    A --> C
    B --> C
    C --> D
    C --> E
    D --> F
    E --> F
    F --> G
    F --> H
    G --> H
    H --> A
    
    I --> C
    J --> F
    K --> D
    K --> E
```

### 4.2 配置结构设计

#### 4.2.1 用户配置扩展（users.json）
```json
{
  "users": [
    {
      "id": "mingwu",
      "name": "明梧",
      "email": "wenxuan.mu@dukekunshan.edu.cn",
      "enabled": true,
      "description": "",
      "festivals_config": "festivals.json",
      "api_config": {
        "deepseek_api_key": "sk-...",
        "deepseek_base_url": "https://api.deepseek.com",
        "mcp_server_url": "https://github.com/modelcontextprotocol/servers/tree/main/src/memory",
        "mcp_namespace": null
      },
      "reply_strategy": {
        "default_mode": "ai_scheduled",  // "immediate" 或 "ai_scheduled"
        "ai_scheduler_config": {
          "consider_factors": ["urgency", "sender_importance", "persona_schedule", "historical_pattern"],
          "min_delay_hours": 0.5,
          "max_delay_hours": 168,
          "working_hours": {
            "start": "09:00",
            "end": "18:00",
            "timezone": "Asia/Shanghai"
          },
          "exclude_weekends": true,
          "exclude_holidays": true
        },
        "interruption_handling": {
          "enable_reassessment": true,
          "urgency_threshold": "medium",
          "temp_reply_enabled": true,
          "max_temp_replies_per_sender": 3
        },
        "queue_management": {
          "enable_priority_queue": true,
          "priority_levels": 3,
          "auto_promotion_enabled": true,
          "promotion_threshold_hours": 24
        }
      }
    }
  ],
  "default_user": "mingwu",
  "version": "2.0",
  "description": "用户配置文件（支持延时回复）"
}
```

#### 4.2.2 邮箱配置扩展（mailboxes.json）
```json
{
  "mailboxes": [
    {
      "id": "yingxing",
      "user_id": "mingwu",
      "name": "应星",
      "email": "yingxing@example.com",
      "enabled": true,
      "outlook_config": "users/mingwu/mailboxes/yingxing/outlook_config.json",
      "persona_file": "users/mingwu/mailboxes/yingxing/persona.md",
      "senders_file": "users/mingwu/mailboxes/yingxing/senders.txt",
      "triggers_config": "users/mingwu/mailboxes/yingxing/triggers.json",
      "memory_db_suffix": "mingwu_yingxing",
      "settings": {
        "enable_auto_reply": true,
        "enable_active_sending": true,
        "reply_interval_minutes": 60,
        "active_send_interval_hours": 24,
        "max_daily_replies": 50,
        "max_daily_active_sends": 10,
        "reply_strategy_override": null  // 可覆盖用户级配置
      }
    }
  ],
  "version": "2.0",
  "schema": "user_oriented_v2"
}
```

### 4.3 数据库表结构修改

#### 4.3.1 reply_queue表扩展
```sql
-- 新增字段
ALTER TABLE reply_queue ADD COLUMN reply_strategy TEXT DEFAULT 'ai_scheduled';
ALTER TABLE reply_queue ADD COLUMN urgency_score REAL DEFAULT 0.0;
ALTER TABLE reply_queue ADD COLUMN sender_importance INTEGER DEFAULT 1;
ALTER TABLE reply_queue ADD COLUMN reassessment_count INTEGER DEFAULT 0;
ALTER TABLE reply_queue ADD COLUMN last_reassessment_time DATETIME;
ALTER TABLE reply_queue ADD COLUMN next_check_time DATETIME;
ALTER TABLE reply_queue ADD COLUMN temp_reply_count INTEGER DEFAULT 0;
ALTER TABLE reply_queue ADD COLUMN context_json TEXT;  -- 存储决策上下文

-- 创建新索引
CREATE INDEX idx_reply_queue_urgency ON reply_queue(urgency_score);
CREATE INDEX idx_reply_queue_next_check ON reply_queue(next_check_time);
CREATE INDEX idx_reply_queue_strategy ON reply_queue(reply_strategy);
```

#### 4.3.2 新增表：reply_strategy_log
```sql
CREATE TABLE IF NOT EXISTS reply_strategy_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    queue_id INTEGER NOT NULL,
    strategy_type TEXT NOT NULL,  -- 'initial', 'reassessment', 'promotion'
    decision_time DATETIME NOT NULL,
    scheduled_time DATETIME NOT NULL,
    urgency_score REAL,
    factors_json TEXT,  -- 决策因素
    ai_response TEXT,   -- AI原始响应
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (queue_id) REFERENCES reply_queue(id) ON DELETE CASCADE
);
```

### 4.4 类图设计

```mermaid
classDiagram
    class UserConfig {
        +String id
        +String name
        +Boolean enabled
        +ReplyStrategyConfig reply_strategy
        +get_reply_strategy()
        +validate_config()
    }
    
    class ReplyStrategyConfig {
        +String default_mode
        +AISchedulerConfig ai_scheduler_config
        +InterruptionConfig interruption_handling
        +QueueConfig queue_management
        +should_reply_immediately()
        +get_working_hours()
    }
    
    class EnhancedQueueManager {
        +QueueManager base
        +add_email_with_strategy()
        +reassess_urgency()
        +promote_priority()
        +get_urgent_emails()
        +reschedule_based_on_interruption()
    }
    
    class DynamicReplyScheduler {
        +ReplyScheduler base
        +decide_reply_time_with_strategy()
        +calculate_urgency_score()
        +consider_persona_schedule()
        +adjust_for_working_hours()
    }
    
    class AlarmScheduler {
        +APScheduler scheduler
        +schedule_reply_task()
        +schedule_reassessment()
        +cancel_scheduled_task()
        +reschedule_task()
    }
    
    class InterruptionHandler {
        +assess_urgency()
        +generate_temp_reply()
        +should_reassess_schedule()
    }
    
    UserConfig --> ReplyStrategyConfig
    EnhancedQueueManager --> DynamicReplyScheduler
    EnhancedQueueManager --> AlarmScheduler
    EnhancedQueueManager --> InterruptionHandler
    DynamicReplyScheduler --> ReplyStrategyConfig
```

## 5. 模块设计

### 5.1 用户配置扩展模块

#### 5.1.1 UserConfig类扩展
```python
@dataclass
class ReplyStrategyConfig:
    """回复策略配置"""
    default_mode: str = "ai_scheduled"  # "immediate" 或 "ai_scheduled"
    ai_scheduler_config: Dict[str, Any] = field(default_factory=dict)
    interruption_handling: Dict[str, Any] = field(default_factory=dict)
    queue_management: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        # 设置默认值
        default_ai_config = {
            "consider_factors": ["urgency", "sender_importance", "persona_schedule"],
            "min_delay_hours": 0.5,
            "max_delay_hours": 168,
            "working_hours": {"start": "09:00", "end": "18:00", "timezone": "Asia/Shanghai"},
            "exclude_weekends": True,
            "exclude_holidays": True
        }
        
        default_interruption = {
            "enable_reassessment": True,
            "urgency_threshold": "medium",
            "temp_reply_enabled": True,
            "max_temp_replies_per_sender": 3
        }
        
        default_queue = {
            "enable_priority_queue": True,
            "priority_levels": 3,
            "auto_promotion_enabled": True,
            "promotion_threshold_hours": 24
        }
        
        # 合并配置
        self.ai_scheduler_config = {**default_ai_config, **self.ai_scheduler_config}
        self.interruption_handling = {**default_interruption, **self.interruption_handling}
        self.queue_management = {**default_queue, **self.queue_management}
    
    def should_reply_immediately(self) -> bool:
        """是否应该立即回复"""
        return self.default_mode == "immediate"
    
    def get_working_hours(self) -> Tuple[time, time]:
        """获取工作时间"""
        wh = self.ai_scheduler_config.get("working_hours", {})
        start = datetime.strptime(wh.get("start", "09:00"), "%H:%M").time()
        end = datetime.strptime(wh.get("end", "18:00"), "%H:%M").time()
        return start, end
```

#### 5.1.2 UserManager扩展
- 添加`get_user_reply_strategy(user_id)`方法
- 添加`validate_reply_strategy()`方法
- 支持配置迁移（从旧版本升级）

### 5.2 队列管理加急功能

#### 5.2.1 EnhancedQueueManager类
```python
class EnhancedQueueManager(QueueManager):
    """增强的队列管理器，支持加急队列和动态优先级"""
    
    def __init__(self, db_path: str, account_id: str = "default", 
                 reply_strategy: Optional[ReplyStrategyConfig] = None):
        super().__init__(db_path, account_id)
        self.reply_strategy = reply_strategy or ReplyStrategyConfig()
    
    def add_email_with_strategy(self, email_data: Dict[str, Any], 
                               user_config: UserConfig) -> int:
        """
        根据用户策略添加邮件到队列
        
        Args:
            email_data: 邮件数据
            user_config: 用户配置
            
        Returns:
            队列ID
        """
        strategy = user_config.reply_strategy
        
        if strategy.should_reply_immediately():
            # 立即回复：计划时间为当前时间
            scheduled_time = datetime.now()
            reply_strategy = "immediate"
        else:
            # AI调度：使用DynamicReplyScheduler决定时间
            scheduler = DynamicReplyScheduler(self.persona_engine, self.deepseek_service)
            decision = scheduler.decide_reply_time_with_strategy(email_data, strategy)
            scheduled_time = decision["scheduled_reply_time"]
            reply_strategy = "ai_scheduled"
            
            # 记录决策因素
            email_data["urgency_score"] = decision.get("urgency_score", 0.0)
            email_data["decision_factors"] = decision.get("factors", {})
        
        # 添加到队列
        queue_id = self.add_email(email_data, scheduled_time)
        
        # 更新策略信息
        self.update_status(queue_id, "pending", 
                          reply_strategy=reply_strategy,
                          urgency_score=email_data.get("urgency_score", 0.0))
        
        return queue_id
    
    def reassess_urgency(self, queue_id: int, new_email: Dict[str, Any]) -> Dict[str, Any]:
        """
        重新评估紧急程度（当收到同一发件人的新邮件时）
        
        Args:
            queue_id: 队列ID
            new_email: 新邮件数据
            
        Returns:
            重新评估结果
        """
        # 获取现有邮件信息
        existing_email = self.get_email_by_id(queue_id)
        
        # 使用InterruptionHandler评估紧急程度
        handler = InterruptionHandler(self.deepseek_service, self.persona_engine)
        assessment = handler.assess_urgency(new_email, [existing_email])
        
        # 记录重新评估
        self._log_reassessment(queue_id, assessment)
        
        # 如果紧急，调整计划时间
        if assessment["is_urgent"] and assessment["suggested_action"] == "提前回复时间":
            adjustment_hours = assessment["recommended_time_adjustment"]
            new_time = existing_email["scheduled_reply_time"] - timedelta(hours=adjustment_hours)
            self.reschedule(queue_id, new_time)
            
            # 更新紧急程度分数
            self.update_status(queue_id, "pending",
                              urgency_score=assessment.get("urgency_score", 0.8),
                              reassessment_count=existing_email.get("reassessment_count", 0) + 1,
                              last_reassessment_time=datetime.now())
        
        return assessment
    
    def promote_priority(self, queue_id: int):
        """
        自动提升优先级（基于等待时间）
        
        Args:
            queue_id: 队列ID
        """
        email = self.get_email_by_id(queue_id)
        if not email:
            return
        
        # 计算等待时间
        received_time = datetime.fromisoformat(email["received_time"])
        wait_hours = (datetime.now() - received_time).total_seconds() / 3600
        
        # 根据策略决定是否提升
        strategy = self.reply_strategy
        threshold = strategy.queue_management.get("promotion_threshold_hours", 24)
        
        if wait_hours >= threshold:
            current_priority = email.get("priority", 2)
            if current_priority > 1:  # 如果不是最高优先级
                new_priority = current_priority - 1
                self.update_status(queue_id, "pending", priority=new_priority)
                
                # 记录提升
                logger.info(f"邮件 {queue_id} 优先级从 {current_priority} 提升到 {new_priority}")
    
    def get_urgent_emails(self, threshold: float = 0.7) -> List[Dict[str, Any]]:
        """
        获取紧急邮件（基于紧急程度分数）
        
        Args:
            threshold: 紧急程度阈值
            
        Returns:
            紧急邮件列表
        """
        conn = self._get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM reply_queue
            WHERE account_id = ? AND status = 'pending'
            AND urgency_score >= ?
            ORDER BY urgency_score DESC, scheduled_reply_time ASC
        ''', (self.account_id, threshold))
        
        rows = cursor.fetchall()
        conn.close()
        
        emails = []
        for row in rows:
            emails.append(dict(row))
        
        return emails
    
    def _log_reassessment(self, queue_id: int, assessment: Dict[str, Any]):
        """记录重新评估日志"""
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO reply_strategy_log
            (queue_id, strategy_type, decision_time, scheduled_time,
             urgency_score, factors_json, ai_response)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (
            queue_id,
            'reassessment',
            datetime.now().isoformat(),
            assessment.get('scheduled_reply_time', datetime.now()).isoformat(),
            assessment.get('urgency_score', 0.0),
            json.dumps(assessment.get('factors', {})),
            assessment.get('ai_response', '')
        ))
        
        conn.commit()
        conn.close()