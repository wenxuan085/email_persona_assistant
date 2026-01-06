#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试重复回复问题是否解决
"""

import sys
import os
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from src.core.queue_manager import QueueManager
from datetime import datetime, timedelta
import tempfile
import sqlite3

def test_duplicate_email_prevention():
    """测试重复邮件预防机制"""
    print("测试重复邮件预防机制...")
    
    # 创建临时数据库
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
        db_path = tmp.name
    
    try:
        # 初始化队列管理器
        queue_manager = QueueManager(db_path, account_id="test_account")
        
        # 创建表
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reply_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT NOT NULL,
                email_id TEXT,
                sender_email TEXT NOT NULL,
                subject TEXT,
                body TEXT,
                received_time TEXT,
                scheduled_reply_time TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                priority INTEGER DEFAULT 2,
                reply_content TEXT,
                actual_reply_time TEXT,
                temp_reply_sent INTEGER DEFAULT 0,
                urgent_reason TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        conn.close()
        
        # 测试数据
        email_data1 = {
            "email_id": "test_email_123",
            "sender_email": "test@example.com",
            "subject": "测试邮件",
            "body": "测试内容",
            "received_time": datetime.now().isoformat(),
            "priority": 2
        }
        
        scheduled_time = datetime.now() + timedelta(hours=1)
        
        # 第一次添加邮件
        queue_id1 = queue_manager.add_email(email_data1, scheduled_time)
        print(f"第一次添加邮件，队列ID: {queue_id1}")
        
        # 第二次添加相同邮件ID的邮件
        queue_id2 = queue_manager.add_email(email_data1, scheduled_time + timedelta(hours=2))
        print(f"第二次添加相同邮件ID，队列ID: {queue_id2}")
        
        # 检查是否返回相同的队列ID（表示更新而不是插入）
        if queue_id1 == queue_id2:
            print("[OK] 重复邮件预防机制工作正常：相同邮件ID返回相同队列ID（更新现有记录）")
        else:
            print("[ERROR] 重复邮件预防机制可能有问题：相同邮件ID返回不同队列ID")
        
        # 检查数据库中的记录数量
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM reply_queue WHERE account_id = 'test_account'")
        count = cursor.fetchone()[0]
        conn.close()
        
        print(f"数据库中的记录数量: {count}")
        if count == 1:
            print("[OK] 数据库记录数量正确：只有1条记录（重复邮件被更新而不是插入）")
        else:
            print(f"[ERROR] 数据库记录数量不正确：期望1条，实际{count}条")
        
        # 测试已发送邮件的重复处理
        print("\n测试已发送邮件的重复处理...")
        
        # 将邮件状态更新为已发送
        queue_manager.update_status(queue_id1, "sent",
                                   reply_content="测试回复",
                                   actual_reply_time=datetime.now())
        
        # 再次尝试添加相同邮件ID的邮件
        queue_id3 = queue_manager.add_email(email_data1, scheduled_time + timedelta(hours=3))
        print(f"邮件已发送后再次添加相同邮件ID，队列ID: {queue_id3}")
        
        if queue_id3 != queue_id1:
            print("[OK] 已发送邮件的重复处理正常：已发送邮件可以重新加入队列（新记录）")
        else:
            print("[ERROR] 已发送邮件的重复处理可能有问题：已发送邮件不应更新原记录")
        
        # 再次检查数据库记录数量
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM reply_queue WHERE account_id = 'test_account'")
        count = cursor.fetchone()[0]
        conn.close()
        
        print(f"数据库中的记录数量: {count}")
        if count == 2:
            print("[OK] 数据库记录数量正确：已发送邮件可以重新加入队列（新记录）")
        else:
            print(f"[ERROR] 数据库记录数量不正确：期望2条，实际{count}条")
        
        return True
        
    finally:
        # 清理临时文件
        if os.path.exists(db_path):
            os.unlink(db_path)
        print("\n测试完成，临时文件已清理")

def test_status_update_for_sent_emails():
    """测试已发送邮件的状态更新"""
    print("\n测试已发送邮件的状态更新...")
    
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tmp:
        db_path = tmp.name
    
    try:
        # 初始化队列管理器
        queue_manager = QueueManager(db_path, account_id="test_account")
        
        # 创建表
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reply_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT NOT NULL,
                email_id TEXT,
                sender_email TEXT NOT NULL,
                subject TEXT,
                body TEXT,
                received_time TEXT,
                scheduled_reply_time TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                priority INTEGER DEFAULT 2,
                reply_content TEXT,
                actual_reply_time TEXT,
                temp_reply_sent INTEGER DEFAULT 0,
                urgent_reason TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        conn.commit()
        conn.close()
        
        # 添加测试邮件
        email_data = {
            "email_id": "test_email_456",
            "sender_email": "test2@example.com",
            "subject": "测试邮件2",
            "body": "测试内容2",
            "received_time": datetime.now().isoformat(),
            "priority": 2
        }
        
        scheduled_time = datetime.now() + timedelta(hours=1)
        queue_id = queue_manager.add_email(email_data, scheduled_time)
        print(f"添加测试邮件，队列ID: {queue_id}")
        
        # 模拟邮件发送成功，更新状态为sent
        reply_content = "这是测试回复内容"
        actual_reply_time = datetime.now()
        
        queue_manager.update_status(queue_id, "sent",
                                   reply_content=reply_content,
                                   actual_reply_time=actual_reply_time)
        
        print(f"邮件状态已更新为'sent'，回复内容长度: {len(reply_content)}，实际回复时间: {actual_reply_time}")
        
        # 检查状态是否正确更新
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT status, reply_content, actual_reply_time FROM reply_queue WHERE id = ?", (queue_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            status = row["status"]
            stored_reply_content = row["reply_content"]
            stored_actual_reply_time = row["actual_reply_time"]
            
            print(f"从数据库读取的状态: {status}")
            print(f"从数据库读取的回复内容: {stored_reply_content[:50]}...")
            print(f"从数据库读取的实际回复时间: {stored_actual_reply_time}")
            
            if status == "sent" and stored_reply_content == reply_content and stored_actual_reply_time:
                print("[OK] 邮件状态更新正常：状态、回复内容和实际回复时间都正确保存")
            else:
                print("[ERROR] 邮件状态更新有问题：某些字段未正确保存")
        else:
            print("❌ 无法从数据库读取邮件记录")
        
        return True
        
    finally:
        # 清理临时文件
        if os.path.exists(db_path):
            os.unlink(db_path)

if __name__ == "__main__":
    print("=" * 60)
    print("重复回复问题测试")
    print("=" * 60)
    
    try:
        test_duplicate_email_prevention()
        test_status_update_for_sent_emails()
        
        print("\n" + "=" * 60)
        print("测试总结:")
        print("1. 重复邮件预防机制：检查相同邮件ID是否被正确处理")
        print("2. 已发送邮件状态更新：检查邮件发送后状态是否正确更新为'sent'")
        print("3. 这些机制可以防止同一封邮件被重复回复")
        print("=" * 60)
        
    except Exception as e:
        print(f"测试过程中发生错误: {e}")
        import traceback
        traceback.print_exc()