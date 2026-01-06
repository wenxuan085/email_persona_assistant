#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动更新管理器
负责从GitHub下载新版本、备份配置、应用更新和恢复配置
"""

import os
import json
import shutil
import tempfile
import zipfile
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import requests

logger = logging.getLogger(__name__)


class UpdateManager:
    """自动更新管理器"""
    
    def __init__(self, project_root: Optional[str] = None):
        """
        初始化更新管理器
        
        Args:
            project_root: 项目根目录路径，如果为None则自动检测
        """
        if project_root is None:
            # 自动检测项目根目录
            self.project_root = Path(__file__).parent.parent.parent
        else:
            self.project_root = Path(project_root)
        
        self.config_dir = self.project_root / "config"
        self.backup_dir = self.project_root / "backup"
        self.backup_dir.mkdir(exist_ok=True)
        
        # GitHub仓库信息
        self.github_repo = "wenxuan085/email_persona_assistant"
        self.github_api_url = f"https://api.github.com/repos/{self.github_repo}"
        self.github_releases_url = f"{self.github_api_url}/releases"
        self.github_latest_url = f"{self.github_releases_url}/latest"
        
        # 需要备份的配置文件和目录
        self.config_files_to_backup = [
            "accounts.json",
            "users.json",
            "mailboxes.json",
            "outlook_config.json",
            "deepseek_config.json",
            "service_config.json",
            "triggers.json",
            "festivals.json",
            "delayed_reply_config.json",
            "persona_selection.json"
        ]
        
        self.config_dirs_to_backup = [
            "personas"
        ]
        
        # 需要排除的文件和目录（不更新）
        self.exclude_patterns = [
            "*.db",  # 数据库文件
            "*.log",  # 日志文件
            "backup/*",  # 备份目录
            "data/*",  # 数据目录
            "__pycache__/*",  # Python缓存
            "*.pyc",  # Python编译文件
            ".git/*",  # Git目录
            ".vscode/*",  # VSCode配置
            "*.bak",  # 备份文件
            "*.tmp"  # 临时文件
        ]
    
    def create_backup(self) -> Tuple[bool, str]:
        """
        创建配置备份
        
        Returns:
            Tuple[bool, str]: (是否成功, 备份路径或错误信息)
        """
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"config_backup_{timestamp}"
            backup_path = self.backup_dir / backup_name
            
            # 创建备份目录
            backup_path.mkdir(exist_ok=True)
            
            # 备份配置文件
            for config_file in self.config_files_to_backup:
                source_path = self.config_dir / config_file
                if source_path.exists():
                    dest_path = backup_path / config_file
                    shutil.copy2(source_path, dest_path)
                    logger.info(f"已备份配置文件: {config_file}")
            
            # 备份配置目录
            for config_dir in self.config_dirs_to_backup:
                source_dir = self.config_dir / config_dir
                if source_dir.exists() and source_dir.is_dir():
                    dest_dir = backup_path / config_dir
                    shutil.copytree(source_dir, dest_dir, dirs_exist_ok=True)
                    logger.info(f"已备份配置目录: {config_dir}")
            
            # 备份版本配置
            version_config_path = self.config_dir / "version_config.json"
            if version_config_path.exists():
                shutil.copy2(version_config_path, backup_path / "version_config.json")
            
            # 创建备份元数据
            backup_metadata = {
                "timestamp": datetime.now().isoformat(),
                "backup_name": backup_name,
                "files_backed_up": len(self.config_files_to_backup),
                "dirs_backed_up": len(self.config_dirs_to_backup),
                "project_version": self._get_current_version()
            }
            
            metadata_path = backup_path / "backup_metadata.json"
            with open(metadata_path, 'w', encoding='utf-8') as f:
                json.dump(backup_metadata, f, indent=2, ensure_ascii=False)
            
            logger.info(f"配置备份创建成功: {backup_path}")
            return True, str(backup_path)
            
        except Exception as e:
            logger.exception("创建配置备份失败")
            return False, str(e)
    
    def restore_backup(self, backup_name: str) -> Tuple[bool, str]:
        """
        从备份恢复配置
        
        Args:
            backup_name: 备份目录名称
            
        Returns:
            Tuple[bool, str]: (是否成功, 成功消息或错误信息)
        """
        try:
            backup_path = self.backup_dir / backup_name
            if not backup_path.exists():
                return False, f"备份目录不存在: {backup_name}"
            
            # 恢复配置文件
            for config_file in self.config_files_to_backup:
                source_path = backup_path / config_file
                if source_path.exists():
                    dest_path = self.config_dir / config_file
                    shutil.copy2(source_path, dest_path)
                    logger.info(f"已恢复配置文件: {config_file}")
            
            # 恢复配置目录
            for config_dir in self.config_dirs_to_backup:
                source_dir = backup_path / config_dir
                if source_dir.exists() and source_dir.is_dir():
                    dest_dir = self.config_dir / config_dir
                    if dest_dir.exists():
                        shutil.rmtree(dest_dir)
                    shutil.copytree(source_dir, dest_dir)
                    logger.info(f"已恢复配置目录: {config_dir}")
            
            # 恢复版本配置
            version_config_source = backup_path / "version_config.json"
            if version_config_source.exists():
                shutil.copy2(version_config_source, self.config_dir / "version_config.json")
            
            logger.info(f"配置恢复成功: {backup_name}")
            return True, f"配置已从备份 {backup_name} 恢复"
            
        except Exception as e:
            logger.exception("恢复配置备份失败")
            return False, str(e)
    
    def list_backups(self) -> List[Dict[str, str]]:
        """
        列出所有可用的备份
        
        Returns:
            List[Dict[str, str]]: 备份列表
        """
        backups = []
        
        if not self.backup_dir.exists():
            return backups
        
        for backup_path in self.backup_dir.iterdir():
            if backup_path.is_dir() and backup_path.name.startswith("config_backup_"):
                metadata_path = backup_path / "backup_metadata.json"
                metadata = {}
                
                if metadata_path.exists():
                    try:
                        with open(metadata_path, 'r', encoding='utf-8') as f:
                            metadata = json.load(f)
                    except:
                        pass
                
                backups.append({
                    "name": backup_path.name,
                    "path": str(backup_path),
                    "timestamp": metadata.get("timestamp", "未知"),
                    "project_version": metadata.get("project_version", "未知"),
                    "size": self._get_directory_size(backup_path)
                })
        
        # 按时间戳排序（最新的在前）
        backups.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return backups
    
    def download_latest_release(self) -> Tuple[bool, str, Optional[str]]:
        """
        从GitHub下载最新版本
        
        Returns:
            Tuple[bool, str, Optional[str]]: (是否成功, 消息, 下载文件路径)
        """
        try:
            # 获取最新版本信息
            logger.info(f"正在从GitHub获取最新版本信息: {self.github_latest_url}")
            response = requests.get(self.github_latest_url, timeout=30)
            
            if response.status_code != 200:
                return False, f"无法获取最新版本信息: HTTP {response.status_code}", None
            
            release_info = response.json()
            latest_version = release_info.get("tag_name", "unknown")
            assets = release_info.get("assets", [])
            
            if not assets:
                return False, "最新版本没有可下载的资源", None
            
            # 查找ZIP格式的发布包
            zip_asset = None
            for asset in assets:
                if asset.get("name", "").endswith(".zip"):
                    zip_asset = asset
                    break
            
            if not zip_asset:
                return False, "未找到ZIP格式的发布包", None
            
            download_url = zip_asset.get("browser_download_url")
            if not download_url:
                return False, "无法获取下载URL", None
            
            # 下载文件
            logger.info(f"正在下载版本 {latest_version}: {download_url}")
            temp_dir = tempfile.gettempdir()
            download_filename = f"email_persona_assistant_{latest_version}.zip"
            download_path = Path(temp_dir) / download_filename
            
            # 下载文件
            response = requests.get(download_url, stream=True, timeout=60)
            response.raise_for_status()
            
            with open(download_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            file_size = download_path.stat().st_size
            logger.info(f"下载完成: {download_path} ({file_size} 字节)")
            
            return True, f"成功下载版本 {latest_version}", str(download_path)
            
        except requests.exceptions.RequestException as e:
            logger.exception("下载最新版本失败")
            return False, f"网络错误: {str(e)}", None
        except Exception as e:
            logger.exception("下载最新版本失败")
            return False, str(e), None
    
    def apply_update(self, zip_file_path: str, backup_before_update: bool = True) -> Tuple[bool, str]:
        """
        应用更新
        
        Args:
            zip_file_path: ZIP文件路径
            backup_before_update: 是否在更新前备份
            
        Returns:
            Tuple[bool, str]: (是否成功, 消息)
        """
        try:
            # 更新前备份
            if backup_before_update:
                success, backup_result = self.create_backup()
                if not success:
                    return False, f"更新前备份失败: {backup_result}"
                logger.info(f"更新前备份创建成功: {backup_result}")
            
            # 创建临时目录用于解压
            temp_dir = tempfile.mkdtemp(prefix="update_")
            temp_path = Path(temp_dir)
            
            try:
                # 解压ZIP文件
                logger.info(f"正在解压更新文件: {zip_file_path}")
                with zipfile.ZipFile(zip_file_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_path)
                
                # 查找解压后的项目目录
                extracted_dirs = list(temp_path.iterdir())
                if not extracted_dirs:
                    return False, "解压后的目录为空"
                
                # 通常GitHub发布的ZIP文件会包含一个目录
                source_dir = extracted_dirs[0]
                if not source_dir.is_dir():
                    return False, "解压后的内容不是目录"
                
                logger.info(f"更新源目录: {source_dir}")
                
                # 应用更新：复制文件到项目目录
                self._copy_directory_with_exclusions(
                    source_dir=source_dir,
                    dest_dir=self.project_root,
                    exclude_patterns=self.exclude_patterns
                )
                
                # 更新版本文件
                self._update_version_file()
                
                logger.info("更新应用成功")
                return True, "更新应用成功"
                
            finally:
                # 清理临时目录
                try:
                    shutil.rmtree(temp_dir)
                    logger.info(f"已清理临时目录: {temp_dir}")
                except:
                    pass
                
                # 删除下载的ZIP文件
                try:
                    os.remove(zip_file_path)
                    logger.info(f"已删除下载文件: {zip_file_path}")
                except:
                    pass
                
        except Exception as e:
            logger.exception("应用更新失败")
            return False, str(e)
    
    def perform_auto_update(self) -> Dict[str, any]:
        """
        执行自动更新流程
        
        Returns:
            Dict[str, any]: 更新结果
        """
        result = {
            "success": False,
            "message": "",
            "backup_created": False,
            "backup_path": "",
            "update_applied": False,
            "new_version": ""
        }
        
        try:
            # 1. 下载最新版本
            success, message, zip_path = self.download_latest_release()
            if not success:
                result["message"] = f"下载失败: {message}"
                return result
            
            # 2. 创建备份
            backup_success, backup_path = self.create_backup()
            if backup_success:
                result["backup_created"] = True
                result["backup_path"] = backup_path
            else:
                logger.warning(f"备份创建失败: {backup_path}")
            
            # 3. 应用更新
            update_success, update_message = self.apply_update(zip_path, backup_before_update=False)
            if update_success:
                result["success"] = True
                result["update_applied"] = True
                result["message"] = "自动更新成功"
                
                # 获取新版本号
                from .version_manager import VersionManager
                vm = VersionManager()
                version_info = vm.get_version_info()
                result["new_version"] = version_info.get("current_version", "未知")
            else:
                result["message"] = f"应用更新失败: {update_message}"
                
                # 如果更新失败但备份成功，尝试恢复
                if result["backup_created"]:
                    restore_success, restore_message = self.restore_backup(Path(backup_path).name)
                    if restore_success:
                        result["message"] += f"。已从备份恢复: {restore_message}"
                    else:
                        result["message"] += f"。恢复备份失败: {restore_message}"
            
            return result
            
        except Exception as e:
            logger.exception("自动更新流程失败")
            result["message"] = f"自动更新流程失败: {str(e)}"
            return result
    
    def _copy_directory_with_exclusions(self, source_dir: Path, dest_dir: Path, exclude_patterns: List[str]):
        """
        复制目录，排除指定模式的文件
        
        Args:
            source_dir: 源目录
            dest_dir: 目标目录
            exclude_patterns: 排除模式列表
        """
        import fnmatch
        
        for item in source_dir.rglob("*"):
            # 检查是否应该排除
            should_exclude = False
            relative_path = item.relative_to(source_dir)
            
            for pattern in exclude_patterns:
                if fnmatch.fnmatch(str(relative_path), pattern):
                    should_exclude = True
                    break
            
            if should_exclude:
                continue
            
            # 构建目标路径
            dest_item = dest_dir / relative_path
            
            if item.is_dir():
                dest_item.mkdir(parents=True, exist_ok=True)
            else:
                # 确保目标目录存在
                dest_item.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, dest_item)
                logger.debug(f"复制文件: {relative_path}")
    
    def _get_current_version(self) -> str:
        """获取当前版本号"""
        try:
            version_file = self.project_root / "VERSION"
            if version_file.exists():
                with open(version_file, 'r', encoding='utf-8') as f:
                    return f.read().strip()
        except:
            pass
        return "未知"
    
    def _update_version_file(self):
        """更新版本文件"""
        try:
            # 从GitHub获取最新版本号
            response = requests.get(self.github_latest_url, timeout=10)
            if response.status_code == 200:
                release_info = response.json()
                latest_version = release_info.get("tag_name", "")
                
                if latest_version:
                    version_file = self.project_root / "VERSION"
                    with open(version_file, 'w', encoding='utf-8') as f:
                        f.write(latest_version)
                    logger.info(f"已更新版本文件: {latest_version}")
        except:
            logger.warning("无法更新版本文件")
    
    def _get_directory_size(self, directory: Path) -> str:
        """获取目录大小（人类可读格式）"""
        total_size = 0
        for file_path in directory.rglob("*"):
            if file_path.is_file():
                total_size += file_path.stat().st_size
        
        # 转换为人类可读格式
        for unit in ['B', 'KB', 'MB', 'GB']:
            if total_size < 1024.0:
                return f"{total_size:.1f} {unit}"
            total_size /= 1024.0
        
        return f"{total_size:.1f} TB"


if __name__ == "__main__":
    # 测试代码
    import sys
    logging.basicConfig(level=logging.INFO)
    
    um = UpdateManager()
    
    # 测试备份功能
    print("测试备份功能...")
    success, result = um.create_backup()
    print(f"备份结果: {success}, {result}")
    
    # 测试列出备份
    print("\n列出备份...")
    backups = um.list_backups()
    for backup in backups:
        print(f"  - {backup['name']} ({backup['timestamp']})")
    
    # 测试下载最新版本（仅在有网络连接时）
    print("\n测试下载最新版本...")
    success, message, path = um.download_latest_release()
    print(f"下载结果: {success}, {message}")
    
    if success and path:
        print(f"下载路径: {path}")
        
        # 测试