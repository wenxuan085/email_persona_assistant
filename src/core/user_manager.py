#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
用户管理器
负责加载和管理用户-邮箱-人设三层架构
"""

import json
import os
import logging
from typing import Dict, List, Optional, Any, Union
from pathlib import Path
from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING
from .reply_strategy_config import ReplyStrategyConfig

logger = logging.getLogger(__name__)


@dataclass
class UserConfig:
    """用户配置数据类"""
    id: str
    name: str
    enabled: bool = True
    api_config: Dict[str, Any] = field(default_factory=dict)
    festivals_config: Optional[str] = None
    global_settings: Dict[str, Any] = field(default_factory=dict)
    reply_strategy: ReplyStrategyConfig = field(default_factory=ReplyStrategyConfig)
    
    def __post_init__(self):
        """初始化后处理"""
        # 确保api_config有默认值
        if not self.api_config:
            self.api_config = {
                "deepseek_api_key": None,
                "deepseek_base_url": "https://api.deepseek.com",
                "mcp_server_url": "http://localhost:8000",
                "mcp_namespace": f"{self.id}_memory"
            }
        
        # 确保global_settings有默认值
        default_global_settings = {
            "log_level": "INFO",
            "max_retries": 3,
            "default_timezone": "Asia/Shanghai",
            "enable_auto_reply": True,
            "enable_active_sending": True,
            "enable_festival_greetings": True
        }
        
        for key, value in default_global_settings.items():
            if key not in self.global_settings:
                self.global_settings[key] = value
        
        # 确保reply_strategy是ReplyStrategyConfig实例
        if isinstance(self.reply_strategy, dict):
            self.reply_strategy = ReplyStrategyConfig.from_dict(self.reply_strategy)
        elif not isinstance(self.reply_strategy, ReplyStrategyConfig):
            self.reply_strategy = ReplyStrategyConfig()
    
    def get_api_key(self) -> Optional[str]:
        """获取DeepSeek API密钥（优先使用用户配置，否则使用环境变量）"""
        if self.api_config.get("deepseek_api_key"):
            return self.api_config["deepseek_api_key"]
        
        # 回退到环境变量
        return os.environ.get("DEEPSEEK_API_KEY")
    
    def get_mcp_namespace(self) -> str:
        """获取MCP命名空间"""
        return self.api_config.get("mcp_namespace", f"{self.id}_memory")
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "id": self.id,
            "name": self.name,
            "enabled": self.enabled,
            "api_config": self.api_config,
            "festivals_config": self.festivals_config,
            "global_settings": self.global_settings,
            "reply_strategy": self.reply_strategy.to_dict()
        }


@dataclass
class MailboxConfig:
    """邮箱配置数据类"""
    id: str
    user_id: str
    name: str
    email: str
    enabled: bool = True
    user_email: Optional[str] = None  # 收件邮箱（原白名单功能）
    outlook_config: Optional[str] = None
    persona_file: Optional[str] = None
    triggers_config: Optional[str] = None
    memory_db_suffix: Optional[str] = None
    settings: Dict[str, Any] = field(default_factory=dict)
    reply_strategy_override: Optional[ReplyStrategyConfig] = None
    
    def __post_init__(self):
        """初始化后处理"""
        # 设置默认的memory_db_suffix
        if not self.memory_db_suffix:
            self.memory_db_suffix = f"{self.user_id}_{self.id}"
        
        # 确保settings有默认值
        default_settings = {
            "enable_auto_reply": True,
            "enable_active_sending": True,
            "reply_interval_minutes": 60,
            "active_send_interval_hours": 24,
            "max_daily_replies": 50,
            "max_daily_active_sends": 10
        }
        
        for key, value in default_settings.items():
            if key not in self.settings:
                self.settings[key] = value
        
        # 处理reply_strategy_override
        if isinstance(self.reply_strategy_override, dict):
            self.reply_strategy_override = ReplyStrategyConfig.from_dict(self.reply_strategy_override)
        elif self.reply_strategy_override is not None and not isinstance(self.reply_strategy_override, ReplyStrategyConfig):
            self.reply_strategy_override = None
    
    def get_memory_db_name(self) -> str:
        """获取记忆数据库名称"""
        return f"email_history_{self.memory_db_suffix}.db"
    
    def get_reply_strategy(self, user_config: Optional[UserConfig] = None) -> ReplyStrategyConfig:
        """获取邮箱的回复策略（优先使用邮箱级别的覆盖配置）"""
        if self.reply_strategy_override is not None:
            return self.reply_strategy_override
        
        # 如果提供了用户配置，使用用户的回复策略
        if user_config:
            return user_config.reply_strategy
        
        # 否则返回默认策略
        return ReplyStrategyConfig()
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {
            "id": self.id,
            "user_id": self.user_id,
            "name": self.name,
            "email": self.email,
            "enabled": self.enabled,
            "user_email": self.user_email,
            "outlook_config": self.outlook_config,
            "persona_file": self.persona_file,
            "triggers_config": self.triggers_config,
            "memory_db_suffix": self.memory_db_suffix,
            "settings": self.settings
        }
        
        # 如果有回复策略覆盖，则包含
        if self.reply_strategy_override is not None:
            result["reply_strategy_override"] = self.reply_strategy_override.to_dict()
        
        return result


class UserManager:
    """用户管理器"""
    
    def __init__(self, config_dir: str):
        """
        初始化用户管理器
        
        Args:
            config_dir: 配置文件目录
        """
        self.config_dir = Path(config_dir)
        self.users: Dict[str, UserConfig] = {}
        self.mailboxes: Dict[str, MailboxConfig] = {}
        self.user_mailboxes: Dict[str, List[MailboxConfig]] = {}
        self.default_user_id: Optional[str] = None
        
        self._load_configs()
        logger.info(f"用户管理器初始化完成，加载了 {len(self.users)} 个用户和 {len(self.mailboxes)} 个邮箱")
    
    def _load_configs(self):
        """加载所有配置"""
        try:
            self._load_users()
            self._load_mailboxes()
            self._build_user_mailbox_relations()
        except Exception as e:
            logger.error(f"加载配置失败: {e}")
            # 创建默认配置
            self._create_default_config()
    
    def _load_users(self):
        """加载用户配置"""
        users_path = self.config_dir / "users.json"
        
        if not users_path.exists():
            logger.warning(f"用户配置文件不存在: {users_path}")
            return
        
        try:
            with open(users_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            logger.error(f"users.json JSON格式错误: {e}")
            return
        
        users_data = data.get("users", [])
        if not users_data:
            logger.warning("users.json 中未定义用户")
            return
        
        for user_data in users_data:
            try:
                user = UserConfig(
                    id=user_data.get("id"),
                    name=user_data.get("name", ""),
                    enabled=user_data.get("enabled", True),
                    api_config=user_data.get("api_config", {}),
                    festivals_config=user_data.get("festivals_config"),
                    global_settings=user_data.get("global_settings", {}),
                    reply_strategy=user_data.get("reply_strategy", {})
                )
                
                if not user.id:
                    logger.warning("用户配置缺少id字段，跳过")
                    continue
                
                self.users[user.id] = user
                logger.debug(f"加载用户: {user.id} ({user.name})")
                
            except Exception as e:
                logger.error(f"加载用户配置失败: {user_data}, 错误: {e}")
        
        # 设置默认用户
        self.default_user_id = data.get("default_user")
        if not self.default_user_id and self.users:
            self.default_user_id = list(self.users.keys())[0]
    
    def _load_mailboxes(self):
        """加载邮箱配置"""
        mailboxes_path = self.config_dir / "mailboxes.json"
        
        if not mailboxes_path.exists():
            logger.warning(f"邮箱配置文件不存在: {mailboxes_path}")
            return
        
        try:
            with open(mailboxes_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            logger.error(f"mailboxes.json JSON格式错误: {e}")
            return
        
        mailboxes_data = data.get("mailboxes", [])
        if not mailboxes_data:
            logger.warning("mailboxes.json 中未定义邮箱")
            return
        
        for mailbox_data in mailboxes_data:
            try:
                mailbox = MailboxConfig(
                    id=mailbox_data.get("id"),
                    user_id=mailbox_data.get("user_id"),
                    name=mailbox_data.get("name", ""),
                    email=mailbox_data.get("email", ""),
                    enabled=mailbox_data.get("enabled", True),
                    user_email=mailbox_data.get("user_email"),  # 新增字段
                    outlook_config=mailbox_data.get("outlook_config"),
                    persona_file=mailbox_data.get("persona_file"),
                    triggers_config=mailbox_data.get("triggers_config"),
                    memory_db_suffix=mailbox_data.get("memory_db_suffix"),
                    settings=mailbox_data.get("settings", {}),
                    reply_strategy_override=mailbox_data.get("reply_strategy_override")
                )
                
                if not mailbox.id:
                    logger.warning("邮箱配置缺少id字段，跳过")
                    continue
                
                if not mailbox.user_id:
                    logger.warning(f"邮箱 {mailbox.id} 缺少user_id字段，跳过")
                    continue
                
                self.mailboxes[mailbox.id] = mailbox
                logger.debug(f"加载邮箱: {mailbox.id} ({mailbox.name}) -> 用户: {mailbox.user_id}")
                
            except Exception as e:
                logger.error(f"加载邮箱配置失败: {mailbox_data}, 错误: {e}")
    
    def _build_user_mailbox_relations(self):
        """构建用户和邮箱的关系"""
        self.user_mailboxes = {}
        
        for mailbox in self.mailboxes.values():
            if mailbox.user_id not in self.user_mailboxes:
                self.user_mailboxes[mailbox.user_id] = []
            
            self.user_mailboxes[mailbox.user_id].append(mailbox)
    
    def _create_default_config(self):
        """创建默认配置（向后兼容）"""
        logger.info("创建默认用户和邮箱配置")
        
        # 创建默认用户
        default_user = UserConfig(
            id="default",
            name="默认用户",
            enabled=True
        )
        self.users["default"] = default_user
        self.default_user_id = "default"
        
        # 创建默认邮箱
        default_mailbox = MailboxConfig(
            id="default_mailbox",
            user_id="default",
            name="默认邮箱",
            email="your_email@example.com",
            enabled=True,
            user_email="recipient@example.com",  # 默认收件邮箱
            outlook_config="users/default/mailboxes/default_mailbox/outlook_config.json",
            persona_file="users/default/mailboxes/default_mailbox/persona.md",
            triggers_config="users/default/mailboxes/default_mailbox/triggers.json",
            memory_db_suffix="default_mailbox"
        )
        self.mailboxes["default_mailbox"] = default_mailbox
        self.user_mailboxes["default"] = [default_mailbox]
    
    # 用户相关方法
    def get_user(self, user_id: str) -> Optional[UserConfig]:
        """根据ID获取用户"""
        return self.users.get(user_id)
    
    def get_all_users(self) -> List[UserConfig]:
        """获取所有用户列表"""
        return list(self.users.values())
    
    def get_enabled_users(self) -> List[UserConfig]:
        """获取所有启用的用户"""
        return [user for user in self.users.values() if user.enabled]
    
    def get_default_user(self) -> Optional[UserConfig]:
        """获取默认用户"""
        if self.default_user_id:
            return self.users.get(self.default_user_id)
        return None
    
    # 邮箱相关方法
    def get_mailbox(self, mailbox_id: str) -> Optional[MailboxConfig]:
        """根据ID获取邮箱"""
        return self.mailboxes.get(mailbox_id)
    
    def get_all_mailboxes(self) -> List[MailboxConfig]:
        """获取所有邮箱列表"""
        return list(self.mailboxes.values())
    
    def get_enabled_mailboxes(self) -> List[MailboxConfig]:
        """获取所有启用的邮箱"""
        return [mailbox for mailbox in self.mailboxes.values() if mailbox.enabled]
    
    def get_user_mailboxes(self, user_id: str) -> List[MailboxConfig]:
        """获取用户的所有邮箱"""
        return self.user_mailboxes.get(user_id, [])
    
    def get_enabled_user_mailboxes(self, user_id: str) -> List[MailboxConfig]:
        """获取用户的所有启用的邮箱"""
        mailboxes = self.get_user_mailboxes(user_id)
        return [mb for mb in mailboxes if mb.enabled]
    
    # 配置验证
    def validate_configs(self) -> Dict[str, List[str]]:
        """验证所有配置，返回错误信息"""
        errors = {
            "users": [],
            "mailboxes": [],
            "reply_strategies": []
        }
        
        # 验证用户
        for user_id, user in self.users.items():
            if not user.id:
                errors["users"].append(f"用户缺少id字段")
            
            if not user.name:
                errors["users"].append(f"用户 {user_id} 缺少name字段")
            
            # 验证回复策略
            try:
                strategy_errors = user.reply_strategy.validate()
                for error in strategy_errors:
                    errors["reply_strategies"].append(f"用户 {user_id}: {error}")
            except Exception as e:
                errors["reply_strategies"].append(f"用户 {user_id} 回复策略验证失败: {e}")
        
        # 验证邮箱
        for mailbox_id, mailbox in self.mailboxes.items():
            if not mailbox.id:
                errors["mailboxes"].append(f"邮箱缺少id字段")
            
            if not mailbox.user_id:
                errors["mailboxes"].append(f"邮箱 {mailbox_id} 缺少user_id字段")
            
            if not mailbox.name:
                errors["mailboxes"].append(f"邮箱 {mailbox_id} 缺少name字段")
            
            if not mailbox.email:
                errors["mailboxes"].append(f"邮箱 {mailbox_id} 缺少email字段")
            
            # 验证user_email字段（简化模型必需字段）
            if not mailbox.user_email:
                errors["mailboxes"].append(f"邮箱 {mailbox_id} 缺少user_email字段（收件邮箱）")
            
            # 验证用户是否存在
            if mailbox.user_id not in self.users:
                errors["mailboxes"].append(f"邮箱 {mailbox_id} 引用了不存在的用户: {mailbox.user_id}")
            
            # 验证邮箱回复策略覆盖（如果存在）
            if mailbox.reply_strategy_override is not None:
                try:
                    strategy_errors = mailbox.reply_strategy_override.validate()
                    for error in strategy_errors:
                        errors["reply_strategies"].append(f"邮箱 {mailbox_id}: {error}")
                except Exception as e:
                    errors["reply_strategies"].append(f"邮箱 {mailbox_id} 回复策略覆盖验证失败: {e}")
        
        return errors
    
    def save_configs(self):
        """保存配置到文件"""
        try:
            # 保存用户配置
            users_data = {
                "users": [user.to_dict() for user in self.users.values()],
                "default_user": self.default_user_id,
                "version": "3.0",
                "schema": "simplified_v1",
                "description": "简化模型：一个自动回复邮箱对应一个人设md文件，并对应一个用户邮箱"
            }
            
            users_path = self.config_dir / "users.json"
            with open(users_path, 'w', encoding='utf-8') as f:
                json.dump(users_data, f, ensure_ascii=False, indent=2)
            
            # 保存邮箱配置
            mailboxes_data = {
                "mailboxes": [mailbox.to_dict() for mailbox in self.mailboxes.values()],
                "version": "3.0",
                "schema": "simplified_v1",
                "description": "简化模型：一个自动回复邮箱对应一个人设md文件，并对应一个用户邮箱"
            }
            
            mailboxes_path = self.config_dir / "mailboxes.json"
            with open(mailboxes_path, 'w', encoding='utf-8') as f:
                json.dump(mailboxes_data, f, ensure_ascii=False, indent=2)
            
            logger.info("配置保存成功（版本 3.0 - 简化模型）")
            return True
            
        except Exception as e:
            logger.error(f"保存配置失败: {e}")
            return False


# 兼容性包装器
class CompatibilityWrapper:
    """兼容性包装器，支持新旧两种配置模式"""
    
    def __init__(self, config_dir: str):
        self.config_dir = config_dir
        self.mode = self._detect_mode()
        self.user_manager = None
        self.account_manager = None
        
        if self.mode == "new":
            self.user_manager = UserManager(config_dir)
        else:
            # 导入现有的AccountManager
            from .account_manager import AccountManager
            self.account_manager = AccountManager(config_dir)
    
    def _detect_mode(self) -> str:
        """检测当前配置模式"""
        users_path = Path(self.config_dir) / "users.json"
        mailboxes_path = Path(self.config_dir) / "mailboxes.json"
        accounts_path = Path(self.config_dir) / "accounts.json"
        
        if users_path.exists() and mailboxes_path.exists():
            return "new"
        elif accounts_path.exists():
            return "legacy"
        else:
            # 默认使用新模式
            return "new"
    
    def get_mode(self) -> str:
        """获取当前模式"""
        return self.mode
    
    def get_accounts(self):
        """获取账户列表（兼容接口）"""
        if self.mode == "new":
            # 将邮箱转换为账户格式
            accounts = []
            for mailbox in self.user_manager.get_all_mailboxes():
                user = self.user_manager.get_user(mailbox.user_id)
                if user:
                    account = {
                        "id": mailbox.id,
                        "name": mailbox.name,
                        "enabled": mailbox.enabled,
                        "outlook_config": mailbox.outlook_config,
                        "persona_config": mailbox.persona_file,
                        "memory_db_suffix": mailbox.memory_db_suffix,
                        "triggers_config": mailbox.triggers_config,
                        "deepseek_api_key": user.api_config.get("deepseek_api_key"),
                        "deepseek_base_url": user.api_config.get("deepseek_base_url", "https://api.deepseek.com"),
                        "mcp_server_url": user.api_config.get("mcp_server_url", "http://localhost:8000"),
                        "mcp_namespace": user.api_config.get("mcp_namespace")
                    }
                    accounts.append(account)
            return accounts
        else:
            return self.account_manager.get_all_accounts()


if __name__ == "__main__":
    # 测试代码
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # 测试UserManager
    manager = UserManager("../../config")
    print(f"模式: 新三层架构")
    print(f"用户数量: {len(manager.get_all_users())}")
    print(f"邮箱数量: {len(manager.get_all_mailboxes())}")
    
    for user in manager.get_all_users():
        print(f"\n用户: {user.id} ({user.name})")
        mailboxes = manager.get_user_mailboxes(user.id)
        print(f"  邮箱数量: {len(mailboxes)}")
        for mb in mailboxes:
            print(f"  - 邮箱: {mb.id} ({mb.name}) - {mb.email}")
    
    # 测试兼容性包装器
