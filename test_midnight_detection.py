#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试凌晨0:05邮件检测功能
"""

import os
import sys
import json
from datetime import datetime, timedelta

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from src.services.outlook_service import OutlookService
from src.core.email_handler import EmailHandler
from src.core.persona_engine import PersonaEngine
from src.core.memory_manager import MemoryManager
from src.services.deepseek_service import DeepSeekService

def test_midnight_detection():
    """测试凌晨邮件检测"""
    print("=" * 60)
    print("测试凌晨0:05邮件检测功能")
    print("=" * 60)
    
    # 1. 检查配置文件
    config_path = "config/outlook_config.json"
    if not os.path.exists(config_path):
        print(f"[ERROR] 配置文件不存在: {config_path}")
        return False
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = json.load(f)
    
    print(f"1. Outlook配置检查:")
    print(f"   - test_mode: {config.get('test_mode')} (应为: false)")
    print(f"   - polling_enabled: {config.get('polling_enabled')} (应为: true)")
    print(f"   - simulate_emails: {config.get('simulate_emails')} (应为: false)")
    
    if config.get('test_mode') == True:
        print("   [WARNING] test_mode为true，系统处于测试模式")
    else:
        print("   [OK] test_mode为false，系统将检测真实邮件")
    
    # 2. 检查轮询设置
    triggers_path = "config/triggers.json"
    if os.path.exists(triggers_path):
        with open(triggers_path, 'r', encoding='utf-8') as f:
            triggers = json.load(f)
        
        check_interval = triggers.get('reply', {}).get('check_interval_minutes', 5)
        print(f"\n2. 轮询设置检查:")
        print(f"   - 检查间隔: {check_interval} 分钟")
        print(f"   - 这意味着系统每{check_interval}分钟检查一次邮件")
        print(f"   - 包括凌晨0:05（如果系统在运行）")
    
    # 3. 检查时间窗口设置
    time_windows = triggers.get('time_windows', {}) if 'triggers' in locals() else {}
    start_hour = time_windows.get('start_hour', 8)
    end_hour = time_windows.get('end_hour', 23)
    
    print(f"\n3. 时间窗口检查:")
    print(f"   - 开始时间: {start_hour}:00")
    print(f"   - 结束时间: {end_hour}:00")
    
    # 检查凌晨0:05是否在时间窗口内
    midnight_time = datetime.now().replace(hour=0, minute=5, second=0, microsecond=0)
    midnight_hour = midnight_time.hour
    
    if start_hour <= midnight_hour <= end_hour:
        print(f"   [OK] 凌晨0:05 ({midnight_hour:02d}:05) 在时间窗口内")
    else:
        print(f"   [WARNING] 凌晨0:05 ({midnight_hour:02d}:05) 不在时间窗口内")
        print(f"   [INFO] 系统可能不会在凌晨0:05检查邮件")
    
    # 4. 测试Outlook服务连接
    print(f"\n4. Outlook服务测试:")
    try:
        outlook_service = OutlookService(config_path)
        print(f"   [OK] Outlook服务初始化成功")
        
        # 检查服务模式
        service_mode = "模拟模式" if hasattr(outlook_service, 'mock_mode') and outlook_service.mock_mode else "真实模式"
        print(f"   - 服务模式: {service_mode}")
        
        # 尝试获取最近邮件（测试连接）
        try:
            emails = outlook_service.get_recent_emails(top=1)
            print(f"   [OK] 可以获取邮件，找到 {len(emails)} 封邮件")
            
            if emails:
                email = emails[0]
                print(f"   - 示例邮件主题: {email.get('subject', '无主题')[:50]}...")
                print(f"   - 发件人: {email.get('sender', {}).get('address', '未知')}")
            
        except Exception as e:
            print(f"   [WARNING] 获取邮件时出错: {e}")
            print(f"   [INFO] 这可能是正常的，如果邮箱中没有邮件")
        
    except Exception as e:
        print(f"   [ERROR] Outlook服务初始化失败: {e}")
        return False
    
    # 5. 检查延时回复系统
    print(f"\n5. 延时回复系统检查:")
    try:
        # 检查数据库
        db_path = "data/email_history.db"
        if os.path.exists(db_path):
            print(f"   [OK] 数据库文件存在: {db_path}")
            
            import sqlite3
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # 检查task_metadata表
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='task_metadata'")
            if cursor.fetchone():
                print(f"   [OK] task_metadata表存在")
                
                # 检查是否有待处理任务
                cursor.execute("SELECT COUNT(*) FROM task_metadata WHERE status IN ('pending', 'scheduled', 'retrying')")
                pending_count = cursor.fetchone()[0]
                print(f"   - 待处理任务: {pending_count} 个")
            else:
                print(f"   [WARNING] task_metadata表不存在")
            
            conn.close()
        else:
            print(f"   [WARNING] 数据库文件不存在: {db_path}")
            
    except Exception as e:
        print(f"   [ERROR] 检查数据库时出错: {e}")
    
    print(f"\n" + "=" * 60)
    print("测试总结:")
    print(f"- Outlook配置: {'正确' if config.get('test_mode') == False else '需要修复'}")
    print(f"- 轮询设置: 每{check_interval if 'check_interval' in locals() else 5}分钟检查一次")
    print(f"- 时间窗口: {start_hour}:00 - {end_hour}:00")
    print(f"- 凌晨0:05检测: {'支持' if start_hour <= 0 <= end_hour else '可能不支持'}")
    print(f"- Outlook服务: {'正常' if 'outlook_service' in locals() else '异常'}")
    print(f"\n建议:")
    
    if config.get('test_mode') == False:
        print("1. ✓ Outlook已配置为真实模式")
    else:
        print("1. ✗ 需要将test_mode改为false")
    
    if start_hour <= 0 <= end_hour:
        print("2. ✓ 时间窗口包含凌晨时段")
    else:
        print("2. ✗ 时间窗口不包含凌晨时段，如需凌晨检测请修改time_windows")
    
    print("3. 确保系统在凌晨时段保持运行")
    print("4. 检查Windows任务计划或系统服务配置")
    
    print(f"\n" + "=" * 60)
    return True

if __name__ == "__main__":
    test_midnight_detection()