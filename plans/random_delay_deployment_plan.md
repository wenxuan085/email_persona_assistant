# 随机延迟功能部署计划

## 1. 部署概述

### 1.1 部署目标
- 将随机延迟功能安全、平滑地集成到生产环境
- 最小化对现有系统的影响
- 确保功能可回滚
- 提供完整的监控和告警

### 1.2 部署范围
- 代码部署：新功能和配置扩展
- 配置更新：用户配置文件迁移
- 数据库变更：无破坏性变更
- 监控部署：新增监控指标

## 2. 部署环境

### 2.1 环境矩阵
```
┌─────────────┬────────────────────┬────────────────────┬────────────────────┐
│   环境     │      开发环境      │     测试环境       │     生产环境       │
├─────────────┼────────────────────┼────────────────────┼────────────────────┤
│ 服务器数量 │         1          │         2          │         3+         │
│ 数据库     │     SQLite本地     │   MySQL测试实例    │  MySQL生产集群     │
│ 配置       │     开发配置       │     测试配置       │     生产配置       │
│ 访问控制   │      开发团队      │     测试团队       │     所有用户       │
│ 监控       │     基础监控       │     完整监控       │     生产监控       │
└─────────────┴────────────────────┴────────────────────┴────────────────────┘
```

### 2.2 依赖检查
```python
# 部署前依赖检查清单
dependencies = {
    "系统要求": [
        "Python 3.8+",
        "SQLite 3.25+ 或 MySQL 5.7+",
        "足够的磁盘空间",
        "网络连接"
    ],
    "软件依赖": [
        "APScheduler >= 3.9.0",
        "SQLAlchemy >= 1.4.0",
        "现有邮件助手系统正常运行"
    ],
    "配置依赖": [
        "有效的用户配置文件",
        "备份的配置文件",
        "迁移脚本可用"
    ]
}
```

## 3. 部署阶段

### 3.1 阶段1：准备阶段（D-7 到 D-1）

#### 3.1.1 代码准备
```bash
# 1. 代码审查完成
git checkout feature/random-delay
git pull origin feature/random-delay

# 2. 构建测试版本
python setup.py sdist bdist_wheel

# 3. 创建部署包
deployment_package = {
    "核心代码": [
        "src/core/reply_strategy_config.py",
        "src/core/dynamic_reply_scheduler.py",
        "src/utils/random_delay.py"
    ],
    "测试代码": [
        "tests/test_random_delay*.py"
    ],
    "配置文件": [
        "config_templates/random_delay_defaults.json"
    ],
    "迁移脚本": [
        "scripts/migrate_random_delay_config.py"
    ],
    "文档": [
        "docs/random_delay_guide.md",
        "plans/random_delay_feature_design.md"
    ]
}
```

#### 3.1.2 配置准备
```python
# 配置迁移策略
migration_strategy = {
    "自动迁移": {
        "描述": "自动为现有用户添加默认随机延迟配置",
        "脚本": "scripts/migrate_random_delay_config.py",
        "回滚脚本": "scripts/rollback_random_delay_config.py"
    },
    "手动迁移": {
        "描述": "重要用户手动验证配置",
        "用户列表": ["admin_user", "critical_user"],
        "验证步骤": ["配置预览", "用户确认", "应用配置"]
    },
    "灰度迁移": {
        "描述": "分批启用功能",
        "批次1": "10% 用户",
        "批次2": "50% 用户",
        "批次3": "100% 用户"
    }
}
```

#### 3.1.3 数据库准备
```sql
-- 检查现有数据库结构
SELECT name FROM sqlite_master WHERE type='table';

-- 验证无破坏性变更
-- 随机延迟功能不需要数据库结构变更
-- 只需要配置字段更新
```

### 3.2 阶段2：测试环境部署（D-Day 09:00-12:00）

#### 3.2.1 部署步骤
```bash
# 步骤1：备份测试环境
backup_dir="/backup/email_assistant_$(date +%Y%m%d_%H%M%S)"
cp -r /opt/email_assistant $backup_dir
echo "测试环境已备份到: $backup_dir"

# 步骤2：停止测试环境服务
systemctl stop email-assistant-test
sleep 10  # 等待服务完全停止

# 步骤3：部署新代码
cd /opt/email_assistant
git fetch origin
git checkout v1.2.0-random-delay
git pull origin v1.2.0-random-delay

# 步骤4：安装依赖
pip install -r requirements.txt --upgrade

# 步骤5：运行数据库迁移
python scripts/migrate_random_delay_config.py --env test --dry-run
python scripts/migrate_random_delay_config.py --env test

# 步骤6：启动服务
systemctl start email-assistant-test
sleep 5  # 等待服务启动

# 步骤7：验证部署
python scripts/verify_random_delay_deployment.py --env test
```

