# 延时回复功能配置说明

## 目录

1. [配置文件结构](#配置文件结构)
2. [服务配置](#服务配置)
3. [回复策略配置](#回复策略配置)
4. [发件人重要性配置](#发件人重要性配置)
5. [时间窗口配置](#时间窗口配置)
6. [中断规则配置](#中断规则配置)
7. [监控告警配置](#监控告警配置)
8. [数据库配置](#数据库配置)
9. [Web界面配置](#web界面配置)
10. [高级配置示例](#高级配置示例)

## 配置文件结构

延时回复功能的配置文件分布在多个位置：

```
config/
├── service_config.json              # 主服务配置
├── reply_strategy_config.json       # 回复策略配置
├── monitoring_config.json           # 监控配置（可选）
├── users/                           # 用户配置目录
│   └── {username}/                  # 具体用户配置
│       └── mailboxes/               # 邮箱配置
│           └── {mailbox_name}/      # 具体邮箱配置
│               ├── senders.txt      # 发件人重要性配置
│               ├── triggers.json    # 触发规则配置
│               └── persona.md       # 人设配置
└── delayed_reply/                   # 延时回复专用配置（可选）
    ├── rules.json                   # 自定义规则
    └── templates/                   # 回复模板
```

## 服务配置

### 文件位置
`config/service_config.json`

### 配置项说明

```json
{
  "delayed_reply": {
    "enabled": true,                    // 是否启用延时回复功能
    "default_strategy": "smart",        // 默认回复策略
    "max_pending_tasks": 100,           // 最大待处理任务数
    "cleanup_days": 30,                 // 自动清理历史数据的天数
    "monitoring_interval": 60,          // 监控检查间隔（秒）
    
    "scheduler": {
      "jobstore": "sqlite",             // 任务存储方式：sqlite/memory
      "timezone": "Asia/Shanghai",      // 时区设置
      "misfire_grace_time": 60,         // 错过执行的宽限时间（秒）
      "max_instances": 3,               // 最大并发实例数
      "coalesce": true                  // 是否合并错过的作业
    },
    
    "retry_policy": {
      "max_retries": 3,                 // 最大重试次数
      "retry_delays": [60, 300, 1800],  // 重试延迟时间（秒）
      "backoff_factor": 2.0             // 退避因子
    },
    
    "working_hours": {
      "enabled": true,                  // 是否启用工作时间限制
      "timezone": "Asia/Shanghai",      // 工作时间时区
      "weekdays": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
      "start_time": "09:00",            // 工作开始时间
      "end_time": "18:00",              // 工作结束时间
      "holidays": [                     // 节假日列表
        "2024-01-01",
        "2024-02-10",
        "2024-02-11"
      ]
    }
  }
}
```

### 详细说明

#### 1. 基本配置
- **enabled**: 控制延时回复功能的开关
- **default_strategy**: 默认回复策略，可选值：`immediate`、`smart`、`delayed_1h`、`delayed_4h`、`next_working_day`
- **max_pending_tasks**: 系统允许的最大待处理任务数，超过此数量会触发告警
- **cleanup_days**: 自动清理历史数据的天数，设置为0表示不自动清理
- **monitoring_interval**: 系统监控检查的时间间隔

#### 2. 调度器配置
- **jobstore**: 任务存储方式
  - `sqlite`: 使用SQLite数据库持久化存储（推荐）
  - `memory`: 使用内存存储（重启后任务会丢失）
- **timezone**: 系统时区，影响任务调度时间
- **misfire_grace_time**: 任务错过执行后的宽限时间
- **max_instances**: 同一任务的最大并发执行实例数
- **coalesce**: 是否合并错过的作业执行

#### 3. 重试策略
- **max_retries**: 任务执行失败时的最大重试次数
- **retry_delays**: 每次重试的延迟时间数组（单位：秒）
- **backoff_factor**: 指数退避因子，当重试次数超过retry_delays长度时使用

#### 4. 工作时间配置
- **enabled**: 是否启用工作时间限制
- **timezone**: 工作时间的时区
- **weekdays**: 工作日列表
- **start_time/end_time**: 工作时间范围
- **holidays**: 节假日列表，格式为YYYY-MM-DD

## 回复策略配置

### 文件位置
`config/reply_strategy_config.json`

### 配置项说明

```json
{
  "strategies": {
    "immediate": {
      "description": "立即回复",
      "action": "reply_now",
      "conditions": [
        {
          "type": "urgency",
          "operator": ">=",
          "value": 0.8
        },
        {
          "type": "sender_importance",
          "operator": ">=",
          "value": 4
        },
        {
          "type": "working_hours",
          "value": true
        }
      ],
      "priority": "high"
    },
    
    "delayed_1h": {
      "description": "1小时后回复",
      "action": "schedule_reply",
      "delay_minutes": 60,
      "conditions": [
        {
          "type": "urgency",
          "operator": ">=",
          "value": 0.5
        },
        {
          "type": "urgency",
          "operator": "<",
          "value": 0.8
        }
      ],
      "priority": "medium"
    },
    
    "delayed_4h": {
      "description": "4小时后回复",
      "action": "schedule_reply",
      "delay_minutes": 240,
      "conditions": [
        {
          "type": "urgency",
          "operator": "<",
          "value": 0.5
        },
        {
          "type": "sender_importance",
          "operator": "<",
          "value": 3
        }
      ],
      "priority": "low"
    },
    
    "next_working_day": {
      "description": "下一个工作日回复",
      "action": "schedule_reply",
      "schedule_type": "next_working_day",
      "conditions": [
        {
          "type": "working_hours",
          "value": false
        },
        {
          "type": "urgency",
          "operator": "<",
          "value": 0.7
        }
      ],
      "priority": "low"
    },
    
    "smart": {
      "description": "智能调度",
      "action": "smart_schedule",
      "algorithm": "multi_factor",
      "factors": [
        {
          "name": "urgency",
          "weight": 0.4,
          "threshold": 0.7
        },
        {
          "name": "sender_importance",
          "weight": 0.3,
          "threshold": 0.6
        },
        {
          "name": "time_sensitivity",
          "weight": 0.2,
          "threshold": 0.5
        },
        {
          "name": "content_complexity",
          "weight": 0.1,
          "threshold": 0.4
        }
      ],
      "priority": "auto"
    }
  },
  
  "fallback_strategy": "delayed_4h",
  
  "override_rules": [
    {
      "condition": {
        "sender_email": "boss@company.com"
      },
      "strategy": "immediate",
      "description": "老板邮件立即回复"
    },
    {
      "condition": {
        "subject_contains": ["紧急", "URGENT", "ASAP"]
      },
      "strategy": "immediate",
      "description": "紧急主题立即回复"
    },
    {
      "condition": {
        "received_time": {
          "hour": 22,
          "operator": ">="
        }
      },
      "strategy": "next_working_day",
      "description": "晚上10点后收到的邮件下一个工作日回复"
    }
  ]
}
```

### 策略类型说明

#### 1. 立即回复 (immediate)
- **适用场景**: 紧急邮件、重要发件人、工作时间
- **执行方式**: 立即发送回复
- **优先级**: 高

#### 2. 定时回复 (delayed_*)
- **适用场景**: 非紧急邮件、普通优先级
- **执行方式**: 在指定延迟后发送回复
- **支持的时间单位**: 分钟、小时、天

#### 3. 下一个工作日回复 (next_working_day)
- **适用场景**: 非工作时间收到的非紧急邮件
- **执行方式**: 在下一个工作日的工作时间发送回复

#### 4. 智能调度 (smart)
- **适用场景**: 需要综合考虑多个因素的复杂场景
- **执行方式**: 基于多因素决策模型动态决定回复时间
- **算法**: 支持多种决策算法

### 条件类型

#### 1. 紧急程度 (urgency)
- **值范围**: 0.0-1.0
- **计算方式**: 基于邮件内容分析
- **操作符**: `>`, `>=`, `<`, `<=`, `==`

#### 2. 发件人重要性 (sender_importance)
- **值范围**: 1-5
- **数据来源**: `senders.txt` 配置文件
- **操作符**: `>`, `>=`, `<`, `<=`, `==`

#### 3. 工作时间 (working_hours)
- **值类型**: 布尔值
- **判断依据**: 当前时间是否在工作时间范围内

#### 4. 时间敏感性 (time_sensitivity)
- **值范围**: 0.0-1.0
- **判断依据**: 邮件中提到的时间相关关键词

#### 5. 内容复杂度 (content_complexity)
- **值范围**: 0.0-1.0
- **计算方式**: 基于邮件长度、段落数、专业术语数量等

### 覆盖规则

覆盖规则允许为特定条件设置特殊的回复策略，优先级高于普通策略：

```json
{
  "condition": {
    "field": "value",
    "field2": {
      "operator": "comparison",
      "value": 123
    }
  },
  "strategy": "strategy_name",
  "description": "规则描述"
}
```

支持的字段：
- `sender_email`: 发件人邮箱
- `sender_name`: 发件人姓名
- `subject_contains`: 主题包含的关键词数组
- `body_contains`: 正文包含的关键词数组
- `received_time`: 接收时间条件
- `has_attachment`: 是否有附件

## 发件人重要性配置

### 文件位置
`config/users/{username}/mailboxes/{mailbox_name}/senders.txt`

### 文件格式

```
# 格式：邮箱地址,重要性级别(1-5),备注
# 重要性级别：5=非常重要，4=重要，3=普通，2=不太重要，1=不重要

boss@company.com,5,直接上级
colleague@company.com,3,同事
important.client@company.com,4,重要客户
newsletter@example.com,1,新闻订阅
spam@example.com,1,垃圾邮件
```

### 重要性级别说明

| 级别 | 描述 | 建议回复策略 |
|------|------|------------|
| 5 | 非常重要 | 立即回复或最短延迟 |
| 4 | 重要 | 较短延迟（1小时内） |
| 3 | 普通 | 正常延迟（1-4小时） |
| 2 | 不太重要 | 较长延迟（4小时以上） |
| 1 | 不重要 | 最大延迟或下一个工作日 |

### 通配符支持

支持使用通配符匹配发件人：

```
# 匹配特定域名的所有发件人
*@company.com,3,公司内部邮件

# 匹配特定前缀的所有发件人
support@*,4,客服邮件

# 匹配所有发件人（默认级别）
*,2,默认级别
```

### 优先级规则

1. 精确匹配优先于通配符匹配
2. 靠前的规则优先于靠后的规则
3. 如果没有匹配的规则，使用默认级别（可在配置中设置）

## 时间窗口配置

### 工作日定义

在 `service_config.json` 的 `working_hours` 部分配置：

```json
"weekdays": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
```

支持的工作日名称：
- `Monday`, `Tuesday`, `Wednesday`, `Thursday`, `Friday`, `Saturday`, `Sunday`
- 或使用数字：`1`（周一）到 `7`（周日）

### 节假日配置

```json
"holidays": [
  "2024-01-01",  // 元旦
  "2024-02-10",  // 春节
  "2024-02-11",  // 春节
  "2024-04-04",  // 清明节
  "2024-05-01",  // 劳动节
  "2024-06-10",  // 端午节
  "2024-09-17",  // 中秋节
  "2024-10-01"   // 国庆节
]
```

### 特殊时间规则

可以在 `reply_strategy_config.json` 中配置特殊时间规则：

```json
{
  "time_rules": [
    {
      "name": "morning_rush",
      "description": "早高峰时间",
      "time_range": {
        "start": "08:00",
        "end": "10:00"
      },
      "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
      "action": "delay",
      "delay_minutes": 30
    },
    {
      "name": "weekend",
      "description": "周末",
      "days": ["Saturday", "Sunday"],
      "action": "next_working_day"
    },
    {
      "name": "lunch_break",
      "description": "午休时间",
      "time_range": {
        "start": "12:00",
        "end": "13:30"
      },
      "days": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"],
      "action": "delay",
      "delay_minutes": 90
    }
  ]
}
```

## 中断规则配置

### 文件位置
`config/delayed_reply/rules.json`（可选）

### 配置示例

```json
{
  "interruption_rules": {
    "enabled": true,
    
    "sender_frequency": {
      "threshold": 3,
      "time_window_minutes": 60,
      "action": "reassess_all",
      "description": "同一发件人在1小时内发送3封以上邮件时重新评估所有相关邮件"
    },
    
    "urgent_keywords": {
      "keywords": ["紧急", "尽快", "马上", "URGENT", "ASAP"],
      "action": "immediate",
      "description": "邮件中包含紧急关键词时立即回复"
    },
    
    "high_importance_sender": {
      "importance_level": 5,
      "action": "immediate",
      "description": "非常重要发件人的邮件立即回复"
    },
    
    "user_intervention": {
      "enabled": true,
      "action": "cancel_or_reschedule",
      "description": "用户手动操作时取消或重新安排任务"
    }
  },
  
  "reassessment_rules": {
    "enabled": true,
    "max_reassessments": 3,
    "reassessment_delay_minutes": 5
  }
}
```

### 中断类型

#### 1. 发件人频率中断
当同一发件人在短时间内发送多封邮件时触发，通常表示有紧急事项需要处理。

#### 2. 紧急关键词中断
邮件内容中包含紧急关键词时触发，无论原定回复策略是什么。

#### 3. 高重要性发件人中断
发件人重要性级别为5时触发，确保重要联系人的邮件得到及时处理。

#### 4. 用户干预中断
用户通过Web界面手动操作时触发，尊重用户的直接指令。

## 监控告警配置

### 文件位置
`config/monitoring_config.json`

### 配置示例

```json
{
  "delayed_reply_monitoring": {
    "enabled": true,
    "metrics_interval": 60,
    
    "alert_thresholds": {
      "pending_tasks": {
        "warning": 50,
        "critical": 100,
        "description": "待处理任务数量"
      },
      
      "failed_tasks_24h": {
        "warning": 5,
        "critical": 10,
        "description": "24小时内失败任务数量"
      },
      
      "avg_processing_time": {
        "warning": 300,
        "critical": 600,
        "description": "平均处理时间（秒）"
      },
      
      "memory_usage": {
        "warning": 500,
        "critical": 800,
        "description": "内存使用量（MB）"
      },
      
      "queue_delay": {
        "warning": 300,
        "critical": 600,
        "description": "队列延迟时间（秒）"
      }
    },
    
    "notification": {
      "enabled": true,
      "methods": ["log", "