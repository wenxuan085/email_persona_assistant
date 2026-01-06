# 延时回复逻辑详细设计文档

## 1. 执行摘要

本设计文档提供了邮件助手延时回复功能的完整架构修改方案。设计基于现有系统架构，通过扩展用户配置、增强队列管理、改进AI决策算法和引入定时任务机制，实现了灵活可配置的延时回复功能。

## 2. 设计目标

### 2.1 核心功能目标
1. **用户可配置的回复策略**：支持即时回复和AI调度回复两种模式
2. **智能时间决策**：基于邮件内容、发件人重要性、人设时间表等多因素决定回复时间
3. **动态优先级调整**：支持邮件排队、加急处理和优先级自动提升
4. **可靠的定时机制**：基于APScheduler的闹钟/定时任务系统
5. **向后兼容**：确保现有配置和数据的平滑迁移

### 2.2 非功能性目标
- **性能**：AI调用优化，数据库查询效率
- **可靠性**：错误处理和回退策略
- **可维护性**：模块化设计，清晰的责任分离
- **可扩展性**：支持未来更多决策因素和策略

## 3. 系统架构

### 3.1 高层架构图

```mermaid
graph TB
    subgraph "配置层"
        A[用户配置管理器]
        B[策略配置加载器]
    end
    
    subgraph "决策层"
        C[策略选择器]
        D[AI时间决策器]
        E[紧急程度评估器]
        F[优先级计算器]
    end
    
    subgraph "执行层"
        G[增强队列管理器]
        H[定时任务调度器]
        I[邮件回复生成器]
        J[中断处理器]
    end
    
    subgraph "存储层"
        K[用户配置数据库]
        L[邮件队列数据库]
        M[记忆数据库]
        N[决策日志数据库]
    end
    
    subgraph "外部服务"
        O[DeepSeek AI服务]
        P[Outlook邮件服务]
        Q[MCP记忆服务]
    end
    
    A --> C
    B --> C
    C --> D
    C --> E
    D --> G
    E --> G
    F --> G
    G --> H
    H --> I
    J --> E
    I --> P
    
    K --> A
    L --> G
    M --> D
    M --> E
    N --> D
    
    D --> O
    E --> O
    G --> Q
```

### 3.2 核心组件交互流程

```mermaid
sequenceDiagram
    participant User as 用户配置
    participant Email as 新邮件到达
    participant Strategy as 策略选择器
    participant AI as AI决策器
    participant Queue as 队列管理器
    participant Scheduler as 定时调度器
    participant Handler as 中断处理器
    
    User->>Strategy: 加载回复策略
    Email->>Strategy: 触发邮件处理
    Strategy->>AI: 请求时间决策（如配置）
    AI->>Queue: 返回计划时间
    Queue->>Scheduler: 安排定时任务
    Scheduler-->>Queue: 确认任务安排
    
    Note over Email,Handler: 中断处理流程
    Email->>Handler: 同一发件人新邮件
    Handler->>AI: 重新评估紧急程度
    AI->>Queue: 建议调整时间
    Queue->>Scheduler: 重新安排任务
```

## 4. 详细设计

### 4.1 配置系统扩展

#### 4.1.1 数据结构设计

```python
@dataclass
class ReplyStrategyConfig:
    """回复策略配置数据类"""
    default_mode: str = "ai_scheduled"  # "immediate" 或 "ai_scheduled"
    ai_scheduler_config: Dict[str, Any] = field(default_factory=dict)
    interruption_handling: Dict[str, Any] = field(default_factory=dict)
    queue_management: Dict[str, Any] = field(default_factory=dict)
    
    # 默认配置值
    DEFAULT_AI_CONFIG = {
        "consider_factors": ["urgency", "sender_importance", "persona_schedule", "historical_pattern"],
        "min_delay_hours": 0.5,
        "max_delay_hours": 168,  # 7天
        "working_hours": {
            "start": "09:00",
            "end": "18:00", 
            "timezone": "Asia/Shanghai"
        },
        "exclude_weekends": True,
        "exclude_holidays": True,
        "holiday_config": "festivals.json"
    }
    
    DEFAULT_INTERRUPTION = {
        "enable_reassessment": True,
        "urgency_threshold": "medium",  # low/medium/high
        "temp_reply_enabled": True,
        "max_temp_replies_per_sender": 3,
        "temp_reply_template": "default"
    }
    
    DEFAULT_QUEUE = {
        "enable_priority_queue": True,
        "priority_levels": 3,  # 1-3，1为最高优先级
        "auto_promotion_enabled": True,
        "promotion_threshold_hours": 24,
        "urgent_threshold_score": 0.7
    }
```