#### 3.2.2 验证检查点
```python
verification_checklist = [
    {
        "检查项": "服务状态",
        "命令": "systemctl status email-assistant-test",
        "期望结果": "active (running)",
        "超时": "30秒"
    },
    {
        "检查项": "配置加载",
        "命令": "python -c 'from src.core.reply_strategy_config import ReplyStrategyConfig; c=ReplyStrategyConfig(); print(c.random_delay_config[\"enable_random_delay\"])'",
        "期望结果": "True",
        "超时": "10秒"
    },
    {
        "检查项": "功能测试",
        "命令": "pytest tests/test_random_delay_integration.py -v",
        "期望结果": "所有测试通过",
        "超时": "300秒"
    },
    {
        "检查项": "API可用性",
        "命令": "curl -f http://localhost:8080/health",
        "期望结果": "HTTP 200",
        "超时": "10秒"
    }
]
```

### 3.3 阶段3：生产环境灰度部署（D-Day 13:00-18:00）

#### 3.3.1 部署策略
```
批次部署计划：
批次1 (13:00-14:00): 10% 用户（内部测试用户）
批次2 (14:00-16:00): 40% 用户（普通用户）
批次3 (16:00-18:00): 50% 用户（剩余用户）

监控间隔：
- 批次部署后：监控15分钟
- 关键指标：错误率、响应时间、队列长度
- 用户反馈：收集前30分钟反馈
```

#### 3.3.2 部署脚本
```bash
#!/bin/bash
# deploy_random_delay.sh

set -e  # 遇到错误立即退出

# 配置
ENVIRONMENT="production"
BACKUP_DIR="/backup/production_$(date +%Y%m%d_%H%M%S)"
DEPLOYMENT_LOG="/var/log/random_delay_deployment.log"
USER_PERCENTAGE=$1  # 传入参数：用户百分比

# 日志函数
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a $DEPLOYMENT_LOG
}

# 步骤1：预检查
log "开始随机延迟功能部署"
log "环境: $ENVIRONMENT, 用户比例: ${USER_PERCENTAGE}%"

# 检查系统状态
if ! systemctl is-active --quiet email-assistant; then
    log "错误: 生产服务未运行"
    exit 1
fi

# 步骤2：备份
log "备份当前系统..."
mkdir -p $BACKUP_DIR
cp -r /opt/email_assistant $BACKUP_DIR/code
cp -r /etc/email_assistant $BACKUP_DIR/config
log "备份完成: $BACKUP_DIR"

# 步骤3：代码部署
log "部署新代码..."
cd /opt/email_assistant
git fetch origin
git checkout v1.2.0-random-delay
git pull origin v1.2.0-random-delay

# 步骤4：依赖更新
log "更新依赖..."
pip install -r requirements.txt --upgrade

# 步骤5：配置迁移（仅对目标用户）
log "迁移配置（用户比例: ${USER_PERCENTAGE}%）..."
python scripts/migrate_random_delay_config.py \
    --env production \
    --user-percentage $USER_PERCENTAGE \
    --enable-feature true

# 步骤6：重启服务
log "重启服务..."
systemctl restart email-assistant
sleep 10  # 等待服务完全启动

# 步骤7：验证部署
log "验证部署..."
python scripts/verify_random_delay_deployment.py \
    --env production \
    --user-percentage $USER_PERCENTAGE

log "部署完成！"
```

#### 3.3.3 监控配置
```python
# 新增监控指标
new_metrics = {
    "random_delay_applied_total": {
        "type": "counter",
        "description": "随机延迟应用总次数",
        "labels": ["priority", "account_id"]
    },
    "random_delay_seconds": {
        "type": "histogram",
        "description": "随机延迟秒数分布",
        "buckets": [1, 5, 10, 15, 20, 30, 60]
    },
    "random_delay_errors_total": {
        "type": "counter",
        "description": "随机延迟错误次数",
        "labels": ["error_type"]
    }
}

# 告警规则
alert_rules = {
    "high_random_delay_error_rate": {
        "condition": "rate(random_delay_errors_total[5m]) > 0.1",
        "severity": "warning",
        "message": "随机延迟错误率过高"
    },
    "random_delay_not_applied": {
        "condition": "random_delay_applied_total == 0 and rate(email_processed_total[5m]) > 10",
        "severity": "critical",
        "message": "随机延迟功能未生效"
    }
}
```

### 3.4 阶段4：监控和优化（D+1 到 D+7）

#### 3.4.1 监控仪表板
```
监控仪表板配置：
1. 功能使用情况
   - 随机延迟应用率
   - 平均延迟时间
   - 各优先级延迟分布

2. 系统性能
   - 响应时间变化
   - 队列处理速度
   - 错误率趋势

3. 业务影响
   - 垃圾邮件识别率
   - 用户满意度
   - 支持请求数量
```

#### 3.4.2 优化调整
```python
# 基于监控数据的优化策略
optimization_strategy = {
    "延迟范围调整": {
        "触发条件": "垃圾邮件识别率 > 阈值",
        "调整动作": "增加默认延迟范围",
        "验证方法": "A/B测试"
    },
    "优先级权重调整": {
        "触发条件": "高优先级邮件延迟投诉",
        "调整动作": "缩小高优先级延迟范围",
        "验证方法": "用户反馈分析"
    },
    "功能开关优化": {
        "触发条件": "特定用户群体问题",
        "调整动作": "按用户组调整配置",
        "验证方法": "分组监控"
    }
}
```

