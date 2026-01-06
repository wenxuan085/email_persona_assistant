#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
邮件助手系统一键启动脚本（Python版本）
支持Windows、macOS、Linux
"""

import os
import sys
import time
import subprocess
import webbrowser
from pathlib import Path

def check_python():
    """检查Python版本"""
    print("检查Python版本...")
    if sys.version_info < (3, 8):
        print(f"错误: Python版本过低 ({sys.version})，需要Python 3.8+")
        return False
    print(f"[OK] Python版本: {sys.version}")
    return True

def check_dependencies():
    """检查并安装依赖"""
    print("\n检查依赖...")
    dependencies = ['Flask', 'requests']
    
    for dep in dependencies:
        try:
            __import__(dep.lower() if dep == 'Flask' else dep)
            print(f"[OK] {dep} 已安装")
        except ImportError:
            print(f"安装 {dep}...")
            try:
                subprocess.check_call([sys.executable, '-m', 'pip', 'install', dep])
                print(f"[OK] {dep} 安装成功")
            except subprocess.CalledProcessError:
                print(f"[ERROR] {dep} 安装失败")
                return False
    
    return True

def check_config():
    """检查配置文件"""
    print("\n检查配置文件...")
    config_dir = Path(__file__).parent / "config"
    
    if not config_dir.exists():
        print("创建config目录...")
        config_dir.mkdir(exist_ok=True)
    
    # 检查必要的配置文件
    required_files = [
        "users.json",
        "mailboxes.json", 
        "outlook_config.json"
    ]
    
    for file in required_files:
        file_path = config_dir / file
        if not file_path.exists():
            print(f"⚠  配置文件不存在: {file}")
            # 创建示例配置文件
            if file == "outlook_config.json":
                create_example_outlook_config(file_path)
            elif file == "users.json":
                create_example_users_config(file_path)
            elif file == "mailboxes.json":
                create_example_mailboxes_config(file_path)
    
    print("[OK] 配置文件检查完成")
    return True

def create_example_outlook_config(file_path):
    """创建示例Outlook配置文件"""
    example_config = {
        "mode": "com",
        "polling_enabled": True,
        "subscription_enabled": False,
        "subscription_expiry_hours": 24,
        "max_retries": 3,
        "profile": "默认",
        "mailbox": "your_email@outlook.com",
        "test_mode": True,
        "simulate_emails": True
    }
    
    import json
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(example_config, f, indent=2, ensure_ascii=False)
    print(f"  已创建示例配置文件: {file_path.name}")

def create_example_users_config(file_path):
    """创建示例用户配置文件"""
    example_config = {
        "users": [
            {
                "id": "default",
                "name": "默认用户",
                "enabled": True,
                "api_config": {
                    "deepseek_api_key": "your_api_key_here",
                    "deepseek_base_url": "https://api.deepseek.com"
                }
            }
        ],
        "default_user": "default",
        "version": "1.0",
        "schema": "user_oriented_v1"
    }
    
    import json
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(example_config, f, indent=2, ensure_ascii=False)
    print(f"  已创建示例配置文件: {file_path.name}")

def create_example_mailboxes_config(file_path):
    """创建示例邮箱配置文件"""
    example_config = {
        "mailboxes": [
            {
                "id": "default_mailbox",
                "user_id": "default",
                "name": "默认邮箱",
                "email": "your_email@outlook.com",
                "enabled": True,
                "outlook_config": "outlook_config.json",
                "persona_file": "personas/default.md",
                "senders_file": "senders.txt",
                "triggers_config": "triggers.json"
            }
        ],
        "version": "1.0",
        "schema": "user_oriented_v1"
    }
    
    import json
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(example_config, f, indent=2, ensure_ascii=False)
    print(f"  已创建示例配置文件: {file_path.name}")

def start_backend():
    """启动后端服务"""
    print("\n启动后端服务...")
    
    # 检查后端应用文件
    backend_app = Path(__file__).parent / "src" / "web" / "app.py"
    if not backend_app.exists():
        print(f"错误: 后端应用文件不存在: {backend_app}")
        return None
    
    try:
        # 启动后端进程
        backend_process = subprocess.Popen(
            [sys.executable, str(backend_app)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8'
        )
        
        print("等待后端启动...")
        time.sleep(3)  # 等待后端启动
        
        # 检查后端是否在运行
        if backend_process.poll() is not None:
            print("错误: 后端进程已退出")
            stdout, _ = backend_process.communicate()
            print(f"输出: {stdout}")
            return None
        
        print("[OK] 后端服务已启动")
        return backend_process
        
    except Exception as e:
        print(f"启动后端失败: {e}")
        return None

def open_browser():
    """打开浏览器"""
    print("\n打开浏览器...")
    url = "http://127.0.0.1:5000"
    
    try:
        webbrowser.open(url)
        print(f"[OK] 浏览器已打开: {url}")
    except Exception as e:
        print(f"打开浏览器失败: {e}")
        print(f"请手动访问: {url}")

def show_dashboard():
    """显示控制面板"""
    print("\n" + "="*50)
    print("邮件助手系统启动完成！")
    print("="*50)
    print("\n访问地址:")
    print("  - 前端界面: http://127.0.0.1:5000")
    print("  - 诊断功能: http://127.0.0.1:5000/#diagnostics")
    print("\n主要功能:")
    print("  1. 配置管理 - 编辑用户、邮箱、人设等配置")
    print("  2. 一键诊断 - 系统健康检查和问题排查")
    print("  3. 邮件监控 - 自动回复和邮件处理")
    print("\n按Ctrl+C停止服务")
    print("="*50)

def main():
    """主函数"""
    print("邮件助手系统一键启动")
    print("="*50)
    
    # 检查环境
    if not check_python():
        return
    
    if not check_dependencies():
        return
    
    if not check_config():
        return
    
    # 启动后端
    backend_process = start_backend()
    if not backend_process:
        print("启动失败，请检查错误信息")
        return
    
    # 打开浏览器
    open_browser()
    
    # 显示控制面板
    show_dashboard()
    
    try:
        # 保持运行，显示后端输出
        print("\n后端日志:")
        print("-"*50)
        for line in backend_process.stdout:
            print(line, end='')
            
    except KeyboardInterrupt:
        print("\n\n正在停止服务...")
        backend_process.terminate()
        backend_process.wait()
        print("服务已停止")
    except Exception as e:
        print(f"\n发生错误: {e}")
        backend_process.terminate()

if __name__ == "__main__":
    main()