#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试Outlook服务状态
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent
sys.path.append(str(PROJECT_ROOT / "src"))

try:
    from services.outlook_service import OutlookService
    
    # 检查配置文件路径
    config_dir = PROJECT_ROOT / "config"
    outlook_config_path = config_dir / "outlook_config.json"
    
    print(f"配置文件路径: {outlook_config_path}")
    print(f"配置文件是否存在: {outlook_config_path.exists()}")
    
    if outlook_config_path.exists():
        try:
            outlook_service = OutlookService(str(outlook_config_path))
            print(f"Outlook服务初始化成功")
            print(f"模拟模式: {outlook_service.is_simulation_mode}")
            print(f"服务可用: {outlook_service.is_available()}")
            
            # 测试发送邮件
            print("\n测试发送邮件...")
            try:
                # 尝试发送测试邮件
                test_result = outlook_service.send_email(
                    "test@example.com",
                    "测试邮件",
                    "这是一封测试邮件"
                )
                print(f"发送结果: {test_result}")
            except Exception as e:
                print(f"发送测试邮件失败: {e}")
                
        except Exception as e:
            print(f"Outlook服务初始化失败: {e}")
    else:
        print("Outlook配置文件不存在")
        
except ImportError as e:
    print(f"导入Outlook服务失败: {e}")
    print("尝试导入Outlook COM服务...")
    
    try:
        from services.outlook_com_service import OutlookComService
        print("Outlook COM服务导入成功")
    except ImportError as e2:
        print(f"导入Outlook COM服务也失败: {e2}")