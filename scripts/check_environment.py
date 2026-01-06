#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
环境验证脚本
检查邮件助手运行所需的环境条件。
"""

import os
import sys
import json
import platform
import subprocess
from pathlib import Path

def print_header(title):
    """打印标题"""
    print("\n" + "="*60)
    print(f" {title}")
    print("="*60)

def check_python_version():
    """检查Python版本"""
    print_header("Python版本检查")
    version = sys.version_info
    print(f"当前Python版本: {sys.version}")
    if version.major >= 3 and version.minor >= 9:
        print("✅ Python版本符合要求 (>=3.9)")
        return True
    else:
        print("❌ Python版本过低，需要3.9或更高版本")
        return False

def check_environment_variables():
    """检查环境变量"""
    print_header("环境变量检查")
    required_vars = ["DEEPSEEK_API_KEY"]
    optional_vars = ["OUTLOOK_CLIENT_ID", "OUTLOOK_CLIENT_SECRET"]
    
    all_present = True
    for var in required_vars:
        value = os.environ.get(var)
        if value:
            print(f"✅ {var} 已设置 (值: {value[:10]}****)")
        else:
            print(f"❌ {var} 未设置")
            all_present = False
    
    for var in optional_vars:
        value = os.environ.get(var)
        if value:
            print(f"⚠️  {var} 已设置 (可选)")
        else:
            print(f"ℹ️  {var} 未设置 (可选)")
    
    return all_present

def check_config_files():
    """检查配置文件"""
    print_header("配置文件检查")
    config_dir = Path(__file__).parent.parent / "config"
    required_files = [
        "outlook_config.json",
        "persona.json",
        "triggers.json",
        "festivals.json",
        "senders.txt",
        "service_config.json"
    ]
    
    all_exist = True
    for filename in required_files:
        filepath = config_dir / filename
        if filepath.exists():
            print(f"✅ {filename} 存在")
        else:
            print(f"❌ {filename} 不存在")
            all_exist = False
    
    # 检查配置文件内容
    try:
        outlook_config = config_dir / "outlook_config.json"
        if outlook_config.exists():
            with open(outlook_config, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if data.get("client_id") and data.get("client_id") != "你的Azure应用客户端ID":
                    print("✅ outlook_config.json 已配置客户端ID")
                else:
                    print("❌ outlook_config.json 客户端ID未更新")
    except Exception as e:
        print(f"⚠️  无法解析outlook_config.json: {e}")
    
    return all_exist

def check_dependencies():
    """检查Python依赖"""
    print_header("Python依赖检查")
    requirements_file = Path(__file__).parent.parent / "requirements.txt"
    if not requirements_file.exists():
        print("❌ requirements.txt 不存在")
        return False
    
    try:
        import schedule
        import msal
        import requests
        import sqlite3
        import lunardate
        print("✅ 核心依赖已安装")
        return True
    except ImportError as e:
        print(f"❌ 依赖未安装: {e}")
        print("请运行: pip install -r requirements.txt")
        return False

def check_network_connectivity():
    """检查网络连通性"""
    print_header("网络连通性检查")
    endpoints = [
        ("Outlook Graph API", "https://graph.microsoft.com"),
        ("DeepSeek API", "https://api.deepseek.com"),
    ]
    
    import requests
    for name, url in endpoints:
        try:
            response = requests.get(url, timeout=5)
            if response.status_code < 500:
                print(f"✅ {name} ({url}) 可访问")
            else:
                print(f"⚠️  {name} ({url}) 返回状态码: {response.status_code}")
        except requests.exceptions.RequestException as e:
            print(f"❌ {name} ({url}) 无法访问: {e}")
    
    return True

def check_service_status():
    """检查Windows服务状态（仅Windows）"""
    print_header("服务状态检查")
    if platform.system() != "Windows":
        print("ℹ️  非Windows系统，跳过服务检查")
        return True
    
    service_name = "EmailPersonaAssistant"
    try:
        result = subprocess.run(
            ["sc", "query", service_name],
            capture_output=True,
            text=True,
            timeout=10
        )
        if "RUNNING" in result.stdout:
            print(f"✅ 服务 '{service_name}' 正在运行")
            return True
        elif "STOPPED" in result.stdout:
            print(f"⚠️  服务 '{service_name}' 已停止")
            return False
        else:
            print(f"ℹ️  服务 '{service_name}' 未安装")
            return False
    except Exception as e:
        print(f"❌ 检查服务状态失败: {e}")
        return False

def check_logs():
    """检查日志文件"""
    print_header("日志文件检查")
    log_dir = Path(__file__).parent.parent / "logs"
    if not log_dir.exists():
        print("❌ logs目录不存在")
        return False
    
    log_file = log_dir / "email_assistant.log"
    if log_file.exists():
        size = log_file.stat().st_size
        print(f"✅ 日志文件存在，大小: {size} 字节")
        
        # 读取最后几行
        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()[-5:]
                if lines:
                    print("最近日志:")
                    for line in lines:
                        print(f"  {line.strip()}")
        except Exception as e:
            print(f"⚠️  无法读取日志: {e}")
        return True
    else:
        print("❌ 日志文件不存在")
        return False

def main():
    """主函数"""
    print("邮件助手环境验证脚本")
    print(f"运行目录: {Path(__file__).parent.parent}")
    print(f"系统平台: {platform.system()} {platform.release()}")
    
    checks = [
        ("Python版本", check_python_version),
        ("环境变量", check_environment_variables),
        ("配置文件", check_config_files),
        ("依赖包", check_dependencies),
        ("网络连通性", check_network_connectivity),
        ("服务状态", check_service_status),
        ("日志文件", check_logs),
    ]
    
    results = []
    for name, func in checks:
        try:
            result = func()
            results.append((name, result))
        except Exception as e:
            print(f"检查 '{name}' 时出错: {e}")
            results.append((name, False))
    
    # 汇总
    print_header("检查汇总")
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ 通过" if result else "❌ 失败"
        print(f"{name}: {status}")
    
    print(f"\n总计: {passed}/{total} 项检查通过")
    
    if passed == total:
        print("\n🎉 所有检查通过，环境配置正确！")
        return 0
    else:
        print("\n⚠️  部分检查未通过，请根据上述提示修复问题。")
        return 1

if __name__ == "__main__":
    sys.exit(main())