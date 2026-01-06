#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试延时回复调度器修复
"""

import os
import sys
import sqlite3
from datetime import datetime, timedelta

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from core.delayed_reply_scheduler import DelayedReplyScheduler, TaskPriority

def test_database_connection():
    """测试数据库连接和表存在性"""
    print("=== 测试数据库连接 ===")
    
    # 测试所有可能的数据库文件
    db_files = [
        "data/email_history.db",
        "data/email_history_default.db", 
        "data/email_history_mingwu_yingxing.db",
        "data/test_email_history.db"
    ]
    
    for db_file in db_files:
        if os.path.exists(db_file):
            print(f"\n检查数据库: {db_file}")
            try:
                conn = sqlite3.connect(db_file)
                cursor = conn.cursor()
                
                # 检查表是否存在
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='task_metadata'")
                table_exists = cursor.fetchone() is not None
                
                if table_exists:
                    print(f"  [OK] task_metadata表存在")
                    
                    # 检查表结构
                    cursor.execute("PRAGMA table_info(task_metadata)")
                    columns = cursor.fetchall()
                    print(f"  表有 {len(columns)} 列")
                    
                    # 检查数据
                    cursor.execute("SELECT COUNT(*) FROM task_metadata")
                    count = cursor.fetchone()[0]
                    print(f"  表中有 {count} 条记录")
                else:
                    print(f"  [ERROR] task_metadata表不存在")
                    
                    # 尝试创建表
                    print("  尝试创建表...")
                    try:
                        cursor.execute('''
                            CREATE TABLE IF NOT EXISTS task_metadata (
                                task_id TEXT PRIMARY KEY,
                                task_type TEXT NOT NULL,
                                queue_id INTEGER,
                                email_id TEXT,
                                sender_email TEXT,
                                account_id TEXT NOT NULL,
                                priority INTEGER NOT NULL,
                                scheduled_time DATETIME,
                                max_retries INTEGER DEFAULT 3,
                                retry_count INTEGER DEFAULT 0,
                                last_attempt DATETIME,
                                next_retry DATETIME,
                                status TEXT NOT NULL,
                                error_message TEXT,
                                created_at DATETIME NOT NULL,
                                updated_at DATETIME NOT NULL
                            )
                        ''')
                        conn.commit()
                        print("  [OK] 表创建成功")
                    except Exception as e:
                        print(f"  [ERROR] 表创建失败: {e}")
                
                conn.close()
                
            except Exception as e:
                print(f"  [ERROR] 数据库连接失败: {e}")
        else:
            print(f"\n数据库文件不存在: {db_file}")

def test_scheduler_initialization():
    """测试调度器初始化"""
    print("\n=== 测试调度器初始化 ===")
    
    # 使用存在的数据库文件
    db_path = "data/email_history_mingwu_yingxing.db"
    
    if not os.path.exists(db_path):
        print(f"数据库文件不存在: {db_path}")
        # 创建目录
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        print(f"已创建目录: {os.path.dirname(db_path)}")
    
    try:
        print(f"初始化调度器，数据库: {db_path}")
        scheduler = DelayedReplyScheduler(db_path)
        print("[OK] 调度器初始化成功")
        
        # 测试获取待处理任务
        print("测试获取待处理任务...")
        pending_tasks = scheduler.get_pending_tasks()
        print(f"[OK] 获取到 {len(pending_tasks)} 个待处理任务")
        
        # 测试获取失败任务数量
        print("测试获取失败任务数量...")
        failed_count = scheduler.get_failed_task_count()
        print(f"[OK] 获取到 {failed_count} 个失败任务")
        
        # 测试健康检查
        print("测试健康检查...")
        health_status = scheduler._health_check()
        print(f"[OK] 健康检查完成: {health_status.get('database_ok', False)}")
        
        return scheduler
        
    except Exception as e:
        print(f"[ERROR] 调度器初始化失败: {e}")
        import traceback
        traceback.print_exc()
        return None

def test_scheduler_functionality(scheduler):
    """测试调度器功能"""
    print("\n=== 测试调度器功能 ===")
    
    if not scheduler:
        print("调度器未初始化，跳过功能测试")
        return
    
    try:
        # 注册测试处理器
        def test_handler(task_meta):
            print(f"测试处理器执行: {task_meta.task_id}")
            return {"success": True}
        
        scheduler.register_task_handler("test_reply", test_handler)
        print("[OK] 测试处理器注册成功")
        
        # 测试安排任务
        print("测试安排任务...")
        test_email_data = {
            "email_id": "test_email_123",
            "sender_email": "test@example.com",
            "account_id": "test_account"
        }
        
        scheduled_time = datetime.now() + timedelta(minutes=5)
        task_id = scheduler.schedule_reply_task(
            queue_id=999,
            email_data=test_email_data,
            scheduled_time=scheduled_time,
            priority=TaskPriority.MEDIUM
        )
        
        print(f"[OK] 任务安排成功，任务ID: {task_id}")
        
        # 测试获取任务状态
        print("测试获取任务状态...")
        task_status = scheduler.get_task_status(task_id)
        if task_status:
            print(f"[OK] 获取任务状态成功: {task_status.get('status')}")
        else:
            print("[ERROR] 获取任务状态失败")
        
        # 测试取消任务
        print("测试取消任务...")
        success = scheduler.cancel_task(task_id)
        if success:
            print("[OK] 任务取消成功")
        else:
            print("[ERROR] 任务取消失败")
        
        # 测试清理旧任务
        print("测试清理旧任务...")
        scheduler.cleanup_old_tasks(days_old=0)  # 清理所有旧任务（仅测试）
        print("[OK] 清理任务完成")
        
    except Exception as e:
        print(f"[ERROR] 功能测试失败: {e}")
        import traceback
        traceback.print_exc()

def main():
    """主测试函数"""
    print("开始测试延时回复调度器修复")
    print("=" * 50)
    
    # 测试数据库连接
    test_database_connection()
    
    # 测试调度器初始化
    scheduler = test_scheduler_initialization()
    
    # 测试调度器功能
    test_scheduler_functionality(scheduler)
    
    print("\n" + "=" * 50)
    print("测试完成")

if __name__ == "__main__":
    main()