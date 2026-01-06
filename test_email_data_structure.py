#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
邮件数据结构测试脚本
验证Outlook COM服务返回的邮件数据结构，并测试delayed_reply_integrator是否能正确处理
"""

import sys
import os
import json
from datetime import datetime, timedelta

# 添加src目录到Python路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from src.core.delayed_reply_integrator import DelayedReplyIntegrator
from src.services.outlook_com_service import OutlookCOMService

def test_outlook_com_email_structure():
    """测试Outlook COM服务返回的邮件数据结构"""
    print("=" * 60)
    print("测试1: Outlook COM服务邮件数据结构")
    print("=" * 60)
    
    # 创建模拟的Outlook COM服务配置
    config_path = "config/outlook_config.json"
    
    # 检查配置文件是否存在
    if not os.path.exists(config_path):
        print(f"警告: 配置文件不存在 {config_path}")
        print("将使用模拟模式进行测试")
        # 创建临时配置文件用于测试
        test_config = {
            "test_mode": True,
            "simulate_emails": True,
            "mode": "com",
            "profile": "默认",
            "mailbox": "",
            "polling_enabled": True,
            "max_retries": 3
        }
        os.makedirs("config", exist_ok=True)
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump(test_config, f, indent=2)
        print(f"已创建测试配置文件: {config_path}")
    
    try:
        # 创建Outlook COM服务实例（模拟模式）
        outlook_service = OutlookCOMService(config_path)
        print("[OK] Outlook COM服务初始化成功")
        
        # 获取模拟邮件数据
        emails = outlook_service.get_recent_emails(top=3)
        print(f"[OK] 获取到 {len(emails)} 封模拟邮件")
        
        if emails:
            # 检查第一封邮件的结构
            first_email = emails[0]
            print("\n邮件数据结构分析:")
            print(f"  1. 字段 'id': {first_email.get('id', '缺失')}")
            print(f"  2. 字段 'subject': {first_email.get('subject', '缺失')}")
            print(f"  3. 字段 'body': {'存在' if 'body' in first_email else '缺失'}")
            
            # 检查sender字段
            sender = first_email.get('sender')
            if sender:
                print(f"  4. 字段 'sender': 字典类型")
                print(f"     - sender['name']: {sender.get('name', '缺失')}")
                print(f"     - sender['address']: {sender.get('address', '缺失')}")
            else:
                print(f"  4. 字段 'sender': 缺失")
            
            print(f"  5. 字段 'receivedDateTime': {first_email.get('receivedDateTime', '缺失')}")
            print(f"  6. 字段 'toRecipients': {'存在' if 'toRecipients' in first_email else '缺失'}")
            print(f"  7. 字段 'isRead': {first_email.get('isRead', '缺失')}")
            
            # 验证数据结构是否符合预期
            required_fields = ['id', 'subject', 'body', 'sender', 'receivedDateTime']
            missing_fields = [field for field in required_fields if field not in first_email]
            
            if missing_fields:
                print(f"\n✗ 邮件缺少必要字段: {missing_fields}")
                return False
            else:
                print("\n[OK] 邮件数据结构完整，符合Outlook COM服务格式")
                return True
        else:
            print("[FAIL] 未获取到邮件数据")
            return False
            
    except Exception as e:
        print(f"[FAIL] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_delayed_reply_integrator_validation():
    """测试delayed_reply_integrator的邮件数据验证"""
    print("\n" + "=" * 60)
    print("测试2: delayed_reply_integrator邮件数据验证")
    print("=" * 60)
    
    try:
        # 创建delayed_reply_integrator实例（使用测试数据库）
        test_db_path = "test_email_data.db"
        integrator = DelayedReplyIntegrator(test_db_path)
        print("[OK] delayed_reply_integrator初始化成功")
        
        # 测试用例1: Outlook COM格式的邮件数据
        outlook_com_email = {
            "id": "test_email_123",
            "subject": "测试邮件主题",
            "body": "这是一封测试邮件内容，用于验证数据结构。",
            "sender": {
                "name": "张三",
                "address": "zhangsan@example.com"
            },
            "receivedDateTime": datetime.now().isoformat(),
            "toRecipients": [
                {"name": "李四", "address": "lisi@example.com"}
            ],
            "isRead": False
        }
        
        print("\n测试用例1: Outlook COM格式邮件")
        print(f"  原始数据字段: id={outlook_com_email.get('id')}, sender={outlook_com_email.get('sender')}")
        
        # 调用验证方法
        is_valid, validation_msg = integrator._validate_email_data(outlook_com_email)
        print(f"  验证结果: {is_valid} - {validation_msg}")
        
        # 检查验证后是否添加了email_id和sender_email字段
        print(f"  验证后email_id字段: {outlook_com_email.get('email_id', '未添加')}")
        print(f"  验证后sender_email字段: {outlook_com_email.get('sender_email', '未添加')}")
        
        if is_valid and 'email_id' in outlook_com_email and 'sender_email' in outlook_com_email:
            print("[OK] Outlook COM格式邮件验证通过，字段转换成功")
            test1_passed = True
        else:
            print("[FAIL] Outlook COM格式邮件验证失败")
            test1_passed = False
        
        # 测试用例2: 标准格式的邮件数据
        standard_email = {
            "email_id": "standard_email_456",
            "sender_email": "wangwu@company.com",
            "sender_name": "王五",
            "subject": "标准格式测试邮件",
            "body": "这是标准格式的测试邮件内容。",
            "received_time": datetime.now().isoformat()
        }
        
        print("\n测试用例2: 标准格式邮件")
        print(f"  原始数据字段: email_id={standard_email.get('email_id')}, sender_email={standard_email.get('sender_email')}")
        
        is_valid, validation_msg = integrator._validate_email_data(standard_email)
        print(f"  验证结果: {is_valid} - {validation_msg}")
        
        if is_valid:
            print("[OK] 标准格式邮件验证通过")
            test2_passed = True
        else:
            print("[FAIL] 标准格式邮件验证失败")
            test2_passed = False
        
        # 测试用例3: 不完整的邮件数据
        incomplete_email = {
            "subject": "不完整邮件",
            "body": "缺少必要字段"
        }
        
        print("\n测试用例3: 不完整邮件数据")
        is_valid, validation_msg = integrator._validate_email_data(incomplete_email)
        print(f"  验证结果: {is_valid} - {validation_msg}")
        
        if not is_valid and "缺少必要字段" in validation_msg:
            print("[OK] 不完整邮件数据正确识别并拒绝")
            test3_passed = True
        else:
            print("[FAIL] 不完整邮件数据验证逻辑有问题")
            test3_passed = False
        
        # 清理测试数据库
        if os.path.exists(test_db_path):
            os.remove(test_db_path)
            print(f"\n已清理测试数据库: {test_db_path}")
        
        return test1_passed and test2_passed and test3_passed
        
    except Exception as e:
        print(f"[FAIL] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_full_email_processing():
    """测试完整的邮件处理流程"""
    print("\n" + "=" * 60)
    print("测试3: 完整邮件处理流程")
    print("=" * 60)
    
    try:
        # 创建delayed_reply_integrator实例
        test_db_path = "test_processing.db"
        integrator = DelayedReplyIntegrator(test_db_path)
        
        # 启动系统
        integrator.start()
        print("[OK] 系统启动成功")
        
        # 创建测试邮件数据（Outlook COM格式）
        test_email = {
            "id": "process_test_789",
            "subject": "完整流程测试邮件",
            "body": "这是一封用于测试完整处理流程的邮件。内容足够长以满足验证要求。",
            "sender": {
                "name": "测试用户",
                "address": "testuser@example.com"
            },
            "receivedDateTime": datetime.now().isoformat(),
            "toRecipients": [
                {"name": "收件人", "address": "recipient@example.com"}
            ],
            "isRead": False
        }
        
        print(f"\n处理邮件: {test_email['subject']}")
        print(f"  发件人: {test_email['sender']['name']} <{test_email['sender']['address']}>")
        
        # 处理邮件
        result = integrator.process_email(test_email)
        
        print(f"\n处理结果:")
        print(f"  成功: {result.get('success', False)}")
        print(f"  策略: {result.get('strategy', {}).get('strategy', '未知')}")
        
        if result.get('success'):
            print("[OK] 邮件处理成功")
            
            # 获取系统统计
            stats = integrator.get_system_stats()
            print(f"\n系统统计:")
            print(f"  已处理邮件总数: {stats.get('metrics', {}).get('total_emails_processed', 0)}")
            print(f"  立即回复数: {stats.get('metrics', {}).get('immediate_replies', 0)}")
            print(f"  计划回复数: {stats.get('metrics', {}).get('scheduled_replies', 0)}")
            
            test_passed = True
        else:
            print(f"[FAIL] 邮件处理失败: {result.get('error', '未知错误')}")
            test_passed = False
        
        # 停止系统
        integrator.stop()
        print("\n[OK] 系统已停止")
        
        # 清理测试数据库
        if os.path.exists(test_db_path):
            os.remove(test_db_path)
            print(f"已清理测试数据库: {test_db_path}")
        
        return test_passed
        
    except Exception as e:
        print(f"[FAIL] 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """主测试函数"""
    print("邮件数据结构验证测试")
    print("=" * 60)
    
    # 运行所有测试
    test_results = []
    
    # 测试1: Outlook COM邮件数据结构
    test1_result = test_outlook_com_email_structure()
    test_results.append(("Outlook COM邮件数据结构", test1_result))
    
    # 测试2: delayed_reply_integrator验证
    test2_result = test_delayed_reply_integrator_validation()
    test_results.append(("delayed_reply_integrator验证", test2_result))
    
    # 测试3: 完整邮件处理流程
    test3_result = test_full_email_processing()
    test_results.append(("完整邮件处理流程", test3_result))
    
    # 输出测试总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    
    all_passed = True
    for test_name, result in test_results:
        status = "[OK] 通过" if result else "[FAIL] 失败"
        print(f"{test_name}: {status}")
        if not result:
            all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("所有测试通过！邮件数据结构修复验证成功。")
        print("系统能够正确处理Outlook COM服务返回的邮件数据。")
        return 0
    else:
        print("部分测试失败，需要进一步检查。")
        return 1

if __name__ == "__main__":
    sys.exit(main())