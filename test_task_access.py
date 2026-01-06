#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试任务访问功能，诊断为什么API找不到queue_1049和queue_1052
"""

import sqlite3
import sys
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent
DATA_DIR = PROJECT_ROOT / "data"

def check_task_in_databases(task_id):
    """在所有数据库中检查任务是否存在"""
    print(f"检查任务 {task_id} 在所有数据库中的存在性")
    print("=" * 60)
    
    # 获取所有数据库文件
    email_history_dbs = list(DATA_DIR.glob("*email_history*.db"))
    
    if not email_history_dbs:
        print("错误：未找到任何数据库文件")
        return
    
    print(f"找到 {len(email_history_dbs)} 个数据库文件:")
    for db in email_history_dbs:
        print(f"  - {db.name}")
    
    # 处理queue_前缀
    actual_id = task_id
    if task_id.startswith('queue_'):
        actual_id = task_id[6:]  # 移除"queue_"前缀
    
    print(f"\n实际ID: {actual_id}")
    
    found = False
    for db_path in email_history_dbs:
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # 检查reply_queue表是否存在
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
            if cursor.fetchone():
                # 查询任务
                cursor.execute("SELECT id, sender_email, subject, status, created_at FROM reply_queue WHERE id = ?", (actual_id,))
                task = cursor.fetchone()
                
                if task:
                    found = True
                    print(f"\n在数据库 {db_path.name} 中找到任务:")
                    print(f"  ID: {task[0]}")
                    print(f"  发件人: {task[1]}")
                    print(f"  主题: {task[2]}")
                    print(f"  状态: {task[3]}")
                    print(f"  创建时间: {task[4]}")
                else:
                    print(f"  数据库 {db_path.name}: 任务不存在")
            else:
                print(f"  数据库 {db_path.name}: 没有reply_queue表")
            
            conn.close()
        except Exception as e:
            print(f"  数据库 {db_path.name}: 查询错误 - {e}")
    
    if not found:
        print(f"\n任务 {task_id} 在所有数据库中都不存在")
    
    return found

def test_api_logic():
    """模拟API的逻辑，看看为什么找不到任务"""
    print("\n\n模拟API查找逻辑")
    print("=" * 60)
    
    task_id = "queue_1049"
    actual_id = task_id[6:]  # 移除"queue_"前缀
    
    # 获取所有数据库文件
    email_history_dbs = list(DATA_DIR.glob("*email_history*.db"))
    
    if not email_history_dbs:
        print("API逻辑：没有找到数据库")
        return
    
    # API使用第一个数据库
    db_path = email_history_dbs[0]
    print(f"API使用的数据库: {db_path.name}")
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 检查reply_queue表是否存在
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
        if cursor.fetchone():
            # 查询任务
            cursor.execute("SELECT id FROM reply_queue WHERE id = ?", (actual_id,))
            task = cursor.fetchone()
            
            if task:
                print(f"API逻辑：在 {db_path.name} 中找到任务 {task_id}")
            else:
                print(f"API逻辑：在 {db_path.name} 中没有找到任务 {task_id}")
                print("这可能是因为任务在其他数据库中")
        else:
            print(f"API逻辑：数据库 {db_path.name} 中没有reply_queue表")
        
        conn.close()
    except Exception as e:
        print(f"API逻辑：查询错误 - {e}")

def main():
    print("测试任务访问功能")
    print("=" * 60)
    
    # 测试queue_1049
    check_task_in_databases("queue_1049")
    
    # 测试queue_1052
    check_task_in_databases("queue_1052")
    
    # 模拟API逻辑
    test_api_logic()
    
    print("\n" + "=" * 60)
    print("测试完成")

if __name__ == "__main__":
    main()