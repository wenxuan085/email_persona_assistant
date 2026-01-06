#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查剩余任务详情，特别是凌晨0:05邮件的任务
"""

import sqlite3
import os
from datetime import datetime

def check_remaining_tasks():
    """检查剩余任务详情"""
    db_file = "data/email_history_mingwu_yingxing.db"
    
    if not os.path.exists(db_file):
        print(f"数据库文件不存在: {db_file}")
        return
    
    print(f"检查数据库: {db_file}")
    print(f"当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*80)
    
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 1. 获取所有任务
    cursor.execute("""
        SELECT id, email_id, sender_email, subject, 
               received_time, scheduled_reply_time, status,
               reply_content, created_at, updated_at
        FROM reply_queue
        ORDER BY scheduled_reply_time
    """)
    
    tasks = cursor.fetchall()
    print(f"总任务数量: {len(tasks)}")
    print()
    
    # 2. 检查凌晨0:05邮件的任务
    print("2. 检查凌晨0:05邮件的任务:")
    midnight_tasks = []
    for task in tasks:
        subject = task['subject'] or ''
        if '0:05' in subject or '00:05' in subject or '凌晨' in subject:
            midnight_tasks.append(task)
    
    if midnight_tasks:
        print(f"   找到 {len(midnight_tasks)} 个凌晨相关任务:")
        for task in midnight_tasks:
            print(f"   - ID: {task['id']}")
            print(f"     主题: {task['subject']}")
            print(f"     发件人: {task['sender_email']}")
            print(f"     接收时间: {task['received_time']}")
            print(f"     计划回复时间: {task['scheduled_reply_time']}")
            print(f"     状态: {task['status']}")
            print()
    else:
        print("   未找到凌晨0:05邮件的任务")
    
    # 3. 显示所有任务详情
    print("3. 所有任务详情:")
    for i, task in enumerate(tasks, 1):
        print(f"   {i}. ID: {task['id']}")
        print(f"      主题: {task['subject']}")
        print(f"      发件人: {task['sender_email']}")
        print(f"      接收时间: {task['received_time']}")
        print(f"      计划回复时间: {task['scheduled_reply_time']}")
        print(f"      状态: {task['status']}")
        print(f"      创建时间: {task['created_at']}")
        print()
    
    # 4. 检查任务时间分布
    print("4. 任务时间分布:")
    cursor.execute("""
        SELECT 
            strftime('%H', scheduled_reply_time) as hour,
            COUNT(*) as count
        FROM reply_queue
        WHERE scheduled_reply_time IS NOT NULL
        GROUP BY strftime('%H', scheduled_reply_time)
        ORDER BY hour
    """)
    
    hour_dist = cursor.fetchall()
    for hour, count in hour_dist:
        print(f"   小时 {hour}:00 - {count} 个任务")
    
    # 5. 检查是否有重复email_id
    print("\n5. 重复检查:")
    cursor.execute("""
        SELECT email_id, COUNT(*) as cnt
        FROM reply_queue
        WHERE email_id IS NOT NULL AND email_id != ''
        GROUP BY email_id
        HAVING cnt > 1
    """)
    
    duplicates = cursor.fetchall()
    if duplicates:
        print(f"   发现 {len(duplicates)} 个重复email_id:")
        for email_id, count in duplicates:
            print(f"     {email_id}: {count}次")
    else:
        print("   没有重复email_id")
    
    conn.close()
    
    print("\n" + "="*80)
    print("检查完成!")

if __name__ == "__main__":
    check_remaining_tasks()