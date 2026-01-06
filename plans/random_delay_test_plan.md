# 随机延迟功能测试计划

## 1. 测试目标

### 1.1 功能验证
- 验证随机延迟功能按预期工作
- 验证配置系统正确加载和应用
- 验证紧急邮件排除逻辑
- 验证优先级相关的延迟范围

### 1.2 质量保证
- 确保功能稳定性
- 验证性能影响在可接受范围内
- 确保错误处理机制健全
- 验证日志记录完整

### 1.3 兼容性验证
- 确保与现有系统兼容
- 验证配置迁移正确性
- 确保向后兼容性

## 2. 测试环境

### 2.1 测试环境配置
```
测试环境1：开发环境
- Python 3.8+
- SQLite 数据库
- 模拟邮件服务器
- 测试配置文件

测试环境2：集成测试环境
- 完整系统部署
- 真实配置数据
- 监控和日志系统
```

### 2.2 测试数据准备
```python
# 测试配置文件
test_configs = [
    {
        "name": "默认配置",
        "config": {
            "enable_random_delay": True,
            "default_min_seconds": 5,
            "default_max_seconds": 30
        }
    },
    {
        "name": "禁用功能",
        "config": {
            "enable_random_delay": False
        }
    },
    {
        "name": "自定义范围",
        "config": {
            "enable_random_delay": True,
            "priority_based_ranges": {
                "high": {"min": 1, "max": 3},
                "medium": {"min": 3, "max": 10},
                "low": {"min": 10, "max": 20}
            }
        }
    }
]

# 测试邮件数据
test_emails = [
    {
        "id": "test_high_priority",
        "priority": "high",
        "urgency_score": 0.8,
        "expected_delay_range": (0, 5)
    },
    {
        "id": "test_medium_priority", 
        "priority": "medium",
        "urgency_score": 0.5,
        "expected_delay_range": (5, 15)
    },
    {
        "id": "test_low_priority",
        "priority": "low",
        "urgency_score": 0.2,
        "expected_delay_range": (15, 30)
    },
    {
        "id": "test_immediate",
        "priority": "high",
        "urgency_score": 0.95,
        "strategy": "immediate",
        "expected_delay": 0
    }
]
```

## 3. 测试类型和范围

### 3.1 单元测试
#### 3.1.1 RandomDelayManager 测试
```python
# tests/test_random_delay_manager.py
class TestRandomDelayManager(unittest.TestCase):
    
    def test_calculate_random_seconds(self):
        """测试随机秒数计算"""
        # 测试正常范围
        result = RandomDelayManager.calculate_random_seconds(5, 10)
        self.assertGreaterEqual(result, 5)
        self.assertLessEqual(result, 10)
        
        # 测试边界条件
        result = RandomDelayManager.calculate_random_seconds(5, 5)
        self.assertEqual(result, 5)
    
    def test_apply_random_delay(self):
        """测试延迟应用"""
        scheduled_time = datetime(2025, 1, 1, 10, 0, 0)
        config = {
            "enable_random_delay": True,
            "default_min_seconds": 5,
            "default_max_seconds": 10
        }
        
        new_time, delay = RandomDelayManager.apply_random_delay(
            scheduled_time, "medium", config
        )
        
        self.assertGreaterEqual(delay, 5)
        self.assertLessEqual(delay, 10)
        self.assertEqual(new_time, scheduled_time + timedelta(seconds=delay))
    
    def test_should_apply_delay(self):
        """测试延迟应用判断"""
        # 测试启用功能
        config = {"enable_random_delay": True}
        self.assertTrue(RandomDelayManager.should_apply_delay({}, {"strategy": "scheduled"}, config))
        
        # 测试禁用功能
        config = {"enable_random_delay": False}
        self.assertFalse(RandomDelayManager.should_apply_delay({}, {"strategy": "scheduled"}, config))
        
        # 测试立即回复排除
        config = {"enable_random_delay": True, "exclude_immediate_replies": True}
        self.assertFalse(RandomDelayManager.should_apply_delay({}, {"strategy": "immediate"}, config))
```

