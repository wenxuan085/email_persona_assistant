#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析提示词内容是否包含完整人设
"""

import sys
import os
sys.path.insert(0, os.getcwd())

def analyze_persona_content():
    print("=== 分析提示词内容是否包含完整人设 ===")
    
    # 检查应星.md文件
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
        
        print("\n2. 生成回复邮件的提示词:")
        
        # 构建完整的提示词
        prompt = builder.build_prompt(
            context_type="reply",
            email_data={
                "sender": {"emailAddress": {"address": "test@example.com", "name": "测试用户"}},
                "subject": "测试邮件主题",
                "body": {"content": "这是一封测试邮件内容。"}
            }
        )
        
        print(f"   提示词长度: {len(prompt)} 字符")
        
        # 读取应星.md文件内容
        with open(persona_path, 'r', encoding='utf-8') as f:
            persona_content = f.read()
        
        print(f"   人设文件长度: {len(persona_content)} 字符")
        
        # 检查关键部分是否在提示词中
        print("\n3. 检查关键内容包含情况:")
        
        key_sections = [
            ("应星角色设定", "角色设定标题"),
            ("性格", "性格部分"),
            ("内敛、自恃的成年人", "性格描述"),
            ("语言风格", "语言风格部分"),
            ("冷静自恃，语言干练", "语言风格描述"),
            ("喜好与习惯", "喜好部分"),
            ("手工打制与金属艺术", "喜好描述"),
            ("外貌", "外貌部分"),
            ("银白色的长发、紫色眼睛", "外貌描述"),
            ("经历", "经历部分"),
            ("百冶大赛", "经历描述"),
            ("世界观", "世界观部分"),
            ("关于用户", "关于用户部分"),
            ("明梧", "用户名称"),
        ]
        
        found_count = 0
        for text, description in key_sections:
            if text in prompt:
                print(f"   [+] 包含 {description}: '{text}'")
                found_count += 1
            else:
                print(f"   [-] 缺少 {description}: '{text}'")
        
        # 检查是否包含完整的模板结构
        print("\n4. 检查提示词结构:")
        
        # 检查是否包含PersonaEngine生成的模板标题
        if "## 人设信息" in prompt:
            print("   [+] 包含人设信息标题")
        else:
            print("   [-] 缺少人设信息标题")
            
        # 检查是否包含任务部分
        if "你需要扮演指定角色应星" in prompt:
            print("   [+] 包含任务指令")
        else:
            print("   [-] 缺少任务指令")
        
        # 计算包含率
        coverage_rate = found_count / len(key_sections) * 100
        print(f"\n5. 内容包含率: {coverage_rate:.1f}% ({found_count}/{len(key_sections)})")
        
        # 提取提示词中的人设部分进行分析
        print("\n6. 提取提示词中的人设部分:")
        
        # 查找人设部分（从"## 人设信息"到下一个"##"）
        import re
        persona_section_match = re.search(r'## 人设信息\s*\n\n(.*?)(?=\n\n## |\Z)', prompt, re.DOTALL)
        if persona_section_match:
            persona_section = persona_section_match.group(1)
            print(f"   人设部分长度: {len(persona_section)} 字符")
            print(f"   人设部分前200字符: {persona_section[:200]}...")
        else:
            print("   无法提取人设部分")
        
        # 验证结果
        print("\n7. 验证结果:")
        if coverage_rate >= 80 and len(prompt) > 1500:
            print("[PASS] 提示词包含完整人设内容")
            print(f"   - 内容包含率: {coverage_rate:.1f}%")
            print(f"   - 提示词长度: {len(prompt)} 字符")
            print(f"   - 包含关键人设元素")
            return True
        else:
            print("[FAIL] 提示词可能不完整")
            print(f"   - 内容包含率: {coverage_rate:.1f}% (需要 >= 80%)")
            print(f"   - 提示词长度: {len(prompt)} 字符 (需要 > 1500)")
            return False
            
    except Exception as e:
        print(f"\n[ERROR] 分析出错: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = analyze_persona_content()
    sys.exit(0 if success else 1)