## 4. 回滚计划

### 4.1 回滚触发条件
```python
rollback_triggers = [
    {
        "条件": "错误率增加 > 5%",
        "严重程度": "高",
        "响应时间": "15分钟内"
    },
    {
        "条件": "关键功能故障",
        "严重程度": "紧急",
        "响应时间": "5分钟内"
    },
    {
        "条件": "用户投诉激增",
        "严重程度": "中",
        "响应时间": "30分钟内"
    },
    {
        "条件": "性能下降 > 20%",
        "严重程度": "高",
        "响应时间": "15分钟内"
    }
]
```

### 4.2 回滚步骤
```bash
#!/bin/bash
# rollback_random_delay.sh

set -e

# 配置
BACKUP_DIR="$1"  # 传入备份目录
ROLLBACK_LOG="/var/log/random_delay_rollback.log"

log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a $ROLLBACK_LOG
}

# 步骤1：停止服务
log "停止服务..."
systemctl stop email-assistant

# 步骤2：恢复代码
log "恢复代码..."
rm -rf /opt/email_assistant
cp -r $BACKUP_DIR/code /opt/email_assistant

# 步骤3：恢复配置
log "恢复配置..."
rm -rf /etc/email_assistant
cp -r $BACKUP_DIR/config /etc/email_assistant

# 步骤4：恢复数据库配置
log "恢复数据库配置..."
python scripts/rollback_random_delay_config.py --env production

# 步骤5：重启服务
log "重启服务..."
systemctl start email-assistant

# 步骤6：验证回滚
log "验证回滚..."
python scripts/verify_system_health.py --env production

log "回滚完成！"
```

### 4.3 回滚验证
```python
# 回滚验证检查表
rollback_verification = [
    {
        "检查项": "配置恢复",
        "验证方法": "检查用户配置中是否移除random_delay_config",
        "期望结果": "配置恢复原状"
    },
    {
        "检查项": "功能禁用",
        "验证方法": "测试邮件处理是否无随机延迟",
        "期望结果": "无随机延迟应用"
    },
    {
        "检查项": "系统稳定性",
        "验证方法": "监控系统指标1小时",
        "期望结果": "指标恢复正常水平"
    }
]
```

## 5. 沟通计划

### 5.1 利益相关者沟通
```
沟通矩阵：
┌──────────────┬──────────────┬──────────────┬──────────────┐
│  利益相关者  │   部署前     │   部署中     │   部署后     │
├──────────────┼──────────────┼──────────────┼──────────────┤
│  开发团队    │ 技术评审会议 │ 实时状态更新 │ 复盘会议     │
│  测试团队    │ 测试计划评审 │ 测试结果通报 │ 验收报告     │
│  运维团队    │ 部署方案评审 │ 部署执行协作 │ 监控报告     │
│  产品团队    │ 功能演示     │ 用户反馈收集 │ 效果评估     │
│  最终用户    │ 功能预告     │ 状态通知     │ 使用指南     │
└──────────────┴──────────────┴──────────────┴──────────────┘
```

### 5.2 沟通时间表
```python
communication_timeline = {
    "D-7": "发布功能预告邮件",
    "D-3": "召开部署准备会议",
    "D-1": "发送维护通知",
    "D-Day 08:00": "部署开始通知",
    "D-Day 13:00": "批次1完成通知",
    "D-Day 16:00": "批次2完成通知",
    "D-Day 18:00": "部署完成通知",
    "D+1": "发送部署总结报告",
    "D+7": "发送功能效果报告"
}
```

## 6. 风险评估与缓解

### 6.1 技术风险
```python
technical_risks = [
    {
        "风险": "配置迁移失败",
        "概率": "低",
        "影响": "高",
        "缓解措施": [
            "预生产环境充分测试",
            "备份所有配置文件",
            "提供手动迁移方案"
        ]
    },
    {
        "风险": "性能下降",
        "概率": "中",
        "影响": "中",
        "缓解措施": [
            "性能测试和优化",
            "灰度发布监控",
            "可配置的性能参数"
        ]
    },
    {
        "风险": "与现有功能冲突",
        "概率": "低",
        "影响": "高",
        "缓解措施": [
            "全面的集成测试",
            "代码审查",
            "紧急回滚方案"
        ]
    }
]
```

### 6.2 业务风险
```python
business_risks = [
    {
        "风险": "用户不满延迟",
        "概率": "中",
        "影响": "中",
        "缓解措施": [
            "清晰的用户沟通",
            "可配置的延迟范围",
            "紧急邮件排除机制"
        ]
    },
    {
        "风险": "垃圾邮件识别率未改善",
        "概率": "低",
        "影响": "低",
        "缓解措施": [
            "监控垃圾邮件率",
            "可调整的延迟策略",
            "备选方案准备"
        ]
    }
]
```

## 7. 成功标准

### 7.1 技术成功标准
```python
technical_success_criteria = {
    "部署成功率": "> 99.9%",
    "系统可用性": "> 99.95%",
    "错误率": "< 0.1%",
    "性能影响": "< 5% 响应时间增加",
    "回滚时间": "< 15分钟"
}
```