#### 3.1.2 ReplyStrategyConfig 测试
```python
# tests/test_reply_strategy_config.py
class TestReplyStrategyConfigExtended(unittest.TestCase):
    
    def test_random_delay_config_defaults(self):
        """测试随机延迟配置默认值"""
        config = ReplyStrategyConfig()
        
        # 验证默认值
        self.assertTrue(config.random_delay_config["enable_random_delay"])
        self.assertEqual(config.random_delay_config["default_min_seconds"], 5)
        self.assertEqual(config.random_delay_config["default_max_seconds"], 30)
        
        # 验证优先级范围
        priority_ranges = config.random_delay_config["priority_based_ranges"]
        self.assertEqual(priority_ranges["high"]["min"], 0)
        self.assertEqual(priority_ranges["high"]["max"], 5)
    
    def test_random_delay_config_validation(self):
        """测试配置验证"""
        config = ReplyStrategyConfig()
        
        # 测试有效配置
        config.random_delay_config["default_min_seconds"] = 10
        config.random_delay_config["default_max_seconds"] = 20
        errors = config.validate()
        self.assertEqual(len(errors), 0)
        
        # 测试无效配置
        config.random_delay_config["default_min_seconds"] = -1
        errors = config.validate()
        self.assertGreater(len(errors), 0)
    
    def test_config_serialization(self):
        """测试配置序列化"""
        config = ReplyStrategyConfig()
        config_dict = config.to_dict()
        
        # 验证包含随机延迟配置
        self.assertIn("random_delay_config", config_dict)
        
        # 验证反序列化
        new_config = ReplyStrategyConfig.from_dict(config_dict)
        self.assertEqual(new_config.random_delay_config["enable_random_delay"], True)
```

#### 3.1.3 DynamicReplyScheduler 测试
```python
# tests/test_dynamic_reply_scheduler_random_delay.py
class TestDynamicReplySchedulerRandomDelay(unittest.TestCase):
    
    def setUp(self):
        """测试准备"""
        self.scheduler = DynamicReplyScheduler(":memory:", "test_account")
        
        # 模拟邮件数据
        self.email_data = {
            "email_id": "test_email_123",
            "sender_email": "test@example.com",
            "subject": "测试邮件",
            "body": "测试内容"
        }
    
    def test_apply_random_delay_integration(self):
        """测试随机延迟集成"""
        # 模拟策略结果
        strategy_result = {
            "strategy": "scheduled",
            "scheduled_time": "2025-01-01 10:00:00",
            "priority": "medium"
        }
        
        # 模拟配置
        strategy_config = {
            "random_delay_config": {
                "enable_random_delay": True,
                "default_min_seconds": 5,
                "default_max_seconds": 10
            }
        }
        
        # 应用随机延迟
        result = self.scheduler._apply_random_delay(
            strategy_result, self.email_data, strategy_config
        )
        
        # 验证结果
        self.assertTrue(result["random_delay_applied"])
        self.assertIn("random_delay_seconds", result)
        self.assertIn("original_scheduled_time", result)
        
        # 验证时间变化
        original_time = datetime.strptime(strategy_result["scheduled_time"], "%Y-%m-%d %H:%M:%S")
        new_time = datetime.strptime(result["scheduled_time"], "%Y-%m-%d %H:%M:%S")
        delay = result["random_delay_seconds"]
        
        self.assertEqual(new_time, original_time + timedelta(seconds=delay))
        self.assertGreaterEqual(delay, 5)
        self.assertLessEqual(delay, 10)
    
    def test_immediate_reply_exclusion(self):
        """测试立即回复排除"""
        strategy_result = {
            "strategy": "immediate",
            "priority": "high"
        }
        
        strategy_config = {
            "random_delay_config": {
                "enable_random_delay": True,
                "exclude_immediate_replies": True
            }
        }
        
        result = self.scheduler._apply_random_delay(
            strategy_result, self.email_data, strategy_config
        )
        
        # 验证未应用延迟
        self.assertNotIn("random_delay_applied", result)
```