#### 4.1.2 配置迁移方案

```python
class ConfigMigrator:
    """配置迁移器，处理从旧版本到新版本的迁移"""
    
    @staticmethod
    def migrate_users_json(old_path: str, new_path: str) -> bool:
        """
        迁移users.json配置文件
        
        Args:
            old_path: 旧配置文件路径
            new_path: 新配置文件路径
            
        Returns:
            是否迁移成功
        """
        try:
            with open(old_path, 'r', encoding='utf-8') as f:
                old_config = json.load(f)
            
            # 检查版本
            version = old_config.get("version", "1.0")
            
            if version.startswith("2."):
                # 已经是新版本，无需迁移
                return True
            
            # 执行迁移
            new_config = {
                "users": [],
                "default_user": old_config.get("default_user"),
                "version": "2.0",
                "description": "迁移自版本 " + version,
                "migration_timestamp": datetime.now().isoformat()
            }
            
            for user in old_config.get("users", []):
                new_user = {
                    **user,
                    "reply_strategy": ReplyStrategyConfig().to_dict()
                }
                new_config["users"].append(new_user)
            
            # 保存新配置
            with open(new_path, 'w', encoding='utf-8') as f:
                json.dump(new_config, f, ensure_ascii=False, indent=2)
            
            return True
            
        except Exception as e:
            logger.error(f"配置迁移失败: {e}")
            return False
```

### 4.2 数据库设计

#### 4.2.1 表结构扩展

```sql
-- 1. reply_queue表扩展
ALTER TABLE reply_queue ADD COLUMN reply_strategy TEXT DEFAULT 'ai_scheduled';
ALTER TABLE reply_queue ADD COLUMN urgency_score REAL DEFAULT 0.0;
ALTER TABLE reply_queue ADD COLUMN sender_importance INTEGER DEFAULT 1;
ALTER TABLE reply_queue ADD COLUMN reassessment_count INTEGER DEFAULT 0;
ALTER TABLE reply_queue ADD COLUMN last_reassessment_time DATETIME;
ALTER TABLE reply_queue ADD COLUMN next_check_time DATETIME;
ALTER TABLE reply_queue ADD COLUMN temp_reply_count INTEGER DEFAULT 0;
ALTER TABLE reply_queue ADD COLUMN context_json TEXT;
ALTER TABLE reply_queue ADD COLUMN decision_factors_json TEXT;

-- 2. 新增决策日志表
CREATE TABLE IF NOT EXISTS reply_strategy_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    queue_id INTEGER NOT NULL,
    strategy_type TEXT NOT NULL,  -- 'initial', 'reassessment', 'promotion', 'interruption'
    decision_time DATETIME NOT NULL,
    scheduled_time DATETIME NOT NULL,
    original_scheduled_time DATETIME,
    urgency_score REAL,
    priority INTEGER,
    factors_json TEXT,
    ai_response TEXT,
    triggered_by TEXT,  -- 'new_email', 'timeout', 'manual'
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (queue_id) REFERENCES reply_queue(id) ON DELETE CASCADE
);

-- 3. 新增发件人重要性表（可选）
CREATE TABLE IF NOT EXISTS sender_importance (
    sender_email TEXT PRIMARY KEY,
    importance_level INTEGER DEFAULT 3,
    category TEXT,  -- 'friend', 'family', 'work', 'service'
    last_interaction DATETIME,
    interaction_count INTEGER DEFAULT 1,
    auto_learned BOOLEAN DEFAULT TRUE,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 创建索引
CREATE INDEX idx_reply_queue_composite ON reply_queue(status, scheduled_reply_time, urgency_score);
CREATE INDEX idx_reply_strategy_log_queue ON reply_strategy_log(queue_id, decision_time);
CREATE INDEX idx_sender_importance_email ON sender_importance(sender_email);
```

