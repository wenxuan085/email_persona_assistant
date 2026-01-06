#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查email_history_logs表
"""

import sqlite3
import os

def check_tables():
    db_path = 'data/email_history_mingwu_yingxing.db'
    if not os.path.exists(db_path):
        print(f"数据库文件不存在: {db_path}")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 检查所有表
    cursor.execute('SELECT name FROM sqlite_master WHERE type="table" ORDER BY name')
    tables = [row[0] for row in cursor.fetchall()]
    print('数据库中的表:')
    for table in tables:
        print(f'  - {table}')
    
    # 检查是否有email_history_logs表
    if 'email_history_logs' in tables:
        print('\nemail_history_logs表存在')
        cursor.execute('SELECT COUNT(*) FROM email_history_logs')
        count = cursor.fetchone()[0]
        print(f'  记录数: {count}')
        
        # 检查表结构
        cursor.execute('PRAGMA table_info(email_history_logs)')
        columns = cursor.fetchall()
        print('  表结构:')
        for col in columns:
            print(f'    {col[1]} ({col[2]})')
    else:
        print('\nemail_history_logs表不存在')
        
        # 检查是否有reply_strategy_log表（可能用于替代）
        if 'reply_strategy_log' in tables:
            print('  但有reply_strategy_log表，可用于日志记录')
    
    conn.close()

if __name__ == "__main__":
    check_tables()