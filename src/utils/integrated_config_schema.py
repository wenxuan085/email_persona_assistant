#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
集成配置文件格式定义
定义将多个配置文件集成到单一JSON文件的格式规范
"""

import json
from typing import Dict, Any, List, Optional
from datetime import datetime
from pathlib import Path


class IntegratedConfigSchema:
    """集成配置文件格式定义"""
    
    # 集成配置文件格式版本
    FORMAT_VERSION = "1.0"
    
    # 必需的核心配置文件
    REQUIRED_CORE_CONFIGS = [
        "service_config.json",
        "triggers.json",
        "deepseek_config.json",
        "persona_selection.json",
        "users.json",
        "mailboxes.json"
    ]
    
    # 排除的文件/目录（根据用户要求）
    EXCLUDED_CONFIGS = [
        "festivals.json",  # 节日设置文件（分开存储）
        "personas/",       # 人设文件夹（分开存储）
        "persona.md",      # 人设文件（分开存储）
        "persona.json"     # 旧版人设文件（分开存储）
    ]
    
    @classmethod
    def create_empty_config(cls) -> Dict[str, Any]:
        """创建空的集成配置文件结构"""
        return {
            "metadata": {
                "version": "1.0",
                "format_version": cls.FORMAT_VERSION,
                "created_at": datetime.now().isoformat(),
                "description": "Email Persona Assistant 集成配置文件",
                "source_config_dir": "./config",
                "export_tool_version": "1.0",
                "included_configs": [
                    "API配置",
                    "邮箱设置",
                    "用户设置",
                    "服务配置",
                    "触发器配置"
                ],
                "excluded_configs": [
                    "节日设置文件（festivals.json）",
                    "人设文件夹（personas/）"
                ]
            },
            "config_files": {
                "root": {},
                "users": {}
            },
            "file_contents": {
                "text_files": {},
                "markdown_files": {}
            },
            "directory_structure": {
                "config": {
                    "users": {}
                }
            }
        }
    
    @classmethod
    def validate_schema(cls, config: Dict[str, Any]) -> List[str]:
        """验证集成配置文件格式
        
        Args:
            config: 集成配置文件数据
            
        Returns:
            错误消息列表，空列表表示验证通过
        """
        errors = []
        
        # 检查必需字段
        required_fields = ["metadata", "config_files", "file_contents", "directory_structure"]
        for field in required_fields:
            if field not in config:
                errors.append(f"缺少必需字段: {field}")
        
        if errors:
            return errors
        
        # 验证metadata
        metadata = config.get("metadata", {})
        metadata_errors = cls._validate_metadata(metadata)
        errors.extend(metadata_errors)
        
        # 验证config_files结构
        config_files = config.get("config_files", {})
        config_files_errors = cls._validate_config_files(config_files)
        errors.extend(config_files_errors)
        
        # 验证file_contents结构
        file_contents = config.get("file_contents", {})
        file_contents_errors = cls._validate_file_contents(file_contents)
        errors.extend(file_contents_errors)
        
        return errors
    
    @classmethod
    def _validate_metadata(cls, metadata: Dict[str, Any]) -> List[str]:
        """验证metadata字段"""
        errors = []
        
        required_metadata_fields = [
            "version", "format_version", "created_at", "description"
        ]
        
        for field in required_metadata_fields:
            if field not in metadata:
                errors.append(f"metadata缺少必需字段: {field}")
        
        # 验证格式版本
        format_version = metadata.get("format_version")
        if format_version != cls.FORMAT_VERSION:
            errors.append(f"不支持的格式版本: {format_version}，期望: {cls.FORMAT_VERSION}")
        
        # 验证创建时间格式
        created_at = metadata.get("created_at")
        if created_at:
            try:
                datetime.fromisoformat(created_at.replace('Z', '+00:00'))
            except ValueError:
                errors.append(f"created_at格式无效: {created_at}")
        
        return errors
    
    @classmethod
    def _validate_config_files(cls, config_files: Dict[str, Any]) -> List[str]:
        """验证config_files字段"""
        errors = []
        
        # 检查必需的部分
        required_sections = ["root", "users"]
        for section in required_sections:
            if section not in config_files:
                errors.append(f"config_files缺少必需部分: {section}")
        
        # 验证核心配置文件是否存在
        root_configs = config_files.get("root", {})
        for config_file in cls.REQUIRED_CORE_CONFIGS:
            if config_file in ["users.json", "mailboxes.json"]:
                # 这些文件在users部分
                continue
            if config_file not in root_configs:
                errors.append(f"缺少核心配置文件: {config_file}")
        
        # 验证users部分
        users_configs = config_files.get("users", {})
        if "users.json" not in users_configs:
            errors.append("users部分缺少users.json")
        if "mailboxes.json" not in users_configs:
            errors.append("users部分缺少mailboxes.json")
        
        return errors
    
    @classmethod
    def _validate_file_contents(cls, file_contents: Dict[str, Any]) -> List[str]:
        """验证file_contents字段"""
        errors = []
        
        # 检查必需的部分
        required_sections = ["text_files", "markdown_files"]
        for section in required_sections:
            if section not in file_contents:
                errors.append(f"file_contents缺少必需部分: {section}")
        
        # 验证文本文件内容
        text_files = file_contents.get("text_files", {})
        for file_path, content in text_files.items():
            if not isinstance(content, str):
                errors.append(f"文本文件内容必须是字符串: {file_path}")
        
        # 验证Markdown文件内容
        markdown_files = file_contents.get("markdown_files", {})
        for file_path, content in markdown_files.items():
            if not isinstance(content, str):
                errors.append(f"Markdown文件内容必须是字符串: {file_path}")
        
        return errors
    
    @classmethod
    def should_include_file(cls, file_path: str) -> bool:
        """判断是否应该包含某个文件
        
        Args:
            file_path: 文件路径
            
        Returns:
            True表示应该包含，False表示应该排除
        """
        # 排除节日设置文件
        if "festivals.json" in file_path:
            return False
        
        # 排除人设相关文件
        if "personas/" in file_path or "persona.md" in file_path or "persona.json" in file_path:
            return False
        
        # 排除备份目录
        if "backup" in file_path.lower():
            return False
        
        # 排除临时文件
        if file_path.endswith(".tmp") or file_path.endswith(".bak"):
            return False
        
        return True
    
    @classmethod
    def get_file_category(cls, file_path: str) -> str:
        """获取文件分类
        
        Args:
            file_path: 文件路径
            
        Returns:
            文件分类: "config_json", "text", "markdown", "other"
        """
        if file_path.endswith(".json"):
            return "config_json"
        elif file_path.endswith(".txt"):
            return "text"
        elif file_path.endswith(".md"):
            return "markdown"
        else:
            return "other"
    
    @classmethod
    def is_core_config_file(cls, file_path: str) -> bool:
        """判断是否是核心配置文件
        
        Args:
            file_path: 文件路径
            
        Returns:
            True表示是核心配置文件
        """
        filename = Path(file_path).name
        
        # 检查是否是必需的核心配置文件
        if filename in cls.REQUIRED_CORE_CONFIGS:
            return True
        
        # 检查是否是Outlook配置
        if "outlook_config" in filename and filename.endswith(".json"):
            return True
        
        # 检查是否是触发器配置
        if "triggers" in filename and filename.endswith(".json"):
            return True
        
        # 检查是否是白名单文件
        if "senders" in filename and filename.endswith(".txt"):
            return True
        
        return False


def load_integrated_config(file_path: str) -> Dict[str, Any]:
    """加载集成配置文件
    
    Args:
        file_path: 集成配置文件路径
        
    Returns:
        集成配置数据
        
    Raises:
        ValueError: 配置文件格式无效
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON解析错误: {e}")
    except FileNotFoundError:
        raise ValueError(f"文件不存在: {file_path}")
    
    # 验证格式
    errors = IntegratedConfigSchema.validate_schema(config)
    if errors:
        raise ValueError(f"配置文件格式无效: {', '.join(errors)}")
    
    return config


def save_integrated_config(config: Dict[str, Any], file_path: str):
    """保存集成配置文件
    
    Args:
        config: 集成配置数据
        file_path: 保存路径
    """
    # 验证配置
    errors = IntegratedConfigSchema.validate_schema(config)
    if errors:
        raise ValueError(f"配置数据无效: {', '.join(errors)}")
    
    # 保存文件
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    # 测试代码
    schema = IntegratedConfigSchema()
    
    # 创建示例配置
    example_config = schema.create_empty_config()
    
    # 验证示例配置
    errors = schema.validate_schema(example_config)
    if errors:
        print("验证错误:", errors)
    else:
        print("示例配置验证通过")
        
        # 保存示例配置
        save_integrated_config(example_config, "example_integrated_config.json")
        print("示例配置已保存到 example_integrated_config.json")