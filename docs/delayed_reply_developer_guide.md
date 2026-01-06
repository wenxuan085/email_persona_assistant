# 延时回复功能开发者指南

## 目录

1. [架构概述](#架构概述)
2. [核心组件](#核心组件)
3. [API参考](#api参考)
4. [扩展开发](#扩展开发)
5. [测试指南](#测试指南)
6. [部署指南](#部署指南)
7. [贡献指南](#贡献指南)

## 架构概述

### 系统架构图

```
┌─────────────────────────────────────────────────────────────┐
│                   邮件人设助手主系统                         │
├─────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │  邮件接收   │  │  人设引擎   │  │  回复生成   │        │
│  └─────────────┘  └─────────────┘  └─────────────┘        │
└───────────────────────────┬─────────────────────────────────┘
                            │
                    ┌───────▼───────┐
                    │ 延时回复集成器 │
                    │ DelayedReply  │
                    │  Integrator   │
                    └───────┬───────┘
                            │
    ┌───────────────────────┼───────────────────────┐
    │                       │                       │
┌───▼──────┐        ┌──────▼──────┐        ┌───────▼──────┐
│ 决策模型  │        │  队列管理   │        │ 定时任务调度 │
│Decision  │        │ QueueManager│        │  Scheduler   │
│ Model    │        └──────┬──────┘        └───────┬──────┘
└──────────┘               │                       │
    │               ┌──────▼──────┐        ┌───────▼──────┐
    │               │  数据库层   │        │  监控系统    │
    │               │  Database   │        │  Monitor     │
    │               └──────────────┘        └──────────────┘
    │                       │                       │
    └───────────────────────┼───────────────────────┘
                            │
                    ┌───────▼───────┐
                    │  配置管理     │
                    │  Config       │
                    └───────────────┘
```

### 数据流

1. **邮件接收** → 主系统接收新邮件
2. **决策流程** → 延时回复集成器分析邮件并决定回复策略
3. **任务创建** → 如果需要延时回复，创建定时任务
4. **任务调度** → 调度器管理任务执行时间
5. **任务执行** → 在预定时间执行回复任务
6. **状态更新** → 更新任务状态并记录日志
7. **监控告警** → 监控系统跟踪系统状态并触发告警

### 技术栈

- **编程语言**: Python 3.8+
- **Web框架**: Flask (管理界面)
- **任务调度**: APScheduler
- **数据库**: SQLite (轻量级), 支持其他SQL数据库
- **监控**: 自定义监控模块 + psutil (系统指标)
- **测试**: unittest, pytest
- **文档**: Markdown + Sphinx (可选)

## 核心组件

### 1. 延时回复调度器 (DelayedReplyScheduler)

#### 位置
`src/core/delayed_reply_scheduler.py`

#### 职责
- 管理定时任务的创建、取消、重新安排
- 处理任务执行失败的重试逻辑
- 持久化任务状态到数据库
- 提供任务状态查询接口

#### 关键类

```python
class DelayedReplyScheduler:
    """延时回复调度器"""
    
    def __init__(self, db_path: str, config_dir: str = "config"):
        # 初始化调度器
        
    def schedule_reply_task(self, queue_id: int, email_data: Dict[str, Any],
                           scheduled_time: datetime, priority: TaskPriority = TaskPriority.MEDIUM) -> str:
        # 安排回复任务
        
    def cancel_task(self, task_id: str) -> bool:
        # 取消任务
        
    def reschedule_task(self, task_id: str, new_time: datetime) -> bool:
        # 重新安排任务
        
    def register_task_handler(self, task_type: str, handler: Callable):
        # 注册任务处理器
        
    def get_pending_tasks(self, account_id: Optional[str] = None) -> List[Dict[str, Any]]:
        # 获取待处理任务
```

#### 任务状态机

```
PENDING → SCHEDULED → RUNNING → COMPLETED
    │         │          │
    │         │          └─────→ FAILED → RETRYING → (重试成功→COMPLETED)
    │         │                          │
    │         │                          └─────→ (重试失败→FAILED)
    │         │
    └─────→ CANCELLED
```

### 2. 延时回复集成器 (DelayedReplyIntegrator)

#### 位置
`src/core/delayed_reply_integrator.py`

#### 职责
- 集成所有延时回复组件
- 提供统一的API接口
- 处理邮件验证和决策流程
- 管理系统状态和统计信息

#### 关键方法

```python
class DelayedReplyIntegrator:
    """延时回复系统集成器"""
    
    def process_email(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """处理新邮件"""
        # 1. 验证邮件数据
        # 2. 检查中断条件
        # 3. 决定回复策略
        # 4. 执行策略
        # 5. 安排定时任务（如果需要）
        # 6. 返回处理结果
        
    def start(self) -> bool:
        """启动集成系统"""
        
    def stop(self) -> bool:
        """停止集成系统"""
        
    def get_system_stats(self) -> Dict[str, Any]:
        """获取系统统计信息"""
        
    def cleanup_old_data(self, days_old: int = 30):
        """清理旧数据"""
```

### 3. 多因素决策模型 (MultiFactorDecisionModel)

#### 位置
`src/core/multi_factor_decision_model_fixed.py`

#### 职责
- 分析邮件紧急程度
- 评估发件人重要性
- 考虑时间敏感性
- 综合决策回复策略

#### 决策因素

```python
class DecisionFactors:
    """决策因素"""
    
    URGENCY = "urgency"           # 紧急程度 (0.0-1.0)
    SENDER_IMPORTANCE = "sender_importance"  # 发件人重要性 (1-5)
    TIME_SENSITIVITY = "time_sensitivity"    # 时间敏感性 (0.0-1.0)
    CONTENT_COMPLEXITY = "content_complexity" # 内容复杂度 (0.0-1.0)
    WORKING_HOURS = "working_hours"          # 是否工作时间 (bool)
    PRIORITY = "priority"         # 优先级 (high/medium/low)
```

#### 决策算法

```python
def decide_reply_strategy(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
    """决定回复策略"""
    
    # 1. 收集所有因素
    factors = self._collect_factors(email_data)
    
    # 2. 计算每个因素的权重得分
    scores = self._calculate_scores(factors)
    
    # 3. 应用决策规则
    strategy = self._apply_decision_rules(scores)
    
    # 4. 返回决策结果
    return {
        "strategy": strategy["name"],
        "confidence": strategy["confidence"],
        "scheduled_time": strategy["time"],
        "reason": strategy["reason"],
        "factors": factors
    }
```

### 4. 队列管理器 (QueueManager)

#### 位置
`src/core/queue_manager.py`

#### 职责
- 管理待回复邮件队列
- 处理队列优先级
- 提供队列统计信息
- 支持队列中断和重新评估

#### 关键方法

```python
class QueueManager:
    """队列管理器"""
    
    def add_to_queue(self, email_data: Dict[str, Any]) -> int:
        """添加邮件到队列"""
        
    def get_pending_emails(self, limit: int = 100) -> List[Dict[str, Any]]:
        """获取待处理邮件"""
        
    def update_status(self, queue_id: int, status: str, **kwargs):
        """更新队列状态"""
        
    def get_queue_stats(self) -> Dict[str, Any]:
        """获取队列统计"""
        
    def cleanup_old_records(self, days_old: int = 30):
        """清理旧记录"""
```

### 5. 监控系统 (DelayedReplyMonitor)

#### 位置
`src/core/delayed_reply_monitor.py`

#### 职责
- 收集系统指标
- 检查告警条件
- 记录告警历史
- 提供系统状态查询

#### 监控指标

```python
class DelayedReplyMonitor:
    """延时回复系统监控器"""
    
    def collect_system_metrics(self) -> Dict[str, Any]:
        """收集系统指标"""
        return {
            "system": self._collect_system_metrics(),      # CPU、内存、磁盘
            "tasks": self._collect_task_metrics(),         # 任务统计
            "performance": self._collect_performance_metrics(),  # 性能指标
            "database": self._collect_database_metrics()   # 数据库指标
        }
        
    def check_alerts(self, metrics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """检查告警条件"""
        
    def record_alert(self, alert: Dict[str, Any]):
        """记录告警"""
```

## API参考

### 1. 调度器API

#### 安排回复任务
```python
def schedule_reply_task(queue_id: int, email_data: Dict[str, Any],
                       scheduled_time: datetime, priority: TaskPriority = TaskPriority.MEDIUM) -> str:
    """
    安排回复任务
    
    Args:
        queue_id: 队列ID
        email_data: 邮件数据
        scheduled_time: 计划回复时间
        priority: 任务优先级
        
    Returns:
        任务ID
    """
```

#### 取消任务
```python
def cancel_task(task_id: str) -> bool:
    """
    取消任务
    
    Args:
        task_id: 任务ID
        
    Returns:
        是否成功取消
    """
```

#### 获取任务状态
```python
def get_task_status(task_id: str) -> Optional[Dict[str, Any]]:
    """
    获取任务状态
    
    Args:
        task_id: 任务ID
        
    Returns:
        任务状态信息
    """
```

### 2. 集成器API

#### 处理邮件
```python
def process_email(email_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    处理新邮件
    
    Args:
        email_data: 邮件数据，必须包含以下字段：
            - email_id: 邮件ID
            - sender_email: 发件人邮箱
            - subject: 邮件主题
            - body: 邮件正文
            - received_time: 接收时间（ISO格式）
            
    Returns:
        处理结果，包含：
            - success: 是否成功
            - strategy: 回复策略
            - execution: 执行结果
            - task_id: 任务ID（如果是延时回复）
    """
```

#### 获取系统统计
```python
def get_system_stats() -> Dict[str, Any]:
    """
    获取系统统计信息
    
    Returns:
        系统统计字典，包含：
            - metrics: 系统指标
            - queue_stats: 队列统计
            - scheduler_stats: 调度器统计
            - system_status: 系统状态
            - error_count: 错误计数
    """
```

### 3. Web管理API

#### 获取待处理任务
```
GET /delayed_reply/tasks
```

**响应示例**:
```json
{
  "success": true,
  "tasks": [
    {
      "task_id": "reply_123_abc",
      "queue_id": 456,
      "sender_email": "user@example.com",
      "subject": "会议安排",
      "scheduled_time": "2024-01-15T14:30:00+08:00",
      "status": "scheduled",
      "priority": "medium"
    }
  ],
  "total": 1
}
```

#### 取消任务
```
POST /delayed_reply/tasks/{task_id}/cancel
```

**请求体**:
```json
{
  "reason": "用户手动取消"
}
```

#### 重新安排任务
```
POST /delayed_reply/tasks/{task_id}/reschedule
```

**请求体**:
```json
{
  "new_time": "2024-01-15T16:00:00+08:00"
}
```

#### 获取系统状态
```
GET /delayed_reply/status
```

**响应示例**:
```json
{
  "success": true,
  "status": {
    "system_status": "running",
    "scheduler_running": true,
    "queue_size": 5,
    "pending_tasks": 3,
    "failed_tasks_24h": 0,
    "avg_processing_time_ms": 125.5,
    "last_health_check": "2024-01-15T10:30:00+08:00"
  }
}
```

## 扩展开发

### 1. 添加新的回复策略

#### 步骤1: 创建策略类
```python
# src/core/strategies/custom_strategy.py
from typing import Dict, Any
from datetime import datetime, timedelta

class CustomReplyStrategy:
    """自定义回复策略"""
    
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        
    def evaluate(self, email_data: Dict[str, Any], factors: Dict[str, Any]) -> Dict[str, Any]:
        """评估邮件并返回策略"""
        
        # 自定义决策逻辑
        if self._meets_custom_condition(email_data, factors):
            return {
                "name": "custom_strategy",
                "action": "schedule_reply",
                "scheduled_time": self._calculate_custom_time(email_data),
                "priority": "medium",
                "confidence": 0.8,
                "reason": "符合自定义条件"
            }
        
        # 如果不满足条件，返回None让其他策略处理
        return None
        
    def _meets_custom_condition(self, email_data: Dict[str, Any], factors: Dict[str, Any]) -> bool:
        """检查是否满足自定义条件"""
        # 实现自定义条件检查逻辑
        return True
        
    def _calculate_custom_time(self, email_data: Dict[str, Any]) -> datetime:
        """计算自定义回复时间"""
        # 实现自定义时间计算逻辑
        return datetime.now() + timedelta(hours=2)
```

#### 步骤2: 注册策略
```python
# 在集成器初始化时注册策略
from src.core.strategies.custom_strategy import CustomReplyStrategy

class DelayedReplyIntegrator:
    def __init__(self, db_path: str, config_dir: str = "config"):
        # ... 其他初始化代码 ...
        
        # 注册自定义策略
        self._register_custom_strategies()
        
    def _register_custom_strategies(self):
        """注册自定义策略"""
        custom_config = self._load_custom_strategy_config()
        custom_strategy = CustomReplyStrategy(custom_config)
        
        # 将策略添加到决策模型
        self.decision_model.register_strategy("custom_strategy", custom_strategy)
```

#### 步骤3: 配置策略
```json
// config/delayed_reply/custom_strategies.json
{
  "custom_strategy": {
    "enabled": true,
    "conditions": [
      {
        "type": "sender_domain",
        "value": "example.com",
        "operator": "=="
      },
      {
        "type": "subject_keywords",
        "value": ["项目", "报告"],
        "operator": "contains_any"
      }
    ],
    "delay_hours": 2,
    "priority": "medium"
  }
}
```

### 2. 添加新的任务处理器

#### 步骤1: 创建处理器函数
```python
# src/core/task_handlers/custom_handler.py
import logging
from typing import Dict, Any
from datetime import datetime

logger = logging.getLogger(__name__)

def handle_custom_task(task_meta) -> Dict[str, Any]:
    """
    处理自定义任务
    
    Args:
        task_meta: 任务元数据
        
    Returns:
        处理结果
    """
    try:
        logger.info(f"开始处理自定义任务: {task_meta.task_id}")
        
        # 获取任务数据
        task_data = task_meta.to_dict()
        
        # 执行自定义逻辑
        result = _execute_custom_logic(task_data)
        
        logger.info(f"自定义任务处理完成: {task_meta.task_id}")
        
        return {
            "success": True,
            "task_id": task_meta.task_id,
            "result": result,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"自定义任务处理失败: {task_meta.task_id}, 错误: {e}")
        raise
        
def _execute_custom_logic(task_data: Dict[str, Any]) -> Dict[str, Any]:
    """执行自定义逻辑"""
    # 实现自定义业务逻辑
    return {"custom_field": "custom_value"}
```

#### 步骤2: 注册处理器
```python
# 在应用启动时注册处理器
from src.core.task_handlers.custom_handler import handle_custom_task

# 获取集成器实例
integrator = get_integrator_instance()

# 注册自定义任务处理器
integrator.task_scheduler.register_task_handler("custom_task", handle_custom_task)
```

#### 步骤3: 安排自定义任务
```python
# 安排自定义任务
task_id = scheduler