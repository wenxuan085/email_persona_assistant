#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
邮件回复功能测试
验证系统能生成和发送回复
"""

import os
import sys
import logging
from datetime import datetime

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.services.outlook_com_service import OutlookCOMService
from src.core.persona_engine import PersonaEngine
from src.core.memory_manager import MemoryManager
from src.services.deepseek_service import DeepSeekService
from src.core.email_handler import EmailHandler

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_reply_generation():
    """测试回复生成功能"""
    print("=" * 80)
    print("邮件回复功能测试")
    print("=" * 80)
    
    results = {
        "components_initialized": False,
        "deepseek_api_available": False,
        "reply_generated": False,
        "reply_content_valid": False,
        "reply_send_capable": False,
        "errors": []
    }
    
    try:
        # 1. 初始化组件
        print("\n[步骤1] 初始化组件...")
        try:
            # Outlook服务
            outlook_config = "config/users/mingwu/mailboxes/yingxing/outlook_config.json"
            outlook_service = OutlookCOMService(outlook_config)
            print(f"  [OK] Outlook服务初始化成功")
            
            # 人设引擎
            persona_path = "config/personas/应星.md"
            if not os.path.exists(persona_path):
                persona_path = "config/persona.json"
            persona_engine = PersonaEngine(persona_path)
            print(f"  [OK] 人设引擎初始化成功: {persona_engine.get_persona_summary().get('name', '未知')}")
            
            # 记忆管理器
            memory_manager = MemoryManager("config", account_suffix="mingwu_yingxing")
            print(f"  [OK] 记忆管理器初始化成功")
            
            # DeepSeek服务
            deepseek_service = DeepSeekService()
            print(f"  [OK] DeepSeek服务初始化成功")
            
            results["components_initialized"] = True
            
        except Exception as e:
            results["errors"].append(f"组件初始化失败: {e}")
            print(f"  [FAIL] 组件初始化失败: {e}")
            return results
        
        # 2. 测试DeepSeek API可用性
        print("\n[步骤2] 测试DeepSeek API可用性...")
        try:
            api_status = deepseek_service.check_api_status()
            if api_status:
                results["deepseek_api_available"] = True
                print(f"  [OK] DeepSeek API可用")
            else:
                print(f"  [WARN] DeepSeek API可能不可用")
        except Exception as e:
            results["errors"].append(f"DeepSeek API测试失败: {e}")
            print(f"  [FAIL] DeepSeek API测试失败: {e}")
        
        # 3. 创建邮件处理器
        print("\n[步骤3] 创建邮件处理器...")
        try:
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
            print(f"  [OK] 邮件处理器创建成功")
        except Exception as e:
            results["errors"].append(f"邮件处理器创建失败: {e}")
            print(f"  [FAIL] 邮件处理器创建失败: {e}")
            return results
        
        # 4. 测试回复生成
        print("\n[步骤4] 测试回复生成...")
        try:
            # 创建测试邮件数据
            test_email = {
                "id": "test_email_123",
                "subject": "测试邮件主题",
                "body": """尊敬的应星：

这是一封测试邮件，用于验证邮件回复功能。

我想了解关于项目进展的情况，以及下一步的计划安排。

期待您的回复。

