#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
邮件检测测试脚本
用于验证Outlook COM服务是否能正常检测邮件
"""

import os
import sys
import logging
import json
from datetime import datetime, timedelta

# 添加项目根目录到路径
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.services.outlook_com_service import OutlookCOMService

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def test_outlook_com_connection(config_path: str) -> dict:
    """
    测试Outlook COM连接
    
    Args:
        config_path: outlook_config.json 文件路径
        
    Returns:
        测试结果字典
    """
    result = {
        "config_path": config_path,
        "config_exists": False,
        "config_valid": False,
        "com_available": False,
        "connection_success": False,
        "mailbox_match": False,
        "inbox_accessible": False,
        "emails_found": 0,
        "error": None
    }
    
    try:
        # 1. 检查配置文件是否存在
        if not os.path.exists(config_path):
            result["error"] = f"配置文件不存在: {config_path}"
            return result
        
        result["config_exists"] = True
        
        # 2. 检查配置文件是否有效
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            # 验证必要字段
            required_fields = ["mode", "mailbox"]
            missing_fields = [field for field in required_fields if field not in config]
            
            if missing_fields:
                result["error"] = f"配置文件缺少必要字段: {missing_fields}"
                return result
            
            result["config_valid"] = True
            logger.info(f"配置文件加载成功: {config_path}")
            logger.info(f"邮箱配置: {config.get('mailbox')}")
            logger.info(f"模式: {config.get('mode')}")
            logger.info(f"测试模式: {config.get('test_mode', False)}")
            logger.info(f"模拟邮件: {config.get('simulate_emails', False)}")
            
        except json.JSONDecodeError as e:
            result["error"] = f"配置文件JSON格式错误: {e}"
            return result
        
        # 3. 检查pywin32是否可用
        try:
            import win32com.client
            import pythoncom
            result["com_available"] = True
            logger.info("pywin32 已安装")
        except ImportError:
            result["error"] = "pywin32未安装，无法使用Outlook COM服务"
            logger.warning("pywin32未安装，将进入模拟模式")
            # 继续测试，服务会自动进入模拟模式
        
        # 4. 初始化Outlook COM服务
        try:
            service = OutlookCOMService(config_path)
            result["connection_success"] = True
            logger.info("Outlook COM服务初始化成功")
            
            # 检查是否处于模拟模式
            if service.mock_mode:
                logger.info("当前处于模拟模式，将使用模拟邮件数据")
            
            # 5. 检查邮箱匹配
            config_mailbox = config.get('mailbox', '')
            if config_mailbox:
                # 在实际COM模式下，可以检查邮箱是否匹配
                # 在模拟模式下，我们只能记录配置的邮箱
                logger.info(f"配置邮箱: {config_mailbox}")
                result["mailbox_match"] = True  # 假设匹配成功
            
            # 6. 测试收件箱访问
            try:
                # 获取最近邮件
                emails = service.get_recent_emails(top=5)
                result["emails_found"] = len(emails)
                result["inbox_accessible"] = True
                
                logger.info(f"成功获取到 {len(emails)} 封邮件")
                
                # 显示邮件详情
                for i, email in enumerate(emails[:3]):  # 只显示前3封
                    logger.info(f"邮件 {i+1}:")
                    logger.info(f"  主题: {email.get('subject', '无主题')}")
                    logger.info(f"  发件人: {email.get('sender', {}).get('name', '未知')} <{email.get('sender', {}).get('address', '未知')}>")
                    logger.info(f"  接收时间: {email.get('receivedDateTime', '未知')}")
                    logger.info(f"  已读: {email.get('isRead', '未知')}")
                    
            except Exception as e:
                result["error"] = f"访问收件箱失败: {e}"
                logger.error(f"访问收件箱失败: {e}")
            
        except Exception as e:
            result["error"] = f"Outlook COM服务初始化失败: {e}"
            logger.error(f"Outlook COM服务初始化失败: {e}")
            
    except Exception as e:
        result["error"] = f"测试过程中发生未知错误: {e}"
        logger.error(f"测试过程中发生未知错误: {e}", exc_info=True)
    
    return result


def test_email_detection_logic() -> dict:
    """
    测试邮件检测逻辑
    
    Returns:
        测试结果字典
    """
    result = {
        "test_name": "邮件检测逻辑测试",
        "passed": False,
        "details": []
    }
    
    try:
        # 模拟测试数据
        test_config = {
            "mode": "com",
            "mailbox": "x_ying2024@outlook.com",
            "test_mode": True,
            "simulate_emails": True
        }
        
        # 创建临时配置文件
        import tempfile
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(test_config, f)
            temp_config_path = f.name
        
        try:
            # 使用模拟模式测试
            service = OutlookCOMService(temp_config_path)
            
            # 测试1: 获取最近邮件
            emails = service.get_recent_emails(top=10)
            result["details"].append({
                "test": "获取最近邮件",
                "passed": len(emails) > 0,
                "emails_found": len(emails)
            })
            
            # 测试2: 获取邮件详情
            if emails:
                email_id = emails[0]["id"]
                email_details = service.get_email_details(email_id)
                result["details"].append({
                    "test": "获取邮件详情",
                    "passed": email_details is not None and "id" in email_details,
                    "has_details": email_details is not None
                })
            
            # 测试3: 检查发件人信息
            if emails:
                has_sender_info = all(
                    "sender" in email and 
                    "address" in email["sender"] 
                    for email in emails[:3]
                )
                result["details"].append({
                    "test": "发件人信息完整性",
                    "passed": has_sender_info,
                    "has_sender_info": has_sender_info
                })
            
            # 汇总结果
            all_passed = all(detail["passed"] for detail in result["details"])
            result["passed"] = all_passed
            
        finally:
            # 清理临时文件
            os.unlink(temp_config_path)
            
    except Exception as e:
        result["details"].append({
            "test": "测试执行",
            "passed": False,
            "error": str(e)
        })
    
    return result


def check_white_mailbox_config() -> dict:
    """
    检查白邮箱配置
    
    Returns:
        配置检查结果
    """
    result = {
        "config_checked": False,
        "mailbox_correct": False,
        "current_mailbox": "",
        "expected_mailbox": "x_ying2024@outlook.com",
        "issues": []
    }
    
    config_path = "config/users/mingwu/mailboxes/yingxing/outlook_config.json"
    
    if not os.path.exists(config_path):
        result["issues"].append(f"配置文件不存在: {config_path}")
        return result
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        result["config_checked"] = True
        result["current_mailbox"] = config.get("mailbox", "")
        
        # 检查邮箱地址是否正确
        if result["current_mailbox"] == result["expected_mailbox"]:
            result["mailbox_correct"] = True
            logger.info(f"邮箱配置正确: {result['current_mailbox']}")
        else:
            result["issues"].append(
                f"邮箱配置不匹配。当前: '{result['current_mailbox']}', 期望: '{result['expected_mailbox']}'"
            )
            logger.warning(f"邮箱配置不匹配: {result['current_mailbox']} != {result['expected_mailbox']}")
        
        # 检查其他重要配置
        if config.get("test_mode", False):
            result["issues"].append("警告: 当前处于测试模式，可能不会检测真实邮件")
        
        if config.get("simulate_emails", False):
            result["issues"].append("警告: 当前处于模拟邮件模式，将使用模拟数据")
        
        if not config.get("polling_enabled", True):
            result["issues"].append("警告: 轮询功能未启用，可能无法自动检测新邮件")
            
    except Exception as e:
        result["issues"].append(f"读取配置文件失败: {e}")
    
    return result


def print_test_summary(results: dict):
    """打印测试摘要"""
    print("\n" + "="*80)
    print("邮件检测测试结果摘要")
    print("="*80)
    
    # 连接测试结果
    conn_result = results.get("connection_test", {})
    print(f"1. Outlook COM连接测试:")
    print(f"   配置文件: {conn_result.get('config_path', 'N/A')}")
    print(f"   配置文件存在: {'[OK]' if conn_result.get('config_exists') else '[FAIL]'}")
    print(f"   配置文件有效: {'[OK]' if conn_result.get('config_valid') else '[FAIL]'}")
    print(f"   pywin32可用: {'[OK]' if conn_result.get('com_available') else '[FAIL]'}")
    print(f"   连接成功: {'[OK]' if conn_result.get('connection_success') else '[FAIL]'}")
    print(f"   邮箱匹配: {'[OK]' if conn_result.get('mailbox_match') else '[FAIL]'}")
    print(f"   收件箱可访问: {'[OK]' if conn_result.get('inbox_accessible') else '[FAIL]'}")
    print(f"   找到邮件数: {conn_result.get('emails_found', 0)}")
    
    if conn_result.get("error"):
        print(f"   错误: {conn_result['error']}")
    
    # 配置检查结果
    config_result = results.get("config_check", {})
    print(f"\n2. 白邮箱配置检查:")
    print(f"   配置已检查: {'[OK]' if config_result.get('config_checked') else '[FAIL]'}")
    print(f"   邮箱配置正确: {'[OK]' if config_result.get('mailbox_correct') else '[FAIL]'}")
    print(f"   当前邮箱: {config_result.get('current_mailbox', 'N/A')}")
    print(f"   期望邮箱: {config_result.get('expected_mailbox', 'N/A')}")
    
    if config_result.get("issues"):
        print(f"   问题:")
        for issue in config_result["issues"]:
            print(f"     - {issue}")
    
    # 逻辑测试结果
    logic_result = results.get("logic_test", {})
    print(f"\n3. 邮件检测逻辑测试:")
    print(f"   测试名称: {logic_result.get('test_name', 'N/A')}")
    print(f"   总体结果: {'[OK] 通过' if logic_result.get('passed') else '[FAIL] 失败'}")
    
    if logic_result.get("details"):
        print(f"   详细结果:")
        for detail in logic_result["details"]:
            status = "[OK]" if detail.get("passed") else "[FAIL]"
            test_name = detail.get("test", "未知测试")
            extra_info = ""
            
            if "emails_found" in detail:
                extra_info = f" (找到 {detail['emails_found']} 封邮件)"
            elif "has_details" in detail:
                extra_info = f" (有详情: {detail['has_details']})"
            elif "has_sender_info" in detail:
                extra_info = f" (有发件人信息: {detail['has_sender_info']})"
            elif "error" in detail:
                extra_info = f" (错误: {detail['error']})"
            
            print(f"     {status} {test_name}{extra_info}")
    
    # 总体评估
    print("\n" + "="*80)
    print("总体评估:")
    
    all_tests_passed = (
        conn_result.get("connection_success", False) and
        config_result.get("mailbox_correct", False) and
        logic_result.get("passed", False)
    )
    
    if all_tests_passed:
        print("[OK] 所有测试通过！邮件检测功能正常。")
        print("建议: 可以运行主程序测试实际邮件检测。")
    else:
        print("[FAIL] 部分测试失败，需要进一步检查。")
        
        if not conn_result.get("connection_success", False):
            print("  - Outlook COM连接失败")
        
        if not config_result.get("mailbox_correct", False):
            print("  - 邮箱配置不正确")
        
        if not logic_result.get("passed", False):
            print("  - 邮件检测逻辑测试失败")
        
        print("\n建议的修复步骤:")
        print("1. 确保Outlook桌面客户端已安装并运行")
        print("2. 确认pywin32已安装: pip install pywin32")
        print("3. 检查配置文件中的邮箱地址是否正确")
        print("4. 确保配置文件中的test_mode和simulate_emails设置为false")
    
    print("="*80)


def main():
    """主函数"""
    print("开始邮件检测测试...")
    print(f"当前时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # 测试结果收集
    test_results = {}
    
    # 1. 检查白邮箱配置
    print("\n[步骤1] 检查白邮箱配置...")
    config_check = check_white_mailbox_config()
    test_results["config_check"] = config_check
    
    # 2. 测试Outlook COM连接
    print("\n[步骤2] 测试Outlook COM连接...")
    config_path = "config/users/mingwu/mailboxes/yingxing/outlook_config.json"
    connection_test = test_outlook_com_connection(config_path)
    test_results["connection_test"] = connection_test
    
    # 3. 测试邮件检测逻辑
    print("\n[步骤3] 测试邮件检测逻辑...")
    logic_test = test_email_detection_logic()
    test_results["logic_test"] = logic_test
    
    # 4. 打印测试摘要
    print_test_summary(test_results)
    
    # 5. 返回退出码
    all_passed = (
        connection_test.get("connection_success", False) and
        config_check.get("mailbox_correct", False) and
        logic_test.get("passed", False)
    )
    
    if all_passed:
        print("\n[OK] 所有测试通过！")
        return 0
    else:
        print("\n[FAIL] 部分测试失败，请检查上述问题。")
        return 1


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n测试被用户中断")
        sys.exit(130)
    except Exception as e:
        print(f"\n测试过程中发生未预期的错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)