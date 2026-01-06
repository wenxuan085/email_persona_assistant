#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析凌晨任务，特别是0:05附近的任务
"""

import sqlite3
import os
from datetime import datetime

def analyze_midnight_tasks():
    """分析凌晨任务"""
    db_file = "data/email_history_mingwu_yingxing.db"
    
    if not os.path.exists(db_file):
        print(f"数据库文件不存在: {db_file}")
        return
    
    print(f"分析数据库: {db_file}")
    print(f"当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("="*80)
    
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    
    # 1. 获取所有任务，按接收时间排序
    cursor.execute("""
        SELECT id, email_id, sender_email, subject, 
               received_time, scheduled_reply_time, status,
               reply_content, created_at, updated_at
        FROM reply_queue
        ORDER BY received_time
    """)
    
    tasks = cursor.fetchall()
    print(f"总任务数量: {len(tasks)}")
    print()
    
    # 2. 分析凌晨任务（00:00 - 02:00）
    print("2. 凌晨任务分析（00:00 - 02:00）:")
    midnight_tasks = []
    for task in tasks:
        received_time = task['received_time']
        if received_time:
            try:
                # 解析时间
                dt = datetime.fromisoformat(received_time.replace('Z', '+00:00'))
                hour = dt.hour
                minute = dt.minute
                
                # 检查是否是凌晨时段
                if hour == 0 or (hour == 23 and minute >= 55):  # 23:55之后也算接近凌晨
                    midnight_tasks.append((task, dt))
            except Exception as e:
                continue
    
    if midnight_tasks:
        print(f"   找到 {len(midnight_tasks)} 个凌晨相关任务:")
        for task, dt in midnight_tasks:
            print(f"   - ID: {task['id']}")
            print(f"     主题: {task['subject']}")
            print(f"     发件人: {task['sender_email']}")
            print(f"     接收时间: {task['received_time']} (本地时间: {dt.strftime('%Y-%m-%d %H:%M:%S')})")
            print(f"     计划回复时间: {task['scheduled_reply_time']}")
            print(f"     状态: {task['status']}")
            
            # 检查是否接近0:05
            if dt.hour == 0 and abs(dt.minute - 5) <= 2:
                print(f"     [接近凌晨0:05] (实际时间: {dt.hour:02d}:{dt.minute:02d})")
            print()
    else:
        print("   未找到凌晨任务")
    
    # 3. 检查是否有重复的凌晨任务
    print("3. 重复凌晨任务检查:")
    email_counts = {}
    for task, dt in midnight_tasks:
        email_id = task['email_id']
        if email_id:
            email_counts[email_id] = email_counts.get(email_id, 0) + 1
    
    duplicate_emails = {email_id: count for email_id, count in email_counts.items() if count > 1}
    if duplicate_emails:
        print(f"   发现 {len(duplicate_emails)} 个重复的凌晨邮件:")
        for email_id, count in duplicate_emails.items():
            print(f"     {email_id[:50]}...: {count}次")
    else:
        print("   没有重复的凌晨邮件")
    
    # 4. 检查任务状态分布
    print("\n4. 凌晨任务状态分布:")
    status_counts = {}
    for task, dt in midnight_tasks:
        status = task['status']
        status_counts[status] = status_counts.get(status, 0) + 1
    
    for status, count in status_counts.items():
        print(f"   {status}: {count}个")
    
    # 5. 检查凌晨0:05附近的任务详情
    print("\n5. 凌晨0:05附近任务详情:")
    near_0505_tasks = []
    for task, dt in midnight_tasks:
        if dt.hour == 0 and abs(dt.minute - 5) <= 2:
            near_0505_tasks.append((task, dt))
    
    if near_0505_tasks:
        print(f"   找到 {len(near_0505_tasks)} 个接近凌晨0:05的任务:")
        for task, dt in near_0505_tasks:
            print(f"   - ID: {task['id']}")
            print(f"     主题: {task['subject']}")
            print(f"     发件人: {task['sender_email']}")
            print(f"     实际接收时间: {dt.strftime('%H:%M:%S')}")
            print(f"     状态: {task['status']}")
            print(f"     计划回复时间: {task['scheduled_reply_time']}")
            print()
    else:
        print("   未找到接近凌晨0:05的任务")
        # 显示最接近的任务
        if midnight_tasks:
            closest_task, closest_dt = min(midnight_tasks, key=lambda x: abs(x[1].hour*60 + x[1].minute - 5))
            print(f"   最接近的任务:")
            print(f"   - ID: {closest_task['id']}")
            print(f"     主题: {closest_task['subject']}")
            print(f"     发件人: {closest_task['sender_email']}")
            print(f"     实际接收时间: {closest_dt.strftime('%H:%M:%S')}")
            print(f"     与0:05相差: {abs(closest_dt.minute - 5)}分钟")
    
    conn.close()
    
    print("\n" + "="*80)
    print("分析完成!")

if __name__ == "__main__":
    analyze_midnight_tasks()