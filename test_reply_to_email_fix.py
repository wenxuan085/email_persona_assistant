#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试reply_to_email修复
验证系统是否使用reply_to_email而不是send_email
"""

import sys
import os
import logging
from unittest.mock import Mock, patch, MagicMock

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 配置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_email_handler_reply_to_email():
    """测试EmailHandler是否使用reply_to_email"""
    print("=== 测试reply_to_email修复 ===")
    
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
    
    # 测试1: 队列邮件有email_id时使用reply_to_email
    print("\n测试1: 队列邮件有email_id时使用reply_to_email")
    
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
    
    # 模拟update_status
    mock_queue_manager.update_status = Mock()
    
    # 处理队列
    processed_count = handler.process_queue(limit=1)
    
    print(f"处理邮件数量: {processed_count}")
    
    # 验证是否调用了reply_to_email
    if mock_outlook.reply_to_email.called:
        print("✓ 成功调用了reply_to_email方法")
        call_args = mock_outlook.reply_to_email.call_args
        print(f"  参数: original_email_id={call_args[0][0]}, reply_content长度={len(call_args[0][1])}")
    else:
        print("✗ 未调用reply_to_email方法")
        
    # 验证是否未调用send_email
    if mock_outlook.send_email.called:
        print("✗ 不应该调用send_email方法，但实际调用了")
    else:
        print("✓ 未调用send_email方法（正确）")
    
    # 重置模拟
    mock_outlook.reset_mock()
    
    # 测试2: 队列邮件没有email_id时使用send_email
    print("\n测试2: 队列邮件没有email_id时使用send_email")
    
    # 模拟队列邮件（没有email_id）
    queue_email_no_id = {
        "id": 2,
        "email_id": "",  # 空email_id
        "sender_email": "test2@example.com",
        "subject": "测试主题2",
        "body": "测试邮件正文2",
        "received_time": "2026-01-01T11:00:00Z",
        "status": "pending"
    }
    
    # 模拟get_due_emails返回邮件
    mock_queue_manager.get_due_emails.return_value = [queue_email_no_id]
    
    # 处理队列
    processed_count = handler.process_queue(limit=1)
    
    print(f"处理邮件数量: {processed_count}")
    
    # 验证是否调用了send_email
    if mock_outlook.send_email.called:
        print("✓ 成功调用了send_email方法（因为没有email_id）")
        call_args = mock_outlook.send_email.call_args
        print(f"  参数: recipient_email={call_args[0][0]}, subject={call_args[0][1]}")
    else:
        print("✗ 未调用send_email方法")
        
    # 验证是否未调用reply_to_email
    if mock_outlook.reply_to_email.called:
        print("✗ 不应该调用reply_to_email方法，但实际调用了")
    else:
        print("✓ 未调用reply_to_email方法（正确）")
    
    # 测试3: 检查日志输出
    print("\n测试3: 检查日志输出")
    
    # 重置模拟
    mock_outlook.reset_mock()
    
    # 模拟队列邮件有email_id
    mock_queue_manager.get_due_emails.return_value = [queue_email]
    
    # 捕获日志
    import io
    from contextlib import redirect_stdout
    
    f = io.StringIO()
    with redirect_stdout(f):
        processed_count = handler.process_queue(limit=1)
    
    output = f.getvalue()
    
    # 检查日志中是否包含"使用reply_to_email回复原邮件"
    if "使用reply_to_email回复原邮件" in output:
        print("✓ 日志中包含'使用reply_to_email回复原邮件'")
    else:
        print("✗ 日志中未找到'使用reply_to_email回复原邮件'")
        print(f"  实际输出: {output[:200]}...")
    
    # 测试4: 检查email_id为"unknown"时使用send_email
    print("\n测试4: 检查email_id为'unknown'时使用send_email")
    
    # 重置模拟
    mock_outlook.reset_mock()
    
    # 模拟队列邮件email_id为"unknown"
    queue_email_unknown = {
        "id": 3,
        "email_id": "unknown",  # "unknown" email_id
        "sender_email": "test3@example.com",
        "subject": "测试主题3",
        "body": "测试邮件正文3",
        "received_time": "2026-01-01T12:00:00Z",
        "status": "pending"
    }
    
    # 模拟get_due_emails返回邮件
    mock_queue_manager.get_due_emails.return_value = [queue_email_unknown]
    
    # 处理队列
    processed_count = handler.process_queue(limit=1)
    
    print(f"处理邮件数量: {processed_count}")
    
    # 验证是否调用了send_email
    if mock_outlook.send_email.called:
        print("✓ 成功调用了send_email方法（因为email_id为'unknown'）")
    else:
        print("✗ 未调用send_email方法")
        
    # 验证是否未调用reply_to_email
    if mock_outlook.reply_to_email.called:
        print("✗ 不应该调用reply_to_email方法，但实际调用了")
    else:
        print("✓ 未调用reply_to_email方法（正确）")
    
    print("\n=== 测试完成 ===")
    
    # 总结
    print("\n总结:")
    print("1. 当队列邮件有有效的email_id时，系统应该使用reply_to_email")
    print("2. 当队列邮件没有email_id或email_id为'unknown'时，系统应该使用send_email")
    print("3. 修复应该减少重复回复问题，因为reply_to_email会在原邮件线程中回复")

if __name__ == "__main__":
    try:
        test_email_handler_reply_to_email()
    except Exception as e:
        print(f"测试失败: {e}")
        import traceback
        traceback.print_exc()