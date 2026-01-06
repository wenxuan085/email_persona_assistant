#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
清理重复任务脚本
"""

import sqlite3
import os
from datetime import datetime

def cleanup_duplicates(db_path):
    """清理重复任务"""
    if not os.path.exists(db_path):
        print(f"数据库文件不存在: {db_path}")
        return
    
    print(f"开始清理数据库: {db_path}")
    print(f"当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 1. 备份当前状态
    print("\n1. 备份当前状态...")
    cursor.execute("SELECT COUNT(*) FROM reply_queue")
    before_count = cursor.fetchone()[0]
    print(f"   清理前总任务数: {before_count}")
    
    # 按状态统计
    cursor.execute("SELECT status, COUNT(*) FROM reply_queue GROUP BY status")
    status_before = cursor.fetchall()
    print("   清理前状态分布:")
    for status, count in status_before:
        print(f"     {status}: {count}")
    
    # 2. 查找重复记录
    print("\n2. 分析重复记录...")
    cursor.execute("""
        SELECT email_id, COUNT(*) as cnt
        FROM reply_queue
        WHERE email_id IS NOT NULL AND email_id != ''
        GROUP BY email_id
        HAVING cnt > 1
        ORDER BY cnt DESC
        LIMIT 5
    """)
    duplicates = cursor.fetchall()
    print("   重复最多的email_id (前5):")
    for email_id, count in duplicates:
        email_display = email_id[:40] + "..." if email_id and len(email_id) > 40 else email_id
        print(f"     {email_display}: {count}次")
    
    # 3. 清理重复记录（保留最早的一条）
    print("\n3. 清理重复记录...")
    cursor.execute("""
        DELETE FROM reply_queue 
        WHERE id NOT IN (
            SELECT MIN(id) 
            FROM reply_queue 
            WHERE email_id IS NOT NULL AND email_id != ''
            GROUP BY email_id, sender_email, subject, received_time
        )
        AND email_id IS NOT NULL AND email_id != ''
    """)
    dup_deleted = cursor.rowcount
    print(f"   删除了 {dup_deleted} 个重复记录")
    
    # 4. 清理测试数据
    print("\n4. 清理测试数据...")
    cursor.execute("""
        DELETE FROM reply_queue 
        WHERE subject LIKE '%测试%' 
           OR subject LIKE '%test%' 
           OR email_id LIKE 'test_%'
    """)
    test_deleted = cursor.rowcount
    print(f"   删除了 {test_deleted} 个测试记录")
    
    # 5. 清理过期的pending任务
    print("\n5. 清理过期的pending任务...")
    cursor.execute("""
        UPDATE reply_queue 
        SET status = 'failed', 
            reply_content = '[系统清理] 任务过期自动清理',
            updated_at = datetime('now')
        WHERE status = 'pending' 
          AND scheduled_reply_time < datetime('now', '-1 day')
    """)
    expired_updated = cursor.rowcount
    print(f"   更新了 {expired_updated} 个过期pending任务状态")
    
    # 提交更改
    conn.commit()
    
    # 6. 统计清理后状态
    print("\n6. 统计清理后状态...")
    cursor.execute("SELECT COUNT(*) FROM reply_queue")
    after_count = cursor.fetchone()[0]
    print(f"   清理后总任务数: {after_count}")
    print(f"   总共清理了: {before_count - after_count} 个任务")
    
    # 按状态统计
    cursor.execute("SELECT status, COUNT(*) FROM reply_queue GROUP BY status")
    status_after = cursor.fetchall()
    print("   清理后状态分布:")
    for status, count in status_after:
        print(f"     {status}: {count}")
    
    # 7. 检查清理效果
    print("\n7. 清理效果检查...")
    
    # 检查是否还有重复
    cursor.execute("""
        SELECT COUNT(DISTINCT email_id) as unique_emails,
               COUNT(*) as total_emails
        FROM reply_queue
        WHERE email_id IS NOT NULL AND email_id != ''
    """)
    unique_emails, total_emails = cursor.fetchone()
    if total_emails > 0:
        duplication_rate = (total_emails - unique_emails) / total_emails * 100
        print(f"   唯一email_id数量: {unique_emails}")
        print(f"   总email_id记录数: {total_emails}")
        print(f"   重复率: {duplication_rate:.2f}%")
    
    # 检查测试数据是否清理干净
    cursor.execute("""
        SELECT COUNT(*) FROM reply_queue 
        WHERE subject LIKE '%测试%' OR subject LIKE '%test%'
    """)
    remaining_tests = cursor.fetchone()[0]
    print(f"   剩余测试数据: {remaining_tests}")
    
    conn.close()
    
    print("\n" + "="*60)
    print("清理完成!")
    print(f"原始任务数: {before_count}")
    print(f"当前任务数: {after_count}")
    print(f"清理任务数: {before_count - after_count}")
    print("="*60)

def main():
    """主函数"""
    db_file = "data/email_history_mingwu_yingxing.db"
    
    # 确认操作
    print("警告: 此操作将永久删除数据库中的重复记录!")
    print(f"目标数据库: {db_file}")
    
    response = input("是否继续? (输入 'yes' 继续): ")
    if response.lower() != 'yes':
        print("操作已取消")
        return
    
    cleanup_duplicates(db_file)

if __name__ == "__main__":
    main()