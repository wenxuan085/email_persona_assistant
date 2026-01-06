#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
排队与打断功能测试
测试队列管理器、回复调度器、打断处理器和邮件处理器的集成
"""

import unittest
import tempfile
import os
import json
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock, patch

# 添加项目根目录到Python路径
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.queue_manager import QueueManager
from src.core.reply_scheduler import ReplyScheduler
from src.core.interruption_handler import InterruptionHandler
from src.core.persona_engine import PersonaEngine
from src.core.email_handler import EmailHandler
from src.core.memory_manager import MemoryManager


class TestQueueManager(unittest.TestCase):
    """测试队列管理器"""
    
    def setUp(self):
        # 创建临时数据库
        self.temp_dir = tempfile.mkdtemp()
        self.db_path = os.path.join(self.temp_dir, "test_queue.db")
        
        # 模拟配置目录
        self.config_dir = self.temp_dir
        
        # 创建队列管理器
        self.queue_manager = QueueManager(self.config_dir, account_id="test_account")
        
        # 测试邮件数据
        self.test_email = {
            "id": "test_email_1",
            "sender": {"emailAddress": {"address": "test@example.com", "name": "Test User"}},
            "subject": "Test Subject",
            "body": {"content": "Test content"},
            "receivedDateTime": datetime.now().isoformat()
        }
    
    def tearDown(self):
        # 清理临时文件
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test_add_email(self):
        """测试添加邮件到队列"""
        queue_data = {
            "email_id": "test_email_1",
            "sender_email": "test@example.com",
            "subject": "Test Subject",
            "body": "Test content",
            "received_time": datetime.now().isoformat(),
            "priority": 2
        }
        result = self.queue_manager.add_email(
            queue_data,
            scheduled_reply_time=datetime.now() + timedelta(hours=1)
        )
        
        self.assertTrue(result)
        
        # 验证邮件已添加
        emails = self.queue_manager.get_emails_by_sender("test@example.com")
        self.assertEqual(len(emails), 1)
        self.assertEqual(emails[0]["email_id"], "test_email_1")
    
    def test_get_due_emails(self):
        """测试获取到期的邮件"""
        # 添加一封已到期的邮件
        past_time = datetime.now() - timedelta(minutes=10)
        past_data = {
            "email_id": "past_email",
            "sender_email": "test@example.com",
            "subject": "Past Email",
            "body": "Past content",
            "received_time": datetime.now().isoformat(),
            "priority": 2
        }
        self.queue_manager.add_email(past_data, past_time)
        
        # 添加一封未来的邮件
        future_time = datetime.now() + timedelta(hours=1)
        future_data = {
            "email_id": "future_email",
            "sender_email": "test@example.com",
            "subject": "Future Email",
            "body": "Future content",
            "received_time": datetime.now().isoformat(),
            "priority": 2
        }
        self.queue_manager.add_email(future_data, future_time)
        
        # 获取到期邮件
        due_emails = self.queue_manager.get_due_emails()
        self.assertEqual(len(due_emails), 1)
        self.assertEqual(due_emails[0]["email_id"], "past_email")
    
    def test_update_status(self):
        """测试更新邮件状态"""
        # 添加邮件
        queue_data = {
            "email_id": "test_email",
            "sender_email": "test@example.com",
            "subject": "Test",
            "body": "Content",
            "received_time": datetime.now().isoformat(),
            "priority": 2
        }
        self.queue_manager.add_email(
            queue_data,
            scheduled_reply_time=datetime.now() + timedelta(hours=1)
        )
        
        # 更新状态
        result = self.queue_manager.update_status("test_email", "sent")
        self.assertTrue(result)
        
        # 验证状态已更新
        emails = self.queue_manager.get_emails_by_sender("test@example.com")
        self.assertEqual(emails[0]["status"], "sent")
    
    def test_get_queue_stats(self):
        """测试获取队列统计信息"""
        # 添加几封不同状态的邮件
        now = datetime.now()
        
        # 待处理邮件
        pending_data = {
            "email_id": "pending_1",
            "sender_email": "test1@example.com",
            "subject": "Pending 1",
            "body": "Content",
            "received_time": now.isoformat(),
            "priority": 2
        }
        self.queue_manager.add_email(pending_data, now + timedelta(hours=1))
        
        # 已发送邮件（需要先添加，然后更新状态）
        sent_data = {
            "email_id": "sent_1",
            "sender_email": "test2@example.com",
            "subject": "Sent 1",
            "body": "Content",
            "received_time": now.isoformat(),
            "priority": 3
        }
        sent_id = self.queue_manager.add_email(sent_data, now - timedelta(hours=1))
        self.queue_manager.update_status(sent_id, "sent")
        
        # 失败邮件
        failed_data = {
            "email_id": "failed_1",
            "sender_email": "test3@example.com",
            "subject": "Failed 1",
            "body": "Content",
            "received_time": now.isoformat(),
            "priority": 2
        }
        failed_id = self.queue_manager.add_email(failed_data, now - timedelta(hours=2))
        self.queue_manager.update_status(failed_id, "failed")
        
        stats = self.queue_manager.get_queue_stats()
        
        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["pending"], 1)
        self.assertEqual(stats["sent"], 1)
        self.assertEqual(stats["failed"], 1)


class TestReplyScheduler(unittest.TestCase):
    """测试回复调度器"""
    
    def setUp(self):
        # 模拟人设引擎
        self.mock_persona = Mock(spec=PersonaEngine)
        self.mock_persona.get_persona_summary.return_value = {
            "name": "测试助手",
            "personality": {"tone": "友好", "style": "口语化"}
        }
        
        # 模拟DeepSeek服务
        self.mock_deepseek = Mock()
        
        # 创建回复调度器
        self.scheduler = ReplyScheduler(self.mock_persona, self.mock_deepseek)
    
    def test_fallback_decision(self):
        """测试回退决策策略"""
        email_data = {
            "sender": {"emailAddress": {"address": "test@example.com", "name": "Test User"}},
            "subject": "Test Subject",
            "body": {"content": "Short email"},
            "receivedDateTime": datetime.now().isoformat()
        }
        
        result = self.scheduler._fallback_decision(email_data)
        
        self.assertIn("scheduled_reply_time", result)
        self.assertIn("reason", result)
        self.assertIn("priority", result)
        self.assertIn("confidence", result)
        
        # 验证时间不是过去
        scheduled_time = result["scheduled_reply_time"]
        if isinstance(scheduled_time, str):
            scheduled_time = datetime.strptime(scheduled_time, "%Y-%m-%d %H:%M:%S")
        self.assertGreater(scheduled_time, datetime.now())
    
    def test_should_merge_replies_fallback(self):
        """测试合并判断回退策略"""
        emails = [
            {
                "subject": "Test Subject 1",
                "body": {"content": "Content 1"},
                "received_time": (datetime.now() - timedelta(minutes=30)).isoformat()
            },
            {
                "subject": "Test Subject 2",
                "body": {"content": "Content 2"},
                "received_time": datetime.now().isoformat()
            }
        ]
        
        result = self.scheduler._fallback_merge_decision(emails)
        
        self.assertIn("should_merge", result)
        self.assertIn("reason", result)
        self.assertIn("suggested_reply_structure", result)


class TestInterruptionHandler(unittest.TestCase):
    """测试打断处理器"""
    
    def setUp(self):
        # 模拟人设引擎
        self.mock_persona = Mock(spec=PersonaEngine)
        self.mock_persona.get_interruption_handling.return_value = {
            "urgency_assessment": {
                "keywords": ["急", "尽快", "紧急", "催", "快点"],
                "question_patterns": ["?", "？", "什么时候", "何时"],
                "time_references": ["今天", "明天", "立刻", "马上"]
            },
            "temp_reply_templates": {
                "acknowledgment": "收到你的邮件了，我正在处理，稍后会给你详细回复。",
                "busy": "我现在有点忙，稍后会仔细阅读并回复你的邮件。",
                "delayed": "你的邮件已收到，我会在{{estimated_time}}前给你回复。"
            }
        }
        
        # 模拟DeepSeek服务
        self.mock_deepseek = Mock()
        
        # 创建打断处理器
        self.handler = InterruptionHandler(self.mock_persona, self.mock_deepseek)
    
    def test_assess_urgency_keywords(self):
        """测试关键词紧急度评估"""
        email_data = {
            "subject": "紧急！请尽快回复",
            "body": {"content": "这个邮件很急，请快点处理！"}
        }
        
        result = self.handler.assess_urgency(email_data, [])
        
        self.assertIn("urgency_level", result)
        self.assertIn("reason", result)
        self.assertIn("confidence", result)
        
        # 应该检测到高紧急度
        self.assertEqual(result["urgency_level"], "high")
    
    def test_generate_temp_reply(self):
        """测试生成临时回复"""
        email_data = {
            "sender": {"emailAddress": {"address": "test@example.com", "name": "Test User"}},
            "subject": "Test Subject",
            "body": {"content": "Test content"}
        }
        
        subject, body = self.handler.generate_temp_reply(email_data, "high")
        
        self.assertIsInstance(subject, str)
        self.assertIsInstance(body, str)
        self.assertGreater(len(subject), 0)
        self.assertGreater(len(body), 0)


class TestEmailHandlerIntegration(unittest.TestCase):
    """测试邮件处理器集成"""
    
    def setUp(self):
        # 创建临时目录
        self.temp_dir = tempfile.mkdtemp()
        
        # 模拟所有依赖
        self.mock_persona = Mock(spec=PersonaEngine)
        self.mock_memory = Mock(spec=MemoryManager)
        self.mock_outlook = Mock()
        self.mock_deepseek = Mock()
        
        # 配置模拟行为
        self.mock_persona.get_persona_summary.return_value = {"name": "测试助手"}
        self.mock_persona.get_reply_time_rules.return_value = {"enabled": True}
        self.mock_persona.get_interruption_handling.return_value = {
            "urgency_assessment": {"keywords": ["急"]},
            "temp_reply_templates": {"acknowledgment": "收到"}
        }
        
        # 创建邮件处理器
        self.handler = EmailHandler(
            config_dir=self.temp_dir,
            persona_engine=self.mock_persona,
            memory_manager=self.mock_memory,
            outlook_service=self.mock_outlook,
            deepseek_service=self.mock_deepseek,
            whitelist_path=None,
            account_id="test_account",
            enable_queue=True
        )
    
    def tearDown(self):
        import shutil
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)
    
    def test_queue_initialization(self):
        """测试队列初始化"""
        self.assertIsNotNone(self.handler.queue_manager)
        self.assertIsNotNone(self.handler.reply_scheduler)
        self.assertIsNotNone(self.handler.interruption_handler)
    
    @patch.object(QueueManager, 'get_emails_by_sender')
    def test_add_to_queue(self, mock_get_emails):
        """测试添加到队列"""
        # 模拟没有现有邮件
        mock_get_emails.return_value = []
        
        # 模拟回复调度器决策
        self.handler.reply_scheduler.decide_reply_time = Mock(return_value={
            "scheduled_reply_time": datetime.now() + timedelta(hours=2),
            "reason": "测试",
            "priority": "normal",
            "confidence": 0.8
        })
        
        # 模拟队列管理器添加
        self.handler.queue_manager.add_email = Mock(return_value=True)
        
        email_data = {
            "id": "test_email",
            "sender": {"emailAddress": {"address": "test@example.com", "name": "Test User"}},
            "subject": "Test Subject",
            "body": {"content": "Test content"},
            "receivedDateTime": datetime.now().isoformat()
        }
        
        result = self.handler._add_to_queue(email_data)
        
        # 应该返回None（不立即回复）
        self.assertIsNone(result)
        
        # 验证队列管理器被调用
        self.handler.queue_manager.add_email.assert_called_once()
    
    @patch.object(QueueManager, 'get_emails_by_sender')
    def test_handle_interruption(self, mock_get_emails):
        """测试处理打断"""
        # 模拟有现有邮件
        existing_email = {
            "email_id": "existing_email",
            "sender_email": "test@example.com",
            "status": "pending",
            "scheduled_reply_time": datetime.now() + timedelta(hours=3)
        }
        mock_get_emails.return_value = [existing_email]
        
        # 模拟打断处理器
        self.handler.interruption_handler.assess_urgency = Mock(return_value={
            "is_urgent": True,
            "urgency_level": "medium",
            "suggested_action": "发送临时回复",
            "reason": "检测到催促",
            "recommended_time_adjustment": 0.0
        })
        
        self.handler.interruption_handler.generate_temp_reply = Mock(return_value={
            "subject": "Re: Test Subject",
            "body": "临时回复",
            "is_temp": True
        })
        
        email_data = {
            "id": "new_email",
            "sender": {"emailAddress": {"address": "test@example.com", "name": "Test User"}},
            "subject": "Test Subject",
            "body": {"content": "请快点回复！"},
            "receivedDateTime": datetime.now().isoformat()
        }
        
        result = self.handler._handle_interruption(email_data, [existing_email])
        
        # 应该返回临时回复
        self.assertIsNotNone(result)
        self.assertTrue(result.get("is_temp", False))


if __name__ == "__main__":
    unittest.main()