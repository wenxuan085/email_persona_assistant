#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
动态回复调度器
集成多因素决策模型，支持两种回复模式：
- 即时回复：紧急邮件立即回复
- AI调度回复：非紧急邮件根据多因素决策安排回复时间
"""

import logging
from typing import Dict, Any, Optional, Tuple
from datetime import datetime, timedelta

from .multi_factor_decision_model_fixed import MultiFactorDecisionModel, DecisionFactors
from .queue_manager import QueueManager
from .reply_strategy_config import ReplyStrategyConfig
# 修复导入问题：使用更灵活的方法
import sys
import os

# 尝试多种导入方式
try:
    # 方式1：尝试从 src.utils 导入
    from src.utils.random_delay import apply_random_delay_to_time, should_apply_random_delay
except ImportError:
    try:
        # 方式2：尝试从 ..utils 导入（相对导入）
        from ..utils.random_delay import apply_random_delay_to_time, should_apply_random_delay
    except ImportError:
        try:
            # 方式3：尝试从 utils 导入（如果 sys.path 已设置）
            from utils.random_delay import apply_random_delay_to_time, should_apply_random_delay
        except ImportError:
            # 方式4：尝试直接添加路径并导入
            # 获取当前文件的目录
            current_dir = os.path.dirname(os.path.abspath(__file__))
            # 获取项目根目录（src的父目录）
            project_root = os.path.dirname(current_dir)
            # 添加 utils 目录到 sys.path
            utils_path = os.path.join(project_root, "utils")
            if utils_path not in sys.path:
                sys.path.insert(0, utils_path)
            # 再次尝试导入
            from random_delay import apply_random_delay_to_time, should_apply_random_delay

logger = logging.getLogger(__name__)


class DynamicReplyScheduler:
    """动态回复调度器"""
    
    def __init__(self, db_path: str, account_id: str = "default", persona_engine=None):
        """
        初始化动态回复调度器
        
        Args:
            db_path: 数据库文件路径
            account_id: 账户标识符
            persona_engine: 人设引擎实例
        """
        self.db_path = db_path
        self.account_id = account_id
        
        # 初始化组件
        self.decision_model = MultiFactorDecisionModel(db_path, persona_engine)
        self.queue_manager = QueueManager(db_path, account_id)
        self.strategy_config = ReplyStrategyConfig()
        
        # 缓存决策结果
        self.decision_cache = {}
        self.cache_ttl = 300  # 5分钟缓存
        
        logger.info(f"动态回复调度器初始化完成，账户: {account_id}")
    
    def decide_reply_strategy(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        决定回复策略
        
        Args:
            email_data: 邮件数据
            
        Returns:
            {
                "strategy": "immediate" | "scheduled",
                "reason": "决策原因",
                "scheduled_time": "2023-12-01 14:30:00" (仅当strategy为scheduled时),
                "priority": "high" | "medium" | "low",
                "decision_factors": DecisionFactors对象
            }
        """
        # 检查缓存
        cache_key = self._get_cache_key(email_data)
        if cache_key in self.decision_cache:
            cached_decision = self.decision_cache[cache_key]
            if datetime.now().timestamp() - cached_decision["timestamp"] < self.cache_ttl:
                logger.debug(f"使用缓存决策: {cache_key}")
                return cached_decision["decision"]
        
        try:
            # 使用多因素决策模型
            decision_factors = self.decision_model.make_decision(email_data)
            
            # 获取策略配置
            strategy_config = self.strategy_config.get_strategy(self.account_id)
            
            # 决定回复策略
            strategy_result = self._apply_strategy_rules(decision_factors, strategy_config, email_data)
            strategy_result["decision_factors"] = decision_factors
            
            # 缓存决策结果
            self.decision_cache[cache_key] = {
                "timestamp": datetime.now().timestamp(),
                "decision": strategy_result
            }
            
            logger.info(f"回复策略决策完成: {strategy_result['strategy']}，原因: {strategy_result['reason']}")
            return strategy_result
            
        except Exception as e:
            logger.error(f"回复策略决策失败: {e}")
            # 回退策略：使用默认配置
            return self._get_fallback_strategy(email_data)
    
    def _apply_strategy_rules(self, decision_factors: DecisionFactors,
                             strategy_config: Dict[str, Any],
                             email_data: Dict[str, Any]) -> Dict[str, Any]:
        """应用策略规则决定回复策略"""
        
        # 规则1：紧急程度极高 -> 立即回复
        if decision_factors.urgency_score >= 0.9 or decision_factors.time_sensitive:
            result = {
                "strategy": "immediate",
                "reason": f"邮件紧急程度极高({decision_factors.urgency_score:.2f})，需要立即回复",
                "priority": "high"
            }
        
        # 规则2：发件人重要性极高 -> 立即回复
        elif decision_factors.sender_importance >= 0.9:
            result = {
                "strategy": "immediate",
                "reason": f"发件人重要性极高({decision_factors.sender_importance:.2f})，需要立即回复",
                "priority": "high"
            }
        
        # 规则3：检查是否在即时回复白名单中
        elif self._is_in_immediate_whitelist(email_data.get("sender_email", "")):
            result = {
                "strategy": "immediate",
                "reason": "发件人在即时回复白名单中",
                "priority": "high"
            }
        
        # 规则4：检查是否触发即时回复关键词
        elif self._has_immediate_keywords(email_data):
            result = {
                "strategy": "immediate",
                "reason": "邮件包含即时回复关键词",
                "priority": "high"
            }
        
        # 规则5：使用AI决策安排回复时间
        else:
            suggested_time = self.decision_model.suggest_reply_time(email_data)
            
            result = {
                "strategy": "scheduled",
                "reason": suggested_time["reason"],
                "scheduled_time": suggested_time["suggested_time"],
                "priority": suggested_time["priority"],
                "delay_hours": suggested_time["delay_hours"]
            }
        
        # 应用随机延迟（如果是调度回复）
        if result["strategy"] == "scheduled":
            result = self._apply_random_delay(result, email_data, strategy_config)
        
        return result
    
    def _apply_random_delay(self, strategy_result: Dict[str, Any],
                           email_data: Dict[str, Any],
                           strategy_config: Dict[str, Any]) -> Dict[str, Any]:
        """应用随机延迟到策略结果"""
        # 获取随机延迟配置
        random_delay_config = strategy_config.get("random_delay_config", {})
        
        # 检查是否应该应用延迟
        if not should_apply_random_delay(strategy_result["strategy"], random_delay_config):
            return strategy_result
        
        try:
            # 解析计划时间
            scheduled_time = datetime.strptime(strategy_result["scheduled_time"], "%Y-%m-%d %H:%M:%S")
            priority = strategy_result.get("priority", "medium")
            sender_id = email_data.get("sender_email")
            email_id = email_data.get("email_id")
            
            # 应用随机延迟
            new_time, delay_seconds = apply_random_delay_to_time(
                scheduled_time=scheduled_time,
                priority=priority,
                config=random_delay_config,
                sender_id=sender_id,
                email_id=email_id
            )
            
            # 如果应用了延迟，更新结果
            if delay_seconds > 0:
                strategy_result["scheduled_time"] = new_time.strftime("%Y-%m-%d %H:%M:%S")
                strategy_result["random_delay_applied"] = True
                strategy_result["random_delay_seconds"] = delay_seconds
                strategy_result["original_scheduled_time"] = scheduled_time.strftime("%Y-%m-%d %H:%M:%S")
                
                # 更新原因说明
                original_reason = strategy_result.get("reason", "")
                strategy_result["reason"] = f"{original_reason}（添加随机延迟 {delay_seconds}秒）"
                
                # 记录日志
                logger.info(
                    f"应用随机延迟: {delay_seconds}秒, "
                    f"原时间: {scheduled_time.strftime('%Y-%m-%d %H:%M:%S')}, "
                    f"新时间: {new_time.strftime('%Y-%m-%d %H:%M:%S')}, "
                    f"优先级: {priority}, 邮件ID: {email_id or 'unknown'}"
                )
            else:
                strategy_result["random_delay_applied"] = False
                strategy_result["random_delay_seconds"] = 0
            
        except Exception as e:
            logger.error(f"应用随机延迟失败: {e}")
            strategy_result["random_delay_applied"] = False
            strategy_result["random_delay_error"] = str(e)
            # 失败时返回原结果
        
        return strategy_result
    
    def _is_in_immediate_whitelist(self, sender_email: str) -> bool:
        """检查发件人是否在即时回复白名单中"""
        # 这里可以集成现有的白名单系统
        # 暂时返回False，后续可以扩展
        return False
    
    def _has_immediate_keywords(self, email_data: Dict[str, Any]) -> bool:
        """检查邮件是否包含即时回复关键词"""
        immediate_keywords = [
            "紧急", "urgent", "asap", "立即", "马上", "急事",
            "救命", "help", "emergency", "critical", "重要通知"
        ]
        
        subject = email_data.get("subject", "").lower()
        body = self._extract_body(email_data).lower()
        
        for keyword in immediate_keywords:
            if keyword.lower() in subject or keyword.lower() in body:
                return True
        
        return False
    
    def _extract_body(self, email_data: Dict[str, Any]) -> str:
        """从邮件数据中提取正文内容"""
        body_data = email_data.get("body", {})
        if isinstance(body_data, dict):
            return body_data.get("content", "")
        else:
            return str(body_data)
    
    def _get_cache_key(self, email_data: Dict[str, Any]) -> str:
        """生成缓存键"""
        sender_email = email_data.get("sender_email", "")
        subject = email_data.get("subject", "")[:50]
        received_time = email_data.get("received_time", "")
        
        return f"{self.account_id}:{sender_email}:{subject}:{received_time}"
    
    def _get_fallback_strategy(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """获取回退策略"""
        # 默认策略：安排在未来24-48小时内回复
        default_delay = 36  # 小时
        scheduled_time = datetime.now() + timedelta(hours=default_delay)
        
        return {
            "strategy": "scheduled",
            "reason": "决策失败，使用默认调度策略",
            "scheduled_time": scheduled_time.strftime("%Y-%m-%d %H:%M:%S"),
            "priority": "medium",
            "delay_hours": default_delay
        }
    
    def execute_strategy(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        执行回复策略
        
        Args:
            email_data: 邮件数据
            
        Returns:
            {
                "success": True/False,
                "action": "immediate_reply" | "added_to_queue" | "marked_urgent",
                "queue_id": 123 (仅当added_to_queue时),
                "reply_time": "2023-12-01 14:30:00" (仅当scheduled时),
                "message": "执行结果描述"
            }
        """
        try:
            # 决定回复策略
            strategy = self.decide_reply_strategy(email_data)
            
            if strategy["strategy"] == "immediate":
                # 立即回复逻辑
                result = self._execute_immediate_reply(email_data, strategy)
                return result
                
            elif strategy["strategy"] == "scheduled":
                # 调度回复逻辑
                result = self._execute_scheduled_reply(email_data, strategy)
                return result
                
            else:
                raise ValueError(f"未知的回复策略: {strategy['strategy']}")
                
        except Exception as e:
            logger.error(f"执行回复策略失败: {e}")
            return {
                "success": False,
                "action": "error",
                "message": f"执行失败: {str(e)}"
            }
    
    def _execute_immediate_reply(self, email_data: Dict[str, Any], strategy: Dict[str, Any]) -> Dict[str, Any]:
        """执行立即回复策略"""
        # 这里应该调用实际的回复生成和发送逻辑
        # 暂时返回成功结果
        
        logger.info(f"执行立即回复: {email_data.get('subject', '无主题')}")
        
        return {
            "success": True,
            "action": "immediate_reply",
            "message": f"立即回复执行成功，优先级: {strategy.get('priority', 'high')}"
        }
    
    def _execute_scheduled_reply(self, email_data: Dict[str, Any], strategy: Dict[str, Any]) -> Dict[str, Any]:
        """执行调度回复策略"""
        try:
            # 解析计划回复时间
            scheduled_time = datetime.strptime(strategy["scheduled_time"], "%Y-%m-%d %H:%M:%S")
            
            # 确定优先级数值
            priority_map = {"high": 1, "medium": 2, "low": 3}
            priority_value = priority_map.get(strategy.get("priority", "medium"), 2)
            
            # 准备队列数据
            queue_data = {
                "email_id": email_data.get("email_id", ""),
                "sender_email": email_data.get("sender_email", ""),
                "subject": email_data.get("subject", ""),
                "body": email_data.get("body", ""),
                "received_time": email_data.get("received_time", datetime.now().isoformat()),
                "priority": priority_value
            }
            
            # 添加到队列
            queue_id = self.queue_manager.add_email(queue_data, scheduled_time)
            
            # 如果是高优先级，标记为加急
            if strategy.get("priority") == "high":
                self.queue_manager.mark_as_urgent(queue_id, strategy.get("reason", "高优先级邮件"))
            
            logger.info(f"邮件已加入队列，ID: {queue_id}，计划回复时间: {scheduled_time}")
            
            return {
                "success": True,
                "action": "added_to_queue",
                "queue_id": queue_id,
                "reply_time": strategy["scheduled_time"],
                "priority": strategy.get("priority", "medium"),
                "message": f"邮件已安排于 {strategy['scheduled_time']} 回复"
            }
            
        except Exception as e:
            logger.error(f"调度回复执行失败: {e}")
            return {
                "success": False,
                "action": "error",
                "message": f"调度失败: {str(e)}"
            }
    
    def reassess_existing_emails(self, sender_email: str, new_email_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        重新评估现有邮件（当同一发件人发送新邮件时）
        
        Args:
            sender_email: 发件人邮箱
            new_email_data: 新邮件数据
            
        Returns:
            {
                "reassessed_count": 3,
                "adjusted_emails": [123, 124, 125],
                "message": "重新评估完成"
            }
        """
        try:
            # 评估新邮件的紧急程度
            decision_factors = self.decision_model.make_decision(new_email_data)
            urgency_score = decision_factors.urgency_score
            
            # 重新评估同一发件人的所有待回复邮件
            adjusted_ids = self.queue_manager.reassess_sender_emails(sender_email, urgency_score)
            
            # 如果新邮件紧急，可能需要调整更多参数
            if urgency_score >= 0.7:
                # 获取该发件人的所有待回复邮件
                pending_emails = self.queue_manager.get_emails_by_sender(sender_email, include_sent=False)
                
                for email in pending_emails:
                    queue_id = email["id"]
                    # 动态调整优先级
                    self.queue_manager.adjust_priority_dynamically(
                        queue_id, urgency_score, decision_factors.sender_importance
                    )
            
            logger.info(f"重新评估完成，发件人: {sender_email}，调整了 {len(adjusted_ids)} 封邮件")
            
            return {
                "success": True,
                "reassessed_count": len(adjusted_ids),
                "adjusted_emails": adjusted_ids,
                "message": f"重新评估完成，调整了 {len(adjusted_ids)} 封邮件"
            }
            
        except Exception as e:
            logger.error(f"重新评估失败: {e}")
            return {
                "success": False,
                "reassessed_count": 0,
                "adjusted_emails": [],
                "message": f"重新评估失败: {str(e)}"
            }
    
    def get_scheduler_stats(self) -> Dict[str, Any]:
        """
        获取调度器统计信息
        
        Returns:
            统计字典
        """
        # 获取队列统计
        queue_stats = self.queue_manager.get_queue_stats()
        
        # 获取加急队列统计
        urgent_stats = self.queue_manager.get_urgent_queue_stats()
        
        # 缓存统计
        cache_stats = {
            "cache_size": len(self.decision_cache),
            "cache_hits": 0,  # 可以扩展实现命中率统计
            "cache_misses": 0
        }
        
        return {
            "queue_stats": queue_stats,
            "urgent_stats": urgent_stats,
            "cache_stats": cache_stats,
            "account_id": self.account_id,
            "timestamp": datetime.now().isoformat()
        }
    
    def clear_cache(self):
        """清空决策缓存"""
        self.decision_cache.clear()
        logger.info("决策缓存已清空")
    
    def validate_email_for_scheduling(self, email_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        验证邮件是否适合调度
        
        Args:
            email_data: 邮件数据
            
        Returns:
            (是否适合调度, 原因)
        """
        # 检查必要字段
        required_fields = ["email_id", "sender_email", "subject"]
        for field in required_fields:
            if not email_data.get(field):
                return False, f"缺少必要字段: {field}"
        
        # 检查发件人是否在黑名单中
        sender_email = email_data.get("sender_email", "")
        if self._is_in_blacklist(sender_email):
            return False, "发件人在黑名单中"
        
        # 检查邮件内容是否为空
        body = self._extract_body(email_data)
        if len(body.strip()) < 5:
            return False, "邮件内容过短"
        
        return True, "邮件适合调度"
    
    def _is_in_blacklist(self, sender_email: str) -> bool:
        """检查发件人是否在黑名单中"""
        # 这里可以集成现有的黑名单系统
        # 暂时返回False，后续可以扩展
        return False


if __name__ == "__main__":
    # 简单测试
    print("DynamicReplyScheduler 模块导入成功")
    print("主要功能:")
    print("- decide_reply_strategy: 决定回复策略")
    print("- execute_strategy: 执行回复策略")
    print("- reassess_existing_emails: 重新评估现有邮件")
    print("- get_scheduler_stats: 获取调度器统计")
    
    # 创建测试实例
    scheduler = DynamicReplyScheduler("data/email_history.db")
    print(f"调度器初始化完成，账户: {scheduler.account_id}")