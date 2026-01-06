#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
邮件处理流程测试
验证完整的邮件检测、处理和回复流程
"""

import os
import sys
import logging
import json
from datetime import datetime

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.services.outlook_com_service import OutlookCOMService
from src.core.email_handler import EmailHandler
from src.core.persona_engine import PersonaEngine
from src.core.memory_manager import MemoryManager
from src.services.deepseek_service import DeepSeekService

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_email_processing_pipeline():
    """测试邮件处理管道"""
    print("=" * 80)
    print("邮件处理流程测试")
    print("=" * 80)
    
    results = {
        "outlook_connection": False,
        "email_detection": False,
        "email_processing": False,
        "reply_generation": False,
        "delayed_reply_integration": False,
        "errors": []
    }
    
    try:
        # 1. 测试Outlook连接
        print("\n[步骤1] 测试Outlook连接...")
        config_path = "config/users/mingwu/mailboxes/yingxing/outlook_config.json"
        
        if not os.path.exists(config_path):
            results["errors"].append(f"配置文件不存在: {config_path}")
            print(f"  [FAIL] 配置文件不存在: {config_path}")
        else:
            try:
                outlook_service = OutlookCOMService(config_path)
                results["outlook_connection"] = True
                print(f"  [OK] Outlook连接成功")
                print(f"      模式: {'模拟模式' if outlook_service.mock_mode else 'COM模式'}")
            except Exception as e:
                results["errors"].append(f"Outlook连接失败: {e}")
                print(f"  [FAIL] Outlook连接失败: {e}")
        
        # 2. 测试邮件检测
        print("\n[步骤2] 测试邮件检测...")
        if results["outlook_connection"]:
            try:
                emails = outlook_service.get_recent_emails(top=5)
                if emails:
                    results["email_detection"] = True
                    print(f"  [OK] 检测到 {len(emails)} 封邮件")
                    
                    # 显示邮件详情
                    for i, email in enumerate(emails[:3]):
                        print(f"      邮件 {i+1}: {email.get('subject', '无主题')}")
                        print(f"          发件人: {email.get('sender', {}).get('name', '未知')}")
                        print(f"          邮箱: {email.get('sender', {}).get('address', '未知')}")
                        print(f"          时间: {email.get('receivedDateTime', '未知')}")
                else:
                    print(f"  [WARN] 未检测到邮件")
            except Exception as e:
                results["errors"].append(f"邮件检测失败: {e}")
                print(f"  [FAIL] 邮件检测失败: {e}")
        
        # 3. 测试邮件处理
        print("\n[步骤3] 测试邮件处理...")
        if results["email_detection"] and emails:
            try:
                # 初始化必要组件
                persona_path = "config/personas/应星.md"
                if not os.path.exists(persona_path):
                    persona_path = "config/persona.json"
                
                persona_engine = PersonaEngine(persona_path)
                memory_manager = MemoryManager("config")
                deepseek_service = DeepSeekService()
                
                # 创建邮件处理器
                email_handler = EmailHandler(
                    config_dir="config",
                    persona_engine=persona_engine,
                    memory_manager=memory_manager,
                    outlook_service=outlook_service,
                    deepseek_service=deepseek_service,
                    whitelist_path=None,
                    account_id="yingxing",
                    enable_queue=True
                )
                
                # 处理第一封邮件
                test_email = emails[0]
                reply = email_handler.process_incoming_email(test_email)
                
                if reply:
                    results["email_processing"] = True
                    results["reply_generation"] = True
                    print(f"  [OK] 邮件处理成功")
                    print(f"      生成回复长度: {len(reply)} 字符")
                    print(f"      回复预览: {reply[:100]}...")
                else:
                    print(f"  [WARN] 未生成回复")
                
            except Exception as e:
                results["errors"].append(f"邮件处理失败: {e}")
                print(f"  [FAIL] 邮件处理失败: {e}")
                import traceback
                traceback.print_exc()
        
        # 4. 测试延时回复集成
        print("\n[步骤4] 测试延时回复集成...")
        try:
            from src.core.delayed_reply_integrator import DelayedReplyIntegrator
            
            # 构建数据库路径
            db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 
                                  "data", "email_history_mingwu_yingxing.db")
            
            # 确保目录存在
            os.makedirs(os.path.dirname(db_path), exist_ok=True)
            
            integrator = DelayedReplyIntegrator(
                db_path=db_path,
                config_dir="config",
                persona_engine=persona_engine,
                deepseek_service=deepseek_service
            )
            
            # 测试邮件处理
            if emails:
                test_email = emails[0]
                result = integrator.process_email(test_email)
                
                if result.get("success"):
                    results["delayed_reply_integration"] = True
                    strategy = result.get("strategy", {})
                    execution = result.get("execution", {})
                    
                    print(f"  [OK] 延时回复处理成功")
                    print(f"      策略: {strategy.get('strategy', 'unknown')}")
                    print(f"      动作: {execution.get('action', 'unknown')}")
                    
                    if strategy.get("strategy") == "scheduled":
                        print(f"      计划时间: {strategy.get('scheduled_time', 'unknown')}")
                        print(f"      队列ID: {execution.get('queue_id', 'unknown')}")
                else:
                    print(f"  [WARN] 延时回复处理未成功: {result.get('error', 'unknown error')}")
            
        except Exception as e:
            results["errors"].append(f"延时回复集成测试失败: {e}")
            print(f"  [FAIL] 延时回复集成测试失败: {e}")
        
        # 打印测试摘要
        print("\n" + "=" * 80)
        print("测试结果摘要")
        print("=" * 80)
        
        total_tests = 5
        passed_tests = sum([
            results["outlook_connection"],
            results["email_detection"],
            results["email_processing"],
            results["reply_generation"],
            results["delayed_reply_integration"]
        ])
        
        print(f"总体结果: {passed_tests}/{total_tests} 项测试通过")
        print()
        
        print("详细结果:")
        print(f"  1. Outlook连接: {'[OK]' if results['outlook_connection'] else '[FAIL]'}")
        print(f"  2. 邮件检测: {'[OK]' if results['email_detection'] else '[FAIL]'}")
        print(f"  3. 邮件处理: {'[OK]' if results['email_processing'] else '[FAIL]'}")
        print(f"  4. 回复生成: {'[OK]' if results['reply_generation'] else '[FAIL]'}")
        print(f"  5. 延时回复集成: {'[OK]' if results['delayed_reply_integration'] else '[FAIL]'}")
        
        if results["errors"]:
            print("\n错误详情:")
            for error in results["errors"]:
                print(f"  - {error}")
        
        print("\n" + "=" * 80)
        
        if passed_tests == total_tests:
            print("[SUCCESS] 所有测试通过！邮件处理流程正常。")
            return 0
        else:
            print("[WARNING] 部分测试失败，需要进一步检查。")
            return 1
            
    except Exception as e:
        print(f"\n[ERROR] 测试过程中发生未预期的错误: {e}")
        import traceback
        traceback.print_exc()
        return 2

if __name__ == "__main__":
    print(f"开始邮件处理流程测试 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    exit_code = test_email_processing_pipeline()
    print(f"测试完成 - 退出码: {exit_code}")
    sys.exit(exit_code)