#### 4.2.2 数据迁移脚本

```python
class DatabaseMigrator:
    """数据库迁移器"""
    
    @staticmethod
    def migrate_reply_queue(db_path: str):
        """迁移reply_queue表"""
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # 检查表结构
            cursor.execute("PRAGMA table_info(reply_queue)")
            columns = [col[1] for col in cursor.fetchall()]
            
            # 添加缺失的列
            new_columns = [
                ("reply_strategy", "TEXT DEFAULT 'ai_scheduled'"),
                ("urgency_score", "REAL DEFAULT 0.0"),
                ("sender_importance", "INTEGER DEFAULT 1"),
                ("reassessment_count", "INTEGER DEFAULT 0"),
                ("last_reassessment_time", "DATETIME"),
                ("next_check_time", "DATETIME"),
                ("temp_reply_count", "INTEGER DEFAULT 0"),
                ("context_json", "TEXT"),
                ("decision_factors_json", "TEXT")
            ]
            
            for col_name, col_type in new_columns:
                if col_name not in columns:
                    cursor.execute(f"ALTER TABLE reply_queue ADD COLUMN {col_name} {col_type}")
                    logger.info(f"已添加列: {col_name}")
            
            # 创建新表
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS reply_strategy_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    queue_id INTEGER NOT NULL,
                    strategy_type TEXT NOT NULL,
                    decision_time DATETIME NOT NULL,
                    scheduled_time DATETIME NOT NULL,
                    original_scheduled_time DATETIME,
                    urgency_score REAL,
                    priority INTEGER,
                    factors_json TEXT,
                    ai_response TEXT,
                    triggered_by TEXT,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (queue_id) REFERENCES reply_queue(id) ON DELETE CASCADE
                )
            ''')
            
            conn.commit()
            logger.info("数据库迁移完成")
            
        except Exception as e:
            logger.error(f"数据库迁移失败: {e}")
            conn.rollback()
        finally:
            conn.close()
```

### 4.3 AI决策算法设计

#### 4.3.1 多因素决策模型

```python
class MultiFactorDecisionModel:
    """多因素决策模型"""
    
    def __init__(self, weights: Optional[Dict[str, float]] = None):
        """
        初始化决策模型
        
        Args:
            weights: 各因素权重，默认值如下：
                urgency: 0.35
                sender_importance: 0.25
                persona_schedule: 0.20
                historical_pattern: 0.15
                content_complexity: 0.05
        """
        self.weights = weights or {
            "urgency": 0.35,
            "sender_importance": 0.25,
            "persona_schedule": 0.20,
            "historical_pattern": 0.15,
            "content_complexity": 0.05
        }
    
    def calculate_optimal_delay(self, factors: Dict[str, float]) -> float:
        """
        计算最优延迟（小时）
        
        Args:
            factors: 各因素评分（0-1）
            
        Returns:
            建议延迟小时数
        """
        # 基础延迟：2小时
        base_delay = 2.0
        
        # 加权计算调整因子
        adjustment = 0.0
        for factor, weight in self.weights.items():
            score = factors.get(factor, 0.5)
            # 分数越高，延迟越短（紧急程度高->延迟短）
            if factor == "urgency":
                adjustment -= (score * weight * 4)  # 紧急程度影响较大
            elif factor == "sender_importance":
                adjustment -= (score * weight * 2)
            elif factor == "content_complexity":
                adjustment += (score * weight * 3)  # 内容复杂，需要更多时间
        
        # 应用调整
        suggested_delay = max(0.5, base_delay + adjustment)  # 最少0.5小时
        
        return suggested_delay
    
    def suggest_priority(self, factors: Dict[str, float]) -> str:
        """
        建议优先级
        
        Args:
            factors: 各因素评分
            
        Returns:
            priority: "low", "normal", "high", "urgent"
        """
        # 计算综合分数
        total_score = 0.0
        for factor, weight in self.weights.items():
            total_score += factors.get(factor, 0.5) * weight
        
        # 根据分数决定优先级
        if total_score >= 0.8:
            return "urgent"
        elif total_score >= 0.6:
            return "high"
        elif total_score >= 0.4:
            return "normal"
        else:
            return "low"
```

