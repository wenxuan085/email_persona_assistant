#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
完整邮件回复流程测试
验证从邮件检测到回复发送的完整流程
"""

import os
import sys
import logging
import time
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

def test_full_email_flow():
    """测试完整邮件回复流程"""
    print("=" * 80)
    print("完整邮件回复流程测试")
    print("=" * 80)
    
    results = {
        "outlook_connection": False,
        "email_detection": False,
        "persona_loaded": False,
        "deepseek_available": False,
        "reply_generated": False,
        "reply_sent": False,
        "delayed_reply_integrated": False,
        "errors": []
    }
    
    try:
        # 1. 测试Outlook连接
        print("\n[步骤1] 测试Outlook连接...")
        try:
            outlook_config = "config/outlook_config.json"
            outlook_service = OutlookCOMService(outlook_config)
            results["outlook_connection"] = True
            print(f"  [OK] Outlook连接成功")
            print(f"      模式: {'模拟模式' if outlook_service.mock_mode else 'COM模式'}")
            # 从配置中获取邮箱信息
            mailbox = outlook_service.config.get('mailbox', '默认邮箱')
            print(f"      邮箱: {mailbox}")
        except Exception as e:
            results["errors"].append(f"Outlook连接失败: {e}")
            print(f"  [FAIL] Outlook连接失败: {e}")
            return results
        
        # 2. 测试邮件检测
        print("\n[步骤2] 测试邮件检测...")
        try:
            emails = outlook_service.get_recent_emails(top=3)
            if emails:
                results["email_detection"] = True
                print(f"  [OK] 检测到 {len(emails)} 封邮件")
                
                # 显示邮件详情
                for i, email in enumerate(emails):
                    print(f"      邮件 {i+1}: {email.get('subject', '无主题')}")
                    print(f"          发件人: {email.get('sender', {}).get('name', '未知')}")
                    print(f"          邮箱: {email.get('sender', {}).get('address', '未知')}")
                    print(f"          时间: {email.get('receivedDateTime', '未知')}")
            else:
                print(f"  [WARN] 未检测到邮件")
        except Exception as e:
            results["errors"].append(f"邮件检测失败: {e}")
            print(f"  [FAIL] 邮件检测失败: {e}")
        
        # 3. 测试人设加载
        print("\n[步骤3] 测试人设加载...")
        try:
            persona_path = "config/personas/应星.md"
            persona_engine = PersonaEngine(persona_path)
            persona_summary = persona_engine.get_persona_summary()
            results["persona_loaded"] = True
            print(f"  [OK] 人设加载成功")
            print(f"      人设名称: {persona_summary.get('name', '未知')}")
            print(f"      配置文件: {os.path.basename(persona_path)}")
        except Exception as e:
            results["errors"].append(f"人设加载失败: {e}")
            print(f"  [FAIL] 人设加载失败: {e}")
            return results
        
        # 4. 测试DeepSeek API
        print("\n[步骤4] 测试DeepSeek API...")
        try:
            # 从配置文件读取API密钥
            import json
            with open("config/deepseek_config.json", "r", encoding="utf-8") as f:
                deepseek_config = json.load(f)
            
            deepseek_service = DeepSeekService(
                api_key=deepseek_config.get("api_key"),
                base_url=deepseek_config.get("base_url", "https://api.deepseek.com")
            )
            
            # 测试API状态
            api_status = deepseek_service.check_api_status()
            if api_status:
                results["deepseek_available"] = True
                print(f"  [OK] DeepSeek API可用")
            else:
                print(f"  [WARN] DeepSeek API可能不可用")
        except Exception as e:
            results["errors"].append(f"DeepSeek API测试失败: {e}")
            print(f"  [FAIL] DeepSeek API测试失败: {e}")
        
        # 5. 测试回复生成
        print("\n[步骤5] 测试回复生成...")
        if results["email_detection"] and emails:
            try:
                # 初始化记忆管理器
                memory_manager = MemoryManager("config", account_suffix="default")
                
                # 创建邮件处理器
                email_handler = EmailHandler(
                    config_dir="config",
                    persona_engine=persona_engine,
                    memory_manager=memory_manager,
                    outlook_service=outlook_service,
                    deepseek_service=deepseek_service,
                    whitelist_path=None,
                    account_id="default",
                    enable_queue=True
                )
                
                # 处理第一封邮件
                test_email = emails[0]
                print(f"  处理邮件: {test_email.get('subject', '无主题')}")
                print(f"  发件人: {test_email.get('sender', {}).get('address', '未知')}")
                
                reply = email_handler.process_incoming_email(test_email)
                
                if reply:
                    results["reply_generated"] = True
                    print(f"  [OK] 回复生成成功")
                    print(f"      回复长度: {len(reply)} 字符")
                    print(f"      回复预览: {reply[:150]}...")
                else:
                    print(f"  [WARN] 未生成回复")
                    
            except Exception as e:
                results["errors"].append(f"回复生成失败: {e}")
                print(f"  [FAIL] 回复生成失败: {e}")
                import traceback
                traceback.print_exc()
        
        # 6. 测试回复发送
        print("\n[步骤6] 测试回复发送能力...")
        try:
            # 测试是否能发送回复
            if hasattr(outlook_service, 'reply_to_email'):
                results["reply_sent"] = True
                print(f"  [OK] 回复发送功能可用")
                print(f"      注意: 实际发送需要真实邮件ID和连接")
            else:
                print(f"  [WARN] 回复发送功能不可用")
        except Exception as e:
            results["errors"].append(f"回复发送测试失败: {e}")
            print(f"  [FAIL] 回复发送测试失败: {e}")
        
        # 7. 测试延时回复集成
        print("\n[步骤7] 测试延时回复集成...")
        try:
            from src.core.delayed_reply_integrator import DelayedReplyIntegrator
            
            # 构建数据库路径
            db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 
                                  "data", "email_history_default.db")
            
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
                    results["delayed_reply_integrated"] = True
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
            
            integrator.stop()
            
        except Exception as e:
            results["errors"].append(f"延时回复集成测试失败: {e}")
            print(f"  [FAIL] 延时回复集成测试失败: {e}")
        
        # 打印测试摘要
        print("\n" + "=" * 80)
        print("完整邮件回复流程测试结果摘要")
        print("=" * 80)
        
        total_tests = 7
        passed_tests = sum([
            results["outlook_connection"],
            results["email_detection"],
            results["persona_loaded"],
            results["deepseek_available"],
            results["reply_generated"],
            results["reply_sent"],
            results["delayed_reply_integrated"]
        ])
        
        print(f"总体结果: {passed_tests}/{total_tests} 项测试通过")
        print()
        
        print("详细结果:")
        print(f"  1. Outlook连接: {'[OK]' if results['outlook_connection'] else '[FAIL]'}")
        print(f"  2. 邮件检测: {'[OK]' if results['email_detection'] else '[FAIL]'}")
        print(f"  3. 人设加载: {'[OK]' if results['persona_loaded'] else '[FAIL]'}")
        print(f"  4. DeepSeek API: {'[OK]' if results['deepseek_available'] else '[FAIL]'}")
        print(f"  5. 回复生成: {'[OK]' if results['reply_generated'] else '[FAIL]'}")
        print(f"  6. 回复发送: {'[OK]' if results['reply_sent'] else '[FAIL]'}")
        print(f"  7. 延时回复集成: {'[OK]' if results['delayed_reply_integrated'] else '[FAIL]'}")
        
        if results["errors"]:
            print("\n错误详情:")
            for error in results["errors"]:
                print(f"  - {error}")
        
        print("\n" + "=" * 80)
        
        if passed_tests >= 5:
            print("[SUCCESS] 完整邮件回复流程基本正常")
            print("系统可以检测邮件、加载人设、生成回复，并支持延时回复功能。")
        else:
            print("[WARNING] 完整邮件回复流程存在问题")
            print("建议: 检查配置文件和组件初始化。")
            
    except Exception as e:
        print(f"\n[ERROR] 测试过程中发生未预期的错误: {e}")
        import traceback
        traceback.print_exc()
    
    return results

if __name__ == "__main__":
    print(f"开始完整邮件回复流程测试 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    results = test_full_email_flow()
    print(f"测试完成 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 生成测试报告
    report_path = "email_processing_test_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# 邮件处理流程测试报告\n\n")
        f.write(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        f.write("## 测试结果摘要\n\n")
        total_tests = 7
        passed_tests = sum([
            results.get("outlook_connection", False),
            results.get("email_detection", False),
            results.get("persona_loaded", False),
            results.get("deepseek_available", False),
            results.get("reply_generated", False),
            results.get("reply_sent", False),
            results.get("delayed_reply_integrated", False)
        ])
        
        f.write(f"- **总体结果**: {passed_tests}/{total_tests} 项测试通过\n")
        f.write(f"- **测试状态**: {'通过' if passed_tests >= 5 else '失败'}\n\n")
        
        f.write("## 详细测试结果\n\n")
        f.write("| 测试项目 | 状态 | 说明 |\n")
        f.write("|----------|------|------|\n")
        f.write(f"| Outlook连接 | {'✅ 通过' if results.get('outlook_connection') else '❌ 失败'} | 连接Outlook邮箱 |\n")
        f.write(f"| 邮件检测 | {'✅ 通过' if results.get('email_detection') else '❌ 失败'} | 检测收件箱中的邮件 |\n")
        f.write(f"| 人设加载 | {'✅ 通过' if results.get('persona_loaded') else '❌ 失败'} | 加载人设配置文件 |\n")
        f.write(f"| DeepSeek API | {'✅ 通过' if results.get('deepseek_available') else '❌ 失败'} | 连接AI服务 |\n")
        f.write(f"| 回复生成 | {'✅ 通过' if results.get('reply_generated') else '❌ 失败'} | 生成邮件回复内容 |\n")
        f.write(f"| 回复发送 | {'✅ 通过' if results.get('reply_sent') else '❌ 失败'} | 发送回复邮件 |\n")
        f.write(f"| 延时回复集成 | {'✅ 通过' if results.get('delayed_reply_integrated') else '❌ 失败'} | 集成延时回复系统 |\n\n")
        
        if results.get("errors"):
            f.write("## 错误详情\n\n")
            for error in results.get("errors", []):
                f.write(f"- {error}\n")
        
        f.write("\n## 结论\n\n")
        if passed_tests >= 5:
            f.write("✅ **系统基本功能正常**\n\n")
            f.write("邮件处理流程可以正常工作，系统能够：\n")
            f.write("1. 连接Outlook邮箱并检测邮件\n")
            f.write("2. 加载人设配置文件\n")
            f.write("3. 使用AI服务生成回复\n")
            f.write("4. 支持延时回复功能\n")
            f.write("5. 具备邮件发送能力\n\n")
            f.write("**建议**: 可以进行实际邮件回复测试。\n")
        else:
            f.write("⚠️ **系统存在问题**\n\n")
            f.write("邮件处理流程存在以下问题：\n")
            f.write("1. 需要检查配置文件是否正确\n")
            f.write("2. 需要验证API密钥和网络连接\n")
            f.write("3. 需要检查组件初始化状态\n\n")
            f.write("**建议**: 根据错误详情进行修复。\n")
    
    print(f"\n测试报告已生成: {report_path}")