### 3.2 集成测试
#### 3.2.1 端到端测试
```python
# tests/test_random_delay_e2e.py
class TestRandomDelayEndToEnd(unittest.TestCase):
    
    def test_complete_workflow(self):
        """测试完整工作流程"""
        # 1. 初始化系统
        scheduler = DynamicReplyScheduler("test.db", "test_account")
        
        # 2. 加载测试配置
        config = {
            "random_delay_config": {
                "enable_random_delay": True,
                "default_min_seconds": 5,
                "default_max_seconds": 15
            }
        }
        
        # 3. 处理测试邮件
        email_data = {
            "email_id": "e2e_test_1",
            "sender_email": "sender@example.com",
            "subject": "集成测试邮件",
            "body": "测试内容",
            "received_time": datetime.now().isoformat()
        }
        
        # 4. 决定回复策略
        strategy = scheduler.decide_reply_strategy(email_data)
        
        # 5. 验证结果
        if strategy["strategy"] == "scheduled":
            self.assertIn("random_delay_applied", strategy)
            self.assertTrue(strategy["random_delay_applied"])
            
            # 验证延迟在范围内
            delay = strategy.get("random_delay_seconds", 0)
            self.assertGreaterEqual(delay, 5)
            self.assertLessEqual(delay, 15)
    
    def test_multiple_emails_sequence(self):
        """测试多封邮件序列"""
        # 测试同一发件人多封邮件的延迟分布
        sender_email = "multi_sender@example.com"
        delays = []
        
        for i in range(10):
            email_data = {
                "email_id": f"multi_test_{i}",
                "sender_email": sender_email,
                "subject": f"测试邮件 {i}",
                "body": "测试内容"
            }
            
            # 这里需要模拟完整的处理流程
            # 验证延迟不是固定的，而是随机的
        
        # 统计延迟分布
        # 验证延迟值在合理范围内
        # 验证没有异常的延迟模式
```

#### 3.2.2 数据库集成测试
```python
# tests/test_random_delay_database.py
class TestRandomDelayDatabase(unittest.TestCase):
    
    def test_queue_integration(self):
        """测试队列集成"""
        # 创建队列管理器
        queue_manager = QueueManager("test.db", "test_account")
        
        # 创建调度器
        scheduler = DelayedReplyScheduler("test.db")
        
        # 安排带随机延迟的任务
        email_data = {
            "email_id": "db_test_1",
            "sender_email": "db_test@example.com",
            "subject": "数据库测试",
            "body": "测试内容"
        }
        
        # 计算带随机延迟的时间
        original_time = datetime.now() + timedelta(hours=1)
        config = {
            "enable_random_delay": True,
            "default_min_seconds": 5,
            "default_max_seconds": 10
        }
        
        # 这里需要集成随机延迟逻辑
        # 验证任务正确保存到数据库
        # 验证时间字段包含随机延迟
```

### 3.3 性能测试
#### 3.3.1 延迟计算性能
```python
# tests/test_random_delay_performance.py
class TestRandomDelayPerformance(unittest.TestCase):
    
    def test_delay_calculation_performance(self):
        """测试延迟计算性能"""
        import time
        
        config = {
            "enable_random_delay": True,
            "default_min_seconds": 5,
            "default_max_seconds": 30
        }
        
        # 测试1000次延迟计算
        start_time = time.time()
        
        for i in range(1000):
            RandomDelayManager.calculate_random_seconds(5, 30)
        
        end_time = time.time()
        elapsed = end_time - start_time
        
        # 验证性能在可接受范围内
        self.assertLess(elapsed, 0.1)  # 1000次计算应在0.1秒内完成
        print(f"1000次延迟计算耗时: {elapsed:.3f}秒")
    
    def test_system_throughput_with_delay(self):
        """测试带延迟的系统吞吐量"""
        # 模拟系统负载
        # 测量添加随机延迟后的处理能力
        # 验证性能下降在可接受范围内
```

