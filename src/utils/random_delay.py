#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
随机延迟管理器
为邮件回复添加随机延迟，防止被识别为垃圾邮件
"""

import random
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class DelayHistory:
    """延迟历史记录"""
    sender_id: str
    last_delayed_time: datetime
    delay_seconds: int
    consecutive_delays: int = 0


class RandomDelayManager:
    """随机延迟管理器"""
    
    def __init__(self):
        """初始化随机延迟管理器"""
        self.delay_history: Dict[str, DelayHistory] = {}
        self.last_reset_time = datetime.now()
    
    @staticmethod
    def calculate_random_seconds(min_seconds: int, max_seconds: int) -> int:
        """
        计算随机延迟秒数
        
        Args:
            min_seconds: 最小延迟秒数
            max_seconds: 最大延迟秒数
            
        Returns:
            随机延迟秒数
        """
        if min_seconds < 0 or max_seconds < 0:
            raise ValueError("延迟秒数不能为负数")
        
        if min_seconds >= max_seconds:
            logger.debug(f"最小延迟 ({min_seconds}) 大于等于最大延迟 ({max_seconds})，使用最小延迟")
            return min_seconds
        
        return random.randint(min_seconds, max_seconds)
    
    def apply_random_delay(
        self,
        scheduled_time: datetime,
        priority: str,
        config: Dict[str, Any],
        sender_id: Optional[str] = None,
        email_id: Optional[str] = None
    ) -> Tuple[datetime, int]:
        """
        应用随机延迟到计划时间
        
        Args:
            scheduled_time: 原计划时间
            priority: 优先级 (high/medium/low)
            config: 随机延迟配置
            sender_id: 发件人ID（可选）
            email_id: 邮件ID（可选，用于日志）
            
        Returns:
            (新时间, 延迟秒数)
        """
        # 检查是否启用随机延迟
        if not config.get("enable_random_delay", True):
            return scheduled_time, 0
        
        # 检查是否应该应用延迟
        if not self._should_apply_delay(config, priority, sender_id, scheduled_time):
            return scheduled_time, 0
        
        try:
            # 获取延迟范围
            delay_range = self._get_delay_range(priority, config)
            min_seconds = delay_range["min"]
            max_seconds = delay_range["max"]
            
            # 检查最大连续延迟限制
            if sender_id and sender_id in self.delay_history:
                history = self.delay_history[sender_id]
                max_consecutive = config.get("max_consecutive_delay", 60)
                if history.consecutive_delays >= 3:  # 连续3次后开始限制
                    # 减少延迟范围
                    reduction_factor = 0.5
                    min_seconds = int(min_seconds * reduction_factor)
                    max_seconds = int(max_seconds * reduction_factor)
                    logger.debug(f"发件人 {sender_id} 连续延迟次数过多，减少延迟范围")
            
            # 计算随机延迟
            delay_seconds = self.calculate_random_seconds(min_seconds, max_seconds)
            
            # 应用延迟
            new_time = scheduled_time + timedelta(seconds=delay_seconds)
            
            # 更新历史记录
            if sender_id:
                self._update_delay_history(sender_id, new_time, delay_seconds)
            
            # 记录日志
            self._log_delay_application(
                email_id=email_id,
                sender_id=sender_id,
                original_time=scheduled_time,
                new_time=new_time,
                delay_seconds=delay_seconds,
                priority=priority,
                delay_range=delay_range
            )
            
            return new_time, delay_seconds
            
        except Exception as e:
            logger.error(f"应用随机延迟失败: {e}")
            # 失败时返回原时间
            return scheduled_time, 0
    
    def _should_apply_delay(
        self,
        config: Dict[str, Any],
        priority: str,
        sender_id: Optional[str] = None,
        scheduled_time: Optional[datetime] = None
    ) -> bool:
        """
        判断是否应该应用随机延迟
        
        Args:
            config: 随机延迟配置
            priority: 优先级
            sender_id: 发件人ID
            scheduled_time: 计划时间（用于冷却时间检查）
            
        Returns:
            是否应该应用延迟
        """
        # 检查是否启用
        if not config.get("enable_random_delay", True):
            return False
        
        # 检查同一发件人冷却时间
        if sender_id and sender_id in self.delay_history:
            history = self.delay_history[sender_id]
            cooldown_seconds = config.get("same_sender_cooldown", 300)
            
            # 使用计划时间或当前时间进行比较
            reference_time = scheduled_time if scheduled_time else datetime.now()
            time_since_last = (reference_time - history.last_delayed_time).total_seconds()
            
            if time_since_last < cooldown_seconds:
                logger.debug(f"发件人 {sender_id} 仍在冷却期内 ({time_since_last:.1f}秒 < {cooldown_seconds}秒)，跳过延迟")
                return False
        
        # 检查是否排除高优先级（可选）
        exclude_high_priority = config.get("exclude_high_priority", False)
        if exclude_high_priority and priority == "high":
            logger.debug(f"高优先级邮件排除随机延迟")
            return False
        
        return True
    
    def _get_delay_range(self, priority: str, config: Dict[str, Any]) -> Dict[str, int]:
        """
        获取指定优先级的延迟范围
        
        Args:
            priority: 优先级
            config: 随机延迟配置
            
        Returns:
            包含 min 和 max 的字典
        """
        # 获取优先级范围配置
        priority_ranges = config.get("priority_based_ranges", {})
        
        if priority in priority_ranges:
            range_config = priority_ranges[priority]
            if isinstance(range_config, dict) and "min" in range_config and "max" in range_config:
                return {
                    "min": range_config["min"],
                    "max": range_config["max"]
                }
        
        # 使用默认范围
        return {
            "min": config.get("default_min_seconds", 5),
            "max": config.get("default_max_seconds", 30)
        }
    
    def _update_delay_history(
        self,
        sender_id: str,
        delayed_time: datetime,
        delay_seconds: int
    ):
        """
        更新延迟历史记录
        
        Args:
            sender_id: 发件人ID
            delayed_time: 延迟后的时间
            delay_seconds: 延迟秒数
        """
        if sender_id in self.delay_history:
            history = self.delay_history[sender_id]
            # 检查是否连续延迟（间隔小于5分钟）
            time_diff = (delayed_time - history.last_delayed_time).total_seconds()
            if time_diff < 300:  # 5分钟
                history.consecutive_delays += 1
            else:
                history.consecutive_delays = 1
            
            history.last_delayed_time = delayed_time
            history.delay_seconds = delay_seconds
        else:
            self.delay_history[sender_id] = DelayHistory(
                sender_id=sender_id,
                last_delayed_time=delayed_time,
                delay_seconds=delay_seconds,
                consecutive_delays=1
            )
        
        # 定期清理历史记录（超过1小时）
        self._cleanup_old_history()
    
    def _cleanup_old_history(self):
        """清理过期的历史记录"""
        current_time = datetime.now()
        expired_senders = []
        
        for sender_id, history in self.delay_history.items():
            # 如果超过1小时没有活动，清理
            if (current_time - history.last_delayed_time).total_seconds() > 3600:
                expired_senders.append(sender_id)
        
        for sender_id in expired_senders:
            del self.delay_history[sender_id]
        
        # 每小时重置一次连续计数
        if (current_time - self.last_reset_time).total_seconds() > 3600:
            for history in self.delay_history.values():
                history.consecutive_delays = max(0, history.consecutive_delays - 1)
            self.last_reset_time = current_time
    
    def _log_delay_application(
        self,
        email_id: Optional[str],
        sender_id: Optional[str],
        original_time: datetime,
        new_time: datetime,
        delay_seconds: int,
        priority: str,
        delay_range: Dict[str, int]
    ):
        """
        记录延迟应用日志
        
        Args:
            email_id: 邮件ID
            sender_id: 发件人ID
            original_time: 原时间
            new_time: 新时间
            delay_seconds: 延迟秒数
            priority: 优先级
            delay_range: 延迟范围
        """
        log_message = (
            f"应用随机延迟: {delay_seconds}秒 "
            f"(范围: {delay_range['min']}-{delay_range['max']}秒, "
            f"优先级: {priority})"
        )
        
        if email_id:
            log_message += f", 邮件ID: {email_id}"
        
        if sender_id:
            log_message += f", 发件人: {sender_id}"
        
        log_message += (
            f", 原时间: {original_time.strftime('%Y-%m-%d %H:%M:%S')}, "
            f"新时间: {new_time.strftime('%Y-%m-%d %H:%M:%S')}"
        )
        
        logger.info(log_message)
    
    def reset_history(self):
        """重置历史记录"""
        self.delay_history.clear()
        self.last_reset_time = datetime.now()
        logger.info("随机延迟历史记录已重置")
    
    def get_history_summary(self) -> Dict[str, Any]:
        """获取历史记录摘要"""
        total_delays = len(self.delay_history)
        recent_delays = 0
        current_time = datetime.now()
        
        for history in self.delay_history.values():
            if (current_time - history.last_delayed_time).total_seconds() < 3600:
                recent_delays += 1
        
        return {
            "total_senders": total_delays,
            "recent_senders": recent_delays,
            "history_entries": [
                {
                    "sender_id": h.sender_id,
                    "last_delayed_time": h.last_delayed_time.isoformat(),
                    "consecutive_delays": h.consecutive_delays
                }
                for h in self.delay_history.values()
            ]
        }


# 全局实例
_random_delay_manager = None


def get_random_delay_manager() -> RandomDelayManager:
    """获取随机延迟管理器单例实例"""
    global _random_delay_manager
    if _random_delay_manager is None:
        _random_delay_manager = RandomDelayManager()
    return _random_delay_manager


def apply_random_delay_to_time(
    scheduled_time: datetime,
    priority: str,
    config: Dict[str, Any],
    sender_id: Optional[str] = None,
    email_id: Optional[str] = None
) -> Tuple[datetime, int]:
    """
    便捷函数：应用随机延迟到时间
    
    Args:
        scheduled_time: 原计划时间
        priority: 优先级
        config: 随机延迟配置
        sender_id: 发件人ID
        email_id: 邮件ID
        
    Returns:
        (新时间, 延迟秒数)
    """
    manager = get_random_delay_manager()
    return manager.apply_random_delay(
        scheduled_time=scheduled_time,
        priority=priority,
        config=config,
        sender_id=sender_id,
        email_id=email_id
    )


def should_apply_random_delay(
    strategy: str,
    config: Dict[str, Any]
) -> bool:
    """
    判断是否应该应用随机延迟（基于策略）
    
    Args:
        strategy: 回复策略 (immediate/scheduled)
        config: 随机延迟配置
        
    Returns:
        是否应该应用延迟
    """
    if not config.get("enable_random_delay", True):
        return False
    
    # 检查是否排除立即回复
    exclude_immediate = config.get("exclude_immediate_replies", True)
    if exclude_immediate and strategy == "immediate":
        return False
    
    return True


if __name__ == "__main__":
    # 测试代码
    import sys
    sys.path.append("../../")
    
    # 设置日志
    logging.basicConfig(level=logging.DEBUG)
    
    print("测试 RandomDelayManager")
    
    # 测试配置
    test_config = {
        "enable_random_delay": True,
        "default_min_seconds": 5,
        "default_max_seconds": 30,
        "priority_based_ranges": {
            "high": {"min": 0, "max": 5},
            "medium": {"min": 5, "max": 15},
            "low": {"min": 15, "max": 30}
        },
        "exclude_immediate_replies": True,
        "max_consecutive_delay": 60,
        "same_sender_cooldown": 300
    }
    
    # 创建管理器
    manager = RandomDelayManager()
    
    # 测试随机延迟计算
    print("\n1. 测试随机延迟计算:")
    for i in range(5):
        delay = manager.calculate_random_seconds(5, 30)
        print(f"  随机延迟 {i+1}: {delay}秒")
    
    # 测试应用延迟
    print("\n2. 测试应用延迟:")
    test_time = datetime.now()
    print(f"  原时间: {test_time}")
    
    new_time, delay_seconds = manager.apply_random_delay(
        scheduled_time=test_time,
        priority="medium",
        config=test_config,
        sender_id="test_sender@example.com",
        email_id="test_email_001"
    )
    
    print(f"  新时间: {new_time}")
    print(f"  延迟秒数: {delay_seconds}")
    
    # 测试历史记录
    print("\n3. 测试历史记录:")
    summary = manager.get_history_summary()
    print(f"  历史摘要: {summary}")
    
    # 测试便捷函数
    print("\n4. 测试便捷函数:")
    test_time2 = datetime.now()
    new_time2, delay2 = apply_random_delay_to_time(
        scheduled_time=test_time2,
        priority="high",
        config=test_config,
        sender_id="test_sender2@example.com"
    )
    print(f"  便捷函数结果: 延迟 {delay2}秒")
    
    # 测试策略判断
    print("\n5. 测试策略判断:")
    print(f"  立即回复是否应用延迟: {should_apply_random_delay('immediate', test_config)}")
    print(f"  调度回复是否应用延迟: {should_apply_random_delay('scheduled', test_config)}")
    
    print("\n随机延迟管理器测试完成")