#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查reply_queue表结构
"""

import sqlite3
import os

def check_table_structure():
    db_path = 'data/email_history_mingwu_yingxing.db'
    if not os.path.exists(db_path):
        print(f"数据库文件不存在: {db_path}")
        return
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # 检查reply_queue表结构
    cursor.execute('PRAGMA table_info(reply_queue)')
    columns = cursor.fetchall()
    print('reply_queue表结构:')
    for col in columns:
        print(f'  {col[1]} ({col[2]})')
    
    # 检查是否有received_time列
    column_names = [col[1] for col in columns]
    print('\n列名列表:', column_names)
    
    # 检查是否有created_at列
    if 'created_at' in column_names:
        print('\n使用created_at列查询示例数据:')
        cursor.execute('SELECT sender_email, created_at FROM reply_queue LIMIT 5')
        rows = cursor.fetchall()
        for row in rows:
            print(f'  发件人: {row[0]}, 创建时间: {row[1]}')
    
    conn.close()

if __name__ == "__main__":
    check_table_structure()