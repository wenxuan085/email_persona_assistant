#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
清理非白名单发件人的任务
"""

import sqlite3
import os
from pathlib import Path

def load_whitelist():
    """加载白名单"""
    whitelist_path = "config/senders.txt"
    if not os.path.exists(whitelist_path):
        print(f"白名单文件不存在: {whitelist_path}")
        return []
    
    with open(whitelist_path, 'r', encoding='utf-8') as f:
        whitelist = [line.strip() for line in f if line.strip() and not line.startswith('#')]
    
    print(f"加载白名单: {len(whitelist)} 个发件人")
    for i, sender in enumerate(whitelist[:10]):
        print(f"  {i+1}. {sender}")
    if len(whitelist) > 10:
        print(f"  ... 还有 {len(whitelist)-10} 个")
    
    return whitelist

def is_whitelisted(sender_email, whitelist):
    """检查发件人是否在白名单中"""
    for whitelist_entry in whitelist:
        # 白名单可能包含完整邮箱或域名
        if whitelist_entry in sender_email:
            return True
    return False

def cleanup_non_whitelist_tasks():
    """清理非白名单发件人的任务"""
    # 数据库路径
    data_dir = Path('data')
    db_path = data_dir / 'email_history.db'
    
    if not db_path.exists():
        print(f"数据库文件不存在: {db_path}")
        return
    
    # 加载白名单
    whitelist = load_whitelist()
    if not whitelist:
        print("白名单为空，无法进行清理")
        return
    
    # 连接数据库
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    # 获取所有待处理任务
    cursor.execute("""
        SELECT id, sender_email, subject, status, scheduled_reply_time
        FROM reply_queue 
        WHERE status IN ('pending', 'urgent_pending')
    """)
    tasks = cursor.fetchall()
    
    print(f"\n当前待处理任务数量: {len(tasks)}")
    
    # 分类任务
    whitelist_tasks = []
    non_whitelist_tasks = []
    
    for task in tasks:
        task_id, sender_email, subject, status, scheduled_time = task
        if is_whitelisted(sender_email, whitelist):
            whitelist_tasks.append(task)
        else:
            non_whitelist_tasks.append(task)
    
    print(f"白名单任务数量: {len(whitelist_tasks)}")
    print(f"非白名单任务数量: {len(non_whitelist_tasks)}")
    
    # 显示非白名单任务详情
    if non_whitelist_tasks:
        print(f"\n非白名单任务详情:")
        for task in non_whitelist_tasks:
            task_id, sender_email, subject, status, scheduled_time = task
            subject_display = subject[:50] + "..." if subject and len(subject) > 50 else subject or "无主题"
            print(f"  ID: {task_id}, 发件人: {sender_email}, 主题: {subject_display}, 状态: {status}, 计划时间: {scheduled_time}")
    
    # 清理非白名单任务
    if non_whitelist_tasks:
        print(f"\n开始清理非白名单任务...")
        non_whitelist_ids = [task[0] for task in non_whitelist_tasks]
        
        # 更新状态为 cancelled
        cursor.execute(f"""
            UPDATE reply_queue 
            SET status = 'cancelled', 
                updated_at = datetime('now')
            WHERE id IN ({','.join(['?'] * len(non_whitelist_ids))})
        """, non_whitelist_ids)
        
        updated_count = cursor.rowcount
        conn.commit()
        
        print(f"已清理 {updated_count} 个非白名单任务（状态更新为 cancelled）")
        
        # 验证清理结果
        cursor.execute("""
            SELECT COUNT(*) 
            FROM reply_queue 
            WHERE status IN ('pending', 'urgent_pending')
            AND sender_email NOT IN (
                SELECT DISTINCT sender_email 
                FROM reply_queue 
                WHERE status IN ('pending', 'urgent_pending')
                AND EXISTS (
                    SELECT 1 FROM (SELECT ? as whitelist_entry) 
                    WHERE sender_email LIKE '%' || whitelist_entry || '%'
                )
            )
        """, (whitelist[0],))
        
        remaining_count = cursor.fetchone()[0]
        print(f"清理后剩余的非白名单待处理任务: {remaining_count} 个")
    else:
        print(f"\n没有需要清理的非白名单任务")
    
    # 检查 task_metadata 表中的孤儿记录
    print(f"\n检查 task_metadata 表中的孤儿记录...")
    cursor.execute("""
        SELECT COUNT(*) 
        FROM task_metadata 
        WHERE task_id NOT IN (SELECT id FROM reply_queue)
    """)
    orphan_count = cursor.fetchone()[0]
    print(f"发现 {orphan_count} 个孤儿任务记录（在 task_metadata 中但不在 reply_queue 中）")
    
    # 清理孤儿记录
    if orphan_count > 0:
        print(f"清理孤儿任务记录...")
        cursor.execute("""
            DELETE FROM task_metadata 
            WHERE task_id NOT IN (SELECT id FROM reply_queue)
        """)
        deleted_count = cursor.rowcount
        conn.commit()
        print(f"已删除 {deleted_count} 个孤儿任务记录")
    
    conn.close()
    
    # 总结报告
    print(f"\n=== 清理完成报告 ===")
    print(f"白名单任务数量: {len(whitelist_tasks)}")
    print(f"清理的非白名单任务数量: {len(non_whitelist_tasks)}")
    print(f"清理的孤儿任务记录数量: {orphan_count}")
    print(f"系统状态: 已清理非白名单发件人的任务")

if __name__ == "__main__":
    cleanup_non_whitelist_tasks()