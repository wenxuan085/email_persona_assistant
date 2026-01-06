#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
延时回复系统端到端测试
测试所有组件：配置扩展、决策模型、队列管理、定时任务、系统集成
"""

import unittest
import tempfile
import os
import json
import time
import sqlite3
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, MagicMock

# 导入被测试的模块
from src.core.delayed_reply_scheduler import DelayedReplyScheduler, TaskMetadata, TaskStatus, TaskPriority
from src.core.delayed_reply_integrator import DelayedReplyIntegrator
from src.core.delayed_reply_monitor import DelayedReplyMonitor
from src.core.multi_factor_decision_model_fixed import MultiFactorDecisionModel
from src.core.queue_manager import QueueManager
from src.core.dynamic_reply_scheduler import DynamicReplyScheduler
from src.core.ai_decision_integrator import AIDecisionIntegrator
from src.core.interruption_handler import InterruptionHandler


class TestDelayedReplyScheduler(unittest.TestCase):
    """测试延时回复调度器"""
    
    def setUp(self):
        """测试前准备"""
        # 创建临时数据库
        self.temp_db = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
        self.db_path = self.temp_db.name
        
        # 初始化调度器
        self.scheduler = DelayedReplyScheduler(self.db_path)
        
    def tearDown(self):
        """测试后清理"""
        self.scheduler.stop()
        self.temp_db.close()
        os.unlink(self.db_path)
    
    def test_scheduler_initialization(self):
        """测试调度器初始化"""
        self.assertIsNotNone(self.scheduler.scheduler)
        self.assertIsInstance(self.scheduler.task_store, dict)
        self.assertIsInstance(self.scheduler.job_store, dict)
        self.assertIsInstance(self.scheduler.task_handlers, dict)
    
    def test_task_metadata_serialization(self):
        """测试任务元数据序列化"""
        task_meta = TaskMetadata(
            task_id="test_task_123",
            task_type="reply_email",
            queue_id=1,
            email_id="email_123",
            sender_email="test@example.com",
            account_id="default",
            priority=TaskPriority.HIGH,
            scheduled_time=datetime.now() + timedelta(hours=1),
            max_retries=3,
            status=TaskStatus.PENDING
        )
        
        # 转换为字典
        task_dict = task_meta.to_dict()
        self.assertIsInstance(task_dict, dict)
        self.assertEqual(task_dict["task_id"], "test_task_123")
        self.assertEqual(task_dict["task_type"], "reply_email")
        self.assertEqual(task_dict["priority"], TaskPriority.HIGH.value)
        
        # 从字典恢复
        restored_task = TaskMetadata.from_dict(task_dict)
        self.assertEqual(restored_task.task_id, "test_task_123")
        self.assertEqual(restored_task.task_type, "reply_email")
        self.assertEqual(restored_task.priority, TaskPriority.HIGH)
    
    def test_schedule_reply_task(self):
        """测试安排回复任务"""
        email_data = {
            "email_id": "test_email_123",
            "sender_email": "sender@example.com",
            "subject": "测试邮件",
            "body": "测试内容",
            "account_id": "default"
        }
        
        scheduled_time = datetime.now() + timedelta(minutes=30)
        task_id = self.scheduler.schedule_reply_task(
            queue_id=1,
            email_data=email_data,
            scheduled_time=scheduled_time,
            priority=TaskPriority.MEDIUM
        )
        
        self.assertIsNotNone(task_id)
        self.assertIn(task_id, self.scheduler.task_store)
        
        task_meta = self.scheduler.task_store[task_id]
        self.assertEqual(task_meta.task_type, "reply_email")
        self.assertEqual(task_meta.queue_id, 1)
        self.assertEqual(task_meta.status, TaskStatus.SCHEDULED)
    
    def test_cancel_task(self):
        """测试取消任务"""
        email_data = {
            "email_id": "test_email_456",
            "sender_email": "sender@example.com",
            "subject": "测试邮件",
            "body": "测试内容",
            "account_id": "default"
        }
        
        scheduled_time = datetime.now() + timedelta(minutes=30)
        task_id = self.scheduler.schedule_reply_task(
            queue_id=2,
            email_data=email_data,
            scheduled_time=scheduled_time,
            priority=TaskPriority.MEDIUM
        )
        
        # 取消任务
        result = self.scheduler.cancel_task(task_id)
        self.assertTrue(result)
        
        # 验证任务状态已更新
        task_status = self.scheduler.get_task_status(task_id)
        self.assertIsNotNone(task_status)
        self.assertEqual(task_status["status"], TaskStatus.CANCELLED.value)
    
    def test_reschedule_task(self):
        """测试重新安排任务"""
        email_data = {
            "email_id": "test_email_789",
            "sender_email": "sender@example.com",
            "subject": "测试邮件",
            "body": "测试内容",
            "account_id": "default"
        }
        
        original_time = datetime.now() + timedelta(minutes=30)
        task_id = self.scheduler.schedule_reply_task(
            queue_id=3,
            email_data=email_data,
            scheduled_time=original_time,
            priority=TaskPriority.MEDIUM
        )
        
        # 重新安排到新时间
        new_time = datetime.now() + timedelta(hours=2)
        result = self.scheduler.reschedule_task(task_id, new_time)
        self.assertTrue(result)
        
        # 验证时间已更新
        task_status = self.scheduler.get_task_status(task_id)
        self.assertIsNotNone(task_status)
        self.assertEqual(
            datetime.fromisoformat(task_status["scheduled_time"].replace('Z', '+00:00')),
            new_time
        )
    
    def test_task_handler_registration(self):
        """测试任务处理器注册"""
        def test_handler(task_meta):
            return {"success": True, "task_id": task_meta.task_id}
        
        self.scheduler.register_task_handler("test_task", test_handler)
        self.assertIn("test_task", self.scheduler.task_handlers)
        self.assertEqual(self.scheduler.task_handlers["test_task"], test_handler)
    
    def test_get_pending_tasks(self):
        """测试获取待处理任务"""
        # 创建多个任务
        for i in range(3):
            email_data = {
                "email_id": f"test_email_{i}",
                "sender_email": f"sender{i}@example.com",
                "subject": f"测试邮件{i}",
                "body": "测试内容",
                "account_id": "default"
            }
            
            self.scheduler.schedule_reply_task(
                queue_id=i,
                email_data=email_data,
                scheduled_time=datetime.now() + timedelta(minutes=10 + i*5),
                priority=TaskPriority.MEDIUM
            )
        
        # 获取待处理任务
        pending_tasks = self.scheduler.get_pending_tasks()
        self.assertGreaterEqual(len(pending_tasks), 3)
        
        # 按账户获取
        account_tasks = self.scheduler.get_pending_tasks("default")
        self.assertGreaterEqual(len(account_tasks), 3)
    
    def test_scheduler_stats(self):
        """测试调度器统计"""
        stats = self.scheduler.get_scheduler_stats()
        self.assertIsInstance(stats, dict)
        self.assertIn("scheduler_running", stats)
        self.assertIn("job_count", stats)
        self.assertIn("task_store_size", stats)
        self.assertIn("status_counts", stats)


class TestDelayedReplyIntegrator(unittest.TestCase):
    """测试延时回复集成器"""
    
    def setUp(self):
        """测试前准备"""
        # 创建临时数据库
        self.temp_db = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
        self.db_path = self.temp_db.name
        
        # 创建必要的表
        self._create_test_tables()
        
        # 初始化集成器
        self.integrator = DelayedReplyIntegrator(self.db_path)
        
    def _create_test_tables(self):
        """创建测试表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 创建队列表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS email_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email_id TEXT NOT NULL,
                sender_email TEXT NOT NULL,
                subject TEXT,
                body TEXT,
                received_time DATETIME,
                scheduled_reply_time DATETIME,
                actual_reply_time DATETIME,
                status TEXT DEFAULT 'pending',
                priority INTEGER DEFAULT 2,
                account_id TEXT DEFAULT 'default',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def tearDown(self):
        """测试后清理"""
        self.integrator.stop()
        self.temp_db.close()
        os.unlink(self.db_path)
    
    def test_integrator_initialization(self):
        """测试集成器初始化"""
        self.assertIsNotNone(self.integrator.decision_model)
        self.assertIsNotNone(self.integrator.queue_manager)
        self.assertIsNotNone(self.integrator.task_scheduler)
        self.assertIsNotNone(self.integrator.dynamic_scheduler)
        self.assertIsNotNone(self.integrator.ai_integrator)
        self.assertIsNotNone(self.integrator.interruption_handler)
        
        self.assertEqual(self.integrator.system_status, "initialized")
        self.assertIsInstance(self.integrator.metrics, dict)
    
    def test_email_validation(self):
        """测试邮件验证"""
        # 有效邮件数据
        valid_email = {
            "email_id": "test_123",
            "sender_email": "test@example.com",
            "subject": "测试主题",
            "body": "这是一封测试邮件，内容足够长以满足验证要求。"
        }
        
        # 测试验证方法
        is_valid, message = self.integrator._validate_email_data(valid_email)
        self.assertTrue(is_valid)
        self.assertEqual(message, "验证通过")
        
        # 无效邮件数据 - 缺少必要字段
        invalid_email = {
            "email_id": "test_456",
            "sender_email": "test@example.com"
            # 缺少subject和body
        }
        
        is_valid, message = self.integrator._validate_email_data(invalid_email)
        self.assertFalse(is_valid)
        self.assertIn("缺少必要字段", message)
        
        # 无效邮件数据 - 邮箱格式错误
        invalid_email2 = {
            "email_id": "test_789",
            "sender_email": "invalid-email",
            "subject": "测试主题",
            "body": "测试内容"
        }
        
        is_valid, message = self.integrator._validate_email_data(invalid_email2)
        self.assertFalse(is_valid)
        self.assertIn("发件人邮箱格式无效", message)
    
    @patch('src.core.dynamic_reply_scheduler.DynamicReplyScheduler.decide_reply_strategy')
    @patch('src.core.dynamic_reply_scheduler.DynamicReplyScheduler.execute_strategy')
    def test_process_email_immediate_reply(self, mock_execute, mock_decide):
        """测试处理邮件 - 立即回复"""
        # 模拟决策结果为立即回复
        mock_decide.return_value = {
            "strategy": "immediate",
            "confidence": 0.95,
            "reason": "紧急邮件需要立即回复"
        }
        
        mock_execute.return_value = {
            "success": True,
            "action": "immediate_reply_sent",
            "queue_id": None
        }
        
        email_data = {
            "email_id": "test_immediate_123",
            "sender_email": "urgent@example.com",
            "subject": "紧急邮件",
            "body": "这是一封紧急邮件，需要立即处理。",
            "received_time": datetime.now().isoformat()
        }
        
        result = self.integrator.process_email(email_data)
        
        self.assertTrue(result["success"])
        self.assertEqual(result["strategy"]["strategy"], "immediate")
        self.assertEqual(result["execution"]["action"], "immediate_reply_sent")
        
        # 验证统计更新
        self.assertEqual(self.integrator.metrics["immediate_replies"], 1)
        self.assertEqual(self.integrator.metrics["total_emails_processed"], 1)
    
    @patch('src.core.dynamic_reply_scheduler.DynamicReplyScheduler.decide_reply_strategy')
    @patch('src.core.dynamic_reply_scheduler.DynamicReplyScheduler.execute_strategy')
    @patch('src.core.delayed_reply_scheduler.DelayedReplyScheduler.schedule_reply_task')
    def test_process_email_scheduled_reply(self, mock_schedule, mock_execute, mock_decide):
        """测试处理邮件 - 定时回复"""
        # 模拟决策结果为定时回复
        scheduled_time_str = (datetime.now() + timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
        mock_decide.return_value = {
            "strategy": "scheduled",
            "scheduled_time": scheduled_time_str,
            "priority": "medium",
            "confidence": 0.85,
            "reason": "非紧急邮件，安排在2小时后回复"
        }
        
        mock_execute.return_value = {
            "success": True,
            "action": "email_queued",
            "queue_id": 123
        }
        
        mock_schedule.return_value = "scheduled_task_123"
        
        email_data = {
            "email_id": "test_scheduled_456",
            "sender_email": "normal@example.com",
            "subject": "普通邮件",
            "body": "这是一封普通邮件，可以稍后回复。",
            "received_time": datetime.now().isoformat()
        }
        
        result = self.integrator.process_email(email_data)
        
        self.assertTrue(result["success"])
        self.assertEqual(result["strategy"]["strategy"], "scheduled")
        self.assertEqual(result["execution"]["action"], "email_queued")
        self.assertEqual(result["execution"]["task_id"], "scheduled_task_123")
        
        # 验证任务被安排
        mock_schedule.assert_called_once()
        
        # 验证统计更新
        self.assertEqual(self.integrator.metrics["scheduled_replies"], 1)
        self.assertEqual(self.integrator.metrics["total_emails_processed"], 1)
    
    def test_system_stats(self):
        """测试系统统计"""
        stats = self.integrator.get_system_stats()
        
        self.assertIsInstance(stats, dict)
        self.assertIn("metrics", stats)
        self.assertIn("queue_stats", stats)
        self.assertIn("scheduler_stats", stats)
        self.assertIn("system_status", stats)
        
        metrics = stats["metrics"]
        self.assertIn("total_emails_processed", metrics)
        self.assertIn("immediate_replies", metrics)
        self.assertIn("scheduled_replies", metrics)
        self.assertIn("failed_decisions", metrics)
        self.assertIn("avg_decision_time_ms", metrics)
    
    def test_cleanup_old_data(self):
        """测试清理旧数据"""
        # 这个方法应该不抛出异常
        try:
            self.integrator.cleanup_old_data(days_old=1)
            success = True
        except Exception as e:
            success = False
            print(f"清理旧数据失败: {e}")
        
        self.assertTrue(success)


class TestDelayedReplyMonitor(unittest.TestCase):
    """测试延时回复监控器"""
    
    def setUp(self):
        """测试前准备"""
        # 创建临时数据库
        self.temp_db = tempfile.NamedTemporaryFile(suffix='.db', delete=False)
        self.db_path = self.temp_db.name
        
        # 创建必要的表
        self._create_test_tables()
        
        # 初始化监控器
        self.monitor = DelayedReplyMonitor(self.db_path)
    
    def _create_test_tables(self):
        """创建测试表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 创建任务表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS delayed_reply_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT NOT NULL,
                email_id TEXT NOT NULL,
                sender_email TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                scheduled_time DATETIME,
                started_at DATETIME,
                completed_at DATETIME,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建日志表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS delayed_reply_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id TEXT,
                level TEXT,
                message TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 插入一些测试数据
        test_time = datetime.now().isoformat()
        for i in range(5):
            cursor.execute('''
                INSERT INTO delayed_reply_tasks 
                (task_id, email_id, sender_email, status, scheduled_time, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                f"task_{i}",
                f"email_{i}",
                f"sender{i}@example.com",
                "pending" if i < 3 else "completed",
                test_time,
                test_time
            ))
        
        conn.commit()
        conn.close()
    
    def tearDown(self):
        """测试后清理"""
        self.monitor.stop_monitoring()
        self.temp_db.close()
        os.unlink(self.db_path)
    
    def test_monitor_initialization(self):
        """测试监控器初始化"""
        self.assertEqual(self.monitor.db_path, self.db_path)
        self.assertTrue(self.monitor.monitoring_enabled)
        self.assertEqual(self.monitor.metrics_interval, 60)
        self.assertIsInstance(self.monitor.metrics, dict)
        self.assertIsInstance(self.monitor.alerts, list)