#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置文件验证工具
验证JSON配置文件的完整性和有效性
"""

import json
import os
import logging
import yaml
from typing import Dict, Any, Optional, List, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)


class ConfigValidationError(Exception):
    """配置验证错误"""
    pass


class ConfigValidator:
    """配置文件验证器"""
    
    # 必需字段定义（文件路径 -> 必需字段列表）
    REQUIRED_FIELDS = {
        "persona.json": ["name", "personality", "knowledge"],
        "outlook_config.json": ["client_id", "tenant_id", "client_secret", "scopes"],
        "triggers.json": ["reply", "proactive"],
        "festivals.json": ["lunar_festivals", "solar_festivals"],
        "service_config.json": ["service_name", "display_name", "description"]
    }
    
    # 字段类型验证（可选）
    FIELD_TYPES = {
        "persona.json": {
            "name": str,
            "personality": dict,
            "knowledge": dict
        },
        "outlook_config.json": {
            "client_id": str,
            "tenant_id": str,
            "client_secret": str,
            "scopes": list
        },
        "persona_selection.json": {
            "selected_persona": str,
            "personas_dir": str
        }
    }
    
    @classmethod
    def validate_config_file(cls, config_path: str) -> Tuple[bool, List[str]]:
        """
        验证单个配置文件
        
        Args:
            config_path: 配置文件路径
            
        Returns:
            (是否有效, 错误消息列表)
        """
        errors = []
        
        # 检查文件是否存在
        if not os.path.exists(config_path):
            errors.append(f"配置文件不存在: {config_path}")
            return False, errors
        
        # 检查文件可读性
        if not os.access(config_path, os.R_OK):
            errors.append(f"配置文件不可读: {config_path}")
            return False, errors
        
        # 根据文件扩展名解析配置
        ext = os.path.splitext(config_path)[1].lower()
        config_data = None
        
        if ext == '.json':
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
            except json.JSONDecodeError as e:
                errors.append(f"配置文件JSON格式错误: {e}")
                return False, errors
            except UnicodeDecodeError as e:
                errors.append(f"配置文件编码错误: {e}")
                return False, errors
        elif ext == '.md':
            try:
                config_data = cls._parse_markdown_config(config_path)
            except ValueError as e:
                errors.append(f"Markdown配置文件解析错误: {e}")
                return False, errors
            except Exception as e:
                errors.append(f"读取Markdown配置文件失败: {e}")
                return False, errors
        else:
            errors.append(f"不支持的文件扩展名: {ext}")
            return False, errors
        
        # 获取文件名用于验证规则
        filename = os.path.basename(config_path)
        
        # 检查必需字段
        if filename in cls.REQUIRED_FIELDS:
            required_fields = cls.REQUIRED_FIELDS[filename]
            # 对于outlook_config.json，如果模式为com，则跳过client_id等字段的检查
            if filename == "outlook_config.json" and config_data.get("mode", "").lower() == "com":
                # COM模式只需要mode字段，其他字段可选
                required_fields = ["mode"]
            for field in required_fields:
                if field not in config_data:
                    errors.append(f"缺少必需字段: {field}")
        
        # 检查字段类型
        if filename in cls.FIELD_TYPES:
            type_rules = cls.FIELD_TYPES[filename]
            # 对于outlook_config.json，如果模式为com，则跳过字段类型检查
            if filename == "outlook_config.json" and config_data.get("mode", "").lower() == "com":
                # COM模式下跳过字段类型检查
                pass
            else:
                for field, expected_type in type_rules.items():
                    if field in config_data:
                        if not isinstance(config_data[field], expected_type):
                            errors.append(f"字段类型错误: {field} 应为 {expected_type.__name__}")
        
        # 特定文件额外验证
        if filename == "outlook_config.json":
            errors.extend(cls._validate_outlook_config(config_data))
        elif filename == "persona.json":
            errors.extend(cls._validate_persona_config(config_data))
        elif filename == "triggers.json":
            errors.extend(cls._validate_triggers_config(config_data))
        elif filename == "persona_selection.json":
            config_dir = os.path.dirname(config_path)
            errors.extend(cls._validate_persona_selection_config(config_data, config_dir))
        
        return len(errors) == 0, errors
    
    @staticmethod
    def _parse_markdown_config(file_path: str) -> Dict[str, Any]:
        """
        解析 Markdown 配置文件，提取 YAML front matter 配置
        """
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # 检测 front matter 分隔符
        if content.startswith('---'):
            parts = content.split('---', 2)
            if len(parts) >= 3:
                yaml_content = parts[1].strip()
            else:
                yaml_content = ''
        else:
            yaml_content = ''
        
        config = {}
        if yaml_content:
            try:
                config = yaml.safe_load(yaml_content)
                if config is None:
                    config = {}
            except yaml.YAMLError as e:
                raise ValueError(f"YAML front matter 解析错误: {e}")
        return config

    @staticmethod
    def _validate_outlook_config(config: Dict[str, Any]) -> List[str]:
        """验证Outlook配置"""
        errors = []
        
        mode = config.get("mode", "").lower()
        if mode == "com":
            # COM模式下不需要验证scopes和api_endpoint
            # 可选：验证COM特定字段（如profile, mailbox）
            pass
        else:
            # Graph API模式：检查必要权限和API端点
            required_scopes = {"Mail.Read", "Mail.Send"}
            scopes = set(config.get("scopes", []))
            missing_scopes = required_scopes - scopes
            if missing_scopes:
                errors.append(f"缺少必要API权限: {missing_scopes}")
            
            # 检查API端点格式
            api_endpoint = config.get("api_endpoint", "")
            if not api_endpoint.startswith("https://"):
                errors.append("api_endpoint 必须使用HTTPS")
        
        return errors
    
    @staticmethod
    def _validate_persona_config(config: Dict[str, Any]) -> List[str]:
        """验证人设配置"""
        errors = []
        
        # 检查性格描述
        personality = config.get("personality", {})
        if not personality.get("tone"):
            errors.append("personality.tone 不能为空")
        
        # 检查兴趣列表
        knowledge = config.get("knowledge", {})
        interests = knowledge.get("interests", [])
        if not interests:
            errors.append("knowledge.interests 不能为空列表")
        
        # 检查问候语模板
        greeting_templates = config.get("greeting_templates", {})
        if not greeting_templates.get("morning"):
            errors.append("greeting_templates.morning 不能为空")
        
        return errors
    
    @staticmethod
    def _validate_triggers_config(config: Dict[str, Any]) -> List[str]:
        """验证触发规则配置"""
        errors = []
        
        # 检查回复配置
        reply_config = config.get("reply", {})
        if reply_config.get("enabled", True):
            check_interval = reply_config.get("check_interval_minutes", 5)
            if check_interval < 1 or check_interval > 60:
                errors.append("reply.check_interval_minutes 应在1-60分钟之间")
        
        # 检查主动发送配置
        proactive_config = config.get("proactive", {})
        if proactive_config.get("enabled", True):
            min_days = proactive_config.get("min_interval_days", 2)
            max_days = proactive_config.get("max_interval_days", 7)
            if min_days < 1:
                errors.append("proactive.min_interval_days 应大于等于1")
            if max_days < min_days:
                errors.append("proactive.max_interval_days 应大于等于 min_interval_days")
        
        return errors

    @staticmethod
    def _validate_persona_selection_config(config: Dict[str, Any], config_dir: str) -> List[str]:
        """验证persona选择配置"""
        errors = []
        
        selected = config.get("selected_persona")
        if not selected:
            errors.append("selected_persona 不能为空")
            return errors
        
        personas_dir = config.get("personas_dir", "personas")
        persona_path = os.path.join(config_dir, personas_dir, selected)
        
        if not os.path.exists(persona_path):
            errors.append(f"选择的persona文件不存在: {persona_path}")
        
        return errors
    
    @classmethod
    def validate_environment_variables(cls, config_dir: str = None) -> Tuple[bool, List[str]]:
        """
        验证环境变量

        Args:
            config_dir: 配置文件目录（用于读取.env文件）

        Returns:
            (是否有效, 错误消息列表)
        """
        import os
        errors = []
        warnings = []
        
        # 首先尝试加载.env文件
        env_vars_loaded = False
        
        # 尝试从多个位置加载.env文件
        env_paths = []
        
        # 1. 项目根目录（config_dir的父目录）
        if config_dir:
            project_root = os.path.dirname(config_dir)
            env_paths.append(os.path.join(project_root, ".env"))
        
        # 2. 配置文件目录
        if config_dir:
            env_paths.append(os.path.join(config_dir, ".env"))
        
        # 3. 当前工作目录
        env_paths.append(".env")
        
        for env_path in env_paths:
            if os.path.exists(env_path):
                try:
                    # 简单解析.env文件（每行 KEY=VALUE 格式）
                    with open(env_path, 'r', encoding='utf-8') as f:
                        for line in f:
                            line = line.strip()
                            if not line or line.startswith('#'):
                                continue
                            if '=' in line:
                                key, value = line.split('=', 1)
                                key = key.strip()
                                value = value.strip()
                                # 设置到环境变量中（仅当前进程）
                                os.environ[key] = value
                    env_vars_loaded = True
                    warnings.append(f".env 文件已加载: {env_path}")
                    break  # 加载第一个找到的.env文件
                except Exception as e:
                    warnings.append(f".env 文件加载失败 ({env_path}): {e}")
        
        if not env_vars_loaded:
            warnings.append(".env 文件不存在，建议创建环境变量配置文件")
        
        # 检查是否使用COM模式（通过读取outlook_config.json）
        use_com_mode = False
        if config_dir:
            outlook_config_path = os.path.join(config_dir, "outlook_config.json")
            if os.path.exists(outlook_config_path):
                try:
                    with open(outlook_config_path, 'r', encoding='utf-8') as f:
                        outlook_config = json.load(f)
                    mode = outlook_config.get("mode", "").lower()
                    if mode == "com":
                        use_com_mode = True
                except Exception:
                    pass
        
        # 必需的环境变量（如果未设置会导致严重错误）
        required_env_vars = [
            "DEEPSEEK_API_KEY",  # 始终需要DeepSeek API密钥
        ]
        
        # 如果不是COM模式，则需要Outlook环境变量
        if not use_com_mode:
            required_env_vars.extend([
                "OUTLOOK_CLIENT_ID",
                "OUTLOOK_CLIENT_SECRET",
            ])
        
        for var in required_env_vars:
            if not os.getenv(var):
                errors.append(f"必需环境变量未设置: {var}")
        
        # 推荐设置的环境变量
        recommended_env_vars = [
            "MCP_SERVER_URL",
            "TIMEZONE",
        ]
        
        # 如果不是COM模式，推荐设置Outlook租户ID
        if not use_com_mode:
            recommended_env_vars.append("OUTLOOK_TENANT_ID")
        
        for var in recommended_env_vars:
            if not os.getenv(var):
                warnings.append(f"推荐环境变量未设置: {var}")
        
        # 验证特定格式（仅当使用Graph模式时）
        if not use_com_mode:
            client_id = os.getenv("OUTLOOK_CLIENT_ID")
            if client_id and not (client_id.startswith("https://") or len(client_id) == 36):
                warnings.append("OUTLOOK_CLIENT_ID 格式可能不正确，应为GUID格式")
        
        return len(errors) == 0, errors + warnings

    @classmethod
    def validate_all_configs(cls, config_dir: str) -> Dict[str, Tuple[bool, List[str]]]:
        """
        验证所有配置文件
        
        Args:
            config_dir: 配置文件目录
            
        Returns:
            字典: 文件名 -> (是否有效, 错误列表)
        """
        results = {}
        
        for filename in cls.REQUIRED_FIELDS.keys():
            config_path = os.path.join(config_dir, filename)
            if os.path.exists(config_path):
                valid, errors = cls.validate_config_file(config_path)
                results[filename] = (valid, errors)
            else:
                results[filename] = (False, [f"文件不存在: {filename}"])
        
        # 验证可选文件
        optional_files = ["senders.txt", ".env", "persona_selection.json"]
        for filename in optional_files:
            config_path = os.path.join(config_dir, filename)
            if os.path.exists(config_path):
                # 简单存在性检查
                results[filename] = (True, [])
            else:
                results[filename] = (True, [f"可选文件不存在: {filename}"])
        
        return results
    
    @classmethod
    def validate_cross_config_consistency(cls, config_dir: str) -> Tuple[bool, List[str]]:
        """
        验证跨配置文件的一致性
        
        Args:
            config_dir: 配置文件目录
            
        Returns:
            (是否有效, 错误消息列表)
        """
        errors = []
        warnings = []
        
        # 检查senders.txt中的邮箱格式
        senders_path = os.path.join(config_dir, "senders.txt")
        if os.path.exists(senders_path):
            try:
                with open(senders_path, 'r', encoding='utf-8') as f:
                    for line_num, line in enumerate(f, 1):
                        line = line.strip()
                        if not line or line.startswith('#'):
                            continue
                        # 简单邮箱格式验证
                        if '@' not in line or '.' not in line.split('@')[-1]:
                            warnings.append(f"senders.txt 第{line_num}行邮箱格式可能不正确: {line}")
            except Exception as e:
                errors.append(f"senders.txt 读取失败: {e}")
        
        # 检查outlook_config.json中的client_id和tenant_id格式（仅Graph模式）
        outlook_config_path = os.path.join(config_dir, "outlook_config.json")
        if os.path.exists(outlook_config_path):
            try:
                with open(outlook_config_path, 'r', encoding='utf-8') as f:
                    outlook_config = json.load(f)
                
                mode = outlook_config.get("mode", "").lower()
                if mode != "com":
                    # 仅Graph模式检查client_id和tenant_id
                    client_id = outlook_config.get("client_id", "")
                    tenant_id = outlook_config.get("tenant_id", "")
                    
                    # GUID格式简单检查（长度为36，包含连字符）
                    if client_id and len(client_id) != 36 and not client_id.startswith("https://"):
                        warnings.append("outlook_config.json client_id 格式可能不正确，应为GUID格式")
                    if tenant_id and len(tenant_id) != 36:
                        warnings.append("outlook_config.json tenant_id 格式可能不正确，应为GUID格式")
                    
            except Exception as e:
                errors.append(f"outlook_config.json 读取失败: {e}")
        
        # 检查festivals.json中的日期有效性
        festivals_path = os.path.join(config_dir, "festivals.json")
        if os.path.exists(festivals_path):
            try:
                with open(festivals_path, 'r', encoding='utf-8') as f:
                    festivals_config = json.load(f)
                
                # 检查农历月份和日期范围
                lunar_festivals = festivals_config.get("lunar_festivals", [])
                for fest in lunar_festivals:
                    month = fest.get("lunar_month")
                    day = fest.get("lunar_day")
                    if month and (month < 1 or month > 12):
                        warnings.append(f"节日 {fest.get('name')} 农历月份超出范围: {month}")
                    if day and (day < 1 or day > 30):
                        warnings.append(f"节日 {fest.get('name')} 农历日期超出范围: {day}")
                
                # 检查公历月份和日期范围
                solar_festivals = festivals_config.get("solar_festivals", [])
                for fest in solar_festivals:
                    month = fest.get("month")
                    day = fest.get("day")
                    if month and (month < 1 or month > 12):
                        warnings.append(f"节日 {fest.get('name')} 公历月份超出范围: {month}")
                    if day and (day < 1 or day > 31):
                        warnings.append(f"节日 {fest.get('name')} 公历日期超出范围: {day}")
                        
            except Exception as e:
                errors.append(f"festivals.json 读取失败: {e}")
        
        return len(errors) == 0, errors + warnings

    @classmethod
    def print_validation_report(cls, results: Dict[str, Tuple[bool, List[str]]]) -> bool:
        """
        打印验证报告
        
        Args:
            results: 验证结果
            
        Returns:
            所有配置是否有效
        """
        all_valid = True
        
        print("=" * 60)
        print("配置文件验证报告")
        print("=" * 60)
        
        for filename, (valid, errors) in results.items():
            status = "[PASS]" if valid else "[FAIL]"
            print(f"\n{filename}: {status}")
            
            if not valid:
                all_valid = False
                for error in errors:
                    print(f"  - {error}")
        
        print("\n" + "=" * 60)
        if all_valid:
            print("所有配置文件验证通过！")
        else:
            print("发现配置问题，请修复后再启动服务。")
        
        return all_valid


def validate_configs_on_startup(config_dir: Optional[str] = None) -> bool:
    """
    启动时验证配置（主程序调用）
    
    Args:
        config_dir: 配置文件目录，如为None则使用默认目录
        
    Returns:
        配置是否有效
    """
    if config_dir is None:
        config_dir = os.path.join(Path(__file__).parent.parent.parent, "config")
    
    try:
        validator = ConfigValidator()
        
        # 验证环境变量
        env_valid, env_messages = validator.validate_environment_variables(config_dir)
        
        # 验证配置文件
        file_results = validator.validate_all_configs(config_dir)
        
        # 验证跨配置一致性
        consistency_valid, consistency_messages = validator.validate_cross_config_consistency(config_dir)
        
        # 合并结果
        all_valid = env_valid and consistency_valid
        for _, (valid, _) in file_results.items():
            if not valid:
                all_valid = False
        
        # 打印报告
        print("=" * 60)
        print("启动配置验证报告")
        print("=" * 60)
        
        # 环境变量报告
        print(f"\n环境变量: {'[PASS]' if env_valid else '[FAIL]'}")
        for msg in env_messages:
            print(f"  - {msg}")
        
        # 配置文件报告
        for filename, (valid, errors) in file_results.items():
            status = "[PASS]" if valid else "[FAIL]"
            print(f"\n{filename}: {status}")
            if not valid:
                for error in errors:
                    print(f"  - {error}")
        
        # 一致性检查报告
        print(f"\n跨配置一致性: {'[PASS]' if consistency_valid else '[WARN]'}")
        for msg in consistency_messages:
            print(f"  - {msg}")
        
        print("\n" + "=" * 60)
        if all_valid:
            print("所有配置验证通过！")
        else:
            print("发现配置问题，请修复后再启动服务。")
            print("\n修复建议：")
            print("1. 检查必需环境变量是否设置（DEEPSEEK_API_KEY 始终需要，OUTLOOK_CLIENT_ID/OUTLOOK_CLIENT_SECRET 仅Graph模式需要）")
            print("2. 确保配置文件存在且格式正确（参考config目录下的示例文件）")
            print("3. 验证senders.txt中的邮箱格式（每行一个邮箱地址）")
            print("4. 检查outlook_config.json配置：")
            print("   - Graph模式：检查client_id和tenant_id是否为有效的GUID")
            print("   - COM模式：确保Windows系统已安装Outlook和pywin32")
            print("5. 如需详细帮助，请参阅README.md中的配置说明")
        
        return all_valid
        
    except Exception as e:
        logger.error(f"配置验证过程发生错误: {e}")
        return False


class IntegratedConfigValidator(ConfigValidator):
    """集成配置文件验证器"""
    
    @classmethod
    def validate_integrated_config(cls, config_path: str) -> Tuple[bool, List[str]]:
        """
        验证集成配置文件
        
        Args:
            config_path: 集成配置文件路径
            
        Returns:
            (是否有效, 错误消息列表)
        """
        errors = []
        
        # 检查文件是否存在
        if not os.path.exists(config_path):
            errors.append(f"集成配置文件不存在: {config_path}")
            return False, errors
        
        # 加载配置文件
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                integrated_config = json.load(f)
        except json.JSONDecodeError as e:
            errors.append(f"集成配置文件JSON格式错误: {e}")
            return False, errors
        
        # 验证必需字段
        required_fields = ["metadata", "config_files", "file_contents", "directory_structure"]
        for field in required_fields:
            if field not in integrated_config:
                errors.append(f"集成配置文件缺少必需字段: {field}")
        
        if errors:
            return False, errors
        
        # 验证metadata
        metadata = integrated_config.get("metadata", {})
        metadata_errors = cls._validate_integrated_metadata(metadata)
        errors.extend(metadata_errors)
        
        # 验证config_files
        config_files = integrated_config.get("config_files", {})
        config_files_errors = cls._validate_integrated_config_files(config_files)
        errors.extend(config_files_errors)
        
        # 验证核心配置完整性
        core_config_errors = cls._validate_core_configs_in_integrated(integrated_config)
        errors.extend(core_config_errors)
        
        return len(errors) == 0, errors
    
    @classmethod
    def _validate_integrated_metadata(cls, metadata: Dict[str, Any]) -> List[str]:
        """验证集成配置文件的metadata"""
        errors = []
        
        required_fields = ["version", "format_version", "created_at", "description"]
        for field in required_fields:
            if field not in metadata:
                errors.append(f"metadata缺少必需字段: {field}")
        
        # 验证格式版本
        format_version = metadata.get("format_version")
        if format_version != "1.0":
            errors.append(f"不支持的集成配置文件格式版本: {format_version}")
        
        return errors
    
    @classmethod
    def _validate_integrated_config_files(cls, config_files: Dict[str, Any]) -> List[str]:
        """验证集成配置文件中的config_files"""
        errors = []
        
        # 检查必需的部分
        required_sections = ["root", "users"]
        for section in required_sections:
            if section not in config_files:
                errors.append(f"config_files缺少必需部分: {section}")
        
        # 验证根级配置文件
        root_configs = config_files.get("root", {})
        required_root_configs = ["service_config.json", "triggers.json", "deepseek_config.json"]
        
        for config_file in required_root_configs:
            if config_file not in root_configs:
                errors.append(f"缺少根级配置文件: {config_file}")
        
        # 验证用户配置文件
        users_configs = config_files.get("users", {})
        required_users_configs = ["users.json", "mailboxes.json"]
        
        for config_file in required_users_configs:
            if config_file not in users_configs:
                errors.append(f"缺少用户配置文件: {config_file}")
        
        return errors
    
    @classmethod
    def _validate_core_configs_in_integrated(cls, integrated_config: Dict[str, Any]) -> List[str]:
        """验证集成配置文件中的核心配置"""
        errors = []
        
        config_files = integrated_config.get("config_files", {})
        
        # 验证service_config.json
        service_config = config_files.get("root", {}).get("service_config.json", {})
        if not service_config.get("service_name"):
            errors.append("service_config.json缺少service_name字段")
        
        # 验证triggers.json
        triggers_config = config_files.get("root", {}).get("triggers.json", {})
        if "reply" not in triggers_config:
            errors.append("triggers.json缺少reply配置")
        
        # 验证users.json
        users_config = config_files.get("users", {}).get("users.json", {})
        if not users_config.get("users"):
            errors.append("users.json中没有用户配置")
        
        # 验证mailboxes.json
        mailboxes_config = config_files.get("users", {}).get("mailboxes.json", {})
        if not mailboxes_config.get("mailboxes"):
            errors.append("mailboxes.json中没有邮箱配置")
        
        return errors
    
    @classmethod
    def extract_and_validate_individual_configs(cls, integrated_config: Dict[str, Any],
                                               temp_dir: str) -> Dict[str, Tuple[bool, List[str]]]:
        """
        从集成配置文件中提取并验证单个配置文件
        
        Args:
            integrated_config: 集成配置数据
            temp_dir: 临时目录路径
            
        Returns:
            验证结果字典
        """
        import tempfile
        import shutil
        
        results = {}
        
        # 创建临时目录
        temp_path = Path(temp_dir)
        temp_path.mkdir(parents=True, exist_ok=True)
        
        try:
            # 提取根级配置文件
            root_configs = integrated_config.get("config_files", {}).get("root", {})
            for filename, config_data in root_configs.items():
                file_path = temp_path / filename
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(config_data, f, indent=2, ensure_ascii=False)
                
                # 验证配置文件
                valid, errors = cls.validate_config_file(str(file_path))
                results[filename] = (valid, errors)
            
            # 提取用户配置文件
            users_configs = integrated_config.get("config_files", {}).get("users", {})
            for filename, config_data in users_configs.items():
                file_path = temp_path / filename
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(config_data, f, indent=2, ensure_ascii=False)
                
                # 验证配置文件
                valid, errors = cls.validate_config_file(str(file_path))
                results[filename] = (valid, errors)
            
            # 提取文本文件（不验证内容，只检查格式）
            text_files = integrated_config.get("file_contents", {}).get("text_files", {})
            for file_path, content in text_files.items():
                full_path = temp_path / file_path
                full_path.parent.mkdir(parents=True, exist_ok=True)
                with open(full_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                
                # 简单验证：文件是否存在且可读
                if full_path.exists() and full_path.is_file():
                    results[file_path] = (True, [])
                else:
                    results[file_path] = (False, [f"无法创建文本文件: {file_path}"])
            
            return results
            
        except Exception as e:
            # 清理临时目录
            if temp_path.exists():
                shutil.rmtree(temp_path)
            raise e


def validate_integrated_config_on_startup(config_path: str) -> bool:
    """
    启动时验证集成配置文件
    
    Args:
        config_path: 集成配置文件路径
        
    Returns:
        配置是否有效
    """
    try:
        validator = IntegratedConfigValidator()
        
        # 验证集成配置文件
        valid, errors = validator.validate_integrated_config(config_path)
        
        if not valid:
            print("集成配置文件验证失败:")
            for error in errors:
                print(f"  - {error}")
            return False
        
        print("集成配置文件验证通过!")
        
        # 加载配置文件以提取和验证单个配置
        with open(config_path, 'r', encoding='utf-8') as f:
            integrated_config = json.load(f)
        
        # 创建临时目录验证单个配置
        import tempfile
        temp_dir = tempfile.mkdtemp(prefix="config_validation_")
        
        try:
            print("\n验证单个配置文件...")
            results = validator.extract_and_validate_individual_configs(integrated_config, temp_dir)
            
            # 打印验证报告
            all_valid = True
            for filename, (valid, file_errors) in results.items():
                status = "[PASS]" if valid else "[FAIL]"
                print(f"\n{filename}: {status}")
                if not valid:
                    all_valid = False
                    for error in file_errors:
                        print(f"  - {error}")
            
            if all_valid:
                print("\n所有配置文件验证通过!")
            else:
                print("\n发现配置问题，请修复后再使用。")
            
            return all_valid
            
        finally:
            # 清理临时目录
            import shutil
            if os.path.exists(temp_dir):
                shutil.rmtree(temp_dir)
        
    except Exception as e:
        print(f"集成配置验证过程发生错误: {e}")
        return False


if __name__ == "__main__":
    # 命令行直接验证
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "--integrated":
        # 验证集成配置文件
        config_path = sys.argv[2] if len(sys.argv) > 2 else "config_integrated.json"
        print(f"验证集成配置文件: {config_path}")
        success = validate_integrated_config_on_startup(config_path)
    else:
        # 验证普通配置文件目录
        config_dir = sys.argv[1] if len(sys.argv) > 1 else "../config"
        print(f"验证配置文件目录: {config_dir}")
        success = validate_configs_on_startup(config_dir)
    
    sys.exit(0 if success else 1)