#### 3.3.2 内存使用测试
```python
def test_memory_usage(self):
    """测试内存使用"""
    import psutil
    import os
    
    process = psutil.Process(os.getpid())
    initial_memory = process.memory_info().rss
    
    # 执行大量延迟计算
    delays = []
    for i in range(10000):
        delay = RandomDelayManager.calculate_random_seconds(1, 100)
        delays.append(delay)
    
    final_memory = process.memory_info().rss
    memory_increase = final_memory - initial_memory
    
    # 验证内存增长在合理范围内
    self.assertLess(memory_increase, 10 * 1024 * 1024)  # 不超过10MB
    print(f"内存增长: {memory_increase / 1024 / 1024:.2f} MB")
```

### 3.4 配置迁移测试
```python
# tests/test_random_delay_config_migration.py
class TestRandomDelayConfigMigration(unittest.TestCase):
    
    def test_backward_compatibility(self):
        """测试向后兼容性"""
        # 旧配置（不含random_delay_config）
        old_config = {
            "default_mode": "ai_scheduled",
            "ai_scheduler_config": {
                "min_delay_hours": 0.5,
                "max_delay_hours": 168
            }
        }
        
        # 应能正确加载并填充默认值
        config = ReplyStrategyConfig.from_dict(old_config)
        
        # 验证包含默认的随机延迟配置
        self.assertIn("random_delay_config", config.to_dict())
        self.assertTrue(config.random_delay_config["enable_random_delay"])
    
    def test_config_migration_tool(self):
        """测试配置迁移工具"""
        # 测试从旧版本配置迁移到新版本
        # 验证随机延迟配置正确添加
```

## 4. 测试执行计划

### 4.1 测试阶段
```
阶段1：单元测试（开发阶段）
- 开发人员本地执行
- 每次提交前必须通过
- 覆盖率目标：>80%

阶段2：集成测试（测试环境）
- 自动化测试套件
- 每日构建时执行
- 验证系统集成

阶段3：系统测试（预生产环境）
- 完整系统测试
- 性能测试
- 用户验收测试

阶段4：验收测试（生产环境）
- 灰度发布测试
- 监控验证
- 用户反馈收集
```

### 4.2 测试数据管理
```python
# 测试数据管理策略
test_data_management = {
    "隔离性": "每个测试用例使用独立的数据",
    "清理策略": "测试后自动清理测试数据",
    "数据生成": "使用工厂模式生成测试数据",
    "数据验证": "验证测试数据的完整性和一致性"
}
```

### 4.3 测试报告
```python
# 测试报告格式
test_report = {
    "测试执行": {
        "总测试用例数": 0,
        "通过数": 0,
        "失败数": 0,
        "跳过数": 0
    },
    "覆盖率": {
        "代码覆盖率": "0%",
        "分支覆盖率": "0%",
        "功能覆盖率": "0%"
    },
    "性能指标": {
        "平均响应时间": "0ms",
        "最大内存使用": "0MB",
        "吞吐量": "0 req/s"
    },
    "问题统计": {
        "严重问题": 0,
        "一般问题": 0,
        "建议改进": 0
    }
}
```

## 5. 自动化测试

### 5.1 测试框架
- **单元测试**: pytest + unittest
- **集成测试**: pytest + 自定义测试框架
- **性能测试**: locust + 自定义性能测试工具
- **API测试**: requests + pytest

### 5.2 持续集成
```yaml
# GitHub Actions 配置示例
name: Random Delay Feature Tests

on:
  push:
    branches: [ main, develop ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v2
    
    - name: Set up Python
      uses: actions/setup-python@v2
      with:
        python-version: '3.8'
    
    - name: Install dependencies
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements.txt
        pip install -r requirements-dev.txt
    
