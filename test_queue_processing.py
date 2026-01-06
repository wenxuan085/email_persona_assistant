#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试队列处理功能，验证终端是否有API调用迹象
"""

import sys
from pathlib import Path
import logging

# 设置日志级别为INFO，以便看到所有日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent
sys.path.append(str(PROJECT_ROOT / "src"))

# 首先，创建一个新的测试邮件到队列中
print("=== 步骤1: 创建新的测试邮件到队列中 ===")

import sqlite3
from datetime import datetime, timedelta
import json

data_dir = PROJECT_ROOT / "data"
db_path = data_dir / "email_history.db"

# 连接到数据库
conn = sqlite3.connect(str(db_path))
cursor = conn.cursor()

# 检查reply_queue表是否存在
cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
if not cursor.fetchone():
    print("reply_queue表不存在")
    conn.close()
    sys.exit(1)

# 创建一个新的测试邮件
test_email_id = f"test_email_{datetime.now().strftime('%Y%m%d%H%M%S')}"
sender_email = "test.sender@example.com"
subject = "测试邮件 - 队列处理功能测试"
body = "这是一封测试邮件，用于测试队列处理功能。"
received_time = datetime.now().isoformat()
# 计划回复时间为5分钟后
scheduled_reply_time = (datetime.now() + timedelta(minutes=5)).isoformat()

# 插入测试邮件
cursor.execute("""
    INSERT INTO reply_queue (
        account_id, email_id, sender_email, subject, body, received_time,
        scheduled_reply_time, status, priority, created_at, updated_at
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
""", (
    "default", test_email_id, sender_email, subject, body, received_time,
    scheduled_reply_time, "pending", 2, 
    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    datetime.now().isoformat()
))

new_task_id = cursor.lastrowid
conn.commit()

print(f"创建了新的测试邮件，ID: {new_task_id}")
print(f"发件人: {sender_email}")
print(f"主题: {subject}")
print(f"计划回复时间: {scheduled_reply_time}")
print(f"状态: pending")

# 检查数据库中的任务
cursor.execute("SELECT COUNT(*) FROM reply_queue WHERE status IN ('pending', 'urgent_pending')")
pending_count = cursor.fetchone()[0]
print(f"\n数据库中待处理任务数量: {pending_count}")

cursor.execute("SELECT id, sender_email, subject, scheduled_reply_time, status FROM reply_queue WHERE status IN ('pending', 'urgent_pending')")
pending_tasks = cursor.fetchall()
print("待处理任务详情:")
for task in pending_tasks:
    print(f"  ID: {task[0]}, 发件人: {task[1]}, 主题: {task[2][:30]}..., 计划时间: {task[3]}, 状态: {task[4]}")

conn.close()

print("\n=== 步骤2: 调用队列处理API ===")

# 现在调用队列处理API
try:
    # 导入Flask应用
    from web.app import app
    
    # 创建测试客户端
    with app.test_client() as client:
        print("调用 /api/delayed_reply/process_queue API...")
        response = client.post('/api/delayed_reply/process_queue')
        
        print(f"响应状态码: {response.status_code}")
        print(f"响应内容类型: {response.content_type}")
        
        if response.status_code == 200:
            result = response.get_json()
            print(f"响应JSON: {json.dumps(result, indent=2, ensure_ascii=False)}")
            
            if result.get('success'):
                processed_count = result.get('processed_count', 0)
                print(f"\n处理了 {processed_count} 个任务")
                
                # 检查结果
                results = result.get('results', [])
                for res in results:
                    method = res.get('method', 'unknown')
                    if 'processed_count' in res:
                        print(f"方法 {method} 处理了 {res['processed_count']} 个任务")
                    elif 'error' in res:
                        print(f"方法 {method} 失败: {res['error']}")
                    elif 'message' in res:
                        print(f"方法 {method}: {res['message']}")
            else:
                print(f"API调用失败: {result.get('error', '未知错误')}")
        else:
            print(f"API调用失败，状态码: {response.status_code}")
            print(f"响应内容: {response.get_data(as_text=True)}")
            
except Exception as e:
    print(f"调用队列处理API失败: {e}")
    import traceback
    traceback.print_exc()

print("\n=== 步骤3: 检查数据库状态 ===")

# 再次检查数据库状态
conn = sqlite3.connect(str(db_path))
cursor = conn.cursor()

cursor.execute("SELECT id, sender_email, subject, scheduled_reply_time, status, reply_content, actual_reply_time FROM reply_queue WHERE id = ?", (new_task_id,))
updated_task = cursor.fetchone()

if updated_task:
    task_id, sender_email, subject, scheduled_time, status, reply_content, actual_reply_time = updated_task
    print(f"更新后的任务状态:")
    print(f"  ID: {task_id}")
    print(f"  发件人: {sender_email}")
    print(f"  主题: {subject[:50]}...")
    print(f"  计划时间: {scheduled_time}")
    print(f"  状态: {status}")
    print(f"  回复内容: {'有' if reply_content else '无'}")
    print(f"  实际回复时间: {actual_reply_time if actual_reply_time else '无'}")
    
    # 检查任务是否被处理
    if status == 'sent':
        print("\n✓ 任务已被标记为已发送")
        if reply_content:
            print("✓ 回复内容已保存到数据库")
        else:
            print("✗ 回复内容未保存到数据库")
        if actual_reply_time:
            print("✓ 实际回复时间已记录")
        else:
            print("✗ 实际回复时间未记录")
    elif status == 'pending' or status == 'urgent_pending':
        print("\n✗ 任务仍处于待处理状态")
    elif status == 'failed':
        print("\n✗ 任务处理失败")
    else:
        print(f"\n? 任务状态为: {status}")
else:
    print(f"未找到任务 ID: {new_task_id}")

conn.close()

print("\n=== 测试完成 ===")