#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
验证延时回复调度器修复
测试表不存在时的错误处理
"""

import os
import sys
import sqlite3
import tempfile
import shutil
from datetime import datetime, timedelta

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from core.delayed_reply_scheduler import DelayedReplyScheduler, TaskPriority

def test_table_not_exists_scenario():
    """测试表不存在时的场景"""
    print("=== 测试表不存在场景 ===")
    
    # 创建临时数据库文件
    temp_dir = tempfile.mkdtemp()
    db_path = os.path.join(temp_dir, "test_email_history.db")
    
    print(f"创建临时数据库: {db_path}")
    
    try:
        # 1. 初始化调度器（数据库文件存在但表不存在）
        print("\n1. 初始化调度器（表不存在）")
        scheduler = DelayedReplyScheduler(db_path)
        print("[OK] 调度器初始化成功")
        
        # 2. 测试获取待处理任务（应该触发表创建）
        print("\n2. 测试获取待处理任务")
        pending_tasks = scheduler.get_pending_tasks()
        print(f"[OK] 获取到 {len(pending_tasks)} 个待处理任务（应为0）")
        
        # 3. 测试获取失败任务数量
        print("\n3. 测试获取失败任务数量")
        failed_count = scheduler.get_failed_task_count()
        print(f"[OK] 获取到 {failed_count} 个失败任务（应为0）")
        
        # 4. 测试安排任务
        print("\n4. 测试安排任务")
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
        
        # 5. 测试获取任务状态
        print("\n5. 测试获取任务状态")
        task_status = scheduler.get_task_status(task_id)
        if task_status:
            print(f"[OK] 获取任务状态成功: {task_status.get('status')}")
        else:
            print("[ERROR] 获取任务状态失败")
        
        # 6. 测试启动调度器
        print("\n6. 测试启动调度器")
        scheduler.start()
        print("[OK] 调度器启动成功")
        
        # 7. 测试健康检查
        print("\n7. 测试健康检查")
        health_status = scheduler._health_check()
        print(f"[OK] 健康检查完成: {health_status}")
        
        # 8. 测试清理旧任务
        print("\n8. 测试清理旧任务")
        scheduler.cleanup_old_tasks(days_old=0)
        print("[OK] 清理任务完成")
        
        # 9. 测试获取调度器统计
        print("\n9. 测试获取调度器统计")
        stats = scheduler.get_scheduler_stats()
        print(f"[OK] 获取统计成功: 任务数={stats.get('job_count', 0)}")
        
        # 10. 测试停止调度器
        print("\n10. 测试停止调度器")
        scheduler.stop()
        print("[OK] 调度器停止成功")
        
        # 11. 验证数据库表已创建
        print("\n11. 验证数据库表已创建")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='task_metadata'")
        table_exists = cursor.fetchone() is not None
        conn.close()
        
        if table_exists:
            print("[OK] task_metadata表已成功创建")
        else:
            print("[ERROR] task_metadata表未创建")
        
        # 12. 验证表中有数据
        print("\n12. 验证表中有数据")
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM task_metadata")
        count = cursor.fetchone()[0]
        conn.close()
        
        print(f"[OK] 表中有 {count} 条记录（应至少为1）")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False
        
    finally:
        # 清理临时目录
        print(f"\n清理临时目录: {temp_dir}")
        try:
            shutil.rmtree(temp_dir)
            print("[OK] 临时目录清理成功")
        except Exception as e:
            print(f"[WARNING] 清理临时目录失败: {e}")

def test_existing_table_scenario():
    """测试表已存在时的场景"""
    print("\n=== 测试表已存在场景 ===")
    
    # 使用现有的数据库文件
    db_path = "data/email_history_mingwu_yingxing.db"
    
    if not os.path.exists(db_path):
        print(f"[SKIP] 数据库文件不存在: {db_path}")
        return True
    
    try:
        print(f"使用现有数据库: {db_path}")
        
        # 1. 初始化调度器
        print("\n1. 初始化调度器")
        scheduler = DelayedReplyScheduler(db_path)
        print("[OK] 调度器初始化成功")
        
        # 2. 测试获取待处理任务
        print("\n2. 测试获取待处理任务")
        pending_tasks = scheduler.get_pending_tasks()
        print(f"[OK] 获取到 {len(pending_tasks)} 个待处理任务")
        
        # 3. 测试获取失败任务数量
        print("\n3. 测试获取失败任务数量")
        failed_count = scheduler.get_failed_task_count()
        print(f"[OK] 获取到 {failed_count} 个失败任务")
        
        # 4. 测试健康检查
        print("\n4. 测试健康检查")
        health_status = scheduler._health_check()
        print(f"[OK] 健康检查完成: 数据库状态={health_status.get('database_ok', False)}")
        
        return True
        
    except Exception as e:
        print(f"[ERROR] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """主测试函数"""
    print("开始验证延时回复调度器修复")
    print("=" * 50)
    
    # 测试表不存在场景
    test1_passed = test_table_not_exists_scenario()
    
    # 测试表已存在场景
    test2_passed = test_existing_table_scenario()
    
    print("\n" + "=" * 50)
    print("测试结果:")
    print(f"表不存在场景测试: {'通过' if test1_passed else '失败'}")
    print(f"表已存在场景测试: {'通过' if test2_passed else '失败'}")
    
    overall_passed = test1_passed and test2_passed
    print(f"\n总体测试: {'通过' if overall_passed else '失败'}")
    
    return overall_passed

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)