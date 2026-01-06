#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试reply_to_email方法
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
            
            # 从数据库中获取email_id
            import sqlite3
            db_path = PROJECT_ROOT / "data" / "email_history.db"
            conn = sqlite3.connect(str(db_path))
            cursor = conn.cursor()
            
            cursor.execute("SELECT email_id, sender_email, subject FROM reply_queue WHERE id = 1")
            task = cursor.fetchone()
            
            if task:
                email_id = task[0]
                sender_email = task[1]
                subject = task[2]
                
                print(f"\n从数据库获取的任务:")
                print(f"  email_id: {email_id[:50]}...")
                print(f"  发件人: {sender_email}")
                print(f"  主题: {subject[:50]}...")
                
                # 测试reply_to_email
                print(f"\n测试reply_to_email...")
                reply_content = "这是一封测试回复邮件，用于验证reply_to_email功能。"
                
                try:
                    send_result = outlook_service.reply_to_email(email_id, reply_content)
                    print(f"reply_to_email调用结果: {send_result}")
                    
                    # 检查返回值的类型
                    print(f"返回值类型: {type(send_result)}")
                    
                    if isinstance(send_result, bool):
                        print(f"布尔值: {send_result}")
                    elif isinstance(send_result, dict):
                        print(f"字典内容: {send_result}")
                    else:
                        print(f"其他类型: {send_result}")
                        
                except Exception as e:
                    print(f"reply_to_email调用异常: {e}")
                    import traceback
                    traceback.print_exc()
            else:
                print("未找到任务")
                
            conn.close()
                
        except Exception as e:
            print(f"Outlook服务初始化失败: {e}")
            import traceback
            traceback.print_exc()
    else:
        print("Outlook配置文件不存在")
        
except ImportError as e:
    print(f"导入Outlook服务失败: {e}")
    import traceback
    traceback.print_exc()