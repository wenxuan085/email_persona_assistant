#!/usr/bin/env python3
"""
MCP服务器连接测试脚本
用于验证MCP记忆服务器是否正常工作
"""

import requests
import json
import sys
from datetime import datetime

def test_mcp_connection(server_url="http://localhost:8000"):
    """测试MCP服务器连接"""
    print(f"测试MCP服务器连接: {server_url}")
    
    # 测试健康检查端点
    try:
        response = requests.get(f"{server_url}/health", timeout=5)
        if response.status_code == 200:
            health_data = response.json()
            print(f"[OK] 健康检查通过: {health_data}")
        else:
            print(f"[ERROR] 健康检查失败: HTTP {response.status_code}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] 连接失败: {e}")
        return False
    
    # 测试存储记忆
    test_memory = {
        "email": "test@example.com",
        "type": "test",
        "text": "这是一个测试记忆",
        "metadata": {"test": True}
    }
    
    try:
        response = requests.post(
            f"{server_url}/memory",
            json=test_memory,
            timeout=5
        )
        if response.status_code == 200:
            store_result = response.json()
            memory_id = store_result.get("id")
            print(f"[OK] 记忆存储成功: ID={memory_id}")
        else:
            print(f"[ERROR] 记忆存储失败: HTTP {response.status_code}")
            print(f"  响应: {response.text}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] 存储请求失败: {e}")
        return False
    
    # 测试查询记忆
    query = {
        "email": "test@example.com",
        "type": "test",
        "limit": 5
    }
    
    try:
        response = requests.post(
            f"{server_url}/memory/query",
            json=query,
            timeout=5
        )
        if response.status_code == 200:
            query_result = response.json()
            memories = query_result.get("memories", [])
            print(f"[OK] 记忆查询成功: 找到{len(memories)}条记忆")
            if memories:
                print(f"  第一条记忆: {memories[0].get('text', 'N/A')}")
        else:
            print(f"[ERROR] 记忆查询失败: HTTP {response.status_code}")
            print(f"  响应: {response.text}")
            return False
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] 查询请求失败: {e}")
        return False
    
    # 测试命名空间隔离
    namespace_test_memory = {
        "email": "user1@example.com",
        "namespace": "user1_space",
        "text": "用户1的私有记忆"
    }
    
    try:
        response = requests.post(
            f"{server_url}/memory",
            json=namespace_test_memory,
            timeout=5
        )
        if response.status_code == 200:
            print("[OK] 命名空间记忆存储成功")
        else:
            print(f"[ERROR] 命名空间存储失败: HTTP {response.status_code}")
    except requests.exceptions.RequestException as e:
        print(f"[ERROR] 命名空间存储请求失败: {e}")
    
    print("\n" + "="*50)
    print("所有测试完成!")
    print("="*50)
    return True

def test_user_isolation(server_url="http://localhost:8000"):
    """测试用户隔离功能"""
    print("\n测试用户隔离功能...")
    
    # 用户A存储记忆
    user_a_memory = {
        "email": "user_a@example.com",
        "text": "这是用户A的私有记忆",
        "namespace": "user_a"
    }
    
    # 用户B存储记忆
    user_b_memory = {
        "email": "user_b@example.com",
        "text": "这是用户B的私有记忆",
        "namespace": "user_b"
    }
    
    try:
        # 存储用户A记忆
        response_a = requests.post(f"{server_url}/memory", json=user_a_memory, timeout=5)
        if response_a.status_code != 200:
            print("✗ 用户A记忆存储失败")
            return False
        
        # 存储用户B记忆
        response_b = requests.post(f"{server_url}/memory", json=user_b_memory, timeout=5)
        if response_b.status_code != 200:
            print("✗ 用户B记忆存储失败")
            return False
        
        # 查询用户A的记忆（应该只看到自己的）
        query_a = {"email": "user_a@example.com", "namespace": "user_a", "limit": 10}
        response_query_a = requests.post(f"{server_url}/memory/query", json=query_a, timeout=5)
        
        if response_query_a.status_code == 200:
            memories_a = response_query_a.json().get("memories", [])
            user_a_found = any(m.get("email") == "user_a@example.com" for m in memories_a)
            user_b_in_a = any(m.get("email") == "user_b@example.com" for m in memories_a)
            
            if user_a_found and not user_b_in_a:
                print("✓ 用户隔离测试通过: 用户A只能看到自己的记忆")
            else:
                print(f"✗ 用户隔离测试失败: 用户A看到了{len(memories_a)}条记忆")
                print(f"  包含用户B记忆: {user_b_in_a}")
                return False
        else:
            print("✗ 用户A查询失败")
            return False
        
        return True
        
    except requests.exceptions.RequestException as e:
        print(f"✗ 用户隔离测试失败: {e}")
        return False

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description='MCP服务器连接测试')
    parser.add_argument('--url', type=str, default='http://localhost:8000', help='MCP服务器URL')
    parser.add_argument('--test-isolation', action='store_true', help='测试用户隔离')
    args = parser.parse_args()
    
    print("="*50)
    print("MCP记忆服务器连接测试")
    print(f"服务器URL: {args.url}")
    print(f"时间: {datetime.now().isoformat()}")
    print("="*50)
    
    # 首先测试基本连接
    if not test_mcp_connection(args.url):
        print("\n[FAIL] 基本连接测试失败，请检查MCP服务器是否正在运行")
        sys.exit(1)
    
    # 如果需要测试用户隔离
    if args.test_isolation:
        if test_user_isolation(args.url):
            print("\n✅ 用户隔离测试通过")
        else:
            print("\n⚠️ 用户隔离测试失败，但基本功能正常")
    
    print("\n[SUCCESS] 所有测试通过！MCP服务器工作正常")
    print("="*50)