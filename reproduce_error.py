#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
重现构建提示词错误
"""

import sys
import os
import logging

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

# 配置日志
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建模拟类
class MockPersona:
    def __init__(self):
        self.persona = {"name": "测试助手"}
    
    def get_prompt_template(self, template_type):
        return "基础提示词"
    
    def get_persona_summary(self):
        return {"name": "测试助手"}

class MockMemory:
    def get_conversation_context(self, email):
        return {}
    
    def record_conversation(self, **kwargs):
        pass
    
    def get_user_preferences(self, email):
        return {}

class MockDeepSeek:
    def generate_response(self, prompt):
        return "测试回复内容"

class MockOutlook:
    def send_email(self, to, subject, body):
        return True

# 导入模块
try:
    from src.core.email_handler import EmailHandler
    from src.core.prompt_builder import PromptBuilder
    print("模块导入成功")
except ImportError as e:
    print(f"无法导入模块: {e}")
    sys.exit(1)

def test_prompt_builder_with_none():
    """测试PromptBuilder处理None"""
    print("\n=== 测试PromptBuilder处理None ===")
    
    # 创建PromptBuilder实例
    persona = MockPersona()
    memory = MockMemory()
    builder = PromptBuilder(persona, memory)
    
    # 测试1: email_data为None
    print("1. 测试email_data为None...")
    try:
        prompt = builder.build_prompt(
            context_type="reply",
            email_data=None,
            trigger_info={"trigger_type": "reply"}
        )
        print(f"   成功构建提示词，长度: {len(prompt)}")
    except Exception as e:
        print(f"   错误: {e}")
        import traceback
        traceback.print_exc()
    
    # 测试2: email_data缺少sender字段
    print("\n2. 测试email_data缺少sender字段...")
    try:
        email_data = {
            "subject": "测试主题",
            "body": "测试正文"
            # 故意不包含"sender"字段
        }
        prompt = builder.build_prompt(
            context_type="reply",
            email_data=email_data,
            trigger_info={"trigger_type": "reply"}
        )
        print(f"   成功构建提示词，长度: {len(prompt)}")
    except Exception as e:
        print(f"   错误: {e}")
        import traceback
        traceback.print_exc()
    
    # 测试3: email_data中sender为None
    print("\n3. 测试email_data中sender为None...")
    try:
        email_data = {
            "sender": None,
            "subject": "测试主题",
            "body": "测试正文"
        }
        prompt = builder.build_prompt(
            context_type="reply",
            email_data=email_data,
            trigger_info={"trigger_type": "reply"}
        )
        print(f"   成功构建提示词，长度: {len(prompt)}")
    except Exception as e:
        print(f"   错误: {e}")
        import traceback
        traceback.print_exc()
    
    # 测试4: email_data中body为None
    print("\n4. 测试email_data中body为None...")
    try:
        email_data = {
            "sender": {"emailAddress": {"address": "test@example.com"}},
            "subject": "测试主题",
            "body": None
        }
        prompt = builder.build_prompt(
            context_type="reply",
            email_data=email_data,
            trigger_info={"trigger_type": "reply"}
        )
        print(f"   成功构建提示词，长度: {len(prompt)}")
    except Exception as e:
        print(f"   错误: {e}")
        import traceback
        traceback.print_exc()

def test_email_handler_scenario():
    """测试EmailHandler实际场景"""
    print("\n=== 测试EmailHandler实际场景 ===")
    
    # 创建EmailHandler实例
    handler = EmailHandler(
        config_dir="config",
        persona_engine=MockPersona(),
        memory_manager=MockMemory(),
        outlook_service=MockOutlook(),
        deepseek_service=MockDeepSeek(),
        enable_queue=False,
        enable_delayed_reply=False
    )
    
    # 测试场景1: 正常的email_data
    print("1. 测试正常email_data...")
    try:
        email_data = {
            "sender": {
                "emailAddress": {
                    "address": "wenxuan.mu@dukekunshan.edu.cn",
                    "name": "测试用户"
                }
            },
            "subject": "测试邮件",
            "body": {
                "content": "这是一封测试邮件"
            },
            "receivedDateTime": "2025-12-31T10:00:00Z"
        }
        
        reply = handler._reply_immediately(
            email_data,
            "wenxuan.mu@dukekunshan.edu.cn",
            "测试邮件",
            "这是一封测试邮件",
            "2025-12-31T10:00:00Z"
        )
        print(f"   成功生成回复，长度: {len(reply)}")
    except Exception as e:
        print(f"   错误: {e}")
        import traceback
        traceback.print_exc()
    
    # 测试场景2: 模拟原始错误场景
    print("\n2. 模拟原始错误场景...")
    try:
        # 创建一个可能触发错误的email_data结构
        email_data = {
            "sender": {},  # 空字典
            "subject": "测试邮件",
            "body": None,
            "receivedDateTime": "2025-12-31T10:00:00Z"
        }
        
        reply = handler._reply_immediately(
            email_data,
            "wenxuan.mu@dukekunshan.edu.cn",
            "测试邮件",
            "",
            "2025-12-31T10:00:00Z"
        )
        print(f"   成功生成回复，长度: {len(reply)}")
    except Exception as e:
        print(f"   错误: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print("开始重现构建提示词错误...")
    print("=" * 60)
    
    test_prompt_builder_with_none()
    test_email_handler_scenario()
    
    print("\n" + "=" * 60)
    print("测试完成！")