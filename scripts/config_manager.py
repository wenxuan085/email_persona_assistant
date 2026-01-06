#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置管理命令行工具
提供配置导出、导入和验证的统一接口
"""

import os
import sys
import argparse
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.utils.config_exporter import ConfigExporter
from src.utils.config_importer import ConfigImporter
from src.utils.config_validator import (
    validate_configs_on_startup,
    validate_integrated_config_on_startup,
    IntegratedConfigValidator
)


def export_config(args):
    """导出配置"""
    exporter = ConfigExporter(args.config_dir)
    success = exporter.export(args.output, args.compress)
    
    if success:
        print(f"\n配置已成功导出到: {args.output}")
        if args.compress:
            print("文件已压缩")
        return 0
    else:
        print("\n配置导出失败")
        return 1


def import_config(args):
    """导入配置"""
    importer = ConfigImporter(args.input)
    success = importer.import_config(args.target_dir, backup=not args.no_backup, force=args.force)
    
    if success:
        print(f"\n配置已成功导入到: {args.target_dir}")
        return 0
    else:
        print("\n配置导入失败")
        return 1


def validate_config(args):
    """验证配置"""
    if args.integrated:
        # 验证集成配置文件
        success = validate_integrated_config_on_startup(args.config_path)
    else:
        # 验证普通配置文件目录
        success = validate_configs_on_startup(args.config_path)
    
    return 0 if success else 1


def show_info(args):
    """显示配置信息"""
    if args.integrated:
        # 显示集成配置文件信息
        config_path = Path(args.config_path)
        if not config_path.exists():
            print(f"配置文件不存在: {config_path}")
            return 1
        
        try:
            import json
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            metadata = config.get("metadata", {})
            config_files = config.get("config_files", {})
            file_contents = config.get("file_contents", {})
            
            print("=" * 60)
            print("集成配置文件信息")
            print("=" * 60)
            
            print(f"\n元数据:")
            print(f"  版本: {metadata.get('version', '未知')}")
            print(f"  格式版本: {metadata.get('format_version', '未知')}")
            print(f"  创建时间: {metadata.get('created_at', '未知')}")
            print(f"  描述: {metadata.get('description', '未知')}")
            
            print(f"\n配置文件:")
            root_count = len(config_files.get("root", {}))
            users_count = len(config_files.get("users", {}))
            print(f"  根级配置文件: {root_count} 个")
            print(f"  用户配置文件: {users_count} 个")
            
            print(f"\n文件内容:")
            text_count = len(file_contents.get("text_files", {}))
            md_count = len(file_contents.get("markdown_files", {}))
            print(f"  文本文件: {text_count} 个")
            print(f"  Markdown文件: {md_count} 个")
            
            print(f"\n包含的配置:")
            included = metadata.get("included_configs", [])
            for config in included:
                print(f"  - {config}")
            
            print(f"\n排除的配置:")
            excluded = metadata.get("excluded_configs", [])
            for config in excluded:
                print(f"  - {config}")
            
            print("\n" + "=" * 60)
            
        except Exception as e:
            print(f"读取配置文件失败: {e}")
            return 1
    else:
        # 显示普通配置目录信息
        config_dir = Path(args.config_path)
        if not config_dir.exists():
            print(f"配置目录不存在: {config_dir}")
            return 1
        
        print("=" * 60)
        print("配置目录信息")
        print("=" * 60)
        
        # 统计文件
        json_files = []
        txt_files = []
        md_files = []
        other_files = []
        
        for root, dirs, files in os.walk(config_dir):
            for file in files:
                file_path = Path(root) / file
                relative_path = file_path.relative_to(config_dir)
                
                if file.endswith('.json'):
                    json_files.append(relative_path)
                elif file.endswith('.txt'):
                    txt_files.append(relative_path)
                elif file.endswith('.md'):
                    md_files.append(relative_path)
                else:
                    other_files.append(relative_path)
        
        print(f"\n文件统计:")
        print(f"  JSON配置文件: {len(json_files)} 个")
        print(f"  文本文件: {len(txt_files)} 个")
        print(f"  Markdown文件: {len(md_files)} 个")
        print(f"  其他文件: {len(other_files)} 个")
        
        print(f"\n核心配置文件:")
        core_files = ["service_config.json", "triggers.json", "deepseek_config.json", 
                     "users.json", "mailboxes.json", "outlook_config.json"]
        for core_file in core_files:
            file_path = config_dir / core_file
            if file_path.exists():
                print(f"  ✓ {core_file}")
            else:
                print(f"  ✗ {core_file} (缺失)")
        
        print("\n" + "=" * 60)
    
    return 0


def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="配置管理工具")
    subparsers = parser.add_subparsers(dest="command", help="可用命令")
    
    # export命令
    export_parser = subparsers.add_parser("export", help="导出配置到单一文件")
    export_parser.add_argument("--config-dir", "-c", default="./config",
                              help="配置文件目录（默认: ./config）")
    export_parser.add_argument("--output", "-o", required=True,
                              help="输出文件路径")
    export_parser.add_argument("--compress", "-z", action="store_true",
                              help="压缩输出文件")
    export_parser.set_defaults(func=export_config)
    
    # import命令
    import_parser = subparsers.add_parser("import", help="从单一文件导入配置")
    import_parser.add_argument("--input", "-i", required=True,
                              help="集成配置文件路径")
    import_parser.add_argument("--target-dir", "-t", default="./config",
                              help="目标配置目录（默认: ./config）")
    import_parser.add_argument("--no-backup", action="store_true",
                              help="不备份现有配置")
    import_parser.add_argument("--force", "-f", action="store_true",
                              help="强制覆盖现有配置")
    import_parser.set_defaults(func=import_config)
    
    # validate命令
    validate_parser = subparsers.add_parser("validate", help="验证配置")
    validate_parser.add_argument("config_path", help="配置文件路径或目录")
    validate_parser.add_argument("--integrated", "-i", action="store_true",
                                help="验证集成配置文件")
    validate_parser.set_defaults(func=validate_config)
    
    # info命令
    info_parser = subparsers.add_parser("info", help="显示配置信息")
    info_parser.add_argument("config_path", help="配置文件路径或目录")
    info_parser.add_argument("--integrated", "-i", action="store_true",
                            help="显示集成配置文件信息")
    info_parser.set_defaults(func=show_info)
    
    # 如果没有提供命令，显示帮助
    if len(sys.argv) == 1:
        parser.print_help()
        return 1
    
    args = parser.parse_args()
    
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\n操作被用户中断")
        return 1
    except Exception as e:
        print(f"发生错误: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())