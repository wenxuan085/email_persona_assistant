#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
创建email_history_logs表
"""

import sqlite3
import sys
from datetime import datetime

def create_email_history_logs_table():
    """创建email_history_logs表"""
    db_path = "data/email_history_mingwu_yingxing.db"
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 检查表是否已存在
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='email_history_logs'")
        if cursor.fetchone():
            print("email_history_logs表已存在")
            # 检查表结构
            cursor.execute("PRAGMA table_info(email_history_logs)")
            columns = cursor.fetchall()
            print("email_history_logs表结构:")
            for col in columns:
                print(f"  {col[1]} ({col[2]})")
            conn.close()
            return
        
        # 创建表
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS email_history_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email_id TEXT NOT NULL,
            level TEXT NOT NULL,
            message TEXT NOT NULL,
            timestamp DATETIME NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
        
        cursor.execute(create_table_sql)
        
        # 创建索引
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_email_history_logs_email_id ON email_history_logs(email_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_email_history_logs_timestamp ON email_history_logs(timestamp)")
        
        conn.commit()
        print("email_history_logs表创建成功")
        
        # 插入一条测试记录
        test_sql = """
        INSERT INTO email_history_logs (email_id, level, message, timestamp)
        VALUES (?, ?, ?, ?)
        """
        cursor.execute(test_sql, ('test_email_001', 'INFO', '测试日志记录', datetime.now().isoformat()))
        conn.commit()
        print("测试记录插入成功")
        
        # 验证表创建
        cursor.execute("SELECT COUNT(*) FROM email_history_logs")
        count = cursor.fetchone()[0]
        print(f"email_history_logs表中有 {count} 条记录")
        
        conn.close()
        
    except Exception as e:
        print(f"创建email_history_logs表失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    create_email_history_logs_table()