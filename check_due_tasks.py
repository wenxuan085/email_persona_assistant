#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查到期任务
"""

import sqlite3
from datetime import datetime

def check_due_tasks():
    db_path = "data/email_history_mingwu_yingxing.db"
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 获取当前时间
    current_time = datetime.now().isoformat()
    print(f"当前时间: {current_time}")
    
    # 检查所有待处理任务
    cursor.execute("SELECT COUNT(*) FROM reply_queue WHERE status IN ('pending', 'urgent_pending')")
    pending_count = cursor.fetchone()[0]
    print(f"待处理任务总数: {pending_count}")
    
    # 检查到期任务（计划时间在当前时间之前）
    cursor.execute("""
        SELECT COUNT(*) FROM reply_queue 
        WHERE status IN ('pending', 'urgent_pending') 
        AND scheduled_reply_time <= ?
    """, (current_time,))
    due_count = cursor.fetchone()[0]
    print(f"到期任务数量（计划时间已过）: {due_count}")
    
    # 获取最早的5个待处理任务
    cursor.execute("""
        SELECT id, subject, scheduled_reply_time, status, created_at
        FROM reply_queue 
        WHERE status IN ('pending', 'urgent_pending')
        ORDER BY scheduled_reply_time ASC 
        LIMIT 5
    """)
    rows = cursor.fetchall()
    
    print("\n最早的5个待处理任务:")
    for row in rows:
        print(f"  ID: {row[0]}")
        print(f"  主题: {row[1]}")
        print(f"  计划时间: {row[2]}")
        print(f"  状态: {row[3]}")
        print(f"  创建时间: {row[4]}")
        print("  ---")
    
    # 检查是否有凌晨0:05创建的任务
    cursor.execute("""
        SELECT id, subject, scheduled_reply_time, status, created_at
        FROM reply_queue 
        WHERE created_at LIKE '%00:05%' OR created_at LIKE '%00:06%'
        ORDER BY created_at DESC
    """)
    midnight_rows = cursor.fetchall()
    
    print(f"\n凌晨0:05-0:06创建的任务数量: {len(midnight_rows)}")
    for row in midnight_rows:
        print(f"  ID: {row[0]}, 主题: {row[1]}, 计划时间: {row[2]}, 状态: {row[3]}, 创建时间: {row[4]}")
    
    conn.close()

if __name__ == "__main__":
    check_due_tasks()