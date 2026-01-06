#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置导入工具
从单一集成配置文件导入配置到分散的文件结构
"""

import os
import json
import shutil
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

from .integrated_config_schema import IntegratedConfigSchema, load_integrated_config


class ConfigImporter:
    """配置导入器"""
    
    def __init__(self, integrated_config_path: str):
        """
        初始化配置导入器
        
        Args:
            integrated_config_path: 集成配置文件路径
        """
        self.integrated_config_path = Path(integrated_config_path)
        self.integrated_config = None
        self.target_dir = None
        self.backup_dir = None
        
    def load_config(self) -> bool:
        """加载集成配置文件
        
        Returns:
            是否成功加载
        """
        try:
            self.integrated_config = load_integrated_config(str(self.integrated_config_path))
            return True
        except ValueError as e:
            print(f"加载集成配置文件失败: {e}")
            return False
        except Exception as e:
            print(f"加载配置文件时发生错误: {e}")
            return False
    
    def validate_config(self) -> Tuple[bool, List[str]]:
        """验证集成配置文件
        
        Returns:
            (是否有效, 错误消息列表)
        """
        if self.integrated_config is None:
            return False, ["未加载集成配置文件"]
        
        errors = IntegratedConfigSchema.validate_schema(self.integrated_config)
        return len(errors) == 0, errors
    
    def backup_existing_config(self, target_dir: str) -> bool:
        """备份现有配置
        
        Args:
            target_dir: 目标配置目录
            
        Returns:
            是否成功备份
        """
        target_path = Path(target_dir)
        
        if not target_path.exists():
            # 目标目录不存在，无需备份
            return True
        
        # 创建备份目录
        backup_time = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.backup_dir = target_path.parent / f"config_backup_{backup_time}"
        
        try:
            # 复制整个配置目录
            shutil.copytree(target_path, self.backup_dir)
            print(f"现有配置已备份到: {self.backup_dir}")
            return True
        except Exception as e:
            print(f"备份现有配置失败: {e}")
            return False
    
    def restore_directory_structure(self, target_dir: str):
        """恢复目录结构
        
        Args:
            target_dir: 目标配置目录
        """
        self.target_dir = Path(target_dir)
        
        # 确保目标目录存在
        self.target_dir.mkdir(parents=True, exist_ok=True)
        
        # 从directory_structure恢复目录结构
        directory_structure = self.integrated_config.get("directory_structure", {})
        self._create_directories_from_structure(directory_structure, self.target_dir)
    
    def _create_directories_from_structure(self, structure: Dict[str, Any], base_dir: Path):
        """从目录结构创建目录
        
        Args:
            structure: 目录结构
            base_dir: 基础目录
        """
        for key, value in structure.items():
            if isinstance(value, dict):
                # 这是一个目录
                dir_path = base_dir / key
                dir_path.mkdir(exist_ok=True)
                self._create_directories_from_structure(value, dir_path)
    
    def write_config_files(self):
        """写入配置文件"""
        if self.integrated_config is None or self.target_dir is None:
            raise ValueError("未加载配置或未设置目标目录")
        
        # 写入根级配置文件
        root_configs = self.integrated_config.get("config_files", {}).get("root", {})
        for filename, config_data in root_configs.items():
            self._write_json_config(filename, config_data, self.target_dir)
        
        # 写入用户配置文件
        users_configs = self.integrated_config.get("config_files", {}).get("users", {})
        for filename, config_data in users_configs.items():
            self._write_json_config(filename, config_data, self.target_dir)
        
        # 写入文本文件
        text_files = self.integrated_config.get("file_contents", {}).get("text_files", {})
        for file_path, content in text_files.items():
            self._write_text_file(file_path, content, self.target_dir)
        
        # 写入Markdown文件
        markdown_files = self.integrated_config.get("file_contents", {}).get("markdown_files", {})
        for file_path, content in markdown_files.items():
            self._write_text_file(file_path, content, self.target_dir)
    
    def _write_json_config(self, filename: str, config_data: Dict[str, Any], base_dir: Path):
        """写入JSON配置文件
        
        Args:
            filename: 文件名
            config_data: 配置数据
            base_dir: 基础目录
        """
        file_path = base_dir / filename
        
        # 确保目录存在
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, indent=2, ensure_ascii=False)
            print(f"写入配置文件: {file_path}")
        except Exception as e:
            print(f"写入配置文件失败 {file_path}: {e}")
    
    def _write_text_file(self, relative_path: str, content: str, base_dir: Path):
        """写入文本文件
        
        Args:
            relative_path: 相对路径
            content: 文件内容
            base_dir: 基础目录
        """
        file_path = base_dir / relative_path
        
        # 确保目录存在
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"写入文件: {file_path}")
        except Exception as e:
            print(f"写入文件失败 {file_path}: {e}")
    
    def verify_import(self) -> Tuple[bool, List[str]]:
        """验证导入结果
        
        Returns:
            (是否成功, 错误消息列表)
        """
        errors = []
        
        if self.integrated_config is None or self.target_dir is None:
            errors.append("未加载配置或未设置目标目录")
            return False, errors
        
        # 检查核心配置文件是否存在
        required_configs = IntegratedConfigSchema.REQUIRED_CORE_CONFIGS
        
        for config_file in required_configs:
            file_path = self.target_dir / config_file
            if not file_path.exists():
                errors.append(f"缺少核心配置文件: {config_file}")
        
        # 检查文件内容
        text_files = self.integrated_config.get("file_contents", {}).get("text_files", {})
        for file_path in text_files.keys():
            full_path = self.target_dir / file_path
            if not full_path.exists():
                errors.append(f"缺少文本文件: {file_path}")
        
        markdown_files = self.integrated_config.get("file_contents", {}).get("markdown_files", {})
        for file_path in markdown_files.keys():
            full_path = self.target_dir / file_path
            if not full_path.exists():
                errors.append(f"缺少Markdown文件: {file_path}")
        
        return len(errors) == 0, errors
    
    def import_config(self, target_dir: str, backup: bool = True, force: bool = False) -> bool:
        """导入配置
        
        Args:
            target_dir: 目标配置目录
            backup: 是否备份现有配置
            force: 是否强制覆盖
            
        Returns:
            是否成功导入
        """
        try:
            print("=" * 60)
            print("开始导入配置")
            print("=" * 60)
            
            # 加载集成配置文件
            print("1. 加载集成配置文件...")
            if not self.load_config():
                return False
            
            # 验证配置文件
            print("2. 验证配置文件...")
            valid, errors = self.validate_config()
            if not valid:
                print("配置文件验证失败:")
                for error in errors:
                    print(f"  - {error}")
                return False
            print("  配置文件验证通过")
            
            # 检查目标目录
            target_path = Path(target_dir)
            if target_path.exists() and not force:
                print(f"目标目录已存在: {target_dir}")
                print("使用 --force 参数强制覆盖，或指定其他目录")
                return False
            
            # 备份现有配置
            if backup and target_path.exists():
                print("3. 备份现有配置...")
                if not self.backup_existing_config(target_dir):
                    print("  备份失败，继续导入...")
            
            # 恢复目录结构
            print("4. 恢复目录结构...")
            self.restore_directory_structure(target_dir)
            
            # 写入配置文件
            print("5. 写入配置文件...")
            self.write_config_files()
            
            # 验证导入结果
            print("6. 验证导入结果...")
            success, errors = self.verify_import()
            if not success:
                print("导入验证失败:")
                for error in errors:
                    print(f"  - {error}")
                
                # 如果有备份，提供恢复选项
                if self.backup_dir and self.backup_dir.exists():
                    print(f"\n可以使用以下命令恢复备份:")
                    print(f"  cp -r {self.backup_dir}/* {target_dir}/")
                
                return False
            
            print("  导入验证通过")
            
            # 打印统计信息
            self._print_import_statistics()
            
            print("\n" + "=" * 60)
            print("配置导入完成!")
            print("=" * 60)
            
            if self.backup_dir and self.backup_dir.exists():
                print(f"\n备份位置: {self.backup_dir}")
                print("如需恢复，请手动复制备份文件")
            
            return True
            
        except Exception as e:
            print(f"导入过程中发生错误: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _print_import_statistics(self):
        """打印导入统计信息"""
        if self.integrated_config is None:
            return
        
        config_files = self.integrated_config.get("config_files", {})
        file_contents = self.integrated_config.get("file_contents", {})
        
        root_count = len(config_files.get("root", {}))
        users_count = len(config_files.get("users", {}))
        text_files_count = len(file_contents.get("text_files", {}))
        markdown_files_count = len(file_contents.get("markdown_files", {}))
        
        print("\n导入统计:")
        print(f"  根级配置文件: {root_count} 个")
        print(f"  用户配置文件: {users_count} 个")
        print(f"  文本文件: {text_files_count} 个")
        print(f"  Markdown文件: {markdown_files_count} 个")
        print(f"  目标目录: {self.target_dir}")


def import_config_command():
    """命令行导入函数"""
    parser = argparse.ArgumentParser(description="从单一文件导入配置")
    parser.add_argument("--input", "-i", required=True,
                       help="集成配置文件路径")
    parser.add_argument("--target-dir", "-t", default="./config",
                       help="目标配置目录（默认: ./config）")
    parser.add_argument("--no-backup", action="store_true",
                       help="不备份现有配置")
    parser.add_argument("--force", "-f", action="store_true",
                       help="强制覆盖现有配置")
    parser.add_argument("--dry-run", "-d", action="store_true",
                       help="模拟运行，不实际写入文件")
    parser.add_argument("--validate-only", action="store_true",
                       help="仅验证配置文件，不导入")
    
    args = parser.parse_args()
    
    # 检查输入文件是否存在
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误: 输入文件不存在: {input_path}")
        return 1
    
    # 创建导入器
    importer = ConfigImporter(str(input_path))
    
    if args.validate_only:
        # 仅验证
        if not importer.load_config():
            return 1
        
        valid, errors = importer.validate_config()
        if valid:
            print("配置文件验证通过")
            return 0
        else:
            print("配置文件验证失败:")
            for error in errors:
                print(f"  - {error}")
            return 1
    
    if args.dry_run:
        # 模拟运行
        print("模拟运行模式（不实际写入文件）")
        if not importer.load_config():
            return 1
        
        valid, errors = importer.validate_config()
        if not valid:
            print("配置文件验证失败:")
            for error in errors:
                print(f"  - {error}")
            return 1
        
        print("配置文件验证通过")
        print(f"将导入到目录: {args.target_dir}")
        
        # 打印统计信息（模拟）
        config = importer.integrated_config
        if config:
            root_count = len(config.get("config_files", {}).get("root", {}))
            users_count = len(config.get("config_files", {}).get("users", {}))
            text_count = len(config.get("file_contents", {}).get("text_files", {}))
            md_count = len(config.get("file_contents", {}).get("markdown_files", {}))
            
            print(f"\n将导入:")
            print(f"  根级配置文件: {root_count} 个")
            print(f"  用户配置文件: {users_count} 个")
            print(f"  文本文件: {text_count} 个")
            print(f"  Markdown文件: {md_count} 个")
        
        return 0
    
    # 实际导入
    backup = not args.no_backup
    success = importer.import_config(args.target_dir, backup=backup, force=args.force)
    
    return 0 if success else 1


if __name__ == "__main__":
    import sys
    sys.exit(import_config_command())