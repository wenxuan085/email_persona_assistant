#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查数据库表结构
"""

import sqlite3

def check_table_structure():
    db_path = "data/email_history_mingwu_yingxing.db"
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 检查reply_queue表结构
    cursor.execute('PRAGMA table_info(reply_queue)')
    columns = cursor.fetchall()
    
    print('reply_queue 表结构:')
    for col in columns:
        print(f'  {col[0]}: {col[1]} ({col[2]})')
    
    # 检查是否有发件人字段
    sender_columns = [col[1] for col in columns]
    print(f'\n发件人相关字段: {[col for col in sender_columns if "sender" in col.lower() or "from" in col.lower()]}')
    
    # 查看所有字段
    print(f'\n所有字段: {sender_columns}')
    
    # 查看前几个任务的完整信息
    cursor.execute("SELECT * FROM reply_queue WHERE status IN ('pending', 'urgent_pending') LIMIT 3")
    rows = cursor.fetchall()
    
    print('\n前3个待处理任务的完整信息:')
    for i, row in enumerate(rows):
        print(f'\n任务 {i+1}:')
        for j, col in enumerate(columns):
            print(f'  {col[1]}: {row[j]}')
    
    conn.close()

if __name__ == "__main__":
    check_table_structure()