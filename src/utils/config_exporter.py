#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置导出工具
将分散的配置文件导出为单一集成配置文件
"""

import os
import json
import shutil
import argparse
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

from .integrated_config_schema import IntegratedConfigSchema, save_integrated_config


class ConfigExporter:
    """配置导出器"""
    
    def __init__(self, config_dir: str):
        """
        初始化配置导出器
        
        Args:
            config_dir: 配置文件目录
        """
        self.config_dir = Path(config_dir)
        self.integrated_config = IntegratedConfigSchema.create_empty_config()
        
        # 更新metadata
        self.integrated_config["metadata"]["source_config_dir"] = str(self.config_dir)
        self.integrated_config["metadata"]["created_at"] = datetime.now().isoformat()
    
    def scan_config_directory(self) -> List[Path]:
        """扫描配置目录，获取所有文件
        
        Returns:
            文件路径列表
        """
        files = []
        
        # 递归扫描目录
        for root, dirs, filenames in os.walk(self.config_dir):
            root_path = Path(root)
            
            # 跳过备份目录
            if "backup" in root.lower():
                continue
                
            for filename in filenames:
                file_path = root_path / filename
                relative_path = file_path.relative_to(self.config_dir)
                
                # 检查是否应该包含该文件
                if IntegratedConfigSchema.should_include_file(str(relative_path)):
                    files.append(file_path)
        
        return files
    
    def read_config_file(self, file_path: Path) -> Optional[Dict[str, Any]]:
        """读取配置文件（JSON格式）
        
        Args:
            file_path: 文件路径
            
        Returns:
            配置数据，如果读取失败返回None
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            print(f"警告: 无法读取配置文件 {file_path}: {e}")
            return None
        except Exception as e:
            print(f"警告: 读取配置文件 {file_path} 时发生错误: {e}")
            return None
    
    def read_text_file(self, file_path: Path) -> Optional[str]:
        """读取文本文件
        
        Args:
            file_path: 文件路径
            
        Returns:
            文件内容，如果读取失败返回None
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            # 尝试其他编码
            try:
                with open(file_path, 'r', encoding='gbk') as f:
                    return f.read()
            except Exception as e:
                print(f"警告: 无法读取文本文件 {file_path}: {e}")
                return None
        except Exception as e:
            print(f"警告: 读取文本文件 {file_path} 时发生错误: {e}")
            return None
    
    def categorize_file(self, file_path: Path) -> Tuple[str, str]:
        """分类文件
        
        Args:
            file_path: 文件路径
            
        Returns:
            (文件类型, 相对路径)
        """
        relative_path = file_path.relative_to(self.config_dir)
        file_type = IntegratedConfigSchema.get_file_category(str(relative_path))
        
        return file_type, str(relative_path)
    
    def process_file(self, file_path: Path):
        """处理单个文件
        
        Args:
            file_path: 文件路径
        """
        file_type, relative_path = self.categorize_file(file_path)
        
        # 根据文件类型处理
        if file_type == "config_json":
            self._process_config_json(file_path, relative_path)
        elif file_type == "text":
            self._process_text_file(file_path, relative_path)
        elif file_type == "markdown":
            self._process_markdown_file(file_path, relative_path)
        else:
            # 其他文件类型，暂时忽略
            pass
    
    def _process_config_json(self, file_path: Path, relative_path: str):
        """处理JSON配置文件"""
        config_data = self.read_config_file(file_path)
        if config_data is None:
            return
        
        # 确定配置文件的位置
        filename = file_path.name
        
        if filename in ["users.json", "mailboxes.json"]:
            # 用户相关配置
            self.integrated_config["config_files"]["users"][filename] = config_data
        elif IntegratedConfigSchema.is_core_config_file(filename):
            # 根级核心配置
            self.integrated_config["config_files"]["root"][filename] = config_data
        else:
            # 其他JSON配置，根据路径放入directory_structure
            self._add_to_directory_structure(relative_path, config_data)
    
    def _process_text_file(self, file_path: Path, relative_path: str):
        """处理文本文件"""
        content = self.read_text_file(file_path)
        if content is None:
            return
        
        # 添加到file_contents
        self.integrated_config["file_contents"]["text_files"][relative_path] = content
        
        # 同时添加到directory_structure
        self._add_to_directory_structure(relative_path, {"type": "text_file", "size": len(content)})
    
    def _process_markdown_file(self, file_path: Path, relative_path: str):
        """处理Markdown文件"""
        content = self.read_text_file(file_path)
        if content is None:
            return
        
        # 添加到file_contents
        self.integrated_config["file_contents"]["markdown_files"][relative_path] = content
        
        # 同时添加到directory_structure
        self._add_to_directory_structure(relative_path, {"type": "markdown_file", "size": len(content)})
    
    def _add_to_directory_structure(self, relative_path: str, data: Any):
        """添加到目录结构
        
        Args:
            relative_path: 相对路径
            data: 要添加的数据
        """
        parts = relative_path.split('/')
        current = self.integrated_config["directory_structure"]
        
        # 遍历路径部分
        for i, part in enumerate(parts):
            if i == len(parts) - 1:
                # 最后一部分是文件名
                if isinstance(current, dict):
                    current[part] = data
            else:
                # 目录部分
                if part not in current:
                    current[part] = {}
                current = current[part]
    
    def export(self, output_path: str, compress: bool = False) -> bool:
        """导出配置
        
        Args:
            output_path: 输出文件路径
            compress: 是否压缩输出
            
        Returns:
            是否成功
        """
        try:
            # 扫描目录
            print("扫描配置目录...")
            files = self.scan_config_directory()
            print(f"找到 {len(files)} 个文件")
            
            # 处理每个文件
            print("处理文件...")
            for i, file_path in enumerate(files):
                self.process_file(file_path)
                if (i + 1) % 10 == 0:
                    print(f"  已处理 {i + 1}/{len(files)} 个文件")
            
            # 验证导出配置
            print("验证导出配置...")
            errors = IntegratedConfigSchema.validate_schema(self.integrated_config)
            if errors:
                print("配置验证失败:")
                for error in errors:
                    print(f"  - {error}")
                return False
            
            # 保存文件
            print(f"保存到 {output_path}...")
            
            if compress:
                # 压缩保存
                import gzip
                with gzip.open(output_path, 'wt', encoding='utf-8') as f:
                    json.dump(self.integrated_config, f, indent=2, ensure_ascii=False)
            else:
                # 普通保存
                save_integrated_config(self.integrated_config, output_path)
            
            # 统计信息
            self._print_statistics()
            
            print("导出完成!")
            return True
            
        except Exception as e:
            print(f"导出过程中发生错误: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _print_statistics(self):
        """打印统计信息"""
        config_files = self.integrated_config["config_files"]
        file_contents = self.integrated_config["file_contents"]
        
        root_count = len(config_files.get("root", {}))
        users_count = len(config_files.get("users", {}))
        text_files_count = len(file_contents.get("text_files", {}))
        markdown_files_count = len(file_contents.get("markdown_files", {}))
        
        print("\n导出统计:")
        print(f"  根级配置文件: {root_count} 个")
        print(f"  用户配置文件: {users_count} 个")
        print(f"  文本文件: {text_files_count} 个")
        print(f"  Markdown文件: {markdown_files_count} 个")
        
        # 计算总大小
        total_size = 0
        for content in file_contents.get("text_files", {}).values():
            total_size += len(content)
        for content in file_contents.get("markdown_files", {}).values():
            total_size += len(content)
        
        print(f"  文件内容总大小: {total_size / 1024:.2f} KB")


def export_config_command():
    """命令行导出函数"""
    parser = argparse.ArgumentParser(description="导出配置到单一文件")
    parser.add_argument("--config-dir", "-c", default="./config",
                       help="配置文件目录（默认: ./config）")
    parser.add_argument("--output", "-o", required=True,
                       help="输出文件路径")
    parser.add_argument("--compress", "-z", action="store_true",
                       help="压缩输出文件")
    parser.add_argument("--verbose", "-v", action="store_true",
                       help="显示详细输出")
    
    args = parser.parse_args()
    
    # 检查配置目录是否存在
    config_dir = Path(args.config_dir)
    if not config_dir.exists():
        print(f"错误: 配置目录不存在: {config_dir}")
        return 1
    
    # 创建导出器
    exporter = ConfigExporter(str(config_dir))
    
    # 执行导出
    success = exporter.export(args.output, args.compress)
    
    return 0 if success else 1


if __name__ == "__main__":
    import sys
    sys.exit(export_config_command())