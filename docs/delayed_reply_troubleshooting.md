# 延时回复功能故障排除指南

## 目录

1. [快速诊断](#快速诊断)
2. [常见问题及解决方案](#常见问题及解决方案)
3. [错误代码解析](#错误代码解析)
4. [日志分析指南](#日志分析指南)
5. [性能优化建议](#性能优化建议)
6. [恢复和备份](#恢复和备份)
7. [联系技术支持](#联系技术支持)

## 快速诊断

### 1. 系统状态检查

运行以下命令检查系统基本状态：

```bash
# 检查Python环境
python --version

# 检查依赖包
pip list | grep -E "(apscheduler|sqlalchemy|flask)"

# 检查服务状态
python scripts/check_environment.py

# 检查延时回复系统
python scripts/verify_delayed_reply_system.py
```

### 2. 快速诊断脚本

使用内置诊断脚本进行快速检查：

```bash
# 运行完整诊断
python scripts/diagnostic_service.py --check delayed_reply

# 检查特定组件
python scripts/diagnostic_service.py --check scheduler
python scripts/diagnostic_service.py --check queue
python scripts/diagnostic_service.py --check database
```

### 3. Web界面状态检查

访问Web管理界面查看系统状态：
- `http://localhost:5000/delayed_reply/status` - 系统状态
- `http://localhost:5000/delayed_reply/stats` - 统计信息
- `http://localhost:5000/delayed_reply/health` - 健康检查

## 常见问题及解决方案

### 问题1：延时回复功能未启用

**症状**：
- 收到的邮件都立即回复，没有延迟
- Web界面中看不到延时回复相关选项
- 日志中没有延时回复相关的记录

**可能原因**：
1. 配置文件中 `enabled` 设置为 `false`
2. 服务配置未正确加载
3. 系统初始化失败

**解决方案**：

1. **检查配置文件**：
   ```bash
   # 检查服务配置
   cat config/service_config.json | grep -A5 -B5 "delayed_reply"
   
   # 确保enabled为true
   # "delayed_reply": {
   #   "enabled": true,
   #   ...
   # }
   ```

2. **重启服务**：
   ```bash
   # 停止服务
   pkill -f "python.*main.py"
   
   # 启动服务
   python src/main.py --config config/service_config.json
   ```

3. **检查初始化日志**：
   ```bash
   # 查看启动日志
   tail -f logs/email_assistant.log | grep -i "delayed_reply"
   
   # 应该看到类似信息：
   # INFO: 延时回复调度器初始化完成
   # INFO: 延时回复系统集成器初始化完成
   ```

### 问题2：任务没有按时执行

**症状**：
- 计划在特定时间回复的邮件没有发送
- 任务状态一直显示为"scheduled"或"pending"
- 没有错误日志，但任务未执行

**可能原因**：
1. 调度器未运行
2. 系统时间不正确
3. 数据库连接问题
4. 任务错过执行时间

**解决方案**：

1. **检查调度器状态**：
   ```bash
   # 查看调度器状态
   curl http://localhost:5000/delayed_reply/status 2>/dev/null | python -m json.tool
   
   # 检查scheduler_running字段
   # "scheduler_running": true
   ```

2. **检查系统时间**：
   ```bash
   # 查看系统时间
   date
   
   # 查看时区设置
   timedatectl status
   
   # 确保时区与配置一致（默认Asia/Shanghai）
   ```

3. **检查数据库连接**：
   ```bash
   # 检查数据库文件
   ls -la data/*.db
   
   # 检查数据库连接
   python -c "
   import sqlite3
   try:
       conn = sqlite3.connect('data/email_history.db')
       cursor = conn.cursor()
       cursor.execute('SELECT 1')
       print('数据库连接正常')
       conn.close()
   except Exception as e:
       print(f'数据库连接失败: {e}')
   "
   ```

4. **检查错过执行的任务**：
   ```bash
   # 查看错过执行的任务
   sqlite3 data/email_history.db "
   SELECT task_id, task_type, scheduled_time, status, error_message
   FROM task_metadata
   WHERE status = 'failed' OR status = 'pending'
   ORDER BY scheduled_time DESC
   LIMIT 10;
   "
   ```

### 问题3：Web界面无法访问

**症状**：
- 浏览器访问 `http://localhost:5000/delayed_reply` 显示错误
- 无法连接服务器
- 页面加载缓慢或空白

**可能原因**：
1. Web服务未启动
2. 端口被占用
3. 防火墙阻止
4. 配置错误

**解决方案**：

1. **检查Web服务状态**：
   ```bash
   # 检查Web进程
   ps aux | grep -E "(app.py|flask)"
   
   # 检查端口占用
   netstat -tlnp | grep :5000
   
   # 启动Web服务
   python src/web/app.py --port 5000 --debug
   ```

2. **检查防火墙设置**：
   ```bash
   # Windows: 检查防火墙规则
   netsh advfirewall firewall show rule name=all | findstr "5000"
   
   # 如果需要，添加防火墙规则
   netsh advfirewall firewall add rule name="Email Assistant Web" dir=in action=allow protocol=TCP localport=5000
   ```

3. **检查配置**：
   ```bash
   # 检查Web配置
   cat src/web/app.py | grep -n "delayed_reply"
   
   # 确保路由正确配置
   # @app.route('/delayed_reply')
   # def delayed_reply_page():
   #     ...
   ```

### 问题4：任务执行失败

**症状**：
- 任务状态显示为"failed"
- 错误日志中有异常信息
- 重试次数达到上限

**可能原因**：
1. 邮件发送失败
2. 网络连接问题
3. 认证失败
4. 资源不足

**解决方案**：

1. **查看失败任务详情**：
   ```bash
   # 查看失败任务
   sqlite3 data/email_history.db "
   SELECT task_id, task_type, scheduled_time, retry_count, error_message
   FROM task_metadata
   WHERE status = 'failed'
   ORDER BY updated_at DESC
   LIMIT 5;
   "
   ```

2. **检查邮件发送配置**：
   ```bash
   # 检查邮件配置
   cat config/outlook_config.json | python -m json.tool
   
   # 测试邮件发送
   python -c "
   from src.core.email_handler import EmailHandler
   try:
       handler = EmailHandler('config/outlook_config.json')
       print('邮件处理器初始化成功')
   except Exception as e:
       print(f'邮件处理器初始化失败: {e}')
   "
   ```

3. **手动重试失败任务**：
   ```python
   # 使用Python脚本手动重试
   import sqlite3
   from src.core.delayed_reply_integrator import DelayedReplyIntegrator
   
   integrator = DelayedReplyIntegrator("data/email_history.db")
   
   # 获取失败任务
   conn = sqlite3.connect("data/email_history.db")
   cursor = conn.cursor()
   cursor.execute("SELECT task_id FROM task_metadata WHERE status = 'failed'")
   failed_tasks = cursor.fetchall()
   
   # 手动重试
   for task_id, in failed_tasks:
       print(f"重试任务: {task_id}")
       success = integrator.task_scheduler.force_execute_task(task_id)
       print(f"结果: {'成功' if success else '失败'}")
   ```

### 问题5：性能问题

**症状**：
- 系统响应缓慢
- 任务处理延迟
- 内存或CPU使用率高

**可能原因**：
1. 任务数量过多
2. 数据库性能问题
3. 资源限制
4. 配置不合理

**解决方案**：

1. **优化任务数量**：
   ```bash
   # 查看任务统计
   sqlite3 data/email_history.db "
   SELECT status, COUNT(*) as count
   FROM task_metadata
   GROUP BY status;
   "
   
   # 如果pending任务过多，考虑：
   # 1. 增加max_pending_tasks限制
   # 2. 清理旧任务
   # 3. 优化策略减少任务生成
   ```

2. **数据库优化**：
   ```bash
   # 优化数据库
   sqlite3 data/email_history.db "VACUUM;"
   sqlite3 data/email_history.db "ANALYZE;"
   
   # 重建索引
   sqlite3 data/email_history.db "
   REINDEX task_metadata;
   REINDEX email_queue;
   "
   ```

3. **调整配置**：
   ```json
   {
     "delayed_reply": {
       "scheduler": {
         "max_instances": 5,  // 增加并发数
         "thread_pool_size": 20  // 增加线程池大小
       },
       "cleanup_days": 7  // 更频繁地清理旧数据
     }
   }
   ```

## 错误代码解析

### 调度器错误

| 错误代码 | 描述 | 解决方案 |
|---------|------|---------|
| SCHEDULER_001 | 调度器初始化失败 | 检查数据库连接和配置 |
| SCHEDULER_002 | 任务调度失败 | 检查任务参数和时间设置 |
| SCHEDULER_003 | 任务执行失败 | 查看具体异常信息 |
| SCHEDULER_004 | 重试次数超限 | 检查重试策略配置 |

### 集成器错误

| 错误代码 | 描述 | 解决方案 |
|---------|------|---------|
| INTEGRATOR_001 | 组件初始化失败 | 检查依赖组件状态 |
| INTEGRATOR_002 | 邮件验证失败 | 检查邮件数据格式 |
| INTEGRATOR_003 | 策略决策失败 | 检查策略配置 |
| INTEGRATOR_004 | 任务执行失败 | 查看任务处理器日志 |

### 监控器错误

| 错误代码 | 描述 | 解决方案 |
|---------|------|---------|
| MONITOR_001 | 指标收集失败 | 检查系统资源访问权限 |
| MONITOR_002 | 告警检查失败 | 检查告警阈值配置 |
| MONITOR_003 | 数据库写入失败 | 检查数据库连接和权限 |
| MONITOR_004 | 监控线程异常 | 重启监控服务 |

### 数据库错误

| 错误代码 | 描述 | 解决方案 |
|---------|------|---------|
| DB_001 | 连接失败 | 检查数据库文件路径和权限 |
| DB_002 | 查询失败 | 检查SQL语句和表结构 |
| DB_003 | 写入失败 | 检查磁盘空间和权限 |
| DB_004 | 事务失败 | 检查并发访问和锁 |

## 日志分析指南

### 日志文件位置

```
logs/
├── email_assistant.log          # 主日志文件
├── delayed_reply.log           # 延时回复专用日志（如果启用）
├── error.log                   # 错误日志
└── access.log                  # 访问日志（Web界面）
```

### 关键日志信息

#### 1. 初始化日志
```
INFO: 延时回复调度器初始化完成，数据库: data/email_history.db
INFO: 延时回复系统集成器初始化完成
INFO: 任务处理器注册完成
INFO: 延时回复系统已启动
```

#### 2. 任务处理日志
```
INFO: 回复任务已安排，ID: reply_123_abc, 队列ID: 456, 时间: 2024-01-15 14:30:00
DEBUG: 任务执行成功: reply_123_abc, 类型: reply_email
WARNING: 作业错过执行: reply_123_abc
ERROR: 作业执行失败: reply_123_abc, 异常: Connection refused
```

#### 3. 监控日志
```
DEBUG: 健康检查: {'scheduler_running': True, 'job_count': 5, ...}
WARNING: [WARNING] PENDING_TASKS_HIGH: 待处理任务过多: 150
ERROR: [ERROR] FAILED_TASKS_HIGH: 24小时内失败任务过多: 15
```

### 日志分析命令

```bash
# 查看最新日志
tail -f logs/email_assistant.log

# 搜索延时回复相关日志
grep -i "delayed_reply\|scheduler\|任务" logs/email_assistant.log

# 搜索错误日志
grep -i "error\|exception\|failed" logs/email_assistant.log

# 按时间范围查看日志
sed -n '/2024-01-15 10:00:00/,/2024-01-15 11:00:00/p' logs/email_assistant.log

# 统计错误类型
grep -o "ERROR:.*" logs/email_assistant.log | sort | uniq -c | sort -rn

# 导出任务执行日志
grep -E "(任务执行|作业执行)" logs/email_assistant.log > task_execution.log
```

### 日志级别配置

在 `config/service_config.json` 中配置日志级别：

```json
{
  "logging": {
    "level": "INFO",  // DEBUG, INFO, WARNING, ERROR
    "delayed_reply_level": "DEBUG",
    "file": "logs/email_assistant.log",
    "max_size_mb": 10,
    "backup_count": 5
  }
}
```

## 性能优化建议

### 1. 数据库优化

#### 索引优化
```sql
-- 添加常用查询的索引
CREATE INDEX IF NOT EXISTS idx_task_metadata_status 
ON task_metadata(status, scheduled_time);

CREATE INDEX IF NOT EXISTS idx_task_metadata_account 
ON task_metadata(account_id, status);

CREATE INDEX IF NOT EXISTS idx_email_queue_status 
ON email_queue(status, scheduled_reply_time);
```

#### 定期维护
```bash
# 每日维护脚本
#!/bin/bash
# 清理旧数据
sqlite3 data/email_history.db "DELETE FROM task_metadata WHERE created_at < date('now', '-30 days');"
# 优化数据库
sqlite3 data/email_history.db "VACUUM;"
sqlite3 data/email_history.db "ANALYZE;"
```

### 2. 内存优化

#### 配置调整
```json
{
  "delayed_reply": {
    "scheduler": {
      "jobstore": "sqlite",  // 使用数据库而不是内存
      "max_instances": 3,     // 限制并发数
      "thread_pool_size": 10  // 合理设置线程池大小
    },
    "cache_size": 1000,       // 限制缓存大小
    "cleanup_days": 7         // 更频繁地清理数据
  }
}
```

#### 监控内存使用
```python
# 内存监控脚本
import psutil
import time

def monitor_memory(interval=60):
    process = psutil.Process()
    while True:
        memory_info = process.memory_info()
        print(f"内存使用: {memory_info.rss / 1024 / 1024:.1f} MB")
        time.sleep(interval)
```

### 3. 任务处理优化

#### 批量处理
```python
# 批量处理任务示例
def process_tasks_in_batch(task_ids, batch_size=10):
    for i in range(0, len(task_ids), batch_size):
        batch = task_ids[i:i+batch_size]
        # 批量处理逻辑
        process_batch(batch)
```

#### 异步处理
```python
# 使用异步处理提高响应速度
import asyncio
from concurrent.futures import ThreadPoolExecutor

async def process_email_async(email_data):
    loop = asyncio.get_event_loop()
    with ThreadPoolExecutor() as executor:
        result = await loop.run_in_executor(
            executor, 
            integrator.process_email, 
            email_data
        )
        return result
```

### 4. 网络优化

#### 连接池配置
```python
# 数据库连接池
from sqlalchemy import create_engine
from sqlalchemy.pool import QueuePool

engine = create_engine(
    'sqlite:///data/email_history.db',
    poolclass=QueuePool,
    pool_size=5,
    max_overflow=10,
    pool_timeout=30,
    pool_recycle=3600
)
```

#### 重试策略优化
```json
{
  "retry_policy": {
    "max_retries": 3,
    "retry_delays": [30, 60, 120],  // 更合理的重试间隔
    "backoff_factor": 1.5,
    "jitter": true  // 添加随机抖动避免惊群效应
  }
}
```

## 恢复和备份

### 1. 数据备份

#### 定期备份脚本
```bash
#!/bin/bash
# backup_delayed_reply.sh
BACKUP_DIR="backups/delayed_reply"
DATE=$(date +%Y%m%d_%H%M%S)

# 创建备份目录
mkdir -p $BACKUP_DIR

# 备份数据库
cp data/email_history.db $BACKUP_DIR/email_history_$DATE.db

# 备份配置
tar -czf $BACKUP_DIR/config_$DATE.tar.gz config/

# 备份日志（可选）
tar -czf $BACKUP_DIR/logs_$DATE.tar.gz logs/

# 保留最近7天的备份
find $BACKUP_DIR -name "*.db