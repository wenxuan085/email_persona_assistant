#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
延时回复系统诊断脚本
用于验证任务重试问题的根本原因
"""

import sys
import os
import sqlite3
from datetime import datetime, timedelta

# 添加项目路径
sys.path.append('.')

def check_database_tables():
    """检查数据库表结构"""
    print("=== 检查数据库表结构 ===")
    
    db_path = 'data/email_history.db'
    if not os.path.exists(db_path):
        print(f"数据库文件不存在: {db_path}")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 获取所有表
        cursor.execute('SELECT name FROM sqlite_master WHERE type="table" ORDER BY name')
        tables = [row[0] for row in cursor.fetchall()]
        
        print(f"数据库中的表 ({len(tables)}个): {tables}")
        
        # 检查关键表
        key_tables = ['task_metadata', 'reply_queue', 'email_history_logs']
        for table in key_tables:
            if table in tables:
                cursor.execute(f'SELECT COUNT(*) FROM {table}')
                count = cursor.fetchone()[0]
                print(f"  {table}: {count} 行")
            else:
                print(f"  {table}: 不存在")
        
        # 检查task_metadata表内容
        if 'task_metadata' in tables:
            print("\n=== task_metadata表内容 ===")
            cursor.execute('''
                SELECT task_id, task_type, status, retry_count, max_retries, 
                       scheduled_time, error_message, created_at
                FROM task_metadata 
                WHERE status IN ('retrying', 'failed', 'scheduled')
                ORDER BY created_at DESC
                LIMIT 10
            ''')
            
            tasks = cursor.fetchall()
            if tasks:
                print(f"找到 {len(tasks)} 个相关任务:")
                for task in tasks:
                    print(f"  ID: {task[0]}, 类型: {task[1]}, 状态: {task[2]}")
                    print(f"     重试: {task[3]}/{task[4]}, 计划时间: {task[5]}")
                    if task[6]:
                        print(f"     错误: {task[6][:100]}...")
                    print()
            else:
                print("没有找到相关任务")
        
        # 检查reply_queue表内容
        if 'reply_queue' in tables:
            print("\n=== reply_queue表内容 ===")
            cursor.execute('''
                SELECT id, sender_email, subject, status, scheduled_reply_time, 
                       created_at, priority
                FROM reply_queue 
                WHERE status IN ('pending', 'urgent_pending', 'processing')
                ORDER BY created_at DESC
                LIMIT 10
            ''')
            
            emails = cursor.fetchall()
            if emails:
                print(f"找到 {len(emails)} 个待处理邮件:")
                for email in emails:
                    print(f"  ID: {email[0]}, 发件人: {email[1]}")
                    print(f"     主题: {email[2]}, 状态: {email[3]}")
                    print(f"     计划回复时间: {email[4]}")
                    print()
            else:
                print("没有找到待处理邮件")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"数据库检查失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def check_task_consistency():
    """检查任务一致性"""
    print("\n=== 检查任务一致性 ===")
    
    db_path = 'data/email_history.db'
    if not os.path.exists(db_path):
        print(f"数据库文件不存在: {db_path}")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 检查task_metadata表中的任务是否在reply_queue表中存在
        cursor.execute('SELECT task_id, queue_id FROM task_metadata WHERE task_type="reply_email"')
        tasks = cursor.fetchall()
        
        print(f"task_metadata表中的回复任务: {len(tasks)} 个")
        
        for task in tasks:
            task_id, queue_id = task
            if queue_id:
                # 检查reply_queue表中是否存在对应的邮件
                cursor.execute('SELECT id, status FROM reply_queue WHERE id = ?', (queue_id,))
                email = cursor.fetchone()
                
                if email:
                    print(f"  ✓ 任务 {task_id} -> 队列ID {queue_id}: 找到邮件 (ID: {email[0]}, 状态: {email[1]})")
                else:
                    print(f"  ✗ 任务 {task_id} -> 队列ID {queue_id}: 未找到对应邮件")
            else:
                print(f"  ? 任务 {task_id}: 没有队列ID")
        
        conn.close()
        
    except Exception as e:
        print(f"任务一致性检查失败: {e}")

def simulate_task_execution():
    """模拟任务执行"""
    print("\n=== 模拟任务执行 ===")
    
    try:
        from src.core.delayed_reply_integrator import DelayedReplyIntegrator
        from src.core.delayed_reply_scheduler import TaskMetadata, TaskStatus, TaskPriority
        
        # 创建集成器实例
        integrator = DelayedReplyIntegrator('data/email_history.db')
        
        # 创建一个测试任务元数据
        test_task = TaskMetadata(
            task_id="test_task_123",
            task_type="reply_email",
            queue_id=1045,  # 使用日志中显示的队列ID
            status=TaskStatus.RETRYING,
            retry_count=1,
            max_retries=3
        )
        
        print(f"创建测试任务: {test_task.task_id}, 队列ID: {test_task.queue_id}")
        
        # 尝试执行任务
        try:
            result = integrator._handle_reply_task(test_task)
            print(f"任务执行结果: {result}")
        except Exception as e:
            print(f"任务执行失败: {e}")
            import traceback
            traceback.print_exc()
            
    except ImportError as e:
        print(f"导入模块失败: {e}")
    except Exception as e:
        print(f"模拟执行失败: {e}")

def check_scheduler_status():
    """检查调度器状态"""
    print("\n=== 检查调度器状态 ===")
    
    try:
        from src.core.delayed_reply_scheduler import DelayedReplyScheduler
        
        scheduler = DelayedReplyScheduler('data/email_history.db')
        
        print(f"调度器运行状态: {scheduler.scheduler.running}")
        print(f"任务存储数量: {len(scheduler.task_store)}")
        print(f"作业存储数量: {len(scheduler.job_store)}")
        print(f"注册的任务处理器: {list(scheduler.task_handlers.keys())}")
        
        # 获取统计信息
        stats = scheduler.get_scheduler_stats()
        print(f"调度器统计:")
        for key, value in stats.items():
            if key != 'health_status':
                print(f"  {key}: {value}")
                
    except Exception as e:
        print(f"检查调度器状态失败: {e}")

def main():
    """主函数"""
    print("延时回复系统诊断工具")
    print("=" * 50)
    
    # 检查数据库表结构
    check_database_tables()
    
    # 检查任务一致性
    check_task_consistency()
    
    # 检查调度器状态
    check_scheduler_status()
    
    # 模拟任务执行
    simulate_task_execution()
    
    print("\n" + "=" * 50)
    print("诊断完成")

if __name__ == "__main__":
    main()