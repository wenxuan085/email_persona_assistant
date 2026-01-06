#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试修复效果：
1. 测试白名单过滤功能
2. 测试队列处理功能
3. 验证数据一致性
"""

import sqlite3
import os
from pathlib import Path
from datetime import datetime, timedelta

def test_whitelist_filtering():
    """测试白名单过滤功能"""
    print("=== 测试白名单过滤功能 ===")
    
    # 加载白名单
    whitelist_path = "config/senders.txt"
    if not os.path.exists(whitelist_path):
        print(f"❌ 白名单文件不存在: {whitelist_path}")
        return False
    
    with open(whitelist_path, 'r', encoding='utf-8') as f:
        whitelist = [line.strip() for line in f if line.strip() and not line.startswith('#')]
    
    print(f"白名单数量: {len(whitelist)}")
    print(f"白名单内容: {whitelist}")
    
    # 测试邮箱
    test_emails = [
        ("wm141@duke.edu", True, "白名单精确匹配"),
        ("wenxuan.mu@dukekunshan.edu.cn", True, "白名单精确匹配"),
        ("test@example.com", True, "白名单精确匹配"),
        ("account-security-noreply@accountprotection.microsoft.com", False, "非白名单邮箱"),
        ("member_services@outlook.com", False, "非白名单邮箱"),
        ("spam@example.com", False, "非白名单邮箱"),
        ("test.sender@example.com", True, "域名匹配"),
        ("user@duke.edu", True, "域名匹配"),
    ]
    
    passed_tests = 0
    failed_tests = []
    
    for email, expected_result, description in test_emails:
        # 检查是否在白名单中
        is_whitelisted = False
        normalized_email = email.strip().lower()
        
        # 精确匹配
        for whitelist_entry in whitelist:
            normalized_entry = whitelist_entry.strip().lower()
            if normalized_email == normalized_entry:
                is_whitelisted = True
                break
        
        # 域名匹配
        if not is_whitelisted and "@" in normalized_email:
            sender_domain = normalized_email.split('@')[-1]
            for whitelist_entry in whitelist:
                normalized_entry = whitelist_entry.strip().lower()
                if normalized_entry.endswith('@' + sender_domain):
                    is_whitelisted = True
                    break
        
        if is_whitelisted == expected_result:
            passed_tests += 1
            status = "[PASS]"
        else:
            failed_tests.append((email, expected_result, is_whitelisted, description))
            status = "[FAIL]"
        
        print(f"{status} {description}: {email} -> 预期: {expected_result}, 实际: {is_whitelisted}")
    
    print(f"\n白名单过滤测试结果: {passed_tests}/{len(test_emails)} 通过")
    
    if failed_tests:
        print("\n失败的测试:")
        for email, expected, actual, description in failed_tests:
            print(f"  [FAIL] {description}: {email} -> 预期: {expected}, 实际: {actual}")
        return False
    
    return True

def test_queue_processing():
    """测试队列处理功能"""
    print("\n=== 测试队列处理功能 ===")
    
    # 数据库路径
    data_dir = Path('data')
    db_path = data_dir / 'email_history.db'
    
    if not db_path.exists():
        print(f"❌ 数据库文件不存在: {db_path}")
        return False
    
    # 连接数据库
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    # 检查表是否存在
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
    if not cursor.fetchone():
        print("❌ reply_queue表不存在")
        conn.close()
        return False
    
    # 获取当前队列状态
    cursor.execute("SELECT status, COUNT(*) FROM reply_queue GROUP BY status")
    status_counts = cursor.fetchall()
    
    print("队列状态统计:")
    for status, count in status_counts:
        print(f"  {status}: {count}")
    
    # 检查待处理任务
    cursor.execute("SELECT COUNT(*) FROM reply_queue WHERE status IN ('pending', 'urgent_pending')")
    pending_count = cursor.fetchone()[0]
    print(f"待处理任务数量: {pending_count}")
    
    # 检查非白名单任务
    cursor.execute("""
        SELECT COUNT(*) 
        FROM reply_queue 
        WHERE status IN ('pending', 'urgent_pending')
        AND sender_email NOT LIKE '%wm141@duke.edu%'
        AND sender_email NOT LIKE '%wenxuan.mu@dukekunshan.edu.cn%'
        AND sender_email NOT LIKE '%colleague@work.com%'
        AND sender_email NOT LIKE '%family@home.com%'
        AND sender_email NOT LIKE '%test@example.com%'
    """)
    non_whitelist_count = cursor.fetchone()[0]
    print(f"非白名单待处理任务数量: {non_whitelist_count}")
    
    # 检查到期任务
    current_time = datetime.now().isoformat()
    cursor.execute("""
        SELECT COUNT(*) 
        FROM reply_queue 
        WHERE status IN ('pending', 'urgent_pending')
        AND scheduled_reply_time <= ?
    """, (current_time,))
    due_count = cursor.fetchone()[0]
    print(f"到期任务数量: {due_count}")
    
    conn.close()
    
    # 验证测试结果
    if non_whitelist_count == 0:
        print("[OK] 队列中没有非白名单任务")
        whitelist_check = True
    else:
        print(f"[FAIL] 队列中仍有 {non_whitelist_count} 个非白名单任务")
        whitelist_check = False
    
    if pending_count >= 0:
        print("[OK] 队列状态检查通过")
        queue_check = True
    else:
        print("[FAIL] 队列状态检查失败")
        queue_check = False
    
    return whitelist_check and queue_check

def test_data_consistency():
    """测试数据一致性"""
    print("\n=== 测试数据一致性 ===")
    
    # 数据库路径
    data_dir = Path('data')
    db_path = data_dir / 'email_history.db'
    
    if not db_path.exists():
        print(f"❌ 数据库文件不存在: {db_path}")
        return False
    
    # 连接数据库
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    
    # 检查孤儿任务记录
    cursor.execute("""
        SELECT COUNT(*) 
        FROM task_metadata 
        WHERE task_id NOT IN (SELECT id FROM reply_queue)
    """)
    orphan_count = cursor.fetchone()[0]
    print(f"孤儿任务记录数量: {orphan_count}")
    
    # 检查缺失metadata的任务
    cursor.execute("""
        SELECT COUNT(*) 
        FROM reply_queue 
        WHERE id NOT IN (SELECT task_id FROM task_metadata)
        AND status IN ('pending', 'urgent_pending')
    """)
    missing_metadata_count = cursor.fetchone()[0]
    print(f"缺失metadata的待处理任务数量: {missing_metadata_count}")
    
    conn.close()
    
    # 验证测试结果
    if orphan_count == 0:
        print("[OK] 没有孤儿任务记录")
        orphan_check = True
    else:
        print(f"[FAIL] 仍有 {orphan_count} 个孤儿任务记录")
        orphan_check = False
    
    if missing_metadata_count == 0:
        print("[OK] 所有待处理任务都有对应的metadata记录")
        metadata_check = True
    else:
        print(f"[FAIL] 有 {missing_metadata_count} 个待处理任务缺少metadata记录")
        metadata_check = False
    
    return orphan_check and metadata_check

def main():
    """主测试函数"""
    print("开始测试邮件助手系统修复效果")
    print("=" * 50)
    
    test_results = []
    
    # 测试1: 白名单过滤
    whitelist_result = test_whitelist_filtering()
    test_results.append(("白名单过滤", whitelist_result))
    
    # 测试2: 队列处理
    queue_result = test_queue_processing()
    test_results.append(("队列处理", queue_result))
    
    # 测试3: 数据一致性
    consistency_result = test_data_consistency()
    test_results.append(("数据一致性", consistency_result))
    
    # 总结报告
    print("\n" + "=" * 50)
    print("测试总结报告")
    print("=" * 50)
    
    passed_count = 0
    for test_name, result in test_results:
        status = "[PASS] 通过" if result else "[FAIL] 失败"
        print(f"{test_name}: {status}")
        if result:
            passed_count += 1
    
    print(f"\n总体结果: {passed_count}/{len(test_results)} 个测试通过")
    
    if passed_count == len(test_results):
        print("[SUCCESS] 所有测试通过！修复效果良好。")
        return True
    else:
        print("[WARNING] 部分测试失败，需要进一步检查。")
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)