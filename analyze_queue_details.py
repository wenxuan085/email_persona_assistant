#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
深入分析reply_queue表中的任务数据
"""

import sqlite3
import os
from datetime import datetime
from collections import Counter

def analyze_queue_details(db_path):
    """分析reply_queue表的详细数据"""
    if not os.path.exists(db_path):
        print(f"数据库文件不存在: {db_path}")
        return
    
    print(f"分析数据库: {db_path}")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 1. 检查总记录数
    cursor.execute("SELECT COUNT(*) FROM reply_queue")
    total_count = cursor.fetchone()[0]
    print(f"总任务数: {total_count}")
    
    # 2. 按状态统计
    cursor.execute("SELECT status, COUNT(*) FROM reply_queue GROUP BY status")
    status_counts = cursor.fetchall()
    print("\n按状态统计:")
    for status, count in status_counts:
        print(f"  {status}: {count} ({count/total_count*100:.1f}%)")
    
    # 3. 按发件人统计
    cursor.execute("SELECT sender_email, COUNT(*) FROM reply_queue GROUP BY sender_email ORDER BY COUNT(*) DESC LIMIT 10")
    sender_counts = cursor.fetchall()
    print("\n发件人统计 (前10):")
    for sender, count in sender_counts:
        print(f"  {sender}: {count}")
    
    # 4. 按账户统计
    cursor.execute("SELECT account_id, COUNT(*) FROM reply_queue GROUP BY account_id ORDER BY COUNT(*) DESC")
    account_counts = cursor.fetchall()
    print("\n账户统计:")
    for account, count in account_counts:
        print(f"  {account}: {count}")
    
    # 5. 检查创建时间分布
    cursor.execute("""
        SELECT 
            DATE(created_at) as date,
            COUNT(*) as count
        FROM reply_queue 
        GROUP BY DATE(created_at)
        ORDER BY date DESC
    """)
    date_counts = cursor.fetchall()
    print("\n按创建日期统计:")
    for date, count in date_counts:
        print(f"  {date}: {count}")
    
    # 6. 检查任务ID范围
    cursor.execute("SELECT MIN(id), MAX(id) FROM reply_queue")
    min_id, max_id = cursor.fetchone()
    print(f"\n任务ID范围: {min_id} - {max_id}")
    print(f"ID数量: {max_id - min_id + 1}")
    
    # 7. 检查是否有重复的email_id
    cursor.execute("""
        SELECT email_id, COUNT(*) as cnt 
        FROM reply_queue 
        GROUP BY email_id 
        HAVING cnt > 1 
        ORDER BY cnt DESC
        LIMIT 5
    """)
    duplicate_emails = cursor.fetchall()
    print("\n重复的email_id (前5):")
    for email_id, count in duplicate_emails:
        print(f"  {email_id[:30]}...: {count}次")
    
    # 8. 检查计划回复时间分布
    cursor.execute("""
        SELECT 
            DATE(scheduled_reply_time) as date,
            COUNT(*) as count
        FROM reply_queue 
        WHERE scheduled_reply_time IS NOT NULL
        GROUP BY DATE(scheduled_reply_time)
        ORDER BY date DESC
        LIMIT 5
    """)
    scheduled_counts = cursor.fetchall()
    print("\n计划回复时间分布 (前5):")
    for date, count in scheduled_counts:
        print(f"  {date}: {count}")
    
    # 9. 检查主题内容
    cursor.execute("""
        SELECT subject, COUNT(*) as cnt
        FROM reply_queue
        GROUP BY subject
        ORDER BY cnt DESC
        LIMIT 10
    """)
    subject_counts = cursor.fetchall()
    print("\n主题统计 (前10):")
    for subject, count in subject_counts:
        subject_display = subject[:40] + "..." if subject and len(subject) > 40 else subject
        print(f"  {subject_display}: {count}")
    
    # 10. 检查是否有测试数据
    cursor.execute("""
        SELECT COUNT(*) FROM reply_queue 
        WHERE email_id LIKE 'test_%' OR subject LIKE '%测试%'
    """)
    test_count = cursor.fetchone()[0]
    print(f"\n测试数据数量: {test_count}")
    
    conn.close()

def main():
    """主函数"""
    db_file = "data/email_history_mingwu_yingxing.db"
    
    if os.path.exists(db_file):
        print("=" * 80)
        analyze_queue_details(db_file)
        print("=" * 80)
        
        # 额外分析：检查是否有批量创建的模式
        print("\n检查批量创建模式:")
        conn = sqlite3.connect(db_file)
        cursor = conn.cursor()
        
        # 检查同一秒内创建的任务数量
        cursor.execute("""
            SELECT strftime('%Y-%m-%d %H:%M:%S', created_at) as second,
                   COUNT(*) as count
            FROM reply_queue
            GROUP BY strftime('%Y-%m-%d %H:%M:%S', created_at)
            HAVING COUNT(*) > 5
            ORDER BY count DESC
            LIMIT 10
        """)
        batch_creations = cursor.fetchall()
        print("同一秒内创建的任务 (超过5个):")
        for second, count in batch_creations:
            print(f"  {second}: {count}个任务")
        
        conn.close()
    else:
        print(f"数据库文件不存在: {db_file}")

if __name__ == "__main__":
    main()