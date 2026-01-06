# 特殊日期检测功能详细设计

## 概述
扩展现有邮件助手系统，支持基于人设规则和用户记忆的特殊日期检测与邮件发送。

## 数据模型

### 1. 人设规则日期 (Persona Rule Dates)
存储在 `persona.json` 的 `special_dates` 数组中。

**示例结构：**
```json
{
  "special_dates": [
    {
      "id": "student_final_week",
      "name": "期末周",
      "description": "学生期末复习周",
      "date_rule": {
        "rule_type": "date_range",
        "start_month": 6,
        "start_day": 15,
        "end_month": 6,
        "end_day": 30,
        "recurring": true,
        "lunar": false
      },
      "reminder": {
        "advance_days": 0,
        "send_time": "09:00"
      },
      "email_context": "这是期末考试周，我正在紧张复习中。",
      "enabled": true
    }
  ]
}
```

**支持的规则类型：**
- `fixed_date`: 固定日期 (年-月-日)
- `relative_date`: 相对日期 (如"每年6月的第三个星期一")
- `date_range`: 日期范围 (开始和结束日期)
- `lunar_date`: 农历日期

### 2. 用户记忆日期 (User Memory Dates)
存储在用户偏好的 `important_dates` 数组中。

**示例结构：**
```json
{
  "important_dates": [
    {
      "id": "user_birthday_123",
      "type": "birthday",
      "name": "张三的生日",
      "date": "1990-05-20",
      "recurring": true,
      "reminder": {
        "advance_days": 7,
        "send_time": "10:00"
      },
      "metadata": {
        "source": "user_input",
        "created_at": "2025-12-20"
      },
      "enabled": true
    }
  ]
}
```

## 组件扩展

### 1. 记忆管理器扩展 (MemoryManager)
**新增方法：**
- `add_important_date(email: str, date_info: dict) -> str`
- `remove_important_date(email: str, date_id: str) -> bool`
- `get_important_dates(email: str) -> List[dict]`
- `get_today_important_dates(email: str) -> List[dict]`
- `get_upcoming_important_dates(email: str, days_ahead: int = 7) -> List[dict]`

**存储位置：**
- 继续使用 `user_preferences` 表中的 `important_dates` JSON字段
- 保持与现有MCP记忆服务器的同步

### 2. 特殊日期检测器 (SpecialDateChecker)
**新模块：** `src/utils/special_date_checker.py`

**核心功能：**
- 加载人设规则和用户记忆日期
- 检查给定日期是否匹配任何特殊日期
- 支持多种规则类型的日期计算
- 返回匹配的日期详情，用于邮件生成

**主要接口：**
```python
class SpecialDateChecker:
    def __init__(self, persona_config_path: str, memory_manager: MemoryManager):
        pass
    
    def check_date(self, date: datetime = None) -> List[dict]:
        """检查指定日期的所有特殊日期"""
        pass
    
    def check_date_for_user(self, email: str, date: datetime = None) -> List[dict]:
        """检查指定用户在该日期的特殊日期"""
        pass
    
    def get_upcoming_dates(self, days_ahead: int = 30) -> List[dict]:
        """获取未来一段时间内的所有特殊日期"""
        pass
```

### 3. 任务调度器扩展 (TaskScheduler)
**新增任务类型：** `check_special_dates`

**调度配置：**
- 在 `triggers.json` 中添加 `special_date_triggers` 部分
- 默认每日检查一次（可配置检查时间）

**示例配置：**
```json
{
  "special_date_triggers": {
    "enabled": true,
    "check_time": "08:00",
    "advance_check_days": 7,
    "only_whitelist": true
  }
}
```

### 4. 邮件处理器扩展 (EmailHandler)
**新增方法：**
- `process_special_date_greeting(date_info: dict, recipient_email: str) -> Tuple[str, str]`
  - 根据日期类型和上下文生成个性化邮件
  - 使用AI生成内容，可结合预定义模板

**提示词构建：**
- 扩展 `persona_engine.get_prompt_template()` 支持 `special_date` 类型
- 在提示词中包含日期上下文和人设状态

## 工作流程

### 每日检查流程
1. **调度触发**：每日指定时间执行 `check_special_dates` 任务
2. **日期检测**：`SpecialDateChecker` 检查当天是否匹配任何特殊日期
3. **用户筛选**：对于每个匹配的日期，获取相关用户（白名单）
4. **邮件生成**：为每个用户生成个性化邮件内容
5. **邮件发送**：通过Outlook服务发送邮件
6. **记录更新**：在记忆系统中记录发送历史

### 邮件生成逻辑
```
日期类型 -> 选择邮件模板 -> 构建AI提示词 -> 生成内容 -> 发送
```

## 集成点

### 主程序初始化
在 `EmailPersonaAssistant._init_components()` 中添加：
```python
# 特殊日期检测器
self.special_date_checker = SpecialDateChecker(
    persona_config=persona_config,
    memory_manager=self.memory_manager
)
```

### 任务处理器注册
在 `EmailPersonaAssistant._register_task_handlers()` 中添加：
```python
self.scheduler.register_task_handler("check_special_dates", self._check_special_dates)
```

### 任务处理实现
```python
def _check_special_dates(self):
    """检查特殊日期并发送邮件"""
    # 获取白名单用户
    # 检查每个用户的特殊日期
    # 发送邮件
```

## 配置更新

### 1. persona.json 扩展
添加 `special_dates` 字段，支持人设相关日期规则。

### 2. triggers.json 扩展
添加 `special_date_triggers` 配置节。

### 3. 数据库迁移
无需迁移，现有 `important_dates` 字段可直接使用。

## 测试策略

### 单元测试
- `SpecialDateChecker` 的日期匹配逻辑
- `MemoryManager` 的日期CRUD操作
- `EmailHandler` 的特殊日期邮件生成

### 集成测试
- 完整流程：从日期检测到邮件发送
- 与现有节日检测功能的兼容性

### 测试数据
提供示例人设配置和用户记忆日期进行测试。

## 后续扩展可能性
1. **提前提醒**：支持日期前N天发送提醒邮件
2. **日期发现**：从对话中自动提取重要日期
3. **日历集成**：连接外部日历服务同步日期
4. **多时区支持**：针对不同时区的用户调整发送时间

## 实施优先级
1. 核心检测逻辑 (SpecialDateChecker)
2. 记忆管理器扩展
3. 调度器集成
4. 邮件生成扩展
5. 配置更新和测试