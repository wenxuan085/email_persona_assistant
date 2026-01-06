#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动清理孤儿任务记录（数据一致性修复）
清理task_metadata表中不在reply_queue表中的任务记录
"""

import sqlite3
import os
from pathlib import Path

def cleanup_orphan_tasks_auto(confirm=True):
    """自动清理孤儿任务记录"""
    # 数据库路径
    data_dir = Path('data')
    db_path = data_dir / 'email_history.db'
    
    if not db_path.exists():
        print(f"数据库文件不存在: {db_path}")
        return
    
    # 连接数据库
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    print(f"开始自动清理孤儿任务记录...")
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
        LIMIT 5
    """)
    orphan_tasks = cursor.fetchall()
    
    print(f"\n前5个孤儿任务详情:")
    for task in orphan_tasks:
        task_id, task_type, scheduled_time, status, created_at = task
        print(f"  任务ID: {task_id}, 类型: {task_type}, 计划时间: {scheduled_time}, 状态: {status}, 创建时间: {created_at}")
    
    if orphan_count > 5:
        print(f"  ... 还有 {orphan_count - 5} 个孤儿任务")
    
    # 自动确认清理
    if not confirm:
        print(f"\n自动清理已禁用，跳过清理操作")
        conn.close()
        return
    
    print(f"\n自动清理 {orphan_count} 个孤儿任务记录...")
    
    # 清理孤儿任务记录
    cursor.execute("""
        DELETE FROM task_metadata 
        WHERE task_id NOT IN (SELECT id FROM reply_queue)
    """)
    
    deleted_count = cursor.rowcount
    conn.commit()
    
    print(f"✅ 已删除 {deleted_count} 个孤儿任务记录")
    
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
        print(f"⚠️  警告: 发现 {missing_metadata_count} 个待处理任务没有对应的task_metadata记录")
        print("这可能导致调度器无法正确处理这些任务")
    else:
        print(f"✅ 所有待处理任务都有对应的task_metadata记录")
    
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
    
    # 返回清理结果
    return {
        "orphan_count": orphan_count,
        "deleted_count": deleted_count,
        "remaining_count": remaining_count,
        "missing_metadata_count": missing_metadata_count,
        "reply_queue_count": reply_queue_count,
        "task_metadata_count": task_metadata_count
    }

if __name__ == "__main__":
    # 自动清理，无需确认
    result = cleanup_orphan_tasks_auto(confirm=True)
    
    if result:
        print(f"\n清理操作完成")
        print(f"原始孤儿任务数: {result['orphan_count']}")
        print(f"已清理任务数: {result['deleted_count']}")
        print(f"剩余孤儿任务数: {result['remaining_count']}")
    else:
        print("清理操作未执行")