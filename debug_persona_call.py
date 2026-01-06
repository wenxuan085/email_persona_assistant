#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
调试PersonaEngine调用
"""

import sys
import os
import logging
sys.path.insert(0, os.getcwd())

# 设置详细日志
logging.basicConfig(level=logging.DEBUG, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

def debug_persona_call():
    print("=== 调试PersonaEngine调用 ===")
    
    try:
        from src.core.persona_engine import PersonaEngine
        from src.core.prompt_builder import PromptBuilder
        
        # 创建PersonaEngine
        persona_path = "config/personas/应星.md"
        print(f"1. 创建PersonaEngine: {persona_path}")
        persona_engine = PersonaEngine(persona_path)
        
        # 直接测试get_prompt_template方法
        print("\n2. 直接调用PersonaEngine.get_prompt_template():")
        for context_type in ["general", "reply", "proactive"]:
            template = persona_engine.get_prompt_template(context_type)
            print(f"   {context_type}: {len(template)} 字符")
            print(f"   前100字符: {template[:100]}...")
        
        # 检查prompt_template属性
        print(f"\n3. PersonaEngine.prompt_template长度: {len(persona_engine.prompt_template)}")
        print(f"   前200字符: {persona_engine.prompt_template[:200]}...")
        
        # 创建PromptBuilder并测试
        print("\n4. 创建PromptBuilder并测试:")
        
        class MockMemoryManager:
            def get_conversation_context(self, email):
                return {'recent_conversations': [], 'preferences': {}}
        
        memory = MockMemoryManager()
        builder = PromptBuilder(persona_engine, memory)
        
        # 手动调用_build_persona_context方法
        print("\n5. 手动调用_build_persona_context:")
        context = {
            "context_type": "reply",
            "persona": persona_engine.get_persona_summary()
        }
        
        # 使用反射调用私有方法
        persona_context = builder._build_persona_context(context)
        print(f"   返回长度: {len(persona_context)} 字符")
        print(f"   前200字符: {persona_context[:200]}...")
        
        # 检查是否包含完整内容
        print("\n6. 检查内容包含:")
        if "你需要扮演指定角色应星" in persona_context:
            print("   [+] 包含任务指令")
        else:
            print("   [-] 缺少任务指令")
            
        if "应星角色设定" in persona_context:
            print("   [+] 包含角色设定")
        else:
            print("   [-] 缺少角色设定")
            
        if "性格" in persona_context:
            print("   [+] 包含性格描述")
        else:
            print("   [-] 缺少性格描述")
        
        # 检查方法调用路径
        print("\n7. 检查prompt_builder.py中的调用逻辑:")
        import inspect
        source = inspect.getsource(builder._build_persona_context)
        print("   _build_persona_context方法源码片段:")
        lines = source.split('\n')
        for i, line in enumerate(lines[:20]):
            print(f"   {i+1}: {line}")
        
        # 检查是否调用了get_prompt_template
        if "get_prompt_template" in source:
            print("\n   [+] 确认：_build_persona_context方法调用了get_prompt_template")
        else:
            print("\n   [-] 警告：_build_persona_context方法可能未调用get_prompt_template")
            
        return True
        
    except Exception as e:
        print(f"\n[ERROR] 调试出错: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = debug_persona_call()
    sys.exit(0 if success else 1)