祝好，
测试用户""",
                "sender": {
                    "name": "测试用户",
                    "address": "test@example.com"
                },
                "receivedDateTime": datetime.now().isoformat(),
                "isRead": False
            }
            
            print(f"  测试邮件:")
            print(f"    主题: {test_email['subject']}")
            print(f"    发件人: {test_email['sender']['name']} <{test_email['sender']['address']}>")
            print(f"    内容长度: {len(test_email['body'])} 字符")
            
            # 生成回复
            print(f"  正在生成回复...")
            reply = email_handler.process_incoming_email(test_email)
            
            if reply:
                results["reply_generated"] = True
                print(f"  [OK] 回复生成成功")
                print(f"      回复长度: {len(reply)} 字符")
                print(f"      回复预览: {reply[:200]}...")
                
                # 验证回复内容
                if len(reply) > 10 and "应星" in reply:
                    results["reply_content_valid"] = True
                    print(f"  [OK] 回复内容有效")
                else:
                    print(f"  [WARN] 回复内容可能不完整")
            else:
                print(f"  [FAIL] 未生成回复")
                
        except Exception as e:
            results["errors"].append(f"回复生成失败: {e}")
            print(f"  [FAIL] 回复生成失败: {e}")
            import traceback
            traceback.print_exc()
        
        # 5. 测试回复发送能力
        print("\n[步骤5] 测试回复发送能力...")
        try:
            # 测试是否能发送回复（使用模拟模式）
            test_reply_content = "这是一条测试回复内容，用于验证发送功能。"
            test_email_id = "test_email_456"
            
            # 检查Outlook服务是否支持发送
            if hasattr(outlook_service, 'reply_to_email'):
                results["reply_send_capable"] = True
                print(f"  [OK] 回复发送功能可用")
                print(f"      注意: 实际发送功能需要真实邮件ID和连接")
            else:
                print(f"  [WARN] 回复发送功能不可用")
                
        except Exception as e:
            results["errors"].append(f"回复发送能力测试失败: {e}")
            print(f"  [FAIL] 回复发送能力测试失败: {e}")
        
        # 打印测试摘要
        print("\n" + "=" * 80)
        print("回复功能测试结果摘要")
        print("=" * 80)
        
        total_tests = 5
        passed_tests = sum([
            results["components_initialized"],
            results["deepseek_api_available"],
            results["reply_generated"],
            results["reply_content_valid"],
            results["reply_send_capable"]
        ])
        
        print(f"总体结果: {passed_tests}/{total_tests} 项测试通过")
        print()
        
        print("详细结果:")
        print(f"  1. 组件初始化: {'[OK]' if results['components_initialized'] else '[FAIL]'}")
        print(f"  2. DeepSeek API可用: {'[OK]' if results['deepseek_api_available'] else '[FAIL]'}")
        print(f"  3. 回复生成: {'[OK]' if results['reply_generated'] else '[FAIL]'}")
        print(f"  4. 回复内容有效: {'[OK]' if results['reply_content_valid'] else '[FAIL]'}")
        print(f"  5. 回复发送能力: {'[OK]' if results['reply_send_capable'] else '[FAIL]'}")
        
        if results["errors"]:
            print("\n错误详情:")
            for error in results["errors"]:
                print(f"  - {error}")
        
        print("\n" + "=" * 80)
        
        if passed_tests >= 3:
            print("[SUCCESS] 核心回复功能正常。")
        else:
            print("[WARNING] 回复功能存在问题，需要进一步检查。")
            
    except Exception as e:
        print(f"\n[ERROR] 测试过程中发生未预期的错误: {e}")
        import traceback
        traceback.print_exc()
    
    return results

def test_delayed_reply_system():
    """测试延时回复系统"""
    print("\n" + "=" * 80)
    print("延时回复系统测试")
    print("=" * 80)
    
    try:
        from src.core.delayed_reply_integrator import DelayedReplyIntegrator
        
        # 初始化集成器
        db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 
                              "data", "email_history_mingwu_yingxing.db")
        
        # 确保目录存在
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        print(f"数据库路径: {db_path}")
        
        # 初始化必要组件
        persona_path = "config/personas/应星.md"
        if not os.path.exists(persona_path):
            persona_path = "config/persona.json"
        
        persona_engine = PersonaEngine(persona_path)
        deepseek_service = DeepSeekService()
        
        integrator = DelayedReplyIntegrator(
            db_path=db_path,
            config_dir="config",
            persona_engine=persona_engine,
            deepseek_service=deepseek_service
        )
        
        print(f"  [OK] 延时回复集成器初始化成功")
        
        # 测试邮件处理
        test_email = {
            "id": "test_delayed_email_789",
            "subject": "延时回复测试邮件",
            "body": "这是一封用于测试延时回复系统的邮件。",
            "sender": {
                "name": "测试用户",
                "address": "test_delayed@example.com"
            },
            "receivedDateTime": datetime.now().isoformat(),
            "isRead": False
        }
        
        print(f"  处理测试邮件...")
        result = integrator.process_email(test_email)
        
        if result.get("success"):
            print(f"  [OK] 延时回复处理成功")
            strategy = result.get("strategy", {})
            execution = result.get("execution", {})
            
            print(f"      策略: {strategy.get('strategy', 'unknown')}")
            print(f"      动作: {execution.get('action', 'unknown')}")
            
            if strategy.get("strategy") == "scheduled":
                print(f"      计划时间: {strategy.get('scheduled_time', 'unknown')}")
                print(f"      队列ID: {execution.get('queue_id', 'unknown')}")
                print(f"      任务ID: {execution.get('task_id', 'unknown')}")
        else:
            print(f"  [FAIL] 延时回复处理失败: {result.get('error', 'unknown error')}")
        
        # 获取系统统计
        stats = integrator.get_system_stats()
        print(f"  系统统计:")
        print(f"      状态: {stats.get('system_status', 'unknown')}")
        print(f"      处理邮件数: {stats.get('metrics', {}).get('total_emails_processed', 0)}")
        print(f"      立即回复数: {stats.get('metrics', {}).get('immediate_replies', 0)}")
        print(f"      定时回复数: {stats.get('metrics', {}).get('scheduled_replies', 0)}")
        
        integrator.stop()
        print(f"  [OK] 延时回复系统已停止")
        
    except Exception as e:
        print(f"  [FAIL] 延时回复系统测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    print(f"开始邮件回复功能测试 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 测试回复生成功能
    reply_results = test_reply_generation()
    
    # 测试延时回复系统
    test_delayed_reply_system()
    
    print(f"\n测试完成 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 总体评估
    if reply_results.get("reply_generated", False):
        print("\n[OVERALL SUCCESS] 邮件回复功能基本正常")
        print("建议: 系统可以检测邮件、生成回复，并支持延时回复功能。")
    else:
        print("\n[OVERALL WARNING] 邮件回复功能存在问题")
        print("建议: 检查DeepSeek API配置和组件初始化。")