#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
检查系统日志中的提示词构建过程
"""

import sys
import os
import logging
sys.path.insert(0, os.getcwd())

def check_prompt_builder_logs():
    print("=== 检查系统日志中的提示词构建过程 ===")
    
    # 设置日志级别为DEBUG以捕获所有日志
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler('prompt_builder_test.log', encoding='utf-8')
        ]
    )
    
    print("1. 初始化组件...")
    
    try:
        from src.core.persona_engine import PersonaEngine
        from src.core.prompt_builder import PromptBuilder
        
        # 创建真实的PersonaEngine
        persona_path = "config/personas/应星.md"
        if not os.path.exists(persona_path):
            print(f"错误：人设文件不存在: {persona_path}")
            return False
        
        print(f"   加载人设文件: {persona_path}")
        persona_engine = PersonaEngine(persona_path)
        
        # 创建一个模拟的MemoryManager
        class MockMemoryManager:
            def get_conversation_context(self, email):
                return {'recent_conversations': [], 'preferences': {}}
        
        memory = MockMemoryManager()
        
        print("2. 创建PromptBuilder实例...")
        builder = PromptBuilder(persona_engine, memory)
        
        print("3. 构建提示词并捕获日志...")
        
        # 构建提示词
        prompt = builder.build_prompt(
            context_type="reply",
            email_data={
                "sender": {"emailAddress": {"address": "test@example.com", "name": "测试用户"}},
                "subject": "测试邮件主题",
                "body": {"content": "这是一封测试邮件内容。"}
            }
        )
        
        print(f"   提示词构建完成，长度: {len(prompt)} 字符")
        
        # 读取日志文件
        print("\n4. 分析日志文件内容...")
        if os.path.exists('prompt_builder_test.log'):
            with open('prompt_builder_test.log', 'r', encoding='utf-8') as f:
                logs = f.read()
            
            # 查找关键日志条目
            key_phrases = [
                "提示词构建器初始化完成",
                "构建的提示词长度",
                "PersonaEngine返回的提示词模板",
                "调用PersonaEngine.get_prompt_template",
                "使用PersonaEngine获取完整的提示词模板",
                "使用回退方法",
                "构建人设上下文时发生意外错误"
            ]
            
            print("   关键日志条目:")
            found_count = 0
            for phrase in key_phrases:
                if phrase in logs:
                    print(f"   [+] 找到: {phrase}")
                    found_count += 1
                else:
                    print(f"   [-] 未找到: {phrase}")
            
            # 提取与提示词构建相关的日志行
            print("\n   相关日志行:")
            lines = logs.split('\n')
            prompt_logs = [line for line in lines if any(keyword in line for keyword in 
                        ['提示词', 'PersonaEngine', '人设', 'build_prompt', '模板'])]
            
            for i, line in enumerate(prompt_logs[:10]):  # 显示前10行
                print(f"   {i+1}. {line}")
            
            # 检查是否使用了正确的PersonaEngine方法
            if "使用PersonaEngine获取完整的提示词模板" in logs or "调用PersonaEngine.get_prompt_template" in logs:
                print("\n   [+] 确认：使用了PersonaEngine.get_prompt_template()方法")
                using_correct_method = True
            else:
                print("\n   [-] 警告：可能未使用PersonaEngine.get_prompt_template()方法")
                using_correct_method = False
            
            # 检查是否有错误
            if "错误" in logs or "ERROR" in logs:
                print("\n   [-] 警告：日志中包含错误")
                has_errors = True
            else:
                print("\n   [+] 确认：日志中没有错误")
                has_errors = False
            
            # 验证结果
            print("\n5. 日志验证结果:")
            if found_count >= 3 and using_correct_method and not has_errors:
                print("[PASS] 日志验证通过")
                print(f"   - 找到 {found_count}/{len(key_phrases)} 个关键日志条目")
                print(f"   - 使用了正确的PersonaEngine方法")
                print(f"   - 没有错误日志")
                return True
            else:
                print("[FAIL] 日志验证失败")
                print(f"   - 找到 {found_count}/{len(key_phrases)} 个关键日志条目")
                print(f"   - 使用正确方法: {using_correct_method}")
                print(f"   - 有错误: {has_errors}")
                return False
        else:
            print("   日志文件不存在")
            return False
            
    except Exception as e:
        print(f"\n[ERROR] 检查日志时出错: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = check_prompt_builder_logs()
    sys.exit(0 if success else 1)