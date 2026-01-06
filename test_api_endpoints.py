#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试后端API调整后的功能
"""

import json
import requests
import sys
import time

BASE_URL = "http://127.0.0.1:5000/api"

def test_get_mailboxes():
    """测试获取邮箱配置API"""
    print("测试 GET /api/mailboxes...")
    try:
        response = requests.get(f"{BASE_URL}/mailboxes")
        if response.status_code == 200:
            data = response.json()
            print(f"  成功: 返回 {len(data.get('mailboxes', []))} 个邮箱")
            print(f"  版本: {data.get('version', 'unknown')}")
            print(f"  架构: {data.get('schema', 'unknown')}")
            return True
        else:
            print(f"  失败: 状态码 {response.status_code}")
            return False
    except Exception as e:
        print(f"  异常: {e}")
        return False

def test_create_mailbox():
    """测试创建邮箱API（新数据模型）"""
    print("测试 POST /api/mailboxes (创建新邮箱)...")
    
    new_mailbox = {
        "id": "test_mailbox_001",
        "name": "测试邮箱",
        "email": "test@example.com",
        "user_email": "user@example.com",  # 新字段：收件邮箱
        "enabled": True,
        "persona_file": "personas/测试人设.md",
        "outlook_config": "config/outlook_test.json",
        "reply_strategy": {  # 新字段：回复策略
            "default_mode": "ai_scheduled",
            "ai_scheduler_config": {
                "min_delay_hours": 1,
                "max_delay_hours": 24
            }
        },
        "description": "测试邮箱配置"
    }
    
    try:
        response = requests.post(f"{BASE_URL}/mailboxes", json=new_mailbox)
        if response.status_code == 200:
            data = response.json()
            print(f"  成功: {data.get('message')}")
            return True
        else:
            print(f"  失败: 状态码 {response.status_code}")
            print(f"  错误: {response.text}")
            return False
    except Exception as e:
        print(f"  异常: {e}")
        return False

def test_get_users():
    """测试获取用户配置API"""
    print("测试 GET /api/users...")
    try:
        response = requests.get(f"{BASE_URL}/users")
        if response.status_code == 200:
            data = response.json()
            print(f"  成功: 返回 {len(data.get('users', []))} 个用户")
            # 检查是否包含reply_strategy字段
            for user in data.get('users', []):
                if 'reply_strategy' in user:
                    print(f"  警告: 用户 {user.get('id')} 仍然包含reply_strategy字段")
            return True
        else:
            print(f"  失败: 状态码 {response.status_code}")
            return False
    except Exception as e:
        print(f"  异常: {e}")
        return False

def test_create_user_without_reply_strategy():
    """测试创建用户API（不包含reply_strategy）"""
    print("测试 POST /api/users (创建新用户，不包含reply_strategy)...")
    
    new_user = {
        "id": "test_user_001",
        "name": "测试用户",
        "email": "testuser@example.com",
        "enabled": True,
        "description": "测试用户配置"
        # 注意：不包含reply_strategy字段
    }
    
    try:
        response = requests.post(f"{BASE_URL}/users", json=new_user)
        if response.status_code == 200:
            data = response.json()
            print(f"  成功: {data.get('message')}")
            return True
        else:
            print(f"  失败: 状态码 {response.status_code}")
            print(f"  错误: {response.text}")
            return False
    except Exception as e:
        print(f"  异常: {e}")
        return False

def test_create_user_with_reply_strategy():
    """测试创建用户API（包含reply_strategy，应该被移除）"""
    print("测试 POST /api/users (创建新用户，包含reply_strategy，应该被移除)...")
    
    new_user = {
        "id": "test_user_002",
        "name": "测试用户2",
        "email": "testuser2@example.com",
        "enabled": True,
        "description": "测试用户配置2",
        "reply_strategy": {  # 这个字段应该被API移除
            "default_mode": "immediate",
            "ai_scheduler_config": {}
        }
    }
    
    try:
        response = requests.post(f"{BASE_URL}/users", json=new_user)
        if response.status_code == 200:
            data = response.json()
            print(f"  成功: {data.get('message')} (reply_strategy应该已被移除)")
            
            # 验证reply_strategy是否被移除
            response = requests.get(f"{BASE_URL}/users")
            if response.status_code == 200:
                users = response.json().get('users', [])
                for user in users:
                    if user.get('id') == 'test_user_002':
                        if 'reply_strategy' in user:
                            print(f"  失败: reply_strategy字段仍然存在")
                            return False
                        else:
                            print(f"  成功: reply_strategy字段已被移除")
                            return True
            return True
        else:
            print(f"  失败: 状态码 {response.status_code}")
            print(f"  错误: {response.text}")
            return False
    except Exception as e:
        print(f"  异常: {e}")
        return False

def test_config_mode():
    """测试配置模式API"""
    print("测试 GET /api/config/mode...")
    try:
        response = requests.get(f"{BASE_URL}/config/mode")
        if response.status_code == 200:
            data = response.json()
            print(f"  成功: 模式={data.get('mode')}")
            print(f"  users_exists={data.get('users_exists')}")
            print(f"  mailboxes_exists={data.get('mailboxes_exists')}")
            print(f"  accounts_exists={data.get('accounts_exists')}")
            return True
        else:
            print(f"  失败: 状态码 {response.status_code}")
            return False
    except Exception as e:
        print(f"  异常: {e}")
        return False

def test_config_validation():
    """测试配置验证API"""
    print("测试 GET /api/config/validate...")
    try:
        response = requests.get(f"{BASE_URL}/config/validate")
        if response.status_code == 200:
            data = response.json()
            print(f"  成功: 状态={data.get('overall_status', 'unknown')}")
            return True
        else:
            print(f"  失败: 状态码 {response.status_code}")
            return False
    except Exception as e:
        print(f"  异常: {e}")
        return False

def cleanup_test_data():
    """清理测试数据"""
    print("清理测试数据...")
    
    # 删除测试邮箱
    try:
        response = requests.delete(f"{BASE_URL}/mailboxes/test_mailbox_001")
        if response.status_code == 200:
            print("  测试邮箱已删除")
    except:
        pass
    
    # 删除测试用户
    try:
        response = requests.delete(f"{BASE_URL}/users/test_user_001")
        if response.status_code == 200:
            print("  测试用户1已删除")
    except:
        pass
    
    try:
        response = requests.delete(f"{BASE_URL}/users/test_user_002")
        if response.status_code == 200:
            print("  测试用户2已删除")
    except:
        pass

def main():
    """主测试函数"""
    print("=" * 60)
    print("后端API调整测试")
    print("=" * 60)
    
    # 检查Web服务是否运行
    print("检查Web服务是否运行...")
    try:
        response = requests.get("http://127.0.0.1:5000/", timeout=2)
        if response.status_code == 200:
            print("Web服务正在运行")
        else:
            print(f"Web服务返回状态码: {response.status_code}")
    except requests.exceptions.ConnectionError:
        print("Web服务未运行，请先启动Web服务")
        print("启动命令: cd c:/Users/14266/Desktop/email_persona_assistant && python src/web/app.py")
        return
    
    print("\n开始API测试...")
    
    tests = [
        test_get_mailboxes,
        test_create_mailbox,
        test_get_users,
        test_create_user_without_reply_strategy,
        test_create_user_with_reply_strategy,
        test_config_mode,
        test_config_validation
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        if test():
            passed += 1
        else:
            failed += 1
        print()
    
    print("=" * 60)
    print(f"测试结果: 通过 {passed}, 失败 {failed}, 总计 {len(tests)}")
    
    # 清理测试数据
    cleanup_test_data()
    
    if failed == 0:
        print("所有测试通过！")
        return 0
    else:
        print(f"{failed} 个测试失败")
        return 1

if __name__ == "__main__":
    sys.exit(main())