#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
真实人设修复测试：使用实际的应星.md文件验证修复效果
"""

import sys
import os
sys.path.insert(0, os.getcwd())

def test_real_persona_fix():
    """使用真实应星.md文件测试修复效果"""
    print("=== 真实人设修复测试 ===")
    
    # 检查应星.md文件是否存在
    persona_path = "config/personas/应星.md"
    if not os.path.exists(persona_path):
        print(f"错误：人设文件不存在: {persona_path}")
        return False
    
    print(f"1. 加载人设文件: {persona_path}")
    
    try:
        from src.core.persona_engine import PersonaEngine
        from src.core.prompt_builder import PromptBuilder
        
        # 创建真实的PersonaEngine
        persona_engine = PersonaEngine(persona_path)
        print(f"   人设名称: {persona_engine.persona.get('name', '未知')}")
        
        # 创建一个模拟的MemoryManager
        class MockMemoryManager:
            def get_conversation_context(self, email):
                return {'recent_conversations': [], 'preferences': {}}
        
        memory = MockMemoryManager()
        builder = PromptBuilder(persona_engine, memory)
        
        print("\n2. 测试不同上下文类型的提示词构建:")
        
        test_cases = [
            ("reply", "回复邮件"),
            ("proactive", "主动发送"),
            ("festival", "节日问候"),
            ("special_date", "特殊日期"),
        ]
        
        for context_type, description in test_cases:
            print(f"\n   {description} ({context_type}):")
            
            # 构建完整的提示词
            prompt = builder.build_prompt(
                context_type=context_type,
                email_data={
                    "sender": {"emailAddress": {"address": "test@example.com", "name": "测试用户"}},
                    "subject": "测试邮件主题",
                    "body": {"content": "这是一封测试邮件内容。"}
                } if context_type == "reply" else None,
                recipient_email="recipient@example.com" if context_type != "reply" else None
            )
            
            print(f"     提示词长度: {len(prompt)} 字符")
            
            # 检查是否包含应星角色的特定内容
            # 从文件内容中提取一些关键词来验证
            with open(persona_path, 'r', encoding='utf-8') as f:
                content = f.read()
                # 查找一些可能的关键词
                keywords = ["应星", "角色", "性格", "背景"]
                found_keywords = [kw for kw in keywords if kw in prompt]
                print(f"     包含关键词: {found_keywords}")
        
        print("\n3. 验证修复效果:")
        
        # 测试reply类型的提示词
        reply_prompt = builder.build_prompt(
            context_type="reply",
            email_data={
                "sender": {"emailAddress": {"address": "test@example.com", "name": "测试用户"}},
                "subject": "测试邮件主题",
                "body": {"content": "这是一封测试邮件内容。"}
            }
        )
        
        old_length = 824  # 诊断报告中提到的旧长度
        new_length = len(reply_prompt)
        
        print(f"   旧提示词长度: {old_length} 字符")
        print(f"   新提示词长度: {new_length} 字符")
        print(f"   长度增加: {new_length - old_length} 字符")
        print(f"   增加比例: {((new_length - old_length) / old_length * 100):.1f}%")
        
        # 检查是否包含完整的人设内容（不仅仅是摘要）
        has_detailed_content = "应星" in reply_prompt and "角色" in reply_prompt
        print(f"   包含详细角色设定: {has_detailed_content}")
        
        if new_length > 1500 and has_detailed_content:
            print("\n[PASS] 真实测试通过：修复成功！")
            print("   - 提示词长度显著增加（从824到{}）".format(new_length))
            print("   - 包含了应星角色的详细设定")
            print("   - 使用了完整的提示词模板")
            return True
        else:
            print("\n[FAIL] 真实测试失败：修复可能未完全生效")
            print(f"   当前长度: {new_length} (需要 > 1500)")
            print(f"   包含详细内容: {has_detailed_content}")
            return False
            
    except Exception as e:
        print(f"\n[ERROR] 测试出错: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_real_persona_fix()
    sys.exit(0 if success else 1)