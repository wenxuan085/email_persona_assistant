#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
账户管理器
负责加载多账户配置，为每个账户创建独立的组件实例

支持新旧两种配置模式：
1. 旧模式：扁平化账户管理（accounts.json）
2. 新模式：用户-邮箱-人设三层架构（users.json + mailboxes.json）
"""

import json
import os
import logging
from typing import Dict, List, Optional, Any, Union
from pathlib import Path

logger = logging.getLogger(__name__)


class Account:
    """单个账户的配置和组件容器"""
    
    def __init__(self, account_id: str, name: str, config_dir: str,
                 outlook_config_path: str, persona_config_path: str,
                 triggers_config_path: str, memory_db_suffix: str,
                 enabled: bool = True, user_email: str = None,
                 senders_file: str = None,
                 deepseek_api_key: str = None, deepseek_base_url: str = "https://api.deepseek.com",
                 mcp_server_url: str = "http://localhost:8000", mcp_namespace: str = None):
        """
        初始化账户
        
        Args:
            account_id: 账户唯一标识
            name: 账户显示名称
            config_dir: 基础配置目录（用于解析相对路径）
            outlook_config_path: Outlook配置文件路径
            persona_config_path: 人设配置文件路径
            triggers_config_path: 触发器配置文件路径
            memory_db_suffix: 记忆数据库后缀（用于区分不同账户）
            enabled: 是否启用该账户
            user_email: 收件邮箱（简化模型中替代白名单功能）
            senders_file: 白名单文件路径（已弃用，保留参数用于向后兼容）
            deepseek_api_key: DeepSeek API密钥，如为None则使用环境变量
            deepseek_base_url: DeepSeek API基础URL
            mcp_server_url: MCP记忆服务器地址
            mcp_namespace: MCP命名空间（用于区分不同用户的记忆）
        """
        self.id = account_id
        self.name = name
        self.enabled = enabled
        self.user_email = user_email
        
        # 解析绝对路径
        self.outlook_config_path = self._resolve_path(outlook_config_path, config_dir)
        self.persona_config_path = self._resolve_path(persona_config_path, config_dir)
        self.triggers_config_path = self._resolve_path(triggers_config_path, config_dir)
        self.memory_db_suffix = memory_db_suffix
        
        # 白名单文件路径（已弃用，保留用于向后兼容）
        # 在简化模型中，使用user_email字段替代白名单功能
        if senders_file is None:
            senders_file = "senders.txt"
        self.senders_file_path = self._resolve_path(senders_file, config_dir)
        
        # API配置
        self.deepseek_api_key = deepseek_api_key
        self.deepseek_base_url = deepseek_base_url
        self.mcp_server_url = mcp_server_url
        self.mcp_namespace = mcp_namespace
        
        # 组件实例（稍后初始化）
        self.outlook_service = None
        self.persona_engine = None
        self.memory_manager = None
        self.email_handler = None
        
        logger.debug(f"账户创建: {self.id} ({self.name}), 收件邮箱: {self.user_email}")
    
    def _resolve_path(self, path: str, base_dir: str) -> str:
        """解析相对路径为绝对路径"""
        # 路径规范化：将Windows反斜杠转换为正斜杠
        if "\\" in path:
            logger.debug(f"检测到Windows路径分隔符，正在规范化: {path}")
            normalized_path = path.replace("\\", "/")
            logger.info(f"路径已规范化: {normalized_path}")
            path = normalized_path
        
        if os.path.isabs(path):
            logger.debug(f"绝对路径: {path}")
            return path
        
        resolved_path = os.path.join(base_dir, path)
        logger.debug(f"解析相对路径: base_dir={base_dir}, path={path} -> {resolved_path}")
        return resolved_path
    
    def validate_paths(self) -> List[str]:
        """验证配置文件是否存在，返回错误列表"""
        errors = []
        
        if not os.path.exists(self.outlook_config_path):
            errors.append(f"Outlook配置文件不存在: {self.outlook_config_path}")
        
        if not os.path.exists(self.persona_config_path):
            errors.append(f"人设配置文件不存在: {self.persona_config_path}")
        
        if not os.path.exists(self.triggers_config_path):
            errors.append(f"触发器配置文件不存在: {self.triggers_config_path}")
        
        # 白名单文件已弃用，不再验证
        # 在简化模型中，使用user_email字段替代白名单功能
        # 保留senders_file_path属性用于向后兼容，但不验证其存在性
        
        return errors
    
    def __repr__(self):
        return f"Account(id={self.id}, name={self.name}, enabled={self.enabled})"


class AccountManager:
    """多账户管理器"""
    
    def __init__(self, config_dir: str):
        """
        初始化账户管理器
        
        Args:
            config_dir: 配置文件目录
        """
        self.config_dir = config_dir
        self.accounts: Dict[str, Account] = {}
        self.default_account_id = None
        
        self._load_accounts()
        logger.info(f"账户管理器初始化完成，加载了 {len(self.accounts)} 个账户")
    
    def _load_accounts(self):
        """加载账户配置"""
        accounts_config_path = os.path.join(self.config_dir, "accounts.json")
        
        if not os.path.exists(accounts_config_path):
            logger.info("未找到多账户配置文件 accounts.json，使用单账户模式")
            self._create_default_account()
            return
        
        try:
            with open(accounts_config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
        except json.JSONDecodeError as e:
            logger.error(f"accounts.json JSON格式错误: {e}")
            logger.warning("使用单账户模式")
            self._create_default_account()
            return
        
        accounts_data = config.get("accounts", [])
        if not accounts_data:
            logger.warning("accounts.json 中未定义账户，使用单账户模式")
            self._create_default_account()
            return
        
        # 加载每个账户
        for acc_data in accounts_data:
            account_id = acc_data.get("id")
            if not account_id:
                logger.warning("账户配置缺少id字段，跳过")
                continue
            
            # 检查是否启用
            enabled = acc_data.get("enabled", True)
            if not enabled:
                logger.info(f"账户 {account_id} 已禁用，跳过")
                continue
            
            # 创建账户对象
            account = Account(
                account_id=account_id,
                name=acc_data.get("name", account_id),
                config_dir=self.config_dir,
                outlook_config_path=acc_data.get("outlook_config", "config/outlook_config.json"),
                persona_config_path=acc_data.get("persona_config", "config/persona.json"),
                triggers_config_path=acc_data.get("triggers_config", "config/triggers.json"),
                memory_db_suffix=acc_data.get("memory_db_suffix", account_id),
                enabled=enabled,
                user_email=acc_data.get("user_email"),  # 新增字段
                senders_file=acc_data.get("senders_file", "senders.txt"),  # 白名单文件
                deepseek_api_key=acc_data.get("deepseek_api_key"),
                deepseek_base_url=acc_data.get("deepseek_base_url"),
                mcp_server_url=acc_data.get("mcp_server_url"),
                mcp_namespace=acc_data.get("mcp_namespace")
            )
            
            # 验证路径
            errors = account.validate_paths()
            if errors:
                logger.error(f"账户 {account_id} 配置文件验证失败: {errors}")
                continue
            
            self.accounts[account_id] = account
        
        # 设置默认账户
        self.default_account_id = config.get("default_account")
        if not self.default_account_id and self.accounts:
            self.default_account_id = list(self.accounts.keys())[0]
        
        logger.info(f"成功加载 {len(self.accounts)} 个账户，默认账户: {self.default_account_id}")
    
    def _create_default_account(self):
        """创建默认单账户（向后兼容）"""
        account = Account(
            account_id="default",
            name="默认账户",
            config_dir=self.config_dir,
            outlook_config_path="outlook_config.json",
            persona_config_path="persona.json",
            triggers_config_path="triggers.json",
            memory_db_suffix="default",
            user_email="recipient@example.com",  # 默认收件邮箱
            senders_file="senders.txt",  # 默认白名单文件
            deepseek_api_key=None,
            deepseek_base_url="https://api.deepseek.com",
            mcp_server_url="http://localhost:8000",
            mcp_namespace=None
        )
        
        # 验证路径，如果文件不存在则使用默认相对路径
        errors = account.validate_paths()
        if errors:
            # 尝试使用绝对路径
            account.outlook_config_path = os.path.join(self.config_dir, "outlook_config.json")
            account.persona_config_path = os.path.join(self.config_dir, "persona.json")
            account.triggers_config_path = os.path.join(self.config_dir, "triggers.json")
        
        self.accounts["default"] = account
        self.default_account_id = "default"
        logger.info("创建默认单账户")
    
    def get_account(self, account_id: str) -> Optional[Account]:
        """根据ID获取账户"""
        return self.accounts.get(account_id)
    
    def get_all_accounts(self) -> List[Account]:
        """获取所有账户列表"""
        return list(self.accounts.values())
    
    def get_enabled_accounts(self) -> List[Account]:
        """获取所有启用的账户"""
        return [acc for acc in self.accounts.values() if acc.enabled]
    
    def get_default_account(self) -> Optional[Account]:
        """获取默认账户"""
        if self.default_account_id:
            return self.accounts.get(self.default_account_id)
        return None


class UnifiedAccountManager:
    """统一账户管理器，支持新旧两种配置模式"""
    
    def __init__(self, config_dir: str):
        """
        初始化统一账户管理器
        
        Args:
            config_dir: 配置文件目录
        """
        self.config_dir = config_dir
        self.mode = self._detect_mode()
        self.account_manager = None
        self.user_manager = None
        
        if self.mode == "legacy":
            self.account_manager = AccountManager(config_dir)
            logger.info(f"使用旧模式（扁平化账户管理）")
        else:
            try:
                from .user_manager import UserManager
                self.user_manager = UserManager(config_dir)
                logger.info(f"使用新模式（用户-邮箱-人设三层架构）")
            except ImportError as e:
                logger.error(f"无法导入UserManager，回退到旧模式: {e}")
                self.mode = "legacy"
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
    
    def get_accounts(self) -> List[Account]:
        """获取所有账户（兼容接口）"""
        if self.mode == "legacy":
            return self.account_manager.get_all_accounts()
        else:
            # 将邮箱转换为Account对象
            accounts = []
            for mailbox in self.user_manager.get_all_mailboxes():
                user = self.user_manager.get_user(mailbox.user_id)
                if user:
                    # 创建Account对象
                    account = Account(
                        account_id=mailbox.id,
                        name=mailbox.name,
                        config_dir=self.config_dir,
                        outlook_config_path=mailbox.outlook_config or "",
                        persona_config_path=mailbox.persona_file or "",
                        triggers_config_path=mailbox.triggers_config or "",
                        memory_db_suffix=mailbox.memory_db_suffix or f"{mailbox.user_id}_{mailbox.id}",
                        enabled=mailbox.enabled,
                        user_email=mailbox.user_email,  # 新增字段
                        deepseek_api_key=user.api_config.get("deepseek_api_key"),
                        deepseek_base_url=user.api_config.get("deepseek_base_url", "https://api.deepseek.com"),
                        mcp_server_url=user.api_config.get("mcp_server_url", "http://localhost:8000"),
                        mcp_namespace=user.api_config.get("mcp_namespace")
                    )
                    accounts.append(account)
            return accounts
    
    def get_enabled_accounts(self) -> List[Account]:
        """获取所有启用的账户"""
        if self.mode == "legacy":
            return self.account_manager.get_enabled_accounts()
        else:
            accounts = self.get_accounts()
            return [acc for acc in accounts if acc.enabled]
    
    def get_account(self, account_id: str) -> Optional[Account]:
        """根据ID获取账户"""
        if self.mode == "legacy":
            return self.account_manager.get_account(account_id)
        else:
            accounts = self.get_accounts()
            for acc in accounts:
                if acc.id == account_id:
                    return acc
            return None
    
    def get_default_account(self) -> Optional[Account]:
        """获取默认账户"""
        if self.mode == "legacy":
            return self.account_manager.get_default_account()
        else:
            # 在新模式中，返回第一个启用的邮箱
            enabled_mailboxes = self.user_manager.get_enabled_mailboxes()
            if enabled_mailboxes:
                mailbox = enabled_mailboxes[0]
                user = self.user_manager.get_user(mailbox.user_id)
                if user:
                    return Account(
                        account_id=mailbox.id,
                        name=mailbox.name,
                        config_dir=self.config_dir,
                        outlook_config_path=mailbox.outlook_config or "",
                        persona_config_path=mailbox.persona_file or "",
                        triggers_config_path=mailbox.triggers_config or "",
                        memory_db_suffix=mailbox.memory_db_suffix or f"{mailbox.user_id}_{mailbox.id}",
                        enabled=mailbox.enabled,
                        user_email=mailbox.user_email,  # 新增字段
                        deepseek_api_key=user.api_config.get("deepseek_api_key"),
                        deepseek_base_url=user.api_config.get("deepseek_base_url", "https://api.deepseek.com"),
                        mcp_server_url=user.api_config.get("mcp_server_url", "http://localhost:8000"),
                        mcp_namespace=user.api_config.get("mcp_namespace")
                    )
            return None
    
    # 新架构特有的方法
    def get_all_users(self):
        """获取所有用户（仅新模式可用）"""
        if self.mode == "new" and self.user_manager:
            return self.user_manager.get_all_users()
        return []
    
    def get_user_mailboxes(self, user_id: str):
        """获取用户的所有邮箱（仅新模式可用）"""
        if self.mode == "new" and self.user_manager:
            return self.user_manager.get_user_mailboxes(user_id)
        return []
    
    def validate_configs(self):
        """验证所有配置"""
        if self.mode == "legacy":
            # 旧模式验证
            errors = []
            for account in self.get_accounts():
                errors.extend(account.validate_paths())
            return {"accounts": errors}
        else:
            # 新模式验证
            return self.user_manager.validate_configs()


if __name__ == "__main__":
    # 测试代码
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # 测试旧模式
    print("=== 测试旧模式 ===")
    manager = AccountManager("../../config")
    print(f"加载账户数量: {len(manager.get_all_accounts())}")
    for acc in manager.get_all_accounts():
        print(f"  - {acc}")
    
    # 测试统一管理器
    print("\n=== 测试统一管理器 ===")
    unified = UnifiedAccountManager("../../config")
    print(f"当前模式: {unified.get_mode()}")
    print(f"账户数量: {len(unified.get_accounts())}")
    
    if unified.get_mode() == "new":
        print(f"用户数量: {len(unified.get_all_users())}")
        for user in unified.get_all_users():
            print(f"  用户: {user.id} ({user.name})")
            mailboxes = unified.get_user_mailboxes(user.id)
            print(f"    邮箱数量: {len(mailboxes)}")
