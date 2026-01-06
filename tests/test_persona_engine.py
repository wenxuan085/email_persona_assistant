#!/usr/bin/env python3
"""
人设引擎单元测试
"""
import sys
import os
import unittest
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.core.persona_engine import PersonaEngine


class TestPersonaEngine(unittest.TestCase):
    """测试人设引擎"""
    
    @classmethod
    def setUpClass(cls):
        """测试类设置"""
        config_path = project_root / 'config/persona.json'
        cls.engine = PersonaEngine(str(config_path))
    
    def test_initialization(self):
        """测试初始化"""
        self.assertIsNotNone(self.engine.persona)
        self.assertIn('name', self.engine.persona)
        self.assertIn('personality', self.engine.persona)
        self.assertIn('knowledge', self.engine.persona)
    
    def test_prompt_generation(self):
        """测试提示词生成"""
        prompt = self.engine.get_prompt_template('reply')
        self.assertIsInstance(prompt, str)
        self.assertGreater(len(prompt), 10)
        
        # 检查是否包含人设信息
        self.assertIn(self.engine.persona['name'], prompt)
    
    def test_experience_update(self):
        """测试经历更新"""
        initial_count = len(self.engine.state['recent_experiences'])
        self.engine.update_experience('测试经历')
        new_count = len(self.engine.state['recent_experiences'])
        self.assertEqual(new_count, initial_count + 1)
        
        # 检查经历内容
        latest = self.engine.state['recent_experiences'][-1]
        self.assertEqual(latest['experience'], '测试经历')
        self.assertIn('timestamp', latest)
    
    def test_greeting_generation(self):
        """测试问候语生成"""
        greeting = self.engine.generate_greeting('morning')
        self.assertIsInstance(greeting, str)
        self.assertGreater(len(greeting), 0)
    
    def test_persona_summary(self):
        """测试人设摘要"""
        summary = self.engine.get_persona_summary()
        self.assertIsInstance(summary, dict)
        self.assertIn('name', summary)
        self.assertIn('personality', summary)
        self.assertIn('state', summary)


if __name__ == '__main__':
    unittest.main()