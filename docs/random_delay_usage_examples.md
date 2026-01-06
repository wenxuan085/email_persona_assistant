# 随机回复间隔功能使用示例

## 概述

本文档提供随机回复间隔功能在不同场景下的具体使用示例，帮助用户理解如何配置和应用该功能。每个示例都包含完整的配置、使用步骤和预期效果。

## 示例目录

1. [基础示例：快速启用功能](#基础示例快速启用功能)
2. [优先级示例：不同优先级邮件处理](#优先级示例不同优先级邮件处理)
3. [冷却机制示例：同一发件人处理](#冷却机制示例同一发件人处理)
4. [排除规则示例：紧急邮件即时回复](#排除规则示例紧急邮件即时回复)
5. [生产环境示例：完整配置方案](#生产环境示例完整配置方案)
6. [监控示例：性能监控和告警](#监控示例性能监控和告警)
7. [故障恢复示例：配置错误处理](#故障恢复示例配置错误处理)

## 基础示例：快速启用功能

### 场景描述
新用户希望快速启用随机回复间隔功能，了解基本效果。

### 配置示例

```json
{
  "random_delay_config": {
    "enable_random_delay": true,
    "default_min_seconds": 10,
    "default_max_seconds": 30,
    "same_sender_cooldown": 300
  }
}
```

### 使用步骤

1. **应用配置**
   ```bash
   # 为所有用户启用功能
   python scripts/config_manager.py --set enable_random_delay=true --all-users
   
   # 设置默认延迟范围
   python scripts/config_manager.py --set default_min_seconds=10 --all-users
   python scripts/config_manager.py --set default_max_seconds=30 --all-users
   ```

2. **验证配置**
   ```bash
   # 检查配置是否生效
   python scripts/config_manager.py --get random_delay_config --user test_user
   ```

3. **测试功能**
   ```python
   # 测试脚本 test_basic_delay.py
   from src.utils.random_delay import RandomDelayManager
   from datetime import datetime
   
   manager = RandomDelayManager()
   sender = "test@example.com"
   priority = "medium"
   base_time = datetime.now()
   
   delay = manager.calculate_delay(sender, priority, base_time)
   print(f"为发件人 {sender} 计算的延迟: {delay} 秒")
   ```

### 预期效果

1. **邮件处理**：
   - 所有邮件回复都会添加10-30秒的随机延迟
   - 同一发件人在5分钟内不会重复应用延迟

2. **日志输出示例**：
   ```
   2025-01-01 10:00:00 INFO [random_delay] 为发件人 test@example.com 应用随机延迟: 15秒
   ```

3. **监控指标**：
   - 延迟应用率：接近100%
   - 平均延迟时间：约20秒

## 优先级示例：不同优先级邮件处理

### 场景描述
用户希望根据邮件优先级应用不同的延迟范围。

### 配置示例

```json
{
  "random_delay_config": {
    "enable_random_delay": true,
    "priority_based_ranges": {
      "high": {"min": 0, "max": 5},
      "medium": {"min": 5, "max": 15},
      "low": {"min": 15, "max": 30}
    }
  }
}
```

### 使用步骤

1. **应用优先级配置**
   ```bash
   python scripts/config_manager.py --set priority_based_ranges.high.min=0 --all-users
   python scripts/config_manager.py --set priority_based_ranges.high.max=5 --all-users
   ```

2. **测试不同优先级**
   ```python
   from src.utils.random_delay import RandomDelayManager
   
   manager = RandomDelayManager()
   sender = "test@example.com"
   
   delay_high = manager.calculate_delay(sender, "high", datetime.now())
   print(f"高优先级延迟: {delay_high} 秒")
   ```

### 预期效果

1. **邮件处理**：
   - 高优先级邮件：0-5秒随机延迟
   - 中优先级邮件：5-15秒随机延迟
   - 低优先级邮件：15-30秒随机延迟

## 冷却机制示例：同一发件人处理

### 场景描述
防止对同一发件人在短时间内重复应用随机延迟。

### 配置示例

```json
{
  "random_delay_config": {
    "enable_random_delay": true,
    "same_sender_cooldown": 600,
    "max_consecutive_delay": 3
  }
}
```

### 使用步骤

1. **配置冷却参数**
   ```bash
   python scripts/config_manager.py --set same_sender_cooldown=600 --all-users
   python scripts/config_manager.py --set max_consecutive_delay=3 --all-users
   ```

2. **测试冷却机制**
   ```python
   from src.utils.random_delay import RandomDelayManager
   from datetime import datetime, timedelta
   
   manager = RandomDelayManager()
   sender = "frequent@example.com"
   
   time1 = datetime.now()
   delay1 = manager.calculate_delay(sender, "medium", time1)
   
   time2 = time1 + timedelta(seconds=10)
   should_delay2 = manager.should_apply_delay(sender, "medium", time2)
   print(f"10秒后是否应用延迟: {should_delay2}")
   ```

### 预期效果

1. **邮件处理**：
   - 同一发件人在10分钟内不会重复应用延迟
   - 连续3次延迟后，第4次邮件将跳过延迟

## 排除规则示例：紧急邮件即时回复

### 场景描述
某些特定场景需要即时回复，不应用随机延迟。

### 配置示例

```json
{
  "random_delay_config": {
    "enable_random_delay": true,
    "exclude_immediate_replies": true,
    "exclude_high_priority": true,
    "excluded_domains": ["urgent.example.com"],
    "excluded_senders": ["admin@company.com"]
  }
}
```

### 使用步骤

1. **配置排除规则**
   ```bash
   python scripts/config_manager.py --set exclude_immediate_replies=true --all-users
   python scripts/config_manager.py --set excluded_domains.0=urgent.example.com --all-users
   ```

2. **测试排除规则**
   ```python
   from src.utils.random_delay import RandomDelayManager
   
   manager = RandomDelayManager()
   
   sender1 = "alert@urgent.example.com"
   should_delay1 = manager.should_apply_delay(sender1, "medium", datetime.now())
   print(f"排除域名邮件是否延迟: {should_delay1}")
   ```

### 预期效果

1. **邮件处理**：
   - 紧急域名邮件立即回复
   - 管理员邮件无延迟
   - 高优先级邮件快速处理

## 生产环境示例：完整配置方案

### 场景描述
生产环境需要平衡安全性和用户体验。

### 配置示例

```json
{
  "random_delay_config": {
    "enable_random_delay": true,
    "default_min_seconds": 5,
    "default_max_seconds": 30,
    "priority_based_ranges": {
      "high": {"min": 0, "max": 5},
      "medium": {"min": 5, "max": 15},
      "low": {"min": 15, "max": 45}
    },
    "same_sender_cooldown": 300,
    "max_consecutive_delay": 5,
    "exclude_immediate_replies": true,
    "cleanup_history_hours": 24,
    "enable_detailed_logging": true
  }
}
```

### 使用步骤

1. **部署完整配置**
   ```bash
   python scripts/deploy_delayed_reply.py --config production_config.json
   ```

2. **验证生产配置**
   ```bash
   python scripts/verify_delayed_reply_system.py --full-check
   ```

### 预期效果

1. **系统性能**：
   - 平均延迟：10-20秒
   - 错误率：< 1%

2. **业务指标**：
   - 垃圾邮件识别率降低：> 50%
   - 邮件送达率提升：> 10%

## 监控示例：性能监控和告警

### 场景描述
建立完整的监控体系。

### 监控配置

```json
{
  "monitoring_config": {
    "random_delay_metrics": {
      "enabled": true,
      "interval": 60,
      "metrics": [
        "application_rate",
        "average_delay",
        "error_rate",
        "cooldown_triggered",
        "exclusion_applied"
      ]
    },
    "alerts": {
      "error_rate_threshold": 0.05,
      "avg_delay_threshold": 30
    }
  }
}
```

### 使用步骤

1. **设置监控**
   ```bash
   python scripts/setup_monitoring.py --component random_delay --interval 60
   ```

2. **查看监控数据**
   ```bash
   python -c "
   from src.utils.random_delay import get_random_delay_manager
   m = get_random_delay_manager()
   stats = m.get_statistics()
   print('监控统计:', stats)
   "
   ```

### 预期效果

1. **监控能力**：
   - 实时跟踪性能指标
   - 自动告警异常情况
   - 历史数据可查询

## 故障恢复示例：配置错误处理

### 场景描述
配置错误导致功能异常时的恢复流程。

### 问题场景

1. **配置错误**：`default_min_seconds` 大于 `default_max_seconds`
2. **功能异常**：随机延迟不生效或报错

### 恢复步骤

1. **诊断问题**
   ```bash
   # 检查配置
   python scripts/config_manager.py --get random_delay_config --user test_user
   
   # 验证配置
   python scripts/verify_delayed_reply_system.py --check-config
   ```

2. **修复配置**
   ```bash
   # 重置错误配置
   python scripts/config_manager.py --reset random_delay_config --user test_user
   
   # 重新设置正确配置
   python scripts/config_manager.py --set default_min_seconds=5 --user test_user
   python scripts/config_manager.py --set default_max_seconds=30 --user test_user
   ```

3. **验证恢复**
   ```bash
   # 测试功能
   python scripts/test_delayed_reply_integration.py --quick-test
   
   # 检查日志
   grep "应用随机延迟" logs/email_assistant.log | tail -5
   ```

### 预期效果

1. **恢复时间**：< 5分钟
2. **数据完整性**：无数据丢失
3. **业务影响**：最小化

## 总结

### 使用建议

1. **新用户**：从基础示例开始，逐步增加复杂度
2. **生产环境**：使用完整配置方案，并设置监控
3. **故障处理**：遵循故障恢复流程，快速恢复

### 最佳实践

1. **配置管理**：使用配置文件而非命令行逐个设置
2. **监控先行**：部署前先设置监控
3. **测试验证**：任何配置变更后都要进行测试

### 支持资源

1. **文档**：参考其他随机延迟相关文档
2. **工具**：使用提供的脚本进行配置和管理
3. **社区**：有问题时查看GitHub Issues或社区论坛

通过以上示例，用户可以快速掌握随机回复间隔功能的使用方法，并根据实际需求进行配置和优化。
