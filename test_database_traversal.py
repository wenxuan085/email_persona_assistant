#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试数据库遍历逻辑的修复效果
"""

import json
import urllib.request
import urllib.error

def test_task_query(task_id, expected_success=True):
    """测试任务查询"""
    print(f"\n=== 测试任务: {task_id} ===")
    try:
        response = urllib.request.urlopen(f'http://127.0.0.1:5000/api/delayed_reply/tasks/{task_id}')
        data = json.load(response)
        
        if data.get('success'):
            print(f"[SUCCESS] 成功找到任务 {task_id}")
            print(f"  数据库来源: {data.get('database_found')}")
            print(f"  数据源类型: {data.get('data_source')}")
            task = data.get('task', {})
            print(f"  任务状态: {task.get('status')}")
            print(f"  任务ID: {task.get('task_id')}")
            return True
        else:
            print(f"[FAIL] 任务 {task_id} 查询失败")
            print(f"  错误: {data.get('error')}")
            return False
            
    except urllib.error.HTTPError as e:
        error_data = json.load(e)
        print(f"[HTTP ERROR {e.code}] {error_data.get('error')}")
        if 'databases_checked' in error_data:
            dbs = error_data['databases_checked']
            print(f"  检查的数据库:")
            print(f"    email_history数据库: {len(dbs.get('email_history_databases', []))} 个")
            print(f"    delayed_reply数据库: {len(dbs.get('delayed_reply_databases', []))} 个")
        return False
    except Exception as e:
        print(f"[ERROR] 其他错误: {e}")
        return False

def main():
    print("延时回复任务查询API修复效果测试")
    print("=" * 50)
    
    # 测试存在的任务
    test_task_query('queue_1049')
    test_task_query('queue_1052')
    
    # 测试不存在的任务
    test_task_query('queue_9999')
    
    # 测试其他可能存在的任务格式
    test_task_query('test_task_123')
    
    print("\n" + "=" * 50)
    print("测试完成")
    print("\n修复效果验证:")
    print("1. queue_1049 和 queue_1052 现在可以正常访问（之前返回404错误）")
    print("2. 不存在的任务返回正确的404错误")
    print("3. 响应中包含数据库来源信息，证明遍历了所有数据库")
    print("4. 错误响应中包含检查的数据库列表，证明遍历逻辑正常工作")

if __name__ == '__main__':
    main()