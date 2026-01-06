#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查任务元数据表
"""

import sqlite3
from datetime import datetime

def check_task_metadata():
    db_path = "data/email_history_mingwu_yingxing.db"
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 检查task_metadata表是否存在
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='task_metadata'")
    table_exists = cursor.fetchone()
    
    if not table_exists:
        print("task_metadata表不存在")
        conn.close()
        return
    
    # 检查task_metadata表中的任务数量
    cursor.execute("SELECT COUNT(*) FROM task_metadata")
    total_tasks = cursor.fetchone()[0]
    print(f"task_metadata表中的总任务数: {total_tasks}")
    
    # 检查不同状态的任务
    cursor.execute("SELECT status, COUNT(*) FROM task_metadata GROUP BY status")
    status_counts = cursor.fetchall()
    print("\n按状态统计的任务数:")
    for status, count in status_counts:
        print(f"  {status}: {count}")
    
    # 检查待处理任务（pending, scheduled, retrying）
    cursor.execute("""
        SELECT COUNT(*) FROM task_metadata 
        WHERE status IN ('pending', 'scheduled', 'retrying')
    """)
    pending_tasks = cursor.fetchone()[0]
    print(f"\n待处理任务数（pending/scheduled/retrying）: {pending_tasks}")
    
    # 检查到期的任务
    current_time = datetime.now().isoformat()
    cursor.execute("""
        SELECT COUNT(*) FROM task_metadata 
        WHERE status IN ('pending', 'scheduled', 'retrying')
        AND scheduled_time <= ?
    """, (current_time,))
    due_tasks = cursor.fetchone()[0]
    print(f"到期任务数（计划时间已过）: {due_tasks}")
    
    # 查看前几个待处理任务
    cursor.execute("""
        SELECT task_id, task_type, queue_id, sender_email, scheduled_time, status
        FROM task_metadata 
        WHERE status IN ('pending', 'scheduled', 'retrying')
        ORDER BY scheduled_time ASC
        LIMIT 5
    """)
    tasks = cursor.fetchall()
    
    print(f"\n前5个待处理任务:")
    for task in tasks:
        print(f"  任务ID: {task[0]}")
        print(f"  类型: {task[1]}")
        print(f"  队列ID: {task[2]}")
        print(f"  发件人: {task[3]}")
        print(f"  计划时间: {task[4]}")
        print(f"  状态: {task[5]}")
        print("  ---")
    
    # 检查reply_queue和task_metadata的关联
    print(f"\n=== 关联分析 ===")
    
    # 检查reply_queue中有但task_metadata中没有的任务
    cursor.execute("""
        SELECT rq.id, rq.sender_email, rq.scheduled_reply_time, rq.status
        FROM reply_queue rq
        LEFT JOIN task_metadata tm ON rq.id = tm.queue_id
        WHERE rq.status IN ('pending', 'urgent_pending')
        AND tm.task_id IS NULL
    """)
    missing_tasks = cursor.fetchall()
    
    print(f"reply_queue中有但task_metadata中没有的任务数: {len(missing_tasks)}")
    if missing_tasks:
        print("这些任务可能没有被正确调度:")
        for task in missing_tasks[:3]:
            print(f"  队列ID: {task[0]}, 发件人: {task[1]}, 计划时间: {task[2]}, 状态: {task[3]}")
    
    # 检查task_metadata中有但reply_queue中没有的任务
    cursor.execute("""
        SELECT tm.task_id, tm.queue_id, tm.sender_email, tm.scheduled_time, tm.status
        FROM task_metadata tm
        LEFT JOIN reply_queue rq ON tm.queue_id = rq.id
        WHERE tm.status IN ('pending', 'scheduled', 'retrying')
        AND rq.id IS NULL
    """)
    orphaned_tasks = cursor.fetchall()
    
    print(f"\ntask_metadata中有但reply_queue中没有的任务数: {len(orphaned_tasks)}")
    if orphaned_tasks:
        print("这些可能是孤儿任务:")
        for task in orphaned_tasks[:3]:
            print(f"  任务ID: {task[0]}, 队列ID: {task[1]}, 发件人: {task[2]}, 计划时间: {task[3]}, 状态: {task[4]}")
    
    conn.close()

if __name__ == "__main__":
    check_task_metadata()