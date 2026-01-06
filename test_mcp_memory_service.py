#!/usr/bin/env python3
"""
MCP记忆服务功能测试脚本
测试MCPMemoryService的记忆存储和检索功能
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.services.mcp_memory_service import MCPMemoryService
from datetime import datetime
import json

def test_memory_storage_and_retrieval():
    """测试记忆存储和检索功能"""
    print("=" * 60)
    print("MCP记忆服务功能测试")
    print("=" * 60)
    
    # 测试1：创建带命名空间的服务
    print("\n1. 测试带命名空间的MCP服务...")
    namespace = "yingxing"
    service = MCPMemoryService(namespace=namespace)
    
    if not service.available:
        print(f"  [ERROR] MCP服务不可用，无法继续测试")
        return False
    
    print(f"  [OK] MCP服务连接成功，命名空间: {namespace}")
    
    # 测试2：存储记忆
    print("\n2. 测试记忆存储...")
    test_memory = {
        "type": "test_memory",
        "text": "这是一个测试记忆，用于验证存储功能",
        "email": "test@example.com",
        "metadata": {"test_id": "memory_storage_test_001", "timestamp": datetime.now().isoformat()}
    }
    
    memory_id = service.store_memory(test_memory)
    if memory_id:
        print(f"  [OK] 记忆存储成功，ID: {memory_id}")
    else:
        print(f"  [ERROR] 记忆存储失败")
        return False
    
    # 测试3：检索记忆
    print("\n3. 测试记忆检索...")
    query = {
        "type": "test_memory",
        "email": "test@example.com"
    }
    
    memories = service.retrieve_memories(query, limit=5)
    if memories:
        print(f"  [OK] 记忆检索成功，找到 {len(memories)} 条记忆")
        for i, mem in enumerate(memories[:2]):  # 只显示前2条
            print(f"    记忆 {i+1}: {mem.get('text', 'N/A')}")
    else:
        print(f"  [ERROR] 记忆检索失败，未找到记忆")
        return False
    
    # 测试4：文本搜索
    print("\n4. 测试文本搜索...")
    search_results = service.search_memories_by_text("测试记忆", memory_type="test_memory", limit=3)
    if search_results:
        print(f"  [OK] 文本搜索成功，找到 {len(search_results)} 条相关记忆")
    else:
        print(f"  [WARNING] 文本搜索未找到相关记忆")
    
    # 测试5：对话历史存储和检索
    print("\n5. 测试对话历史功能...")
    conversation_id = service.store_conversation(
        email="user@example.com",
        conversation_type="test_conversation",
        content="用户说：你好，这是一个测试对话",
        ai_response="AI回复：你好！这是一个测试回复"
    )
    
    if conversation_id:
        print(f"  [OK] 对话存储成功，ID: {conversation_id}")
        
        # 获取对话历史
        history = service.get_conversation_history("user@example.com", limit=5)
        if history:
            print(f"  [OK] 对话历史检索成功，找到 {len(history)} 条记录")
        else:
            print(f"  [WARNING] 对话历史检索未找到记录")
    else:
        print(f"  [ERROR] 对话存储失败")
    
    # 测试6：用户画像功能
    print("\n6. 测试用户画像功能...")
    profile_data = {
        "name": "测试用户",
        "preferences": {"language": "zh-CN", "timezone": "Asia/Shanghai"},
        "interests": ["技术", "AI", "自动化"]
    }
    
    profile_success = service.update_user_profile("profile_user@example.com", profile_data)
    if profile_success:
        print(f"  [OK] 用户画像更新成功")
        
        # 获取用户画像
        retrieved_profile = service.get_user_profile("profile_user@example.com")
        if retrieved_profile:
            print(f"  [OK] 用户画像检索成功: {json.dumps(retrieved_profile, indent=2, ensure_ascii=False)}")
        else:
            print(f"  [WARNING] 用户画像检索失败")
    else:
        print(f"  [ERROR] 用户画像更新失败")
    
    # 测试7：统计信息
    print("\n7. 测试统计信息...")
    stats = service.get_statistics()
    if stats.get("available", False):
        print(f"  [OK] 统计信息获取成功")
        print(f"     可用: {stats.get('available')}")
        if "memory_count" in stats:
            print(f"     记忆数量: {stats.get('memory_count')}")
    else:
        print(f"  [WARNING] 统计信息不可用: {stats.get('error', '未知错误')}")
    
    print("\n" + "=" * 60)
    print("所有功能测试完成!")
    print("=" * 60)
    return True

def test_namespace_isolation():
    """测试命名空间隔离功能"""
    print("\n" + "=" * 60)
    print("命名空间隔离测试")
    print("=" * 60)
    
    # 创建两个不同命名空间的服务
    service_a = MCPMemoryService(namespace="namespace_a")
    service_b = MCPMemoryService(namespace="namespace_b")
    
    if not service_a.available or not service_b.available:
        print("  [ERROR] MCP服务不可用，无法进行命名空间隔离测试")
        return False
    
    # 在命名空间A存储记忆
    memory_a = {
        "type": "namespace_test",
        "text": "这是命名空间A的私有记忆",
        "email": "user@example.com",
        "metadata": {"namespace": "A"}
    }
    
    memory_id_a = service_a.store_memory(memory_a)
    if not memory_id_a:
        print("  [ERROR] 命名空间A记忆存储失败")
        return False
    
    # 在命名空间B存储记忆
    memory_b = {
        "type": "namespace_test",
        "text": "这是命名空间B的私有记忆",
        "email": "user@example.com",
        "metadata": {"namespace": "B"}
    }
    
    memory_id_b = service_b.store_memory(memory_b)
    if not memory_id_b:
        print("  [ERROR] 命名空间B记忆存储失败")
        return False
    
    # 在命名空间A中查询，应该只看到A的记忆
    query = {"type": "namespace_test", "email": "user@example.com"}
    memories_a = service_a.retrieve_memories(query, limit=10)
    memories_b = service_b.retrieve_memories(query, limit=10)
    
    print(f"  命名空间A找到 {len(memories_a)} 条记忆")
    print(f"  命名空间B找到 {len(memories_b)} 条记忆")
    
    # 检查隔离性
    a_has_b_memory = any("命名空间B" in str(mem.get("text", "")) for mem in memories_a)
    b_has_a_memory = any("命名空间A" in str(mem.get("text", "")) for mem in memories_b)
    
    if not a_has_b_memory and not b_has_a_memory:
        print("  [OK] 命名空间隔离测试通过：不同命名空间的记忆完全隔离")
        return True
    else:
        print("  [ERROR] 命名空间隔离测试失败：命名空间未完全隔离")
        print(f"    A包含B的记忆: {a_has_b_memory}")
        print(f"    B包含A的记忆: {b_has_a_memory}")
        return False

def test_fallback_mechanism():
    """测试降级机制"""
    print("\n" + "=" * 60)
    print("降级机制测试")
    print("=" * 60)
    
    # 创建一个连接到无效服务器的服务
    invalid_service = MCPMemoryService(server_url="http://localhost:9999", namespace="test_fallback")
    
    print(f"  连接到无效服务器: http://localhost:9999")
    print(f"  服务可用性: {invalid_service.available}")
    
    if not invalid_service.available:
        print("  [OK] 降级机制测试通过：当MCP服务器不可用时，服务正确标记为不可用")
        
        # 测试存储操作（应该返回None）
        test_memory = {"type": "fallback_test", "text": "测试降级机制"}
        memory_id = invalid_service.store_memory(test_memory)
        if memory_id is None:
            print("  [OK] 存储操作正确降级：返回None")
        else:
            print(f"  [WARNING] 存储操作未正确降级：返回了 {memory_id}")
        
        # 测试检索操作（应该返回空列表）
        memories = invalid_service.retrieve_memories({"type": "fallback_test"}, limit=5)
        if memories == []:
            print("  [OK] 检索操作正确降级：返回空列表")
        else:
            print(f"  [WARNING] 检索操作未正确降级：返回了 {len(memories)} 条记录")
        
        return True
    else:
        print("  [ERROR] 降级机制测试失败：连接到无效服务器时服务仍显示为可用")
        return False

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description='MCP记忆服务功能测试')
    parser.add_argument('--test-all', action='store_true', help='运行所有测试')
    parser.add_argument('--test-storage', action='store_true', help='只测试存储和检索')
    parser.add_argument('--test-namespace', action='store_true', help='只测试命名空间隔离')
    parser.add_argument('--test-fallback', action='store_true', help='只测试降级机制')
    args = parser.parse_args()
    
    # 如果没有指定测试，默认运行所有测试
    if not (args.test_storage or args.test_namespace or args.test_fallback):
        args.test_all = True
    
    results = []
    
    if args.test_all or args.test_storage:
        print("\n>>> 运行记忆存储和检索测试 <<<")
        results.append(("存储和检索", test_memory_storage_and_retrieval()))
    
    if args.test_all or args.test_namespace:
        print("\n>>> 运行命名空间隔离测试 <<<")
        results.append(("命名空间隔离", test_namespace_isolation()))
    
    if args.test_all or args.test_fallback:
        print("\n>>> 运行降级机制测试 <<<")
        results.append(("降级机制", test_fallback_mechanism()))
    
    # 汇总结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    
    all_passed = True
    for test_name, passed in results:
        status = "通过" if passed else "失败"
        print(f"  {test_name}: {status}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("[SUCCESS] 所有测试通过！MCP记忆服务功能正常")
    else:
        print("[ERROR] 部分测试失败，请检查MCP服务配置")
        sys.exit(1)