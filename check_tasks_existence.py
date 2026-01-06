#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查任务queue_1049和queue_1052的存在性
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from fix_nonexistent_tasks import validate_task_exists, find_nonexistent_tasks, cleanup_nonexistent_tasks

def main():
    print("检查任务queue_1049和queue_1052的存在性")
    print("=" * 60)
    
    # 检查queue_1049
    print("\n1. 检查任务 queue_1049:")
    result_1049 = validate_task_exists("queue_1049")
    print(f"   任务ID: {result_1049['task_id']}")
    print(f"   是否存在: {'是' if result_1049['exists_in_any_database'] else '否'}")
    
    if result_1049['exists_in_any_database']:
        for db_result in result_1049['database_results']:
            if db_result['exists']:
                info = db_result['task_info']
                print(f"   在数据库 {db_result['database']} 中找到:")
                print(f"     状态: {info.get('status', '未知')}")
                print(f"     发件人: {info.get('sender_email', '未知')}")
                print(f"     主题: {info.get('subject', '未知')}")
                print(f"     创建时间: {info.get('created_at', '未知')}")
    
    # 检查queue_1052
    print("\n2. 检查任务 queue_1052:")
    result_1052 = validate_task_exists("queue_1052")
    print(f"   任务ID: {result_1052['task_id']}")
    print(f"   是否存在: {'是' if result_1052['exists_in_any_database'] else '否'}")
    
    if result_1052['exists_in_any_database']:
        for db_result in result_1052['database_results']:
            if db_result['exists']:
                info = db_result['task_info']
                print(f"   在数据库 {db_result['database']} 中找到:")
                print(f"     状态: {info.get('status', '未知')}")
                print(f"     发件人: {info.get('sender_email', '未知')}")
                print(f"     主题: {info.get('subject', '未知')}")
                print(f"     创建时间: {info.get('created_at', '未知')}")
    
    # 查找所有不存在的任务
    print("\n3. 查找所有不存在的任务:")
    nonexistent_tasks = find_nonexistent_tasks()
    if nonexistent_tasks:
        print(f"   找到 {len(nonexistent_tasks)} 个不存在的任务:")
        for task in nonexistent_tasks:
            print(f"     - {task['task_id']}: {task['reason']}")
    else:
        print("   没有找到不存在的任务")
    
    # 清理不存在的任务
    print("\n4. 清理不存在的任务:")
    cleanup_result = cleanup_nonexistent_tasks()
    print(f"   成功: {cleanup_result['success']}")
    print(f"   消息: {cleanup_result['message']}")
    print(f"   清理数量: {cleanup_result['cleaned_count']}")
    
    if cleanup_result['nonexistent_tasks']:
        print("   清理的任务列表:")
        for task in cleanup_result['nonexistent_tasks']:
            print(f"     - {task['task_id']}")
    
    print("\n" + "=" * 60)
    print("检查完成")

if __name__ == "__main__":
    main()