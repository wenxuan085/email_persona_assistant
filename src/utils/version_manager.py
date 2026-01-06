"""
版本管理工具类
负责版本检测、更新检查和版本信息管理
"""

import json
import os
import re
import requests
from datetime import datetime
from typing import Dict, Optional, Tuple, List
import logging

logger = logging.getLogger(__name__)


class VersionManager:
    """版本管理器"""
    
    # GitHub仓库信息
    GITHUB_REPO = "wenxuan085/email_persona_assistant"
    GITHUB_API_URL = f"https://api.github.com/repos/{GITHUB_REPO}"
    
    def __init__(self, config_dir: str = "config"):
        """
        初始化版本管理器
        
        Args:
            config_dir: 配置目录路径
        """
        self.config_dir = config_dir
        self.version_file = "VERSION"
        self.changelog_file = "CHANGELOG.md"
        self.version_config_file = os.path.join(config_dir, "version_config.json")
        
        # 加载版本配置
        self.version_config = self._load_version_config()
        
    def _load_version_config(self) -> Dict:
        """加载版本配置"""
        default_config = {
            "auto_update": False,
            "update_check_interval_hours": 24,
            "last_update_check": None,
            "update_channel": "stable",
            "notified_versions": []
        }
        
        if os.path.exists(self.version_config_file):
            try:
                with open(self.version_config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    # 合并默认配置
                    for key, value in default_config.items():
                        if key not in config:
                            config[key] = value
                    return config
            except Exception as e:
                logger.error(f"加载版本配置失败: {e}")
                return default_config
        else:
            return default_config
    
    def _save_version_config(self):
        """保存版本配置"""
        try:
            os.makedirs(os.path.dirname(self.version_config_file), exist_ok=True)
            with open(self.version_config_file, 'w', encoding='utf-8') as f:
                json.dump(self.version_config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"保存版本配置失败: {e}")
    
    def get_current_version(self) -> Dict:
        """
        获取当前版本信息
        
        Returns:
            Dict: 版本信息字典
        """
        version_info = {
            "version": "unknown",
            "build_date": None,
            "git_commit": None,
            "api_provider": "DeepSeek API",
            "update_available": False,
            "latest_version": None
        }
        
        # 读取版本文件
        if os.path.exists(self.version_file):
            try:
                with open(self.version_file, 'r', encoding='utf-8') as f:
                    version = f.read().strip()
                    version_info["version"] = version
            except Exception as e:
                logger.error(f"读取版本文件失败: {e}")
        
        # 尝试获取构建日期（从CHANGELOG中解析）
        if os.path.exists(self.changelog_file):
            try:
                with open(self.changelog_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    # 查找当前版本对应的日期
                    pattern = r"## 当前版本：v[\d\.]+\s+\((\d{4}-\d{2}-\d{2})\)"
                    match = re.search(pattern, content)
                    if match:
                        version_info["build_date"] = match.group(1)
            except Exception as e:
                logger.error(f"解析CHANGELOG失败: {e}")
        
        # 检查是否有更新可用
        try:
            latest_info = self.get_latest_version_info()
            if latest_info and latest_info.get("tag_name"):
                current = self.parse_version(version_info["version"])
                latest = self.parse_version(latest_info["tag_name"])
                if current and latest and latest > current:
                    version_info["update_available"] = True
                    version_info["latest_version"] = latest_info["tag_name"]
        except Exception as e:
            logger.debug(f"检查更新失败: {e}")
        
        return version_info
    
    def parse_version(self, version_str: str) -> Optional[Tuple[int, int, int]]:
        """
        解析版本字符串为元组
        
        Args:
            version_str: 版本字符串，如 "v1.2.3"
            
        Returns:
            Optional[Tuple[int, int, int]]: (主版本, 次版本, 修订号) 或 None
        """
        if not version_str:
            return None
        
        # 移除前缀 "v" 和可能的其他字符
        clean_version = re.sub(r'^v', '', version_str)
        clean_version = re.sub(r'[^0-9.]', '', clean_version)
        
        parts = clean_version.split('.')
        if len(parts) >= 3:
            try:
                return (int(parts[0]), int(parts[1]), int(parts[2]))
            except ValueError:
                return None
        return None
    
    def compare_versions(self, version1: str, version2: str) -> int:
        """
        比较两个版本
        
        Args:
            version1: 第一个版本
            version2: 第二个版本
            
        Returns:
            int: 1 if version1 > version2, -1 if version1 < version2, 0 if equal
        """
        v1 = self.parse_version(version1)
        v2 = self.parse_version(version2)
        
        if not v1 or not v2:
            return 0
        
        if v1 > v2:
            return 1
        elif v1 < v2:
            return -1
        else:
            return 0
    
    def get_latest_version_info(self) -> Optional[Dict]:
        """
        从GitHub获取最新版本信息
        
        Returns:
            Optional[Dict]: 最新版本信息或None
        """
        try:
            # 获取最新的release
            response = requests.get(
                f"{self.GITHUB_API_URL}/releases/latest",
                timeout=10
            )
            
            if response.status_code == 200:
                release_info = response.json()
                return {
                    "tag_name": release_info.get("tag_name", ""),
                    "name": release_info.get("name", ""),
                    "published_at": release_info.get("published_at", ""),
                    "html_url": release_info.get("html_url", ""),
                    "body": release_info.get("body", ""),
                    "prerelease": release_info.get("prerelease", False)
                }
            else:
                # 如果没有release，尝试获取tags
                response = requests.get(
                    f"{self.GITHUB_API_URL}/tags",
                    timeout=10
                )
                if response.status_code == 200:
                    tags = response.json()
                    if tags:
                        latest_tag = tags[0]
                        return {
                            "tag_name": latest_tag.get("name", ""),
                            "name": latest_tag.get("name", ""),
                            "published_at": "",
                            "html_url": f"https://github.com/{self.GITHUB_REPO}/releases/tag/{latest_tag.get('name', '')}",
                            "body": "",
                            "prerelease": False
                        }
        except requests.exceptions.RequestException as e:
            logger.debug(f"获取GitHub版本信息失败: {e}")
        except Exception as e:
            logger.error(f"处理GitHub响应失败: {e}")
        
        return None
    
    def check_for_updates(self, force: bool = False) -> Dict:
        """
        检查更新
        
        Args:
            force: 是否强制检查（忽略时间间隔）
            
        Returns:
            Dict: 更新检查结果
        """
        result = {
            "current_version": "unknown",
            "latest_version": None,
            "update_available": False,
            "last_checked": None,
            "error": None,
            "release_info": None
        }
        
        # 获取当前版本
        current_info = self.get_current_version()
        result["current_version"] = current_info["version"]
        
        # 检查是否需要检查更新（基于时间间隔）
        if not force and self.version_config.get("auto_update"):
            last_check = self.version_config.get("last_update_check")
            if last_check:
                try:
                    last_check_time = datetime.fromisoformat(last_check)
                    hours_since_last = (datetime.now() - last_check_time).total_seconds() / 3600
                    if hours_since_last < self.version_config.get("update_check_interval_hours", 24):
                        # 未到检查时间
                        result["last_checked"] = last_check
                        return result
                except Exception:
                    pass
        
        try:
            # 获取最新版本信息
            latest_info = self.get_latest_version_info()
            if latest_info:
                result["latest_version"] = latest_info["tag_name"]
                result["release_info"] = latest_info
                
                # 比较版本
                if self.compare_versions(latest_info["tag_name"], current_info["version"]) > 0:
                    result["update_available"] = True
                
                # 更新最后检查时间
                self.version_config["last_update_check"] = datetime.now().isoformat()
                self._save_version_config()
                result["last_checked"] = self.version_config["last_update_check"]
                
        except Exception as e:
            result["error"] = str(e)
            logger.error(f"检查更新失败: {e}")
        
        return result
    
    def get_version_info(self) -> Dict:
        """
        获取完整的版本信息
        
        Returns:
            Dict: 版本信息字典
        """
        current_version_info = self.get_current_version()
        latest_version_info = self.get_latest_version_info()
        system_status = self.get_system_status()
        
        # 检查是否有更新可用
        update_available = False
        latest_version = None
        
        if latest_version_info and latest_version_info.get("tag_name"):
            current = self.parse_version(current_version_info["version"])
            latest = self.parse_version(latest_version_info["tag_name"])
            if current and latest and latest > current:
                update_available = True
                latest_version = latest_version_info["tag_name"]
        
        return {
            "current_version": current_version_info["version"],
            "build_date": current_version_info["build_date"],
            "latest_version": latest_version,
            "update_available": update_available,
            "system_status": system_status,
            "version_config": self.version_config
        }
    
    def get_system_status(self) -> Dict:
        """
        获取系统状态信息
        
        Returns:
            Dict: 系统状态信息
        """
        version_info = self.get_current_version()
        
        # 获取API厂商信息（从配置中读取）
        api_provider = "DeepSeek API"
        try:
            deepseek_config_path = os.path.join(self.config_dir, "deepseek_config.json")
            if os.path.exists(deepseek_config_path):
                with open(deepseek_config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    if config.get("api_provider"):
                        api_provider = config["api_provider"]
        except Exception:
            pass
        
        # 获取Outlook配置模式
        outlook_mode = "unknown"
        try:
            outlook_config_path = os.path.join(self.config_dir, "outlook_config.json")
            if os.path.exists(outlook_config_path):
                with open(outlook_config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    outlook_mode = config.get("mode", "unknown")
        except Exception:
            pass
        
        # 获取Python版本和操作系统信息
        import platform
        import sys
        
        return {
            "version": version_info["version"],
            "build_date": version_info["build_date"],
            "api_provider": api_provider,
            "outlook_mode": outlook_mode,
            "auto_update_enabled": self.version_config.get("auto_update", False),
            "update_channel": self.version_config.get("update_channel", "stable"),
            "config_dir": os.path.abspath(self.config_dir),
            "project_root": os.path.abspath(os.path.join(self.config_dir, "..")),
            "python_version": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
            "operating_system": f"{platform.system()} {platform.release()}"
        }
    
    def update_version_config(self, config_updates: Dict) -> bool:
        """
        更新版本配置
        
        Args:
            config_updates: 配置更新字典（支持前端格式）
            
        Returns:
            bool: 是否成功
        """
        try:
            # 处理前端发送的配置格式转换
            processed_updates = {}
            
            for key, value in config_updates.items():
                # 转换前端字段名为内部字段名
                if key == "auto_update_enabled":
                    processed_updates["auto_update"] = value
                elif key == "check_frequency":
                    # 将check_frequency转换为update_check_interval_hours
                    if value == "daily":
                        processed_updates["update_check_interval_hours"] = 24
                    elif value == "weekly":
                        processed_updates["update_check_interval_hours"] = 168  # 7天
                    elif value == "monthly":
                        processed_updates["update_check_interval_hours"] = 720  # 30天
                    elif value == "manual":
                        processed_updates["update_check_interval_hours"] = 0  # 手动检查
                    else:
                        # 默认每天检查
                        processed_updates["update_check_interval_hours"] = 24
                elif key == "last_check_time":
                    processed_updates["last_update_check"] = value
                elif key == "update_channel":
                    processed_updates["update_channel"] = value
                elif key == "update_check_interval_hours":
                    processed_updates["update_check_interval_hours"] = value
                elif key == "notified_versions":
                    processed_updates["notified_versions"] = value
                else:
                    # 其他字段直接使用
                    processed_updates[key] = value
            
            # 应用更新到版本配置
            for key, value in processed_updates.items():
                if key in self.version_config:
                    self.version_config[key] = value
                else:
                    # 如果键不存在，也允许添加（用于未来扩展）
                    self.version_config[key] = value
            
            self._save_version_config()
            return True
        except Exception as e:
            logger.error(f"更新版本配置失败: {e}")
            return False
    
    def get_version_config(self) -> Dict:
        """
        获取版本配置（用于前端显示）
        
        Returns:
            Dict: 版本配置字典
        """
        # 将update_check_interval_hours转换为前端需要的check_frequency
        interval_hours = self.version_config.get("update_check_interval_hours", 24)
        check_frequency = "daily"  # 默认每天
        
        if interval_hours >= 168:  # 7天 = 168小时
            check_frequency = "weekly"
        elif interval_hours >= 720:  # 30天 ≈ 720小时
            check_frequency = "monthly"
        elif interval_hours <= 0:  # 0或负数表示手动检查
            check_frequency = "manual"
        
        return {
            "auto_update_enabled": self.version_config.get("auto_update", False),
            "check_frequency": check_frequency,
            "last_check_time": self.version_config.get("last_update_check"),
            "update_channel": self.version_config.get("update_channel", "stable"),
            "update_check_interval_hours": interval_hours,
            "notified_versions": self.version_config.get("notified_versions", [])
        }


# 全局版本管理器实例
_version_manager: Optional[VersionManager] = None

def get_version_manager() -> VersionManager:
    """获取全局版本管理器实例"""
    global _version_manager
    if _version_manager is None:
        _version_manager = VersionManager()
    return _version_manager