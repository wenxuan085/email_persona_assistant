#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试reply_to_email修复 - 简化版
验证系统是否使用reply_to_email而不是send_email
"""

import sys
import os
import logging

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 配置日志
logging.basicConfig(level=logging.WARNING, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_email_handler_reply_to_email():
    """测试EmailHandler是否使用reply_to_email"""
    print("=== Testing reply_to_email fix ===")
    
    # 模拟依赖
    from unittest.mock import Mock, patch
    
    # 模拟对象
    mock_persona = Mock()
    mock_memory = Mock()
    mock_outlook = Mock()
    mock_deepseek = Mock()
    
    # 配置模拟对象
    mock_persona.get_prompt_template.return_value = "Test prompt"
    mock_deepseek.generate_response.return_value = "Test reply content"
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
    
    # 测试1: 队列邮件有email_id时使用reply_to_email
    print("\nTest 1: Queue email with email_id should use reply_to_email")
    
    # 模拟队列邮件
    queue_email = {
        "id": 1,
        "email_id": "test-email-id-123",
        "sender_email": "test@example.com",
        "subject": "Test subject",
        "body": "Test email body",
        "received_time": "2026-01-01T10:00:00Z",
        "status": "pending"
    }
    
    # 模拟get_due_emails返回邮件
    mock_queue_manager.get_due_emails.return_value = [queue_email]
    
    # 模拟update_status
    mock_queue_manager.update_status = Mock()
    
    # 处理队列
    processed_count = handler.process_queue(limit=1)
    
    print(f"Processed emails: {processed_count}")
    
    # 验证是否调用了reply_to_email
    if mock_outlook.reply_to_email.called:
        print("PASS: Called reply_to_email method")
        call_args = mock_outlook.reply_to_email.call_args
        print(f"  Args: original_email_id={call_args[0][0]}, reply_content length={len(call_args[0][1])}")
    else:
        print("FAIL: Did not call reply_to_email method")
        
    # 验证是否未调用send_email
    if mock_outlook.send_email.called:
        print("FAIL: Should not call send_email method, but it was called")
    else:
        print("PASS: Did not call send_email method (correct)")
    
    # 重置模拟
    mock_outlook.reset_mock()
    
    # 测试2: 队列邮件没有email_id时使用send_email
    print("\nTest 2: Queue email without email_id should use send_email")
    
    # 模拟队列邮件（没有email_id）
    queue_email_no_id = {
        "id": 2,
        "email_id": "",  # 空email_id
        "sender_email": "test2@example.com",
        "subject": "Test subject 2",
        "body": "Test email body 2",
        "received_time": "2026-01-01T11:00:00Z",
        "status": "pending"
    }
    
    # 模拟get_due_emails返回邮件
    mock_queue_manager.get_due_emails.return_value = [queue_email_no_id]
    
    # 处理队列
    processed_count = handler.process_queue(limit=1)
    
    print(f"Processed emails: {processed_count}")
    
    # 验证是否调用了send_email
    if mock_outlook.send_email.called:
        print("PASS: Called send_email method (no email_id)")
        call_args = mock_outlook.send_email.call_args
        print(f"  Args: recipient_email={call_args[0][0]}, subject={call_args[0][1]}")
    else:
        print("FAIL: Did not call send_email method")
        
    # 验证是否未调用reply_to_email
    if mock_outlook.reply_to_email.called:
        print("FAIL: Should not call reply_to_email method, but it was called")
    else:
        print("PASS: Did not call reply_to_email method (correct)")
    
    # 测试3: 检查email_id为"unknown"时使用send_email
    print("\nTest 3: Queue email with email_id='unknown' should use send_email")
    
    # 重置模拟
    mock_outlook.reset_mock()
    
    # 模拟队列邮件email_id为"unknown"
    queue_email_unknown = {
        "id": 3,
        "email_id": "unknown",  # "unknown" email_id
        "sender_email": "test3@example.com",
        "subject": "Test subject 3",
        "body": "Test email body 3",
        "received_time": "2026-01-01T12:00:00Z",
        "status": "pending"
    }
    
    # 模拟get_due_emails返回邮件
    mock_queue_manager.get_due_emails.return_value = [queue_email_unknown]
    
    # 处理队列
    processed_count = handler.process_queue(limit=1)
    
    print(f"Processed emails: {processed_count}")
    
    # 验证是否调用了send_email
    if mock_outlook.send_email.called:
        print("PASS: Called send_email method (email_id='unknown')")
    else:
        print("FAIL: Did not call send_email method")
        
    # 验证是否未调用reply_to_email
    if mock_outlook.reply_to_email.called:
        print("FAIL: Should not call reply_to_email method, but it was called")
    else:
        print("PASS: Did not call reply_to_email method (correct)")
    
    print("\n=== Test Summary ===")
    print("1. When queue email has valid email_id: system should use reply_to_email")
    print("2. When queue email has no email_id or email_id='unknown': system should use send_email")
    print("3. This fix should reduce duplicate reply issues because reply_to_email replies in the original email thread")

if __name__ == "__main__":
    try:
        test_email_handler_reply_to_email()
    except Exception as e:
        print(f"Test failed: {e}")
        import traceback
        traceback.print_exc()