#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析任务创建机制和ID生成规则
"""

import sqlite3
import os
from datetime import datetime
from collections import Counter

def analyze_task_creation(db_path):
    """分析任务创建机制"""
    if not os.path.exists(db_path):
        print(f"数据库文件不存在: {db_path}")
        return
    
    print(f"分析数据库: {db_path}")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 1. 检查reply_queue表的创建时间分布
    print("\n1. 任务创建时间分析:")
    cursor.execute("""
        SELECT 
            strftime('%Y-%m-%d %H:%M', created_at) as minute,
            COUNT(*) as count
        FROM reply_queue
        GROUP BY strftime('%Y-%m-%d %H:%M', created_at)
        ORDER BY count DESC
        LIMIT 20
    """)
    minute_counts = cursor.fetchall()
    print("按分钟创建的任务数量 (前20):")
    for minute, count in minute_counts:
        print(f"  {minute}: {count}个任务")
    
    # 2. 检查同一email_id的任务数量
    print("\n2. 同一email_id的任务数量分析:")
    cursor.execute("""
        SELECT email_id, COUNT(*) as count
        FROM reply_queue
        GROUP BY email_id
        ORDER BY count DESC
        LIMIT 10
    """)
    email_counts = cursor.fetchall()
    print("同一email_id的任务数量 (前10):")
    for email_id, count in email_counts:
        email_display = email_id[:40] + "..." if email_id and len(email_id) > 40 else email_id
        print(f"  {email_display}: {count}个任务")
    
    # 3. 检查任务ID的连续性
    print("\n3. 任务ID连续性分析:")
    cursor.execute("SELECT id FROM reply_queue ORDER BY id")
    ids = [row[0] for row in cursor.fetchall()]
    
    if ids:
        min_id = min(ids)
        max_id = max(ids)
        total_ids = len(ids)
        expected_ids = max_id - min_id + 1
        
        print(f"  最小ID: {min_id}")
        print(f"  最大ID: {max_id}")
        print(f"  实际任务数: {total_ids}")
        print(f"  ID范围大小: {expected_ids}")
        print(f"  缺失ID数量: {expected_ids - total_ids}")
        
        # 检查是否有ID跳跃
        missing_ids = []
        for i in range(min_id, max_id + 1):
            if i not in ids:
                missing_ids.append(i)
        
        if missing_ids:
            print(f"  缺失的ID示例: {missing_ids[:10]}")
            if len(missing_ids) > 10:
                print(f"  ... 共{len(missing_ids)}个缺失ID")
        else:
            print("  ID连续，无缺失")
    
    # 4. 检查发件人重复情况
    print("\n4. 发件人重复分析:")
    cursor.execute("""
        SELECT sender_email, COUNT(*) as count
        FROM reply_queue
        WHERE sender_email IS NOT NULL AND sender_email != ''
        GROUP BY sender_email
        ORDER BY count DESC
        LIMIT 10
    """)
    sender_counts = cursor.fetchall()
    print("发件人重复次数 (前10):")
    for sender, count in sender_counts:
        print(f"  {sender}: {count}次")
    
    # 5. 检查主题重复情况
    print("\n5. 主题重复分析:")
    cursor.execute("""
        SELECT subject, COUNT(*) as count
        FROM reply_queue
        WHERE subject IS NOT NULL AND subject != ''
        GROUP BY subject
        ORDER BY count DESC
        LIMIT 10
    """)
    subject_counts = cursor.fetchall()
    print("主题重复次数 (前10):")
    for subject, count in subject_counts:
        subject_display = subject[:50] + "..." if subject and len(subject) > 50 else subject
        print(f"  {subject_display}: {count}次")
    
    # 6. 检查是否有测试数据
    print("\n6. 测试数据检查:")
    cursor.execute("""
        SELECT COUNT(*) FROM reply_queue 
        WHERE email_id LIKE 'test_%' 
           OR subject LIKE '%测试%' 
           OR subject LIKE '%test%'
    """)
    test_count = cursor.fetchone()[0]
    print(f"  测试数据数量: {test_count}")
    
    # 7. 检查计划回复时间分布
    print("\n7. 计划回复时间分析:")
    cursor.execute("""
        SELECT 
            DATE(scheduled_reply_time) as date,
            COUNT(*) as count
        FROM reply_queue
        WHERE scheduled_reply_time IS NOT NULL
        GROUP BY DATE(scheduled_reply_time)
        ORDER BY date
    """)
    scheduled_counts = cursor.fetchall()
    print("按计划回复日期统计:")
    for date, count in scheduled_counts:
        print(f"  {date}: {count}个任务")
    
    # 8. 检查状态分布
    print("\n8. 任务状态分析:")
    cursor.execute("""
        SELECT status, COUNT(*) as count
        FROM reply_queue
        GROUP BY status
        ORDER BY count DESC
    """)
    status_counts = cursor.fetchall()
    print("任务状态分布:")
    for status, count in status_counts:
        print(f"  {status}: {count}个任务")
    
    # 9. 检查是否有批量创建模式（同一秒内创建多个任务）
    print("\n9. 批量创建模式检查:")
    cursor.execute("""
        SELECT 
            strftime('%Y-%m-%d %H:%M:%S', created_at) as second,
            COUNT(*) as count
        FROM reply_queue
        GROUP BY strftime('%Y-%m-%d %H:%M:%S', created_at)
        HAVING COUNT(*) > 1
        ORDER BY count DESC
        LIMIT 10
    """)
    batch_creations = cursor.fetchall()
    print("同一秒内创建多个任务的情况:")
    if batch_creations:
        for second, count in batch_creations:
            print(f"  {second}: {count}个任务")
    else:
        print("  未发现批量创建模式")
    
    # 10. 检查任务创建的时间间隔
    print("\n10. 任务创建时间间隔分析:")
    cursor.execute("""
        SELECT created_at 
        FROM reply_queue 
        ORDER BY created_at
    """)
    timestamps = [row[0] for row in cursor.fetchall()]
    
    if len(timestamps) > 1:
        # 计算时间间隔
        intervals = []
        for i in range(1, len(timestamps)):
            try:
                t1 = datetime.fromisoformat(timestamps[i-1].replace('Z', '+00:00'))
                t2 = datetime.fromisoformat(timestamps[i].replace('Z', '+00:00'))
                interval = (t2 - t1).total_seconds()
                intervals.append(interval)
            except:
                pass
        
        if intervals:
            avg_interval = sum(intervals) / len(intervals)
            min_interval = min(intervals)
            max_interval = max(intervals)
            
            print(f"  平均创建间隔: {avg_interval:.2f}秒 ({avg_interval/60:.2f}分钟)")
            print(f"  最小创建间隔: {min_interval:.2f}秒")
            print(f"  最大创建间隔: {max_interval:.2f}秒 ({max_interval/3600:.2f}小时)")
            
            # 统计间隔分布
            immediate = len([i for i in intervals if i < 1])  # 小于1秒
            quick = len([i for i in intervals if 1 <= i < 10])  # 1-10秒
            normal = len([i for i in intervals if 10 <= i < 60])  # 10-60秒
            slow = len([i for i in intervals if i >= 60])  # 大于60秒
            
            print(f"  间隔分布:")
            print(f"    <1秒: {immediate}次 ({immediate/len(intervals)*100:.1f}%)")
            print(f"    1-10秒: {quick}次 ({quick/len(intervals)*100:.1f}%)")
            print(f"    10-60秒: {normal}次 ({normal/len(intervals)*100:.1f}%)")
            print(f"    >60秒: {slow}次 ({slow/len(intervals)*100:.1f}%)")
    
    conn.close()

def check_duplicate_patterns(db_path):
    """检查重复模式"""
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    print("\n" + "="*80)
    print("重复模式深度分析:")
    
    # 检查完全相同的记录
    cursor.execute("""
        SELECT 
            sender_email, subject, body, received_time,
            COUNT(*) as count
        FROM reply_queue
        GROUP BY sender_email, subject, body, received_time
        HAVING COUNT(*) > 1
        ORDER BY count DESC
        LIMIT 5
    """)
    exact_duplicates = cursor.fetchall()
    
    print("完全相同的记录 (前5):")
    if exact_duplicates:
        for sender, subject, body, received_time, count in exact_duplicates:
            subject_display = subject[:30] + "..." if subject and len(subject) > 30 else subject
            print(f"  {sender}: {subject_display} - {count}次")
    else:
        print("  未发现完全相同的记录")
    
    # 检查相似主题
    cursor.execute("""
        SELECT subject, COUNT(*) as count
        FROM reply_queue
        WHERE subject LIKE '%测试%' OR subject LIKE '%test%'
        GROUP BY subject
        HAVING COUNT(*) > 1
        ORDER BY count DESC
        LIMIT 5
    """)
    test_subjects = cursor.fetchall()
    
    print("\n测试主题重复 (前5):")
    if test_subjects:
        for subject, count in test_subjects:
            print(f"  {subject}: {count}次")
    else:
        print("  未发现测试主题重复")
    
    conn.close()

def main():
    """主函数"""
    db_file = "data/email_history_mingwu_yingxing.db"
    
    if os.path.exists(db_file):
        print("="*80)
        print("任务创建机制分析报告")
        print("="*80)
        
        analyze_task_creation(db_file)
        check_duplicate_patterns(db_file)
        
        print("\n" + "="*80)
        print("初步结论:")
        print("1. 检查是否有批量创建模式")
        print("2. 检查任务ID是否连续")
        print("3. 检查重复记录情况")
        print("4. 分析创建时间间隔")
        print("="*80)
    else:
        print(f"数据库文件不存在: {db_file}")

if __name__ == "__main__":
    main()