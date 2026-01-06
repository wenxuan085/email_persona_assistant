#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试Flask应用启动脚本
"""

import sys
import os
import time
import threading
import requests
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent
sys.path.append(str(project_root))

def start_flask_app():
    """启动Flask应用"""
    import subprocess
    import signal
    
    # 启动Flask应用
    flask_cmd = [sys.executable, "src/web/app.py"]
    process = subprocess.Popen(
        flask_cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        universal_newlines=True
    )
    
    print(f"Flask应用已启动，进程ID: {process.pid}")
    
    # 等待应用启动
    time.sleep(3)
    
    return process

def check_flask_health():
    """检查Flask应用健康状态"""
    try:
        response = requests.get("http://127.0.0.1:5000/", timeout=5)
        if response.status_code == 200:
            print(f"Flask应用健康检查通过，状态码: {response.status_code}")
            return True
        else:
            print(f"Flask应用健康检查失败，状态码: {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("无法连接到Flask应用，可能未启动")
        return False
    except Exception as e:
        print(f"Flask应用健康检查异常: {e}")
        return False

def test_version_api():
    """测试版本信息API"""
    try:
        response = requests.get("http://127.0.0.1:5000/api/version/info", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"版本信息API测试通过，状态码: {response.status_code}")
            print(f"版本信息: {data}")
            return True
        else:
            print(f"版本信息API测试失败，状态码: {response.status_code}")
            return False
    except Exception as e:
        print(f"版本信息API测试异常: {e}")
        return False

def test_system_status_api():
    """测试系统状态API"""
    try:
        response = requests.get("http://127.0.0.1:5000/api/version/system_status", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"系统状态API测试通过，状态码: {response.status_code}")
            print(f"系统状态: {data}")
            return True
        else:
            print(f"系统状态API测试失败，状态码: {response.status_code}")
            return False
    except Exception as e:
        print(f"系统状态API测试异常: {e}")
        return False

def test_update_check_api():
    """测试自动更新检查API"""
    try:
        response = requests.get("http://127.0.0.1:5000/api/version/check_update", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print(f"自动更新检查API测试通过，状态码: {response.status_code}")
            print(f"更新信息: {data}")
            return True
        else:
            print(f"自动更新检查API测试失败，状态码: {response.status_code}")
            return False
    except Exception as e:
        print(f"自动更新检查API测试异常: {e}")
        return False

def test_version_page():
    """测试版本管理页面"""
    try:
        response = requests.get("http://127.0.0.1:5000/version_management", timeout=5)
        if response.status_code == 200:
            print(f"版本管理页面测试通过，状态码: {response.status_code}")
            return True
        else:
            print(f"版本管理页面测试失败，状态码: {response.status_code}")
            return False
    except Exception as e:
        print(f"版本管理页面测试异常: {e}")
        return False

def test_navigation_menu():
    """测试导航菜单中的版本管理链接"""
    try:
        response = requests.get("http://127.0.0.1:5000/", timeout=5)
        if response.status_code == 200:
            # 检查页面中是否包含版本管理链接
            if 'version_management' in response.text or '版本管理' in response.text:
                print(f"导航菜单测试通过，页面中包含版本管理链接")
                return True
            else:
                print(f"导航菜单测试失败，页面中未找到版本管理链接")
                return False
        else:
            print(f"导航菜单测试失败，状态码: {response.status_code}")
            return False
    except Exception as e:
        print(f"导航菜单测试异常: {e}")
        return False

def main():
    """主测试函数"""
    print("=" * 60)
    print("开始测试版本管理模块完整功能")
    print("=" * 60)
    
    # 启动Flask应用
    print("\n1. 启动Flask应用...")
    flask_process = start_flask_app()
    
    # 等待应用完全启动
    time.sleep(5)
    
    # 检查应用健康状态
    print("\n2. 检查Flask应用健康状态...")
    if not check_flask_health():
        print("Flask应用启动失败，终止测试")
        flask_process.terminate()
        return False
    
    # 测试版本信息API
    print("\n3. 测试版本信息API...")
    version_api_success = test_version_api()
    
    # 测试系统状态API
    print("\n4. 测试系统状态API...")
    system_status_success = test_system_status_api()
    
    # 测试自动更新检查API
    print("\n5. 测试自动更新检查API...")
    update_check_success = test_update_check_api()
    
    # 测试版本管理页面
    print("\n6. 测试版本管理页面...")
    version_page_success = test_version_page()
    
    # 测试导航菜单链接
    print("\n7. 测试导航菜单链接...")
    navigation_success = test_navigation_menu()
    
    # 停止Flask应用
    print("\n8. 停止Flask应用...")
    flask_process.terminate()
    flask_process.wait()
    print("Flask应用已停止")
    
    # 汇总测试结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    
    test_results = {
        "Flask应用启动": True,  # 如果能走到这里，说明启动成功
        "版本信息API": version_api_success,
        "系统状态API": system_status_success,
        "自动更新检查API": update_check_success,
        "版本管理页面": version_page_success,
        "导航菜单链接": navigation_success
    }
    
    all_passed = True
    for test_name, passed in test_results.items():
        status = "✓ 通过" if passed else "✗ 失败"
        print(f"{test_name}: {status}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("所有测试通过！版本管理模块功能正常。")
    else:
        print("部分测试失败，请检查相关组件。")
    
    return all_passed

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)