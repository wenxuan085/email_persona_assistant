#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
扩展的配置验证器
专门用于验证用户-邮箱-人设三层架构的配置
"""

import json
import os
import re
from pathlib import Path
from typing import Dict, List, Any, Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class ConfigValidatorExtended:
    """扩展的配置验证器"""
    
    def __init__(self, config_dir: str):
        """
        初始化配置验证器
        
        Args:
            config_dir: 配置文件目录
        """
        self.config_dir = Path(config_dir)
    
    def validate_all(self) -> Dict[str, Any]:
        """
        验证所有配置
        
        Returns:
            包含验证结果的字典
        """
        results = {
            "overall_status": "unknown",
            "mode": self._detect_mode(),
            "errors": [],
            "warnings": [],
            "validations": {}
        }
        
        mode = results["mode"]
        
        if mode == "new":
            # 验证新模式配置
            user_validation = self.validate_users_config()
            mailbox_validation = self.validate_mailboxes_config()
            
            results["validations"]["users"] = user_validation
            results["validations"]["mailboxes"] = mailbox_validation
            
            # 收集所有错误和警告
            if user_validation.get("has_errors"):
                results["errors"].extend(user_validation.get("errors", []))
            if user_validation.get("has_warnings"):
                results["warnings"].extend(user_validation.get("warnings", []))
                
            if mailbox_validation.get("has_errors"):
                results["errors"].extend(mailbox_validation.get("errors", []))
            if mailbox_validation.get("has_warnings"):
                results["warnings"].extend(mailbox_validation.get("warnings", []))
            
            # 验证用户和邮箱之间的关系
            relation_validation = self.validate_user_mailbox_relations()
            results["validations"]["relations"] = relation_validation
            
            if relation_validation.get("has_errors"):
                results["errors"].extend(relation_validation.get("errors", []))
            if relation_validation.get("has_warnings"):
                results["warnings"].extend(relation_validation.get("warnings", []))
            
        else:
            # 验证旧模式配置
            accounts_validation = self.validate_accounts_config()
            results["validations"]["accounts"] = accounts_validation
            
            if accounts_validation.get("has_errors"):
                results["errors"].extend(accounts_validation.get("errors", []))
            if accounts_validation.get("has_warnings"):
                results["warnings"].extend(accounts_validation.get("warnings", []))
        
        # 确定整体状态
        if results["errors"]:
            results["overall_status"] = "error"
        elif results["warnings"]:
            results["overall_status"] = "warning"
        else:
            results["overall_status"] = "ok"
        
        return results
    
    def _detect_mode(self) -> str:
        """检测当前配置模式"""
        users_path = self.config_dir / "users.json"
        mailboxes_path = self.config_dir / "mailboxes.json"
        accounts_path = self.config_dir / "accounts.json"
        
        if users_path.exists() and mailboxes_path.exists():
            return "new"
        elif accounts_path.exists():
            return "legacy"
        else:
            return "new"  # 默认使用新模式
    
    def validate_users_config(self) -> Dict[str, Any]:
        """验证用户配置"""
        users_path = self.config_dir / "users.json"
        validation = {
            "file_exists": False,
            "is_valid_json": False,
            "has_errors": False,
            "has_warnings": False,
            "errors": [],
            "warnings": [],
            "users_count": 0,
            "enabled_users_count": 0
        }
        
        if not users_path.exists():
            validation["errors"].append("users.json 文件不存在")
            validation["has_errors"] = True
            return validation
        
        validation["file_exists"] = True
        
        # 验证JSON格式
        try:
            with open(users_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            validation["is_valid_json"] = True
        except json.JSONDecodeError as e:
            validation["errors"].append(f"users.json JSON格式错误: {e}")
            validation["has_errors"] = True
            return validation
        
        # 验证必需字段
        if "users" not in data:
            validation["errors"].append("users.json 缺少 'users' 字段")
            validation["has_errors"] = True
        
        users = data.get("users", [])
        validation["users_count"] = len(users)
        
        if not isinstance(users, list):
            validation["errors"].append("'users' 字段必须是数组")
            validation["has_errors"] = True
            return validation
        
        # 验证每个用户
        user_ids = set()
        for idx, user in enumerate(users):
            if not isinstance(user, dict):
                validation["errors"].append(f"用户 #{idx} 必须是对象")
                validation["has_errors"] = True
                continue
            
            # 验证必需字段
            required_fields = ["id", "name", "enabled"]
            for field in required_fields:
                if field not in user:
                    validation["errors"].append(f"用户 #{idx} 缺少必需字段 '{field}'")
                    validation["has_errors"] = True
            
            # 验证用户ID唯一性
            user_id = user.get("id")
            if user_id:
                if user_id in user_ids:
                    validation["errors"].append(f"用户ID重复: {user_id}")
                    validation["has_errors"] = True
                else:
                    user_ids.add(user_id)
            
            # 验证ID格式
            if user_id and not self._is_valid_id(user_id):
                validation["warnings"].append(f"用户ID '{user_id}' 包含特殊字符，建议只使用字母、数字和下划线")
                validation["has_warnings"] = True
            
            # 验证API配置
            api_config = user.get("api_config", {})
            if api_config:
                if "deepseek_base_url" in api_config:
                    url = api_config["deepseek_base_url"]
                    if not self._is_valid_url(url):
                        validation["warnings"].append(f"用户 {user_id} 的 deepseek_base_url 格式可能不正确: {url}")
                        validation["has_warnings"] = True
            
            # 统计启用的用户
            if user.get("enabled", False):
                validation["enabled_users_count"] += 1
        
        # 验证默认用户
        default_user = data.get("default_user")
        if default_user and default_user not in user_ids:
            validation["warnings"].append(f"默认用户 '{default_user}' 不存在于用户列表中")
            validation["has_warnings"] = True
        
        return validation
    
    def validate_mailboxes_config(self) -> Dict[str, Any]:
        """验证邮箱配置（支持简化模型版本3.0）"""
        mailboxes_path = self.config_dir / "mailboxes.json"
        validation = {
            "file_exists": False,
            "is_valid_json": False,
            "has_errors": False,
            "has_warnings": False,
            "errors": [],
            "warnings": [],
            "mailboxes_count": 0,
            "enabled_mailboxes_count": 0
        }
        
        if not mailboxes_path.exists():
            validation["errors"].append("mailboxes.json 文件不存在")
            validation["has_errors"] = True
            return validation
        
        validation["file_exists"] = True
        
        # 验证JSON格式
        try:
            with open(mailboxes_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            validation["is_valid_json"] = True
        except json.JSONDecodeError as e:
            validation["errors"].append(f"mailboxes.json JSON格式错误: {e}")
            validation["has_errors"] = True
            return validation
        
        # 检查版本信息
        version = data.get("version", "2.0")
        schema = data.get("schema", "")
        is_simplified_model = (version == "3.0" and schema == "simplified_v1")
        if is_simplified_model:
            validation["warnings"].append("检测到简化模型配置（版本3.0）")
            validation["has_warnings"] = True
        
        # 验证必需字段
        if "mailboxes" not in data:
            validation["errors"].append("mailboxes.json 缺少 'mailboxes' 字段")
            validation["has_errors"] = True
        
        mailboxes = data.get("mailboxes", [])
        validation["mailboxes_count"] = len(mailboxes)
        
        if not isinstance(mailboxes, list):
            validation["errors"].append("'mailboxes' 字段必须是数组")
            validation["has_errors"] = True
            return validation
        
        # 验证每个邮箱
        mailbox_ids = set()
        for idx, mailbox in enumerate(mailboxes):
            if not isinstance(mailbox, dict):
                validation["errors"].append(f"邮箱 #{idx} 必须是对象")
                validation["has_errors"] = True
                continue
            
            # 根据模型版本确定必需字段
            if is_simplified_model:
                # 简化模型必需字段
                required_fields = ["id", "name", "email", "user_email", "enabled"]
            else:
                # 旧模型必需字段
                required_fields = ["id", "user_id", "name", "email", "enabled"]
            
            for field in required_fields:
                if field not in mailbox:
                    validation["errors"].append(f"邮箱 #{idx} 缺少必需字段 '{field}'")
                    validation["has_errors"] = True
            
            # 验证邮箱ID唯一性
            mailbox_id = mailbox.get("id")
            if mailbox_id:
                if mailbox_id in mailbox_ids:
                    validation["errors"].append(f"邮箱ID重复: {mailbox_id}")
                    validation["has_errors"] = True
                else:
                    mailbox_ids.add(mailbox_id)
            
            # 验证ID格式
            if mailbox_id and not self._is_valid_id(mailbox_id):
                validation["warnings"].append(f"邮箱ID '{mailbox_id}' 包含特殊字符，建议只使用字母、数字和下划线")
                validation["has_warnings"] = True
            
            # 验证发件邮箱格式
            email = mailbox.get("email", "")
            if email and not self._is_valid_email(email):
                validation["warnings"].append(f"邮箱 {mailbox_id} 的发件邮箱地址格式可能不正确: {email}")
                validation["has_warnings"] = True
            
            # 验证收件邮箱格式（user_email）- 简化模型必需
            user_email = mailbox.get("user_email", "")
            if user_email and not self._is_valid_email(user_email):
                validation["warnings"].append(f"邮箱 {mailbox_id} 的收件邮箱地址格式可能不正确: {user_email}")
                validation["has_warnings"] = True
            
            # 验证配置文件路径（移除senders_file）
            config_fields = ["outlook_config", "persona_file", "triggers_config"]
            for field in config_fields:
                path = mailbox.get(field)
                if path:
                    full_path = self.config_dir / path
                    if not full_path.exists():
                        validation["warnings"].append(f"邮箱 {mailbox_id} 的 {field} 文件不存在: {path}")
                        validation["has_warnings"] = True
            
            # 验证回复策略配置（如果存在）
            if "reply_strategy" in mailbox:
                reply_strategy = mailbox["reply_strategy"]
                if not isinstance(reply_strategy, dict):
                    validation["warnings"].append(f"邮箱 {mailbox_id} 的 reply_strategy 必须是对象")
                    validation["has_warnings"] = True
            
            # 统计启用的邮箱
            if mailbox.get("enabled", False):
                validation["enabled_mailboxes_count"] += 1
        
        return validation
    
    def validate_user_mailbox_relations(self) -> Dict[str, Any]:
        """验证用户和邮箱之间的关系（支持简化模型）"""
        validation = {
            "has_errors": False,
            "has_warnings": False,
            "errors": [],
            "warnings": [],
            "users_without_mailboxes": [],
            "mailboxes_without_users": []
        }
        
        # 加载用户和邮箱数据
        users_data = self._load_json_file("users.json")
        mailboxes_data = self._load_json_file("mailboxes.json")
        
        if not users_data or not mailboxes_data:
            validation["errors"].append("无法加载用户或邮箱数据")
            validation["has_errors"] = True
            return validation
        
        users = users_data.get("users", [])
        mailboxes = mailboxes_data.get("mailboxes", [])
        
        # 检查配置版本
        version = mailboxes_data.get("version", "2.0")
        schema = mailboxes_data.get("schema", "")
        is_simplified_model = (version == "3.0" and schema == "simplified_v1")
        
        # 收集用户ID
        user_ids = {user.get("id") for user in users if user.get("id")}
        
        if is_simplified_model:
            # 简化模型：邮箱没有user_id字段，通过user_email关联
            # 检查用户邮箱是否与邮箱配置中的user_email匹配
            user_emails = {user.get("email") for user in users if user.get("email")}
            mailbox_user_emails = {mb.get("user_email") for mb in mailboxes if mb.get("user_email")}
            
            # 检查没有关联邮箱的用户（通过邮箱地址）
            for user in users:
                user_email = user.get("email")
                user_id = user.get("id")
                if user_email and user_email not in mailbox_user_emails:
                    validation["warnings"].append(f"用户 '{user_id}' 的邮箱地址没有关联的邮箱配置")
                    validation["has_warnings"] = True
                    validation["users_without_mailboxes"].append(user_id)
            
            # 检查引用不存在的用户邮箱的邮箱
            for mailbox in mailboxes:
                user_email = mailbox.get("user_email")
                mailbox_id = mailbox.get("id")
                
                if user_email and user_email not in user_emails:
                    validation["warnings"].append(f"邮箱 '{mailbox_id}' 引用了不存在的用户邮箱: {user_email}")
                    validation["has_warnings"] = True
                    validation["mailboxes_without_users"].append(mailbox_id)
        else:
            # 旧模型：通过user_id字段关联
            mailbox_user_ids = {mb.get("user_id") for mb in mailboxes if mb.get("user_id")}
            
            # 检查没有邮箱的用户
            for user_id in user_ids:
                if user_id not in mailbox_user_ids:
                    validation["warnings"].append(f"用户 '{user_id}' 没有关联的邮箱")
                    validation["has_warnings"] = True
                    validation["users_without_mailboxes"].append(user_id)
            
            # 检查引用不存在的用户的邮箱
            for mailbox in mailboxes:
                user_id = mailbox.get("user_id")
                mailbox_id = mailbox.get("id")
                
                if user_id and user_id not in user_ids:
                    validation["errors"].append(f"邮箱 '{mailbox_id}' 引用了不存在的用户: {user_id}")
                    validation["has_errors"] = True
                    validation["mailboxes_without_users"].append(mailbox_id)
        
        return validation
    
    def validate_accounts_config(self) -> Dict[str, Any]:
        """验证旧模式的账户配置（更新以支持user_email字段）"""
        accounts_path = self.config_dir / "accounts.json"
        validation = {
            "file_exists": False,
            "is_valid_json": False,
            "has_errors": False,
            "has_warnings": False,
            "errors": [],
            "warnings": [],
            "accounts_count": 0,
            "enabled_accounts_count": 0
        }
        
        if not accounts_path.exists():
            validation["errors"].append("accounts.json 文件不存在")
            validation["has_errors"] = True
            return validation
        
        validation["file_exists"] = True
        
        # 验证JSON格式
        try:
            with open(accounts_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            validation["is_valid_json"] = True
        except json.JSONDecodeError as e:
            validation["errors"].append(f"accounts.json JSON格式错误: {e}")
            validation["has_errors"] = True
            return validation
        
        # 验证必需字段
        if "accounts" not in data:
            validation["errors"].append("accounts.json 缺少 'accounts' 字段")
            validation["has_errors"] = True
        
        accounts = data.get("accounts", [])
        validation["accounts_count"] = len(accounts)
        
        if not isinstance(accounts, list):
            validation["errors"].append("'accounts' 字段必须是数组")
            validation["has_errors"] = True
            return validation
        
        # 验证每个账户
        account_ids = set()
        for idx, account in enumerate(accounts):
            if not isinstance(account, dict):
                validation["errors"].append(f"账户 #{idx} 必须是对象")
                validation["has_errors"] = True
                continue
            
            # 验证必需字段
            required_fields = ["id", "name", "enabled"]
            for field in required_fields:
                if field not in account:
                    validation["errors"].append(f"账户 #{idx} 缺少必需字段 '{field}'")
                    validation["has_errors"] = True
            
            # 验证账户ID唯一性
            account_id = account.get("id")
            if account_id:
                if account_id in account_ids:
                    validation["errors"].append(f"账户ID重复: {account_id}")
                    validation["has_errors"] = True
                else:
                    account_ids.add(account_id)
            
            # 验证配置文件路径（移除senders_file）
            config_fields = ["outlook_config", "persona_config", "triggers_config"]
            for field in config_fields:
                path = account.get(field)
                if path:
                    full_path = self.config_dir / path
                    if not full_path.exists():
                        validation["warnings"].append(f"账户 {account_id} 的 {field} 文件不存在: {path}")
                        validation["has_warnings"] = True
            
            # 验证user_email字段（如果存在）
            user_email = account.get("user_email")
            if user_email and not self._is_valid_email(user_email):
                validation["warnings"].append(f"账户 {account_id} 的收件邮箱地址格式可能不正确: {user_email}")
                validation["has_warnings"] = True
            
            # 统计启用的账户
            if account.get("enabled", False):
                validation["enabled_accounts_count"] += 1
        
        # 验证默认账户
        default_account = data.get("default_account")
        if default_account and default_account not in account_ids:
            validation["warnings"].append(f"默认账户 '{default_account}' 不存在于账户列表中")
            validation["has_warnings"] = True
        
        return validation
    
    def _load_json_file(self, filename: str) -> Optional[Dict[str, Any]]:
        """加载JSON文件"""
        file_path = self.config_dir / filename
        if not file_path.exists():
            return None
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except json.JSONDecodeError:
            return None
    
    def _is_valid_id(self, id_str: str) -> bool:
        """验证ID格式（只允许字母、数字、下划线）"""
        return bool(re.match(r'^[a-zA-Z0-9_]+$', id_str))
    
    def _is_valid_email(self, email: str) -> bool:
        """验证邮箱格式（简单验证）"""
        return bool(re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email))
    
    def _is_valid_url(self, url: str) -> bool:
        """验证URL格式（简单验证）"""
        return bool(re.match(r'^https?://[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', url))


def validate_config_api(config_dir: str) -> Dict[str, Any]:
    """
    API函数：验证配置
    
    Args:
        config_dir: 配置文件目录
        
    Returns:
        验证结果
    """
    validator = ConfigValidatorExtended(config_dir)
    return validator.validate_all()


if __name__ == "__main__":
    # 测试代码
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    validator = ConfigValidatorExtended("../../config")
    results = validator.validate_all()
    
    print("配置验证结果:")
    print(f"模式: {results['mode']}")
    print(f"整体状态: {results['overall_status']}")
    print(f"错误数量: {len(results['errors'])}")
    print(f"警告数量: {len(results['warnings'])}")
    
    if results['errors']:
        print("\n错误列表:")
        for error in results['errors']:
            print(f"  - {error}")
    
    if results['warnings']:
        print("\n警告列表:")
        for warning in results['warnings']:
            print(f"  - {warning}")
    
    # 显示验证详情
    for key, value in results['validations'].items():
        print(f"\n{key} 验证:")
        if isinstance(value, dict):
            for subkey, subvalue in value.items():
                if subkey not in ['errors', 'warnings']:
                    print(f"  {subkey}: {subvalue}")