#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
清理孤儿任务记录（数据一致性修复）
清理task_metadata表中不在reply_queue表中的任务记录
"""

import sqlite3
import os
from pathlib import Path

def cleanup_orphan_tasks():
    """清理孤儿任务记录"""
    # 数据库路径
    data_dir = Path('data')
    db_path = data_dir / 'email_history.db'
    
    if not db_path.exists():
        print(f"数据库文件不存在: {db_path}")
        return
    
    # 连接数据库
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    print(f"开始清理孤儿任务记录...")
    print(f"数据库: {db_path}")
    
    # 检查表是否存在
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('reply_queue', 'task_metadata')")
    tables = cursor.fetchall()
    table_names = [table[0] for table in tables]
    
    if 'reply_queue' not in table_names:
        print("reply_queue表不存在，无法进行清理")
        conn.close()
        return
    
    if 'task_metadata' not in table_names:
        print("task_metadata表不存在，无需清理")
        conn.close()
        return
    
    # 获取孤儿任务数量
    cursor.execute("""
        SELECT COUNT(*) 
        FROM task_metadata 
        WHERE task_id NOT IN (SELECT id FROM reply_queue)
    """)
    orphan_count = cursor.fetchone()[0]
    
    print(f"发现 {orphan_count} 个孤儿任务记录（在task_metadata中但不在reply_queue中）")
    
    if orphan_count == 0:
        print("没有孤儿任务记录需要清理")
        conn.close()
        return
    
    # 显示部分孤儿任务详情
    cursor.execute("""
        SELECT task_id, task_type, scheduled_time, status, created_at
        FROM task_metadata 
        WHERE task_id NOT IN (SELECT id FROM reply_queue)
        LIMIT 10
    """)
    orphan_tasks = cursor.fetchall()
    
    print(f"\n前10个孤儿任务详情:")
    for task in orphan_tasks:
        task_id, task_type, scheduled_time, status, created_at = task
        print(f"  任务ID: {task_id}, 类型: {task_type}, 计划时间: {scheduled_time}, 状态: {status}, 创建时间: {created_at}")
    
    if orphan_count > 10:
        print(f"  ... 还有 {orphan_count - 10} 个孤儿任务")
    
    # 确认清理
    print(f"\n是否要清理这 {orphan_count} 个孤儿任务记录？")
    print("输入 'yes' 确认清理，其他输入取消:")
    confirmation = input().strip().lower()
    
    if confirmation != 'yes':
        print("清理操作已取消")
        conn.close()
        return
    
    # 清理孤儿任务记录
    print(f"开始清理孤儿任务记录...")
    cursor.execute("""
        DELETE FROM task_metadata 
        WHERE task_id NOT IN (SELECT id FROM reply_queue)
    """)
    
    deleted_count = cursor.rowcount
    conn.commit()
    
    print(f"已删除 {deleted_count} 个孤儿任务记录")
    
    # 验证清理结果
    cursor.execute("""
        SELECT COUNT(*) 
        FROM task_metadata 
        WHERE task_id NOT IN (SELECT id FROM reply_queue)
    """)
    remaining_count = cursor.fetchone()[0]
    
    print(f"清理后剩余的孤儿任务记录: {remaining_count} 个")
    
    # 检查数据一致性
    print(f"\n检查数据一致性...")
    
    # 检查reply_queue表中的任务是否有对应的task_metadata记录
    cursor.execute("""
        SELECT COUNT(*) 
        FROM reply_queue 
        WHERE id NOT IN (SELECT task_id FROM task_metadata)
        AND status IN ('pending', 'urgent_pending')
    """)
    missing_metadata_count = cursor.fetchone()[0]
    
    if missing_metadata_count > 0:
        print(f"警告: 发现 {missing_metadata_count} 个待处理任务没有对应的task_metadata记录")
        print("这可能导致调度器无法正确处理这些任务")
        
        # 显示部分缺失记录
        cursor.execute("""
            SELECT id, sender_email, subject, scheduled_reply_time, status
            FROM reply_queue 
            WHERE id NOT IN (SELECT task_id FROM task_metadata)
            AND status IN ('pending', 'urgent_pending')
            LIMIT 5
        """)
        missing_tasks = cursor.fetchall()
        
        print("前5个缺失task_metadata记录的任务:")
        for task in missing_tasks:
            task_id, sender_email, subject, scheduled_time, status = task
            subject_display = subject[:50] + "..." if subject and len(subject) > 50 else subject or "无主题"
            print(f"  任务ID: {task_id}, 发件人: {sender_email}, 主题: {subject_display}, 计划时间: {scheduled_time}, 状态: {status}")
    
    # 统计清理后的表大小
    cursor.execute("SELECT COUNT(*) FROM reply_queue")
    reply_queue_count = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM task_metadata")
    task_metadata_count = cursor.fetchone()[0]
    
    print(f"\n=== 清理完成报告 ===")
    print(f"reply_queue表记录数: {reply_queue_count}")
    print(f"task_metadata表记录数: {task_metadata_count}")
    print(f"清理的孤儿任务记录数量: {deleted_count}")
    print(f"剩余孤儿任务记录: {remaining_count}")
    print(f"数据不一致的任务数量: {missing_metadata_count}")
    
    if remaining_count == 0 and missing_metadata_count == 0:
        print(f"✅ 数据一致性检查通过：所有任务记录都已同步")
    else:
        print(f"⚠️  数据一致性检查未通过：存在不一致的记录")
    
    conn.close()

if __name__ == "__main__":
    cleanup_orphan_tasks()