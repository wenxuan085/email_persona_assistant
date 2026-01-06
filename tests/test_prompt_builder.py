#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PromptBuilder 单元测试
"""

import unittest
import os
import sys
from unittest.mock import Mock, MagicMock
from datetime import datetime

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.prompt_builder import PromptBuilder


class TestPromptBuilder(unittest.TestCase):
    def setUp(self):
        """设置测试环境"""
        # 创建模拟对象
        self.mock_persona = Mock()
        self.mock_memory = Mock()
        self.mock_lunar_calendar = Mock()
        self.mock_special_date_checker = Mock()
        
        # 配置模拟人设
        self.mock_persona.get_persona_summary.return_value = {
            "name": "测试助手",
            "personality": {"tone": "友好", "style": "口语化"}
        }
        self.mock_persona.persona = {
            "knowledge": {
                "interests": ["科技", "阅读"],
                "expertise": ["Python"]
            },
            "response_constraints": {
                "avoid_topics": ["政治"],
                "preferred_topics": ["技术"]
            }
        }
        
        # 配置模拟记忆
        self.mock_memory.get_conversation_context.return_value = {
            "recent_conversations": [
                {"type": "incoming", "content": "你好，最近在学Python", "response": "很好！", "time": "2025-12-20"}
            ],
            "preferences": {"topics_of_interest": ["编程"]},
            "summary": "最近聊过Python学习"
        }
        
        # 配置模拟时间检测
        self.mock_lunar_calendar.get_today_festivals.return_value = {
            "lunar_festivals": [],
            "solar_festivals": [],
            "solar_term": None
        }
        self.mock_special_date_checker.check_date.return_value = []
        
        # 创建提示词构建器实例
        self.builder = PromptBuilder(
            persona_engine=self.mock_persona,
            memory_manager=self.mock_memory,
            lunar_calendar=self.mock_lunar_calendar,
            special_date_checker=self.mock_special_date_checker
        )

    def test_build_prompt_reply(self):
        """测试回复邮件提示词构建"""
        email_data = {
            "sender": {
                "emailAddress": {
                    "address": "test@example.com",
                    "name": "测试用户"
                }
            },
            "subject": "关于Python学习",
            "body": {"content": "你好，我想请教Python的问题"},
            "receivedDateTime": "2025-12-21T10:00:00Z"
        }
        
        prompt = self.builder.build_prompt(
            context_type="reply",
            email_data=email_data,
            trigger_info={"trigger_type": "reply"}
        )
        
        # 验证提示词包含关键信息
        self.assertIn("测试助手", prompt)
        self.assertIn("Python", prompt)
        self.assertIn("回复邮件", prompt)
        self.assertIn("时间与日期", prompt)
        
    def test_build_prompt_proactive(self):
        """测试主动发送邮件提示词构建"""
        prompt = self.builder.build_prompt(
            context_type="proactive",
            recipient_email="friend@example.com",
            trigger_info={"trigger_type": "proactive", "notes": "主动问候"}
        )
        
        self.assertIn("测试助手", prompt)
        self.assertIn("主动发送", prompt)
        self.assertIn("对话历史", prompt)
        
    def test_build_prompt_festival(self):
        """测试节日邮件提示词构建"""
        # 模拟节日检测
        self.mock_lunar_calendar.get_today_festivals.return_value = {
            "lunar_festivals": [{"name": "春节"}],
            "solar_festivals": [],
            "solar_term": None
        }
        
        prompt = self.builder.build_prompt(
            context_type="festival",
            recipient_email="friend@example.com",
            trigger_info={"trigger_type": "festival", "festival_name": "春节"}
        )
        
        self.assertIn("春节", prompt)
        self.assertIn("节日", prompt)
        
    def test_build_prompt_special_date(self):
        """测试特殊日期邮件提示词构建"""
        prompt = self.builder.build_prompt(
            context_type="special_date",
            recipient_email="friend@example.com",
            trigger_info={"trigger_type": "special_date", "date_name": "生日"}
        )
        
        self.assertIn("特殊日期", prompt)
        self.assertIn("生日", prompt)
        
    def test_build_prompt_random_date(self):
        """测试随机日期邮件提示词构建"""
        prompt = self.builder.build_prompt(
            context_type="random_date",
            recipient_email="friend@example.com",
            trigger_info={"trigger_type": "random_date"}
        )
        
        self.assertIn("定期问候", prompt)
        self.assertIn("测试助手", prompt)
        
    def test_collect_time_context(self):
        """测试时间上下文收集"""
        # 通过构建提示词间接测试
        prompt = self.builder.build_prompt(
            context_type="proactive",
            recipient_email="test@example.com",
            trigger_info={}
        )
        
        self.assertIn("现在是", prompt)
        
    def test_persona_context_inclusion(self):
        """测试人设上下文包含"""
        prompt = self.builder.build_prompt(
            context_type="reply",
            email_data={
                "sender": {"emailAddress": {"address": "test@example.com", "name": "Test"}},
                "subject": "Test",
                "body": {"content": "Test"}
            },
            trigger_info={}
        )
        
        self.assertIn("人设信息", prompt)
        self.assertIn("测试助手", prompt)
        self.assertIn("科技", prompt)
        self.assertIn("阅读", prompt)
        
    def test_memory_context_inclusion(self):
        """测试记忆上下文包含"""
        prompt = self.builder.build_prompt(
            context_type="reply",
            email_data={
                "sender": {"emailAddress": {"address": "test@example.com", "name": "Test"}},
                "subject": "Test",
                "body": {"content": "Test"}
            },
            trigger_info={}
        )
        
        self.assertIn("对话历史", prompt)
        self.assertIn("Python", prompt)
        
    def test_empty_memory(self):
        """测试无记忆时的提示词构建"""
        # 模拟空记忆
        self.mock_memory.get_conversation_context.return_value = {
            "recent_conversations": [],
            "preferences": {},
            "summary": "无历史对话"
        }
        
        prompt = self.builder.build_prompt(
            context_type="proactive",
            recipient_email="new@example.com",
            trigger_info={}
        )
        
        self.assertIn("第一次对话", prompt)
        
    def test_error_handling(self):
        """测试错误处理（组件失败）"""
        # 模拟组件抛出异常
        self.mock_lunar_calendar.get_today_festivals.side_effect = Exception("节日检测失败")
        
        # 应能正常处理而不崩溃
        prompt = self.builder.build_prompt(
            context_type="proactive",
            recipient_email="test@example.com",
            trigger_info={}
        )
        
        self.assertIsInstance(prompt, str)
        self.assertTrue(len(prompt) > 0)


if __name__ == "__main__":
    unittest.main()