#### 4.3.2 紧急程度评估算法

```python
class UrgencyAssessor:
    """紧急程度评估器"""
    
    URGENCY_KEYWORDS = {
        "high": ["urgent", "紧急", "尽快", "asap", "立即", "马上", "急", "!!!", "？？？"],
        "medium": ["important", "重要", "请尽快", "希望尽快", "期待回复"],
        "low": ["when convenient", "有空时", "不着急", "随意"]
    }
    
    TIME_SENSITIVE_PATTERNS = [
        (r"今天\s*[之内内前]", 0.9),
        (r"明天\s*[之内内前]", 0.7),
        (r"本周\s*[之内内前]", 0.5),
        (r"下周\s*[之内内前]", 0.3),
        (r"\d+\s*小时?内", 0.8),
        (r"\d+\s*天?内", 0.6)
    ]
    
    def assess(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        评估邮件紧急程度
        
        Returns:
            {
                "score": 0.75,
                "level": "high",
                "keywords_found": ["urgent", "尽快"],
                "time_sensitive": True,
                "reason": "检测到紧急关键词和今天的时间要求"
            }
        """
        body = self._extract_body(email_data).lower()
        subject = email_data.get("subject", "").lower()
        
        score = 0.0
        keywords_found = []
        time_sensitive = False
        
        # 1. 关键词检测
        for level, keywords in self.URGENCY_KEYWORDS.items():
            for keyword in keywords:
                if keyword in body or keyword in subject:
                    keywords_found.append(keyword)
                    if level == "high":
                        score += 0.4
                    elif level == "medium":
                        score += 0.2
                    elif level == "low":
                        score -= 0.1
        
        # 2. 时间敏感模式检测
        for pattern, pattern_score in self.TIME_SENSITIVE_PATTERNS:
            if re.search(pattern, body) or re.search(pattern, subject):
                time_sensitive = True
                score += pattern_score
        
        # 3. 标点符号分析
        question_density = (body.count('?') + subject.count('?')) / max(len(body), 1)
        exclamation_density = (body.count('!') + subject.count('!')) / max(len(body), 1)
        
        if question_density > 0.01:  # 每100字符1个问号
            score += min(question_density * 10, 0.2)
        if exclamation_density > 0.01:
            score += min(exclamation_density * 10, 0.3)
        
        # 4. 邮件长度（短邮件可能更紧急）
        if len(body.strip()) < 50:
            score += 0.1
        
        # 限制分数范围
        score = max(0.0, min(1.0, score))
        
        # 确定紧急级别
        if score >= 0.7:
            level = "high"
        elif score >= 0.4:
            level = "medium"
        else:
            level = "low"
        
        return {
            "score": round(score, 2),
            "level": level,
            "keywords_found": keywords_found,
            "time_sensitive": time_sensitive,
            "reason": self._generate_reason(score, keywords_found, time_sensitive)
        }
```

### 4.4 定时任务系统设计

#### 4.4.1 基于APScheduler的实现

```python
class DelayedReplyScheduler:
    """延时回复调度器"""
    
    def __init__(self, config_dir: str):
        self.config_dir = config_dir
        self.scheduler = BackgroundScheduler()
        self.scheduler.start()
        
        # 注册任务存储
        self.task_registry = {}  # queue_id -> job_id
        self.callback_registry = {}  # job_id -> callback_info
        
        #