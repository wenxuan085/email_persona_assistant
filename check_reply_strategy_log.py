#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查reply_strategy_log表结构
"""

import sqlite3
import sys

def check_reply_strategy_log():
    """检查reply_strategy_log表结构"""
    db_path = "data/email_history_mingwu_yingxing.db"
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 检查表是否存在
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_strategy_log'")
        if not cursor.fetchone():
            print("reply_strategy_log表不存在")
            return
        
        # 获取表结构
        cursor.execute("PRAGMA table_info(reply_strategy_log)")
        columns = cursor.fetchall()
        
        print("reply_strategy_log表结构:")
        print("=" * 50)
        for col in columns:
            print(f"  {col[0]}: {col[1]} ({col[2]}) - {'NOT NULL' if col[3] else 'NULLABLE'} - PK: {col[5]}")
        
        # 获取示例数据
        cursor.execute("SELECT * FROM reply_strategy_log LIMIT 3")
        rows = cursor.fetchall()
        
        print("\n示例数据（前3行）:")
        print("=" * 50)
        for row in rows:
            print(row)
        
        # 获取列名
        cursor.execute("SELECT * FROM reply_strategy_log LIMIT 0")
        column_names = [description[0] for description in cursor.description]
        print(f"\n列名: {column_names}")
        
        conn.close()
        
    except Exception as e:
        print(f"检查reply_strategy_log表失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    check_reply_strategy_log()