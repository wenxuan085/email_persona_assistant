#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查新创建的任务记录
"""

import sqlite3
import os
from datetime import datetime

def check_database(db_path):
    """检查数据库中的任务记录"""
    if not os.path.exists(db_path):
        print(f"数据库文件不存在: {db_path}")
        return
    
    print(f"检查数据库: {db_path}")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 检查所有表
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    print(f"表列表: {[t[0] for t in tables]}")
    
    # 检查task_metadata表
    if ('task_metadata',) in tables:
        cursor.execute("SELECT COUNT(*) FROM task_metadata")
        count = cursor.fetchone()[0]
        print(f"task_metadata表中的记录数: {count}")
        
        if count > 0:
            cursor.execute("""
                SELECT task_id, task_type, email_id, account_id, 
                       scheduled_time, status, created_at 
                FROM task_metadata 
                ORDER BY created_at DESC 
                LIMIT 10
            """)
            rows = cursor.fetchall()
            print("\n最新的任务记录:")
            for row in rows:
                print(f"  task_id: {row[0]}")
                print(f"  task_type: {row[1]}")
                print(f"  email_id: {row[2][:30]}..." if row[2] and len(row[2]) > 30 else f"  email_id: {row[2]}")
                print(f"  account_id: {row[3]}")
                print(f"  scheduled_time: {row[4]}")
                print(f"  status: {row[5]}")
                print(f"  created_at: {row[6]}")
                print("  ---")
    else:
        print("task_metadata表不存在")
    
    # 检查reply_queue表（替代email_history表）
    if ('reply_queue',) in tables:
        cursor.execute("SELECT COUNT(*) FROM reply_queue")
        count = cursor.fetchone()[0]
        print(f"\nreply_queue表中的记录数: {count}")
        
        if count > 0:
            cursor.execute("""
                SELECT id, subject, sender_email, received_time,
                       reply_strategy, scheduled_reply_time, created_at
                FROM reply_queue
                ORDER BY received_time DESC
                LIMIT 5
            """)
            rows = cursor.fetchall()
            print("\n最新的邮件记录:")
            for row in rows:
                print(f"  id: {row[0]}")
                print(f"  主题: {row[1]}")
                print(f"  发件人: {row[2]}")
                print(f"  接收时间: {row[3]}")
                print(f"  回复策略: {row[4]}")
                print(f"  计划回复时间: {row[5]}")
                print(f"  创建时间: {row[6]}")
                print("  ---")
    
    conn.close()

def main():
    """主函数"""
    # 检查所有可能的数据库文件
    db_files = [
        "data/email_history_mingwu_yingxing.db",
        "data/email_history_yingxing.db", 
        "data/email_history.db",
        "data/email_history_default.db"
    ]
    
    for db_file in db_files:
        if os.path.exists(db_file):
            print(f"\n{'='*60}")
            check_database(db_file)
    
    # 检查当前目录下的所有.db文件
    print(f"\n{'='*60}")
    print("检查data目录下的所有.db文件:")
    for root, dirs, files in os.walk("data"):
        for file in files:
            if file.endswith(".db"):
                db_path = os.path.join(root, file)
                print(f"\n检查: {db_path}")
                check_database(db_path)

if __name__ == "__main__":
    main()