#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
回复策略配置数据类
定义延时回复相关的配置结构
"""

import json
import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class ReplyStrategyConfig:
    """回复策略配置数据类"""
    default_mode: str = "ai_scheduled"  # "immediate" 或 "ai_scheduled"
    ai_scheduler_config: Dict[str, Any] = field(default_factory=dict)
    interruption_handling: Dict[str, Any] = field(default_factory=dict)
    queue_management: Dict[str, Any] = field(default_factory=dict)
    random_delay_config: Dict[str, Any] = field(default_factory=dict)
    
    # 默认配置值
    DEFAULT_AI_CONFIG = {
        "consider_factors": ["urgency", "sender_importance", "persona_schedule", "historical_pattern"],
        "min_delay_hours": 0.5,
        "max_delay_hours": 168,  # 7天
        "working_hours": {
            "start": "09:00",
            "end": "18:00",
            "timezone": "Asia/Shanghai"
        },
        "exclude_weekends": True,
        "exclude_holidays": True,
        "holiday_config": "festivals.json"
    }
    
    DEFAULT_INTERRUPTION = {
        "enable_reassessment": True,
        "urgency_threshold": "medium",  # low/medium/high
        "temp_reply_enabled": True,
        "max_temp_replies_per_sender": 3,
        "temp_reply_template": "default"
    }
    
    DEFAULT_QUEUE = {
        "enable_priority_queue": True,
        "priority_levels": 3,  # 1-3，1为最高优先级
        "auto_promotion_enabled": True,
        "promotion_threshold_hours": 24,
        "urgent_threshold_score": 0.7
    }
    
    DEFAULT_RANDOM_DELAY = {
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
    
    def __post_init__(self):
        """初始化后处理，填充默认值"""
        # 填充AI调度配置默认值
        for key, value in self.DEFAULT_AI_CONFIG.items():
            if key not in self.ai_scheduler_config:
                self.ai_scheduler_config[key] = value
        
        # 填充中断处理配置默认值
        for key, value in self.DEFAULT_INTERRUPTION.items():
            if key not in self.interruption_handling:
                self.interruption_handling[key] = value
        
        # 填充队列管理配置默认值
        for key, value in self.DEFAULT_QUEUE.items():
            if key not in self.queue_management:
                self.queue_management[key] = value
        
        # 填充随机延迟配置默认值
        for key, value in self.DEFAULT_RANDOM_DELAY.items():
            if key not in self.random_delay_config:
                self.random_delay_config[key] = value
        
        # 验证模式
        if self.default_mode not in ["immediate", "ai_scheduled"]:
            logger.warning(f"无效的回复模式: {self.default_mode}，使用默认值 'ai_scheduled'")
            self.default_mode = "ai_scheduled"
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "default_mode": self.default_mode,
            "ai_scheduler_config": self.ai_scheduler_config,
            "interruption_handling": self.interruption_handling,
            "queue_management": self.queue_management,
            "random_delay_config": self.random_delay_config
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'ReplyStrategyConfig':
        """从字典创建实例"""
        return cls(
            default_mode=data.get("default_mode", "ai_scheduled"),
            ai_scheduler_config=data.get("ai_scheduler_config", {}),
            interruption_handling=data.get("interruption_handling", {}),
            queue_management=data.get("queue_management", {}),
            random_delay_config=data.get("random_delay_config", {})
        )
    
    def validate(self) -> List[str]:
        """验证配置，返回错误信息列表"""
        errors = []
        
        # 验证模式
        if self.default_mode not in ["immediate", "ai_scheduled"]:
            errors.append(f"无效的回复模式: {self.default_mode}")
        
        # 验证AI配置
        if "min_delay_hours" in self.ai_scheduler_config:
            min_delay = self.ai_scheduler_config["min_delay_hours"]
            if not isinstance(min_delay, (int, float)) or min_delay < 0:
                errors.append(f"无效的最小延迟小时数: {min_delay}")
        
        if "max_delay_hours" in self.ai_scheduler_config:
            max_delay = self.ai_scheduler_config["max_delay_hours"]
            if not isinstance(max_delay, (int, float)) or max_delay < 0:
                errors.append(f"无效的最大延迟小时数: {max_delay}")
        
        # 验证工作时间
        if "working_hours" in self.ai_scheduler_config:
            wh = self.ai_scheduler_config["working_hours"]
            if not isinstance(wh, dict):
                errors.append("working_hours 必须是字典")
            else:
                if "start" not in wh or "end" not in wh:
                    errors.append("working_hours 必须包含 start 和 end 字段")
        
        # 验证中断处理
        if "urgency_threshold" in self.interruption_handling:
            threshold = self.interruption_handling["urgency_threshold"]
            if threshold not in ["low", "medium", "high"]:
                errors.append(f"无效的紧急程度阈值: {threshold}")
        
        if "max_temp_replies_per_sender" in self.interruption_handling:
            max_temp = self.interruption_handling["max_temp_replies_per_sender"]
            if not isinstance(max_temp, int) or max_temp < 0:
                errors.append(f"无效的最大临时回复数: {max_temp}")
        
        # 验证随机延迟配置
        errors.extend(self._validate_random_delay_config())
        
        return errors
    
    def _validate_random_delay_config(self) -> List[str]:
        """验证随机延迟配置"""
        errors = []
        config = self.random_delay_config
        
        # 验证 enable_random_delay
        if "enable_random_delay" in config and not isinstance(config["enable_random_delay"], bool):
            errors.append("enable_random_delay 必须是布尔值")
        
        # 验证 default_min_seconds
        if "default_min_seconds" in config:
            min_sec = config["default_min_seconds"]
            if not isinstance(min_sec, int) or min_sec < 0:
                errors.append(f"无效的 default_min_seconds: {min_sec}")
        
        # 验证 default_max_seconds
        if "default_max_seconds" in config:
            max_sec = config["default_max_seconds"]
            if not isinstance(max_sec, int) or max_sec < 0:
                errors.append(f"无效的 default_max_seconds: {max_sec}")
        
        # 验证 min <= max
        if ("default_min_seconds" in config and "default_max_seconds" in config):
            min_sec = config["default_min_seconds"]
            max_sec = config["default_max_seconds"]
            if min_sec > max_sec:
                errors.append(f"default_min_seconds ({min_sec}) 不能大于 default_max_seconds ({max_sec})")
        
        # 验证 priority_based_ranges
        if "priority_based_ranges" in config:
            ranges = config["priority_based_ranges"]
            if not isinstance(ranges, dict):
                errors.append("priority_based_ranges 必须是字典")
            else:
                for priority, range_config in ranges.items():
                    if not isinstance(range_config, dict):
                        errors.append(f"priority_based_ranges['{priority}'] 必须是字典")
                    else:
                        if "min" not in range_config or "max" not in range_config:
                            errors.append(f"priority_based_ranges['{priority}'] 必须包含 min 和 max 字段")
                        else:
                            min_val = range_config["min"]
                            max_val = range_config["max"]
                            if not isinstance(min_val, int) or min_val < 0:
                                errors.append(f"priority_based_ranges['{priority}']['min'] 无效: {min_val}")
                            if not isinstance(max_val, int) or max_val < 0:
                                errors.append(f"priority_based_ranges['{priority}']['max'] 无效: {max_val}")
                            if isinstance(min_val, int) and isinstance(max_val, int) and min_val > max_val:
                                errors.append(f"priority_based_ranges['{priority}']: min ({min_val}) 不能大于 max ({max_val})")
        
        # 验证 exclude_immediate_replies
        if "exclude_immediate_replies" in config and not isinstance(config["exclude_immediate_replies"], bool):
            errors.append("exclude_immediate_replies 必须是布尔值")
        
        # 验证 max_consecutive_delay
        if "max_consecutive_delay" in config:
            max_delay = config["max_consecutive_delay"]
            if not isinstance(max_delay, int) or max_delay < 0:
                errors.append(f"无效的 max_consecutive_delay: {max_delay}")
        
        # 验证 same_sender_cooldown
        if "same_sender_cooldown" in config:
            cooldown = config["same_sender_cooldown"]
            if not isinstance(cooldown, int) or cooldown < 0:
                errors.append(f"无效的 same_sender_cooldown: {cooldown}")
        
        return errors
    
    def is_immediate_mode(self) -> bool:
        """是否为即时回复模式"""
        return self.default_mode == "immediate"
    
    def is_ai_scheduled_mode(self) -> bool:
        """是否为AI调度回复模式"""
        return self.default_mode == "ai_scheduled"
    
    def get_min_delay_hours(self) -> float:
        """获取最小延迟小时数"""
        return self.ai_scheduler_config.get("min_delay_hours", self.DEFAULT_AI_CONFIG["min_delay_hours"])
    
    def get_max_delay_hours(self) -> float:
        """获取最大延迟小时数"""
        return self.ai_scheduler_config.get("max_delay_hours", self.DEFAULT_AI_CONFIG["max_delay_hours"])
    
    def get_working_hours(self) -> Dict[str, Any]:
        """获取工作时间配置"""
        return self.ai_scheduler_config.get("working_hours", self.DEFAULT_AI_CONFIG["working_hours"])
    
    def should_exclude_weekends(self) -> bool:
        """是否排除周末"""
        return self.ai_scheduler_config.get("exclude_weekends", self.DEFAULT_AI_CONFIG["exclude_weekends"])
    
    def should_exclude_holidays(self) -> bool:
        """是否排除节假日"""
        return self.ai_scheduler_config.get("exclude_holidays", self.DEFAULT_AI_CONFIG["exclude_holidays"])
    
    def get_urgent_threshold_score(self) -> float:
        """获取紧急阈值分数"""
        return self.queue_management.get("urgent_threshold_score", self.DEFAULT_QUEUE["urgent_threshold_score"])
    
    def is_random_delay_enabled(self) -> bool:
        """随机延迟是否启用"""
        return self.random_delay_config.get("enable_random_delay", self.DEFAULT_RANDOM_DELAY["enable_random_delay"])
    
    def get_random_delay_range(self, priority: str = "medium") -> Dict[str, int]:
        """获取指定优先级的随机延迟范围"""
        priority_ranges = self.random_delay_config.get(
            "priority_based_ranges",
            self.DEFAULT_RANDOM_DELAY["priority_based_ranges"]
        )
        
        if priority in priority_ranges:
            return priority_ranges[priority]
        
        # 返回默认范围
        return {
            "min": self.random_delay_config.get("default_min_seconds", self.DEFAULT_RANDOM_DELAY["default_min_seconds"]),
            "max": self.random_delay_config.get("default_max_seconds", self.DEFAULT_RANDOM_DELAY["default_max_seconds"])
        }
    
    def should_exclude_immediate_replies(self) -> bool:
        """是否排除立即回复"""
        return self.random_delay_config.get(
            "exclude_immediate_replies",
            self.DEFAULT_RANDOM_DELAY["exclude_immediate_replies"]
        )
    
    def get_same_sender_cooldown(self) -> int:
        """获取同一发件人冷却时间（秒）"""
        return self.random_delay_config.get(
            "same_sender_cooldown",
            self.DEFAULT_RANDOM_DELAY["same_sender_cooldown"]
        )
    
    def get_max_consecutive_delay(self) -> int:
        """获取最大连续延迟（秒）"""
        return self.random_delay_config.get(
            "max_consecutive_delay",
            self.DEFAULT_RANDOM_DELAY["max_consecutive_delay"]
        )


class ConfigMigrator:
    """配置迁移器，处理从旧版本到新版本的迁移"""
    
    @staticmethod
    def migrate_users_json(old_path: str, new_path: str) -> bool:
        """
        迁移users.json配置文件
        
        Args:
            old_path: 旧配置文件路径
            new_path: 新配置文件路径
            
        Returns:
            是否迁移成功
        """
        try:
            with open(old_path, 'r', encoding='utf-8') as f:
                old_config = json.load(f)
            
            # 检查版本
            version = old_config.get("version", "1.0")
            
            if version.startswith("2."):
                # 已经是新版本，无需迁移
                logger.info(f"users.json 已经是版本 {version}，无需迁移")
                return True
            
            # 执行迁移
            new_config = {
                "users": [],
                "default_user": old_config.get("default_user"),
                "version": "2.0",
                "description": f"迁移自版本 {version}",
                "migration_timestamp": datetime.now().isoformat()
            }
            
            for user in old_config.get("users", []):
                new_user = {
                    **user,
                    "reply_strategy": ReplyStrategyConfig().to_dict()
                }
                new_config["users"].append(new_user)
            
            # 保存新配置
            with open(new_path, 'w', encoding='utf-8') as f:
                json.dump(new_config, f, ensure_ascii=False, indent=2)
            
            logger.info(f"users.json 已从版本 {version} 迁移到 2.0")
            return True
            
        except Exception as e:
            logger.error(f"users.json 配置迁移失败: {e}")
            return False
    
    @staticmethod
    def migrate_mailboxes_json(old_path: str, new_path: str) -> bool:
        """
        迁移mailboxes.json配置文件
        
        Args:
            old_path: 旧配置文件路径
            new_path: 新配置文件路径
            
        Returns:
            是否迁移成功
        """
        try:
            with open(old_path, 'r', encoding='utf-8') as f:
                old_config = json.load(f)
            
            # 检查版本
            version = old_config.get("version", "1.0")
            
            if version.startswith("2."):
                # 已经是新版本，无需迁移
                logger.info(f"mailboxes.json 已经是版本 {version}，无需迁移")
                return True
            
            # 执行迁移
            new_config = {
                "mailboxes": old_config.get("mailboxes", []),
                "version": "2.0",
                "description": f"迁移自版本 {version}",
                "migration_timestamp": datetime.now().isoformat()
            }
            
            # 保存新配置
            with open(new_path, 'w', encoding='utf-8') as f:
                json.dump(new_config, f, ensure_ascii=False, indent=2)
            
            logger.info(f"mailboxes.json 已从版本 {version} 迁移到 2.0")
            return True
            
        except Exception as e:
            logger.error(f"mailboxes.json 配置迁移失败: {e}")
            return False


if __name__ == "__main__":
    # 测试代码
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # 测试ReplyStrategyConfig
    print("测试 ReplyStrategyConfig:")
    config = ReplyStrategyConfig()
    print(f"默认模式: {config.default_mode}")
    print(f"AI配置: {config.ai_scheduler_config}")
    print(f"中断处理: {config.interruption_handling}")
    print(f"队列管理: {config.queue_management}")
    
    # 测试验证
    errors = config.validate()
    print(f"验证结果: {errors}")
    
    # 测试从字典创建
    custom_config = {
        "default_mode": "immediate",
        "ai_scheduler_config": {
            "min_delay_hours": 1.0,
            "max_delay_hours": 48.0
        }
    }
    config2 = ReplyStrategyConfig.from_dict(custom_config)
    print(f"\n自定义配置模式: {config2.default_mode}")
    print(f"最小延迟: {config2.get_min_delay_hours()} 小时")
    
    print("\nReplyStrategyConfig 测试完成")