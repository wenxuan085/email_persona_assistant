#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试邮件状态更新修复
验证邮件发送成功后状态是否正确更新为"sent"，避免重复回复问题
"""

import sys
import os
import logging
from unittest.mock import Mock, patch, MagicMock
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_status_update_after_send():
    """测试邮件发送成功后状态更新"""
    print("=== 测试邮件状态更新修复 ===")
    
    # 模拟依赖
    mock_persona = Mock()
    mock_memory = Mock()
    mock_outlook = Mock()
    mock_deepseek = Mock()
    
    # 配置模拟对象
    mock_persona.get_prompt_template.return_value = "测试提示词"
    mock_deepseek.generate_response.return_value = "测试回复内容"
    mock_outlook.send_email.return_value = True
    mock_outlook.reply_to_email.return_value = True
    mock_outlook.is_simulation_mode = False
    
    # 导入EmailHandler
    from src.core.email_handler import EmailHandler
    
    # 创建EmailHandler实例
    handler = EmailHandler(
        config_dir="./config",
        persona_engine=mock_persona,
        memory_manager=mock_memory,
        outlook_service=mock_outlook,
        deepseek_service=mock_deepseek,
        enable_queue=True,
        enable_delayed_reply=False
    )
    
    # 模拟队列管理器
    mock_queue_manager = Mock()
    handler.queue_manager = mock_queue_manager
    handler.reply_scheduler = Mock()
    handler.interruption_handler = Mock()
    
    # 测试1: 邮件发送成功后状态更新为"sent"
    print("\n测试1: 邮件发送成功后状态更新为'sent'")
    
    # 模拟队列邮件
    queue_email = {
        "id": 1,
        "email_id": "test-email-id-123",
        "sender_email": "test@example.com",
        "subject": "测试主题",
        "body": "测试邮件正文",
        "received_time": "2026-01-01T10:00:00Z",
        "status": "pending"
    }
    
    # 模拟get_due_emails返回邮件
    mock_queue_manager.get_due_emails.return_value = [queue_email]
    
    # 模拟update_status - 用于跟踪状态更新
    status_updates = []
    def track_status_update(queue_id, status, **kwargs):
        status_updates.append({
            "queue_id": queue_id,
            "status": status,
            "kwargs": kwargs
        })
        print(f"状态更新跟踪: queue_id={queue_id}, status={status}")
    
    mock_queue_manager.update_status = Mock(side_effect=track_status_update)
    
    # 处理队列
    processed_count = handler.process_queue(limit=1)
    
    print(f"处理邮件数量: {processed_count}")
    
    # 验证状态更新序列
    print(f"状态更新次数: {len(status_updates)}")
    
    expected_status_sequence = ["processing", "sent"]
    actual_status_sequence = [update["status"] for update in status_updates]
    
    print(f"期望状态序列: {expected_status_sequence}")
    print(f"实际状态序列: {actual_status_sequence}")
    
    if actual_status_sequence == expected_status_sequence:
        print("✓ 状态更新序列正确")
    else:
        print("✗ 状态更新序列不正确")
        
    # 验证最终状态为"sent"
    if status_updates and status_updates[-1]["status"] == "sent":
        print("✓ 最终状态为'sent'")
        # 验证是否包含reply_content和actual_reply_time
        last_update = status_updates[-1]
        if "reply_content" in last_update["kwargs"]:
            print("✓ 状态更新包含reply_content")
        else:
            print("✗ 状态更新未包含reply_content")
            
        if "actual_reply_time" in last_update["kwargs"]:
            print("✓ 状态更新包含actual_reply_time")
        else:
            print("✗ 状态更新未包含actual_reply_time")
    else:
        print("✗ 最终状态不是'sent'")
    
    # 测试2: 状态更新失败时的处理
    print("\n测试2: 状态更新失败时的处理")
    
    # 重置模拟
    mock_outlook.reset_mock()
    status_updates.clear()
    
    # 模拟update_status第一次调用失败，第二次调用成功
    call_count = 0
    def failing_status_update(queue_id, status, **kwargs):
        nonlocal call_count
        call_count += 1
        if call_count == 1:  # 第一次调用失败
            raise Exception("模拟数据库连接失败")
        # 第二次调用成功
        status_updates.append({
            "queue_id": queue_id,
            "status": status,
            "kwargs": kwargs
        })
        print(f"状态更新成功: queue_id={queue_id}, status={status}")
    
    mock_queue_manager.update_status = Mock(side_effect=failing_status_update)
    
    # 模拟队列邮件
    mock_queue_manager.get_due_emails.return_value = [queue_email]
    
    # 处理队列
    processed_count = handler.process_queue(limit=1)
    
    print(f"处理邮件数量: {processed_count}")
    print(f"状态更新调用次数: {call_count}")
    
    # 验证即使状态更新失败，邮件也被计入处理计数
    if processed_count > 0:
        print("✓ 即使状态更新失败，邮件也被计入处理计数（避免重复处理）")
    else:
        print("✗ 状态更新失败导致邮件未被计入处理计数")
    
    # 测试3: 发送失败时的状态处理
    print("\n测试3: 发送失败时的状态处理")
    
    # 重置模拟
    mock_outlook.reset_mock()
    status_updates.clear()
    call_count = 0
    
    # 模拟发送失败
    mock_outlook.reply_to_email.return_value = False
    
    def track_all_status_updates(queue_id, status, **kwargs):
        status_updates.append({
            "queue_id": queue_id,
            "status": status,
            "kwargs": kwargs
        })
        print(f"状态更新: queue_id={queue_id}, status={status}")
    
    mock_queue_manager.update_status = Mock(side_effect=track_all_status_updates)
    
    # 处理队列
    processed_count = handler.process_queue(limit=1)
    
    print(f"处理邮件数量: {processed_count}")
    
    # 验证发送失败时状态不是"sent"
    sent_updates = [update for update in status_updates if update["status"] == "sent"]
    if not sent_updates:
        print("✓ 发送失败时状态未更新为'sent'")
    else:
        print("✗ 发送失败时状态错误地更新为'sent'")
    
    # 验证是否调用了退避策略（通过_handle_send_failure）
    # 注意：由于我们模拟了queue_manager，_handle_send_failure可能会被调用
    # 我们可以检查状态更新中是否有"pending"（退避策略会重置为pending）
    pending_updates = [update for update in status_updates if update["status"] == "pending"]
    if pending_updates:
        print("✓ 发送失败后应用了退避策略（状态重置为pending）")
    else:
        print("⚠️ 未检测到退避策略应用")
    
    # 测试4: 检查日志输出
    print("\n测试4: 检查状态更新日志输出")
    
    # 重置模拟
    mock_outlook.reset_mock()
    mock_outlook.reply_to_email.return_value = True
    
    # 捕获日志
    import io
    from contextlib import redirect_stdout, redirect_stderr
    
    f = io.StringIO()
    with redirect_stdout(f), redirect_stderr(f):
        # 使用简单的update_status模拟
        def simple_update_status(queue_id, status, **kwargs):
            print(f"[LOG] 状态更新: {queue_id} -> {status}")
        
        mock_queue_manager.update_status = Mock(side_effect=simple_update_status)
        mock_queue_manager.get_due_emails.return_value = [queue_email]
        
        processed_count = handler.process_queue(limit=1)
    
    output = f.getvalue()
    
    # 检查日志中是否包含状态更新信息
    log_checks = [
        "状态更新: pending -> processing",
        "状态已更新为'sent'",
        "状态更新失败",
        "状态重试更新成功"
    ]
    
    print("日志检查:")
    for check in log_checks:
        if check in output:
            print(f"  ✓ 找到: {check}")
        else:
            print(f"  ✗ 未找到: {check}")
    
    print("\n=== 测试完成 ===")
    
    # 总结
    print("\n总结:")
    print("1. 邮件发送成功后，状态应该正确更新为'sent'")
    print("2. 状态更新失败时，系统应该重试并记录错误")
    print("3. 即使状态更新失败，邮件也应该被标记为已处理，避免重复回复")
    print("4. 发送失败时，应该应用退避策略，而不是标记为'sent'")
    print("5. 增强的日志记录应该帮助跟踪状态变化")

if __name__ == "__main__":
    try:
        test_status_update_after_send()
    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()