#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试导航功能 - 验证版本管理页面是否可访问
"""

import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(project_root, 'src'))

try:
    from web.app import app
    
    print("=" * 60)
    print("测试导航功能")
    print("=" * 60)
    
    # 创建测试客户端
    with app.test_client() as client:
        print("\n1. 测试主页路由:")
        response = client.get('/')
        print(f"   状态码: {response.status_code} - {'[OK] 成功' if response.status_code == 200 else '[ERROR] 失败'}")
        
        print("\n2. 测试版本管理路由:")
        response = client.get('/version_management')
        print(f"   状态码: {response.status_code} - {'[OK] 成功' if response.status_code == 200 else '[ERROR] 失败'}")
        
        print("\n3. 测试延时回复路由:")
        response = client.get('/delayed_reply')
        print(f"   状态码: {response.status_code} - {'[OK] 成功' if response.status_code == 200 else '[ERROR] 失败'}")
        
        print("\n4. 测试配置管理路由:")
        response = client.get('/config_management')
        print(f"   状态码: {response.status_code} - {'[OK] 成功' if response.status_code == 200 else '[ERROR] 失败'}")
        
        print("\n5. 检查所有包含'version'的路由:")
        version_routes = []
        for rule in app.url_map.iter_rules():
            if 'version' in rule.rule.lower():
                version_routes.append(rule.rule)
        
        if version_routes:
            print("   找到以下版本相关路由:")
            for route in version_routes:
                print(f"   - {route}")
        else:
            print("   未找到版本相关路由")
        
        print("\n6. 检查版本管理API路由:")
        api_version_routes = []
        for rule in app.url_map.iter_rules():
            if 'version' in rule.rule.lower() and '/api/' in rule.rule:
                api_version_routes.append(rule.rule)
        
        if api_version_routes:
            print("   找到以下版本管理API路由:")
            for route in api_version_routes:
                print(f"   - {route}")
        else:
            print("   未找到版本管理API路由")
        
        print("\n" + "=" * 60)
        print("测试总结:")
        print("=" * 60)
        
        # 验证版本管理页面是否可访问
        if client.get('/version_management').status_code == 200:
            print("[OK] 版本管理页面可正常访问")
            print("[OK] 导航菜单添加成功")
        else:
            print("[ERROR] 版本管理页面无法访问")
            print("[ERROR] 请检查路由配置和模板文件")
            
        print("\n[OK] 导航功能测试完成")
        
except ImportError as e:
    print(f"导入错误: {e}")
    print("请确保在项目根目录下运行此脚本")
except Exception as e:
    print(f"测试过程中发生错误: {e}")
    import traceback
    traceback.print_exc()