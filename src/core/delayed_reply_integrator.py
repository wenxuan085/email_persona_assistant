#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
延时回复系统集成器
集成所有延时回复组件（决策模型、队列管理、定时任务），提供统一的API接口
"""

import logging
import json
import os
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime, timedelta

from .multi_factor_decision_model_fixed import MultiFactorDecisionModel, DecisionFactors, UrgencyAssessor, SenderImportanceAssessor
from .queue_manager import QueueManager
from .delayed_reply_scheduler import DelayedReplyScheduler, TaskPriority, TaskStatus
from .dynamic_reply_scheduler import DynamicReplyScheduler
from .ai_decision_integrator import AIDecisionIntegrator
from .interruption_handler import InterruptionHandler

logger = logging.getLogger(__name__)


class DelayedReplyIntegrator:
    """延时回复系统集成器"""
    
    def __init__(self, db_path: str, config_dir: str = "config", persona_engine=None, deepseek_service=None):
        """
        初始化延时回复系统集成器
        
        Args:
            db_path: 数据库文件路径
            config_dir: 配置目录路径
            persona_engine: 人设引擎实例
            deepseek_service: DeepSeek服务实例
        """
        self.db_path = db_path
        self.config_dir = config_dir
        self.persona_engine = persona_engine
        self.deepseek_service = deepseek_service
        
        # 白名单路径
        self.whitelist_path = os.path.join(config_dir, "senders.txt")
        
        # 加载白名单
        self.whitelist = self._load_whitelist()
        
        # 初始化所有组件
        self._init_components()
        
        # 状态管理
        self.system_status = "initialized"
        self.last_health_check = datetime.now()
        self.error_count = 0
        
        # 监控指标
        self.metrics = {
            "total_emails_processed": 0,
            "immediate_replies": 0,
            "scheduled_replies": 0,
            "failed_decisions": 0,
            "avg_decision_time_ms": 0,
            "whitelist_filtered": 0
        }
        
        logger.info(f"延时回复系统集成器初始化完成，白名单数量: {len(self.whitelist)}")
    
    def _load_whitelist(self) -> List[str]:
        """加载发件人白名单"""
        try:
            if not os.path.exists(self.whitelist_path):
                logger.warning(f"白名单文件不存在: {self.whitelist_path}")
                return []
            
            with open(self.whitelist_path, 'r', encoding='utf-8') as f:
                emails = [line.strip() for line in f if line.strip() and not line.startswith('#')]
            return emails
        except Exception as e:
            logger.error(f"加载白名单失败: {e}")
            return []
    
    def is_whitelisted(self, sender_email: str) -> bool:
        """
        检查发件人是否在白名单中
        
        Args:
            sender_email: 发件人邮箱
            
        Returns:
            bool: 是否在白名单中
        """
        # 规范化发件人邮箱（转换为小写，去除空格）
        normalized_sender = sender_email.strip().lower() if sender_email else ""
        
        # 如果发件人地址为空，直接返回False
        if not normalized_sender:
            logger.warning(f"发件人地址为空，无法进行白名单验证")
            return False
        
        # 简单匹配（大小写不敏感）
        for email in self.whitelist:
            normalized_email = email.strip().lower()
            if normalized_sender == normalized_email:
                logger.debug(f"白名单精确匹配: {normalized_sender} == {normalized_email}")
                return True
        
        # 支持模糊匹配（域名匹配）
        sender_domain = normalized_sender.split('@')[-1] if '@' in normalized_sender else ''
        if sender_domain:
            for email in self.whitelist:
                normalized_email = email.strip().lower()
                if normalized_email.endswith('@' + sender_domain):
                    logger.debug(f"白名单域名匹配: {normalized_sender} 域名 {sender_domain} 匹配 {normalized_email}")
                    return True
        
        logger.info(f"发件人不在白名单中: {normalized_sender} (原始: {sender_email})")
        return False

    def _init_components(self):
        """初始化所有组件"""
        # 1. 多因素决策模型
        self.decision_model = MultiFactorDecisionModel(self.db_path, self.persona_engine)
        
        # 2. 紧急程度评估器
        self.urgency_assessor = UrgencyAssessor()
        
        # 3. 发件人重要性评估器
        self.sender_importance_assessor = SenderImportanceAssessor(self.db_path)
        
        # 4. 队列管理器
        self.queue_manager = QueueManager(self.db_path)
        
        # 5. 定时任务调度器
        self.task_scheduler = DelayedReplyScheduler(self.db_path, self.config_dir)
        
        # 6. 动态回复调度器
        self.dynamic_scheduler = DynamicReplyScheduler(self.db_path, persona_engine=self.persona_engine)
        
        # 7. AI决策集成器
        self.ai_integrator = AIDecisionIntegrator(
            self.db_path,
            self.persona_engine,
            deepseek_service=self.deepseek_service
        )
        
        # 8. 中断处理器
        self.interruption_handler = InterruptionHandler(
            self.deepseek_service,
            self.persona_engine
        )
        
        # 注册任务处理器
        self._register_task_handlers()
    
    def _register_task_handlers(self):
        """注册任务处理器"""
        # 注册回复邮件任务处理器
        self.task_scheduler.register_task_handler("reply_email", self._handle_reply_task)
        
        # 注册重新评估任务处理器
        self.task_scheduler.register_task_handler("reassess_email", self._handle_reassess_task)
        
        # 注册健康检查任务处理器
        self.task_scheduler.register_task_handler("health_check", self._handle_health_check)
        
        logger.info("任务处理器注册完成")
    
    def start(self):
        """启动集成系统"""
        try:
            # 启动定时任务调度器
            self.task_scheduler.start()
            
            # 启动其他组件
            self.system_status = "running"
            
            # 执行初始健康检查
            self._perform_health_check()
            
            logger.info("延时回复系统已启动")
            return True
            
        except Exception as e:
            logger.error(f"启动系统失败: {e}")
            self.system_status = "error"
            self.error_count += 1
            return False
    
    def stop(self):
        """停止集成系统"""
        try:
            # 停止定时任务调度器
            self.task_scheduler.stop()
            
            # 更新系统状态
            self.system_status = "stopped"
            
            logger.info("延时回复系统已停止")
            return True
            
        except Exception as e:
            logger.error(f"停止系统失败: {e}")
            return False
    
    def process_email(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理新邮件
        
        Args:
            email_data: 邮件数据
            
        Returns:
            处理结果
        """
        start_time = datetime.now()
        self.metrics["total_emails_processed"] += 1
        
        try:
            # 1. 验证邮件数据
            is_valid, validation_msg = self._validate_email_data(email_data)
            if not is_valid:
                logger.warning(f"邮件数据验证失败: {validation_msg}")
                return {
                    "success": False,
                    "error": validation_msg,
                    "action": "validation_failed"
                }
            
            # 2. 检查白名单
            sender_email = email_data.get("sender_email", "")
            if not self.is_whitelisted(sender_email):
                logger.info(f"[SKIP] 发件人不在白名单中，跳过处理: {sender_email}")
                self.metrics["whitelist_filtered"] += 1
                return {
                    "success": True,
                    "action": "whitelist_filtered",
                    "message": f"发件人不在白名单中: {sender_email}",
                    "timestamp": datetime.now().isoformat()
                }
            
            logger.info(f"[OK] 白名单检查通过: {sender_email}")
            
            # 3. 检查是否中断处理
            if self.interruption_handler.should_interrupt(sender_email, email_data):
                logger.info(f"检测到中断条件，发件人: {sender_email}")
                return self._handle_interruption(sender_email, email_data)
            
            # 4. 决定回复策略
            strategy_result = self.dynamic_scheduler.decide_reply_strategy(email_data)
            
            # 5. 执行策略
            execution_result = self.dynamic_scheduler.execute_strategy(email_data)
            
            # 6. 如果策略是调度回复，安排定时任务
            if strategy_result["strategy"] == "scheduled" and execution_result["success"]:
                queue_id = execution_result.get("queue_id")
                if queue_id:
                    # 安排定时回复任务
                    scheduled_time = datetime.strptime(
                        strategy_result["scheduled_time"],
                        "%Y-%m-%d %H:%M:%S"
                    )
                    
                    # 确定任务优先级
                    priority_map = {
                        "high": TaskPriority.HIGH,
                        "medium": TaskPriority.MEDIUM,
                        "low": TaskPriority.LOW
                    }
                    priority = priority_map.get(strategy_result.get("priority", "medium"), TaskPriority.MEDIUM)
                    
                    # 安排任务
                    task_id = self.task_scheduler.schedule_reply_task(
                        queue_id=queue_id,
                        email_data=email_data,
                        scheduled_time=scheduled_time,
                        priority=priority
                    )
                    
                    execution_result["task_id"] = task_id
            
            # 7. 记录决策时间
            decision_time_ms = (datetime.now() - start_time).total_seconds() * 1000
            self._update_decision_time_metric(decision_time_ms)
            
            # 8. 更新统计
            if strategy_result["strategy"] == "immediate":
                self.metrics["immediate_replies"] += 1
            elif strategy_result["strategy"] == "scheduled":
                self.metrics["scheduled_replies"] += 1
            
            result = {
                "success": True,
                "strategy": strategy_result,
                "execution": execution_result,
                "decision_time_ms": decision_time_ms,
                "timestamp": datetime.now().isoformat()
            }
            
            logger.info(f"邮件处理完成: {email_data.get('subject', '无主题')}, 策略: {strategy_result['strategy']}")
            return result
            
        except Exception as e:
            logger.error(f"邮件处理失败: {e}")
            self.metrics["failed_decisions"] += 1
            self.error_count += 1
            
            return {
                "success": False,
                "error": str(e),
                "action": "processing_failed",
                "timestamp": datetime.now().isoformat()
            }
    
    def _validate_email_data(self, email_data: Dict[str, Any]) -> tuple[bool, str]:
        """验证邮件数据"""
        # 支持两种字段名：email_id 或 id
        email_id = email_data.get("email_id")
        if not email_id:
            # 尝试使用 id 字段
            email_id = email_data.get("id")
            if email_id:
                # 将 id 字段的值复制到 email_id 字段，确保后续代码可以正常工作
                email_data["email_id"] = email_id
            else:
                return False, "缺少必要字段: email_id 或 id"
        
        # 提取发件人邮箱（支持多种数据结构）
        sender_email = email_data.get("sender_email")
        if not sender_email:
            # 尝试从 sender 字段中提取
            sender = email_data.get("sender")
            if sender:
                if isinstance(sender, dict):
                    # Outlook COM 结构：{"name": "...", "address": "..."}
                    if "address" in sender:
                        sender_email = sender.get("address")
                    # Graph API 结构：{"emailAddress": {"address": "...", "name": "..."}}
                    elif "emailAddress" in sender and isinstance(sender["emailAddress"], dict):
                        sender_email = sender["emailAddress"].get("address")
                    # 其他可能的结构
                    elif "email" in sender:
                        sender_email = sender.get("email")
                elif isinstance(sender, str) and "@" in sender:
                    # 直接是邮箱字符串
                    sender_email = sender
            
            if sender_email:
                # 将提取的发件人邮箱设置到 email_data 中，确保后续代码可以正常工作
                email_data["sender_email"] = sender_email
            else:
                return False, "缺少必要字段: sender_email 或有效的 sender 字段"
        
        # 检查发件人邮箱格式
        if "@" not in sender_email:
            return False, "发件人邮箱格式无效"
        
        # 检查主题字段
        subject = email_data.get("subject", "")
        if not subject:
            return False, "缺少必要字段: subject"
        
        # 检查邮件内容
        body = email_data.get("body", "")
        if not body:
            return False, "缺少必要字段: body"
        
        # 处理 body 字段可能是字典的情况
        if isinstance(body, dict):
            body = body.get("content", "")
        
        if len(str(body).strip()) < 5:
            return False, "邮件内容过短"
        
        return True, "验证通过"
    
    def _handle_interruption(self, sender_email: str, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """处理中断"""
        try:
            # 使用中断处理器处理
            interruption_result = self.interruption_handler.handle_interruption(
                sender_email, email_data
            )
            
            if interruption_result["success"]:
                # 如果中断处理建议重新评估，执行重新评估
                if interruption_result.get("needs_reassessment", False):
                    reassessment_result = self._reassess_sender_emails(sender_email, email_data)
                    interruption_result["reassessment"] = reassessment_result
            
            return {
                "success": True,
                "action": "interruption_handled",
                "interruption_result": interruption_result,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"中断处理失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "action": "interruption_failed",
                "timestamp": datetime.now().isoformat()
            }
    
    def _reassess_sender_emails(self, sender_email: str, new_email_data: Dict[str, Any]) -> Dict[str, Any]:
        """重新评估同一发件人的所有邮件"""
        try:
            # 使用动态调度器重新评估
            reassessment_result = self.dynamic_scheduler.reassess_existing_emails(
                sender_email, new_email_data
            )
            
            if reassessment_result["success"]:
                # 为每个调整的邮件安排重新评估任务
                adjusted_ids = reassessment_result.get("adjusted_emails", [])
                for queue_id in adjusted_ids:
                    # 安排重新评估任务（立即执行）
                    task_id = f"reassess_{queue_id}_{datetime.now().timestamp()}"
                    
                    # 这里可以安排一个立即执行的任务来更新队列状态
                    # 暂时记录日志
                    logger.info(f"邮件 {queue_id} 需要重新评估，发件人: {sender_email}")
            
            return reassessment_result
            
        except Exception as e:
            logger.error(f"重新评估失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "reassessed_count": 0,
                "adjusted_emails": []
            }
    
    def _handle_reply_task(self, task_meta) -> Dict[str, Any]:
        """处理回复任务"""
        try:
            queue_id = task_meta.queue_id
            if not queue_id:
                logger.error(f"回复任务缺少队列ID，任务元数据: {task_meta}")
                raise ValueError("任务缺少队列ID")
            
            logger.info(f"开始处理回复任务，队列ID: {queue_id}, 任务ID: {task_meta.task_id}")
            
            # 从队列获取邮件信息
            pending_emails = self.queue_manager.get_pending_emails()
            logger.debug(f"获取到 {len(pending_emails)} 个待处理邮件")
            
            target_email = None
            email_found = False
            
            for i, email in enumerate(pending_emails):
                email_id = email.get("id")
                logger.debug(f"检查邮件 {i+1}: ID={email_id}, 队列ID={queue_id}")
                if str(email_id) == str(queue_id):
                    target_email = email
                    email_found = True
                    logger.info(f"找到匹配的邮件，ID: {email_id}, 主题: {email.get('subject', '无主题')}")
                    break
            
            if not target_email:
                logger.error(f"队列中未找到邮件: {queue_id}")
                logger.error(f"待处理邮件列表中的ID: {[email.get('id') for email in pending_emails]}")
                raise ValueError(f"队列中未找到邮件: {queue_id}")
            
            # 这里应该调用实际的邮件回复逻辑
            # 暂时模拟回复成功
            logger.info(f"执行回复任务，队列ID: {queue_id}, 主题: {target_email.get('subject', '无主题')}")
            
            # 更新队列状态为已发送
            update_result = self.queue_manager.update_status(
                queue_id,
                "sent",
                actual_reply_time=datetime.now(),
                reply_content="自动回复内容（模拟）"
            )
            
            logger.info(f"队列状态更新结果: {update_result}")
            
            return {
                "success": True,
                "queue_id": queue_id,
                "action": "email_replied",
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"回复任务执行失败: {e}", exc_info=True)
            raise
    
    def _handle_reassess_task(self, task_meta) -> Dict[str, Any]:
        """处理重新评估任务"""
        try:
            queue_id = task_meta.queue_id
            logger.info(f"执行重新评估任务，队列ID: {queue_id}")
            
            # 这里可以实现具体的重新评估逻辑
            # 暂时返回成功
            return {
                "success": True,
                "queue_id": queue_id,
                "action": "reassessed",
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"重新评估任务执行失败: {e}")
            raise
    
    def _handle_health_check(self, task_meta) -> Dict[str, Any]:
        """处理健康检查任务"""
        return self._perform_health_check()
    
    def _perform_health_check(self) -> Dict[str, Any]:
        """执行健康检查"""
        try:
            self.last_health_check = datetime.now()
            
            # 检查各组件状态
            components_status = {
                "decision_model": True,  # 假设正常
                "queue_manager": self._check_queue_manager(),
                "task_scheduler": self.task_scheduler.scheduler.running if hasattr(self.task_scheduler, 'scheduler') else False,
                "dynamic_scheduler": True,
                "ai_integrator": True
            }
            
            # 获取系统统计
            system_stats = self.get_system_stats()
            
            # 检查错误计数
            has_errors = self.error_count > 0
            
            health_status = {
                "timestamp": datetime.now().isoformat(),
                "system_status": self.system_status,
                "components_status": components_status,
                "has_errors": has_errors,
                "error_count": self.error_count,
                "system_stats": system_stats,
                "overall_health": "healthy" if all(components_status.values()) and not has_errors else "degraded"
            }
            
            logger.debug(f"健康检查完成: {health_status['overall_health']}")
            return health_status
            
        except Exception as e:
            logger.error(f"健康检查失败: {e}")
            return {
                "timestamp": datetime.now().isoformat(),
                "system_status": "error",
                "error": str(e),
                "overall_health": "unhealthy"
            }
    
    def _check_queue_manager(self) -> bool:
        """检查队列管理器状态"""
        try:
            # 尝试执行简单查询
            stats = self.queue_manager.get_queue_stats()
            return isinstance(stats, dict)
        except:
            return False
    
    def _update_decision_time_metric(self, new_time_ms: float):
        """更新决策时间指标"""
        current_avg = self.metrics["avg_decision_time_ms"]
        total_processed = self.metrics["total_emails_processed"]
        
        # 计算新的平均值
        if total_processed > 0:
            new_avg = (current_avg * (total_processed - 1) + new_time_ms) / total_processed
            self.metrics["avg_decision_time_ms"] = new_avg
    
    def get_system_stats(self) -> Dict[str, Any]:
        """
        获取系统统计信息
        
        Returns:
            系统统计字典
        """
        # 获取各组件统计
        queue_stats = self.queue_manager.get_queue_stats()
        scheduler_stats = self.task_scheduler.get_scheduler_stats()
        
        # 合并统计
        stats = {
            "metrics": self.metrics,
            "queue_stats": queue_stats,
            "scheduler_stats": scheduler_stats,
            "system_status": self.system_status,
            "error_count": self.error_count,
            "last_health_check": self.last_health_check.isoformat(),
            "uptime": self._get_uptime() if hasattr(self, '_start_time') else "unknown",
            "timestamp": datetime.now().isoformat()
        }
        
        return stats
    
    def _get_uptime(self) -> str:
        """获取系统运行时间"""
        if hasattr(self, '_start_time'):
            uptime = datetime.now() - self._start_time
            days = uptime.days
            hours, remainder = divmod(uptime.seconds, 3600)
            minutes, seconds = divmod(remainder, 60)
            
            if days > 0:
                return f"{days}d {hours}h {minutes}m"
            elif hours > 0:
                return f"{hours}h {minutes}m"
            else:
                return f"{minutes}m {seconds}s"
        return "unknown"
    
    def get_pending_tasks(self, account_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        获取待处理任务
        
        Args:
            account_id: 账户ID（可选）
            
        Returns:
            任务列表
        """
        return self.task_scheduler.get_pending_tasks(account_id)
    
    def cancel_task(self, task_id: str) -> bool:
        """
        取消任务
        
        Args:
            task_id: 任务ID
            
        Returns:
            是否成功取消
        """
        return self.task_scheduler.cancel_task(task_id)
    
    def reschedule_task(self, task_id: str, new_time: datetime) -> bool:
        """
        重新安排任务
        
        Args:
            task_id: 任务ID
            new_time: 新的计划时间
            
        Returns:
            是否成功重新安排
        """
        return self.task_scheduler.reschedule_task(task_id, new_time)
    
    def force_process_email(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        强制处理邮件（绕过某些检查）
        
        Args:
            email_data: 邮件数据
            
        Returns:
            处理结果
        """
        logger.warning("强制处理邮件，跳过某些检查")
        
        # 设置强制处理标志
        email_data["force_process"] = True
        
        # 调用标准处理流程
        return self.process_email(email_data)
    
    def cleanup_old_data(self, days_old: int = 30):
        """
        清理旧数据
        
        Args:
            days_old: 保留天数
        """
        try:
            # 清理队列中的旧记录
            self.queue_manager.cleanup_old_records(days_old)
            
            # 清理任务元数据中的旧记录
            self.task_scheduler.cleanup_old_tasks(days_old)
            
            logger.info(f"已清理超过 {days_old} 天的旧数据")
            
        except Exception as e:
            logger.error(f"清理旧数据失败: {e}")
    
    def export_system_state(self) -> Dict[str, Any]:
        """
        导出系统状态
        
        Returns:
            系统状态字典
        """
        try:
            state = {
                "system_stats": self.get_system_stats(),
                "pending_tasks": self.get_pending_tasks(),
                "queue_stats": self.queue_manager.get_queue_stats(),
                "scheduler_stats": self.task_scheduler.get_scheduler_stats(),
                "metrics": self.metrics,
                "export_timestamp": datetime.now().isoformat(),
                "version": "1.0.0"
            }
            
            return state
            
        except Exception as e:
            logger.error(f"导出系统状态失败: {e}")
            return {"error": str(e)}
    
    def import_system_state(self, state_data: Dict[str, Any]) -> bool:
        """
        导入系统状态
        
        Args:
            state_data: 系统状态数据
            
        Returns:
            是否成功导入
        """
        try:
            # 这里可以实现状态导入逻辑
            # 暂时只记录日志
            logger.info(f"导入系统状态，时间戳: {state_data.get('export_timestamp', 'unknown')}")
            return True
            
        except Exception as e:
            logger.error(f"导入系统状态失败: {e}")
            return False
    
    def process_due_tasks(self, limit: int = 10) -> int:
        """
        处理到期的延时回复任务
        
        Args:
            limit: 最大处理任务数量
            
        Returns:
            处理的任务数量
        """
        try:
            logger.info(f"开始处理到期任务，限制: {limit}")
            
            # 获取到期的任务
            pending_tasks = self.task_scheduler.get_pending_tasks()
            
            # 过滤出到期的任务（计划时间已过）
            current_time = datetime.now()
            due_tasks = []
            
            for task in pending_tasks:
                scheduled_time_str = task.get("scheduled_time")
                if scheduled_time_str:
                    try:
                        scheduled_time = datetime.fromisoformat(scheduled_time_str.replace('Z', '+00:00'))
                        if scheduled_time <= current_time:
                            due_tasks.append(task)
                    except Exception as e:
                        logger.warning(f"解析任务计划时间失败: {scheduled_time_str}, 错误: {e}")
                        # 如果无法解析时间，也认为是到期任务
                        due_tasks.append(task)
            
            # 限制处理数量
            tasks_to_process = due_tasks[:limit]
            processed_count = 0
            
            logger.info(f"找到 {len(due_tasks)} 个到期任务，将处理 {len(tasks_to_process)} 个")
            
            # 处理每个到期任务
            for task in tasks_to_process:
                task_id = task.get("task_id")
                if not task_id:
                    continue
                    
                try:
                    # 强制立即执行任务
                    success = self.task_scheduler.force_execute_task(task_id)
                    if success:
                        processed_count += 1
                        logger.info(f"任务执行成功: {task_id}")
                    else:
                        logger.warning(f"任务执行失败: {task_id}")
                        
                except Exception as e:
                    logger.error(f"处理任务 {task_id} 时发生异常: {e}")
                    # 继续处理下一个任务
            
            logger.info(f"到期任务处理完成，共处理 {processed_count} 个任务")
            return processed_count
            
        except Exception as e:
            logger.error(f"处理到期任务失败: {e}")
            return 0


if __name__ == "__main__":
    # 简单测试
    print("DelayedReplyIntegrator 模块导入成功")
    print("主要功能:")
    print("- process_email: 处理新邮件")
    print("- start/stop: 启动/停止系统")
    print("- get_system_stats: 获取系统统计")
    print("- get_pending_tasks: 获取待处理任务")
    print("- process_due_tasks: 处理到期任务")
    
    # 创建测试实例
    integrator = DelayedReplyIntegrator("data/email_history.db")
    print(f"集成器初始化完成，数据库: {integrator.db_path}")
    
    # 测试邮件数据
    test_email = {
        "email_id": "test_123",
        "sender_email": "test@example.com",
        "sender_name": "测试用户",
        "subject": "测试邮件主题",
        "body": "这是一封测试邮件内容",
        "received_time": datetime.now().isoformat()
    }
    
    print(f"测试邮件数据准备完成")
    print("注意：实际测试需要启动系统并配置相关组件")