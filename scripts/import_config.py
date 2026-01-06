#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
配置导入命令行工具
从单一集成配置文件导入配置到分散的文件结构
"""

import os
import sys
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.utils.config_importer import import_config_command


def main():
    """主函数"""
    try:
        return import_config_command()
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