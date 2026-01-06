#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试人设修复：验证_build_persona_context方法是否使用persona_engine.get_prompt_template()
"""

import sys
import os
sys.path.insert(0, os.getcwd())

def test_persona_fix():
    """测试修复后的_build_persona_context方法"""
    print("=== 测试人设修复 ===")
    
    # 创建一个模拟的PersonaEngine
    class MockPersonaEngine:
        def __init__(self):
            self.persona = {'name': '测试人设'}
        
        def get_prompt_template(self, context_type='general'):
            # 模拟一个完整的提示词模板，长度应该超过1500字符
            base_template = f"""## 完整人设模板（{context_type}）

你是一个AI助手，扮演"应星"这个角色。

角色背景：
应星是一位资深软件工程师，拥有10年以上的开发经验，擅长Python、JavaScript和系统架构设计。
他性格沉稳、专业，但在朋友面前也会展现幽默的一面。

专业技能：
- Python高级开发
- 系统架构设计
- 团队管理与技术指导
- 自动化测试与DevOps

沟通风格：
- 技术讨论时严谨专业
- 日常交流时轻松幽默
- 回复邮件时注重礼貌和细节

近期经历：
最近在参与一个大型分布式系统的重构项目，同时也在学习Rust语言。

这是完整的{context_type}人设模板，包含详细角色设定。"""
            
            # 添加更多内容以确保长度
            additional_content = "\n\n" + "详细角色设定内容。" * 50
            return base_template + additional_content
        
        def get_persona_summary(self):
            return {'name': '测试人设', 'personality': {'tone': '友好', 'style': '口语化'}}
    
    # 创建一个模拟的MemoryManager
    class MockMemoryManager:
        def get_conversation_context(self, email):
            return {'recent_conversations': [], 'preferences': {}}
    
    try:
        from src.core.prompt_builder import PromptBuilder
        
        # 创建测试实例
        persona = MockPersonaEngine()
        memory = MockMemoryManager()
        builder = PromptBuilder(persona, memory)
        
        print("1. 测试reply上下文类型:")
        context_reply = {
            'context_type': 'reply',
            'persona': persona.get_persona_summary()
        }
        result_reply = builder._build_persona_context(context_reply)
        print(f"   结果长度: {len(result_reply)} 字符")
        print(f"   包含'完整人设模板': {'完整人设模板' in result_reply}")
        print(f"   包含'reply': {'reply' in result_reply}")
        
        print("\n2. 测试proactive上下文类型:")
        context_proactive = {
            'context_type': 'proactive',
            'persona': persona.get_persona_summary()
        }
        result_proactive = builder._build_persona_context(context_proactive)
        print(f"   结果长度: {len(result_proactive)} 字符")
        print(f"   包含'proactive': {'proactive' in result_proactive}")
        
        print("\n3. 测试festival上下文类型:")
        context_festival = {
            'context_type': 'festival',
            'persona': persona.get_persona_summary()
        }
        result_festival = builder._build_persona_context(context_festival)
        print(f"   结果长度: {len(result_festival)} 字符")
        
        print("\n4. 验证长度显著增加:")
        old_length = 824  # 诊断报告中提到的旧长度
        new_length = len(result_reply)
        print(f"   旧长度: {old_length} 字符")
        print(f"   新长度: {new_length} 字符")
        print(f"   增加比例: {((new_length - old_length) / old_length * 100):.1f}%")
        print(f"   是否显著增加 (>1500字符): {new_length > 1500}")
        
        print("\n5. 验证方法调用:")
        # 检查是否调用了get_prompt_template
        print("   通过结果内容验证 - 如果包含'完整人设模板'，说明调用了get_prompt_template")
        
        if new_length > 1500 and '完整人设模板' in result_reply:
            print("\n✅ 测试通过：修复成功！")
            print("   - 使用了persona_engine.get_prompt_template()")
            print("   - 提示词长度显著增加")
            print("   - 包含了完整的人设模板")
            return True
        else:
            print("\n❌ 测试失败：修复可能未生效")
            return False
            
    except Exception as e:
        print(f"\n❌ 测试出错: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = test_persona_fix()
    sys.exit(0 if success else 1)