#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试版本管理API的独立脚本
"""

import sys
import os
import json
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.append(str(project_root))
sys.path.append(str(project_root / "src"))

def test_version_manager_direct():
    """直接测试版本管理器类"""
    print("=" * 60)
    print("直接测试版本管理器类")
    print("=" * 60)
    
    try:
        from utils.version_manager import VersionManager
        
        # 创建版本管理器实例
        vm = VersionManager()
        
        # 测试获取当前版本
        print("\n1. 测试获取当前版本...")
        current_version = vm.get_current_version()
        print(f"   当前版本: {current_version['version']}")
        print(f"   构建日期: {current_version['build_date']}")
        print(f"   是否有更新: {current_version['update_available']}")
        
        # 测试获取版本信息
        print("\n2. 测试获取版本信息...")
        version_info = vm.get_version_info()
        print(f"   当前版本: {version_info['current_version']}")
        print(f"   最新版本: {version_info['latest_version']}")
        print(f"   是否有更新: {version_info['update_available']}")
        
        # 测试获取系统状态
        print("\n3. 测试获取系统状态...")
        system_status = vm.get_system_status()
        print(f"   API提供商: {system_status['api_provider']}")
        print(f"   Outlook模式: {system_status['outlook_mode']}")
        print(f"   Python版本: {system_status['python_version']}")
        print(f"   操作系统: {system_status['operating_system']}")
        
        # 测试检查更新
        print("\n4. 测试检查更新...")
        update_check = vm.check_for_updates(force=True)
        print(f"   当前版本: {update_check['current_version']}")
        print(f"   最新版本: {update_check['latest_version']}")
        print(f"   是否有更新: {update_check['update_available']}")
        print(f"   错误信息: {update_check['error']}")
        
        # 测试版本配置
        print("\n5. 测试版本配置...")
        config = vm.version_config
        print(f"   自动更新: {config.get('auto_update', False)}")
        print(f"   检查间隔: {config.get('update_check_interval_hours', 24)}小时")
        
        print("\n✓ 版本管理器类测试通过")
        return True
        
    except Exception as e:
        print(f"\n✗ 版本管理器类测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_update_manager_direct():
    """直接测试更新管理器类"""
    print("\n" + "=" * 60)
    print("直接测试更新管理器类")
    print("=" * 60)
    
    try:
        from utils.update_manager import UpdateManager
        
        # 创建更新管理器实例
        um = UpdateManager()
        
        # 测试列出备份
        print("\n1. 测试列出备份...")
        backups = um.list_backups()
        print(f"   找到 {len(backups)} 个备份")
        for backup in backups[:3]:  # 只显示前3个
            print(f"   - {backup['name']} ({backup['timestamp']})")
        
        # 测试创建备份
        print("\n2. 测试创建备份...")
        success, result = um.create_backup()
        if success:
            print(f"   备份创建成功: {result}")
        else:
            print(f"   备份创建失败: {result}")
        
        # 测试获取更新管理器信息
        print("\n3. 测试更新管理器信息...")
        print(f"   备份目录: {um.backup_dir}")
        print(f"   配置目录: {um.config_dir}")
        
        print("\n✓ 更新管理器类测试通过")
        return True
        
    except Exception as e:
        print(f"\n✗ 更新管理器类测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_flask_api_endpoints():
    """测试Flask API端点（需要Flask应用运行）"""
    print("\n" + "=" * 60)
    print("测试Flask API端点")
    print("=" * 60)
    
    print("\n注意：此测试需要Flask应用正在运行")
    print("请先运行 'python src/web/app.py' 启动Flask应用")
    print("然后运行 'python test_flask_startup.py' 进行完整测试")
    
    return True

def main():
    """主测试函数"""
    print("开始测试版本管理模块")
    print("=" * 60)
    
    # 测试版本管理器
    version_manager_success = test_version_manager_direct()
    
    # 测试更新管理器
    update_manager_success = test_update_manager_direct()
    
    # 提示Flask API测试
    flask_api_success = test_flask_api_endpoints()
    
    # 汇总结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    
    results = {
        "版本管理器类": version_manager_success,
        "更新管理器类": update_manager_success,
        "Flask API端点": "需要手动测试"
    }
    
    all_passed = version_manager_success and update_manager_success
    
    for test_name, passed in results.items():
        if passed is True:
            status = "✓ 通过"
        elif passed is False:
            status = "✗ 失败"
        else:
            status = f"⚠ {passed}"
        print(f"{test_name}: {status}")
    
    print("\n" + "=" * 60)
    if all_passed:
        print("核心组件测试通过！版本管理模块基础功能正常。")
        print("\n下一步：")
        print("1. 启动Flask应用: python src/web/app.py")
        print("2. 运行完整测试: python test_flask_startup.py")
        print("3. 访问版本管理页面: http://127.0.0.1:5000/version_management")
    else:
        print("部分测试失败，请检查相关组件。")
    
    return all_passed

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)