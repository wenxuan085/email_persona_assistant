#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Outlook COM服务封装
使用pywin32与Outlook桌面客户端交互，实现邮件收发、回复等功能
替代Graph API，无需Client ID/Secret
"""

import logging
import json
import os
import sys
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

# 尝试导入pywin32，如果不可用则抛出错误
try:
    import win32com.client
    import pythoncom
    WIN32_AVAILABLE = True
except ImportError:
    WIN32_AVAILABLE = False

logger = logging.getLogger(__name__)


class OutlookCOMService:
    def __init__(self, config_path: str):
        """
        初始化Outlook COM服务

        Args:
            config_path: outlook_config.json 文件路径
        """
        self.config_path = config_path
        self.config = self._load_config()
        self.outlook_app = None
        self.namespace = None
        self.inbox = None
        
        # 检查是否启用模拟模式
        self.test_mode = self.config.get('test_mode', False)
        self.simulate_emails = self.config.get('simulate_emails', False)
        self.mock_mode = self.test_mode or self.simulate_emails
        
        if self.mock_mode:
            logger.info("Outlook COM服务初始化完成（模式: 模拟模式）")
            # 在模拟模式下，不需要初始化COM连接
            return
        
        if not WIN32_AVAILABLE:
            raise ImportError("pywin32未安装，无法使用Outlook COM服务。请安装：pip install pywin32")
        
        self._init_outlook_com()
        logger.info("Outlook COM服务初始化完成（模式: COM）")

    def _load_config(self) -> Dict[str, Any]:
        """加载配置"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            # 设置默认值
            config.setdefault('mode', 'com')
            config.setdefault('profile', '默认')
            config.setdefault('mailbox', '')
            config.setdefault('polling_enabled', True)
            config.setdefault('max_retries', 3)
            return config
        except FileNotFoundError:
            logger.error(f"Outlook配置文件不存在: {self.config_path}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Outlook配置文件JSON格式错误: {e}")
            raise

    def _init_outlook_com(self):
        """初始化Outlook COM连接"""
        try:
            # 初始化COM（单线程单元）
            pythoncom.CoInitialize()
            
            # 创建Outlook应用程序对象
            self.outlook_app = win32com.client.Dispatch("Outlook.Application")
            self.namespace = self.outlook_app.GetNamespace("MAPI")
            
            # 根据配置选择邮箱
            mailbox = self.config.get('mailbox')
            profile = self.config.get('profile')
            
            # 如果指定了邮箱地址，尝试查找对应的邮箱
            if mailbox:
                found = False
                for store in self.namespace.Stores:
                    if store.ExchangeStoreType == 3:  # 主要邮箱
                        store_mailbox = store.DisplayName
                        logger.debug(f"检查邮箱: {store_mailbox}")
                        if mailbox.lower() in store_mailbox.lower():
                            self.inbox = store.GetDefaultFolder(6)  # olFolderInbox
                            found = True
                            break
                if not found:
                    logger.warning(f"未找到邮箱 {mailbox}，使用默认收件箱")
                    self.inbox = self.namespace.GetDefaultFolder(6)  # olFolderInbox
            else:
                # 使用默认收件箱
                self.inbox = self.namespace.GetDefaultFolder(6)  # olFolderInbox
            
            logger.info(f"Outlook COM连接成功，收件箱: {self.inbox.Name}")
            
        except Exception as e:
            logger.error(f"Outlook COM初始化失败: {e}")
            raise

    def _generate_mock_emails(self, count: int = 5) -> List[Dict[str, Any]]:
        """
        生成模拟邮件数据
        
        Args:
            count: 生成邮件数量
            
        Returns:
            模拟邮件列表
        """
        import random
        from datetime import datetime, timedelta
        
        mock_senders = [
            {"name": "张三", "address": "zhangsan@example.com"},
            {"name": "李四", "address": "lisi@company.com"},
            {"name": "王五", "address": "wangwu@gmail.com"},
            {"name": "赵六", "address": "zhaoliu@outlook.com"},
            {"name": "测试用户", "address": "test@test.com"}
        ]
        
        mock_subjects = [
            "项目进度更新",
            "会议邀请：下周团队会议",
            "重要通知：系统维护",
            "欢迎使用我们的服务",
            "关于产品反馈的回复",
            "季度报告已发布",
            "密码重置请求",
            "新功能上线通知",
            "合作机会探讨",
            "感谢您的订阅"
        ]
        
        mock_bodies = [
            "尊敬的客户，您的项目进展顺利，预计下周可以完成第一阶段。",
            "请查收附件中的会议议程，如有任何问题请随时联系。",
            "系统将于本周末进行维护，预计停机时间为2小时。",
            "感谢您选择我们的产品，我们将竭诚为您提供优质服务。",
            "我们已经收到您的反馈，并将尽快改进相关功能。",
            "本季度财务报告已上传至共享文件夹，请查阅。",
            "点击以下链接重置您的密码：https://example.com/reset",
            "我们很高兴地宣布，新版本已经上线，包含多项改进。",
            "我们对贵公司的业务很感兴趣，希望能有机会合作。",
            "您的订阅已成功激活，感谢您的支持！"
        ]
        
        emails = []
        for i in range(count):
            # 生成随机时间（最近7天内）
            days_ago = random.randint(0, 7)
            hours_ago = random.randint(0, 23)
            minutes_ago = random.randint(0, 59)
            received_time = datetime.now() - timedelta(days=days_ago, hours=hours_ago, minutes=minutes_ago)
            
            sender = random.choice(mock_senders)
            subject = random.choice(mock_subjects)
            body = random.choice(mock_bodies)
            
            # 生成收件人列表（1-3个收件人）
            to_count = random.randint(1, 3)
            to_recipients = []
            for j in range(to_count):
                recipient_sender = random.choice(mock_senders)
                to_recipients.append({
                    "name": recipient_sender["name"],
                    "address": recipient_sender["address"]
                })
            
            email_data = {
                "id": f"mock_email_{i}_{random.randint(1000, 9999)}",
                "subject": subject,
                "body": body,
                "sender": sender,
                "receivedDateTime": received_time.isoformat(),
                "toRecipients": to_recipients,
                "isRead": random.choice([True, False])
            }
            
            emails.append(email_data)
        
        # 按接收时间降序排序
        emails.sort(key=lambda x: x["receivedDateTime"], reverse=True)
        
        logger.info(f"生成 {len(emails)} 封模拟邮件")
        return emails

    def get_recent_emails(self, top: int = 10, skip: int = 0) -> List[Dict[str, Any]]:
        """
        获取最近邮件

        Args:
            top: 返回数量
            skip: 跳过数量

        Returns:
            邮件列表，每封邮件包含以下字段：
            - id: EntryID（唯一标识）
            - subject: 主题
            - body: 正文内容
            - sender: 发件人信息（字典，包含name和address）
            - receivedDateTime: 接收时间（ISO格式字符串）
            - toRecipients: 收件人列表（列表）
        """
        # 模拟模式：返回模拟邮件数据
        if self.mock_mode:
            mock_emails = self._generate_mock_emails(count=top + skip)
            # 应用skip逻辑
            if skip < len(mock_emails):
                return mock_emails[skip:skip+top]
            return []
        
        if not self.inbox:
            logger.error("收件箱未初始化")
            return []
        
        try:
            items = self.inbox.Items
            # 按接收时间降序排序
            items.Sort("[ReceivedTime]", True)  # True表示降序
            
            emails = []
            count = 0
            skipped = 0
            
            for i in range(1, items.Count + 1):
                if skipped < skip:
                    skipped += 1
                    continue
                
                if count >= top:
                    break
                
                try:
                    mail = items.Item(i)
                    # 跳过非邮件对象（如会议邀请）
                    if mail.Class != 43:  # olMail
                        continue
                    
                    # 提取发件人信息（修复版）
                    sender = mail.Sender
                    sender_name = sender.Name if sender else ""
                    sender_address = ""
                    
                    # 调试日志：记录发件人对象信息
                    logger.debug(f"邮件发件人对象: {sender}, 类型: {type(sender) if sender else 'None'}")
                    
                    if sender:
                        # 方法1: 尝试通过SenderEmailAddress属性获取
                        if hasattr(mail, 'SenderEmailAddress') and mail.SenderEmailAddress:
                            sender_address = mail.SenderEmailAddress
                            logger.debug(f"通过SenderEmailAddress获取发件人地址: {sender_address}")
                        
                        # 方法2: 如果方法1失败，尝试通过AddressEntry获取
                        if not sender_address and hasattr(sender, 'AddressEntry') and sender.AddressEntry:
                            try:
                                if hasattr(sender.AddressEntry, 'Type') and sender.AddressEntry.Type == "EX":
                                    exchange_user = sender.AddressEntry.GetExchangeUser()
                                    if exchange_user and hasattr(exchange_user, 'PrimarySmtpAddress'):
                                        sender_address = exchange_user.PrimarySmtpAddress
                                        logger.debug(f"通过ExchangeUser获取发件人地址: {sender_address}")
                                    else:
                                        sender_address = sender.AddressEntry.Address if hasattr(sender.AddressEntry, 'Address') else ""
                                        logger.debug(f"通过AddressEntry.Address获取发件人地址: {sender_address}")
                                else:
                                    sender_address = sender.AddressEntry.Address if hasattr(sender.AddressEntry, 'Address') else ""
                                    logger.debug(f"通过AddressEntry.Address获取发件人地址: {sender_address}")
                            except Exception as e:
                                logger.debug(f"获取发件人地址失败: {e}")
                                sender_address = sender.AddressEntry.Address if hasattr(sender.AddressEntry, 'Address') and sender.AddressEntry.Address else ""
                        
                        # 方法3: 如果以上方法都失败，尝试从发件人名称中提取邮箱
                        if not sender_address and sender_name:
                            # 尝试从名称中提取邮箱格式（如 "张三 <zhangsan@example.com>"）
                            import re
                            email_match = re.search(r'<([^>]+)>', sender_name)
                            if email_match:
                                sender_address = email_match.group(1)
                                logger.debug(f"从发件人名称中提取邮箱: {sender_address}")
                    
                    # 如果仍然没有地址，记录警告
                    if not sender_address:
                        logger.warning(f"无法提取发件人地址，发件人名称: '{sender_name}', 邮件ID: {mail.EntryID}")
                        # 尝试最后的手段：使用发件人名称作为地址（如果包含@符号）
                        if '@' in sender_name:
                            sender_address = sender_name
                            logger.debug(f"使用发件人名称作为地址: {sender_address}")
                    
                    # 提取收件人信息
                    to_recipients = []
                    try:
                        for recipient in mail.Recipients:
                            to_recipients.append({
                                "name": recipient.Name,
                                "address": recipient.Address
                            })
                    except:
                        pass
                    
                    # 构建邮件字典
                    email_data = {
                        "id": mail.EntryID,
                        "subject": mail.Subject,
                        "body": mail.Body,
                        "sender": {
                            "name": sender_name,
                            "address": sender_address
                        },
                        "receivedDateTime": mail.ReceivedTime.isoformat() if hasattr(mail.ReceivedTime, 'isoformat') else str(mail.ReceivedTime),
                        "toRecipients": to_recipients,
                        "isRead": mail.UnRead == False
                    }
                    
                    emails.append(email_data)
                    count += 1
                    
                except Exception as e:
                    logger.warning(f"处理邮件时出错: {e}", exc_info=True)
                    continue
            
            logger.info(f"获取到 {len(emails)} 封邮件")
            return emails
            
        except Exception as e:
            logger.error(f"获取邮件失败: {e}")
            return []

    def send_email(self, recipient_email: str, subject: str, body: str,
                   is_html: bool = False) -> bool:
        """
        发送邮件

        Args:
            recipient_email: 收件人邮箱
            subject: 邮件主题
            body: 邮件正文
            is_html: 是否为HTML格式

        Returns:
            是否发送成功
        """
        # 模拟模式：记录发送操作但不实际发送
        if self.mock_mode:
            logger.info(f"[模拟模式] 邮件发送成功: {recipient_email}, 主题: {subject[:50]}...")
            logger.debug(f"[模拟模式] 邮件内容: {body[:100]}...")
            return True
        
        if not self.outlook_app:
            logger.error("Outlook应用程序未初始化")
            return False
        
        try:
            # 创建新邮件
            mail = self.outlook_app.CreateItem(0)  # olMailItem
            
            # 设置收件人
            mail.Recipients.Add(recipient_email)
            # 解析收件人
            mail.Recipients.ResolveAll()
            
            # 设置主题和正文
            mail.Subject = subject
            if is_html:
                mail.HTMLBody = body
            else:
                mail.Body = body
            
            # 发送邮件
            mail.Send()
            
            logger.info(f"邮件发送成功: {recipient_email}, 主题: {subject[:50]}...")
            return True
            
        except Exception as e:
            logger.error(f"邮件发送失败: {e}")
            return False

    def reply_to_email(self, original_email_id: str, reply_content: str,
                       is_html: bool = False) -> bool:
        """
        回复邮件

        Args:
            original_email_id: 原邮件EntryID
            reply_content: 回复内容
            is_html: 是否为HTML格式

        Returns:
            是否回复成功
        """
        # 模拟模式：记录回复操作但不实际发送
        if self.mock_mode:
            logger.info(f"[模拟模式] 邮件回复成功: {original_email_id}")
            logger.debug(f"[模拟模式] 回复内容: {reply_content[:100]}...")
            return True
        
        if not self.inbox:
            logger.error("收件箱未初始化")
            return False
        
        try:
            # 根据EntryID获取原邮件
            original_mail = self.namespace.GetItemFromID(original_email_id)
            if not original_mail:
                logger.error(f"未找到邮件: {original_email_id}")
                return False
            
            # 创建回复
            reply = original_mail.Reply()
            
            # 设置回复内容
            if is_html:
                reply.HTMLBody = reply_content
            else:
                reply.Body = reply_content
            
            # 发送回复
            reply.Send()
            
            logger.info(f"邮件回复成功: {original_email_id}")
            return True
            
        except Exception as e:
            logger.error(f"邮件回复失败: {e}")
            return False

    def create_subscription(self, notification_url: str,
                           expiry_hours: int = 24) -> Optional[str]:
        """
        创建邮件变更订阅（COM模式不支持，返回None）

        Args:
            notification_url: 通知URL（忽略）
            expiry_hours: 订阅过期时间（忽略）

        Returns:
            None
        """
        # 模拟模式：记录操作但不实际创建订阅
        if self.mock_mode:
            logger.info(f"[模拟模式] 订阅创建成功（模拟）: {notification_url}")
            return f"mock_subscription_{int(time.time())}"
        
        logger.info("COM模式不支持订阅功能，将使用轮询方式检查邮件")
        return None

    def renew_subscription(self, subscription_id: str,
                          expiry_hours: int = 24) -> bool:
        """
        续订订阅（COM模式不支持，返回False）

        Args:
            subscription_id: 订阅ID（忽略）
            expiry_hours: 新的过期时间（忽略）

        Returns:
            False
        """
        # 模拟模式：记录操作并返回成功
        if self.mock_mode:
            logger.info(f"[模拟模式] 订阅续订成功（模拟）: {subscription_id}")
            return True
        
        logger.debug("COM模式不支持订阅功能")
        return False

    def get_email_details(self, email_id: str) -> Dict[str, Any]:
        """
        获取邮件详情

        Args:
            email_id: 邮件EntryID

        Returns:
            邮件详情字典
        """
        # 模拟模式：返回模拟邮件详情
        if self.mock_mode:
            # 尝试从模拟邮件缓存中查找
            mock_emails = self._generate_mock_emails(count=10)
            for email in mock_emails:
                if email["id"] == email_id:
                    return email
            
            # 如果没找到，创建一个新的模拟邮件
            import random
            from datetime import datetime, timedelta
            
            mock_senders = [
                {"name": "张三", "address": "zhangsan@example.com"},
                {"name": "李四", "address": "lisi@company.com"}
            ]
            
            return {
                "id": email_id,
                "subject": "模拟邮件详情",
                "body": "这是模拟邮件的详细内容，用于测试目的。",
                "sender": random.choice(mock_senders),
                "receivedDateTime": (datetime.now() - timedelta(days=1)).isoformat(),
                "toRecipients": [{"name": "测试收件人", "address": "recipient@example.com"}],
                "conversationId": f"mock_conversation_{random.randint(1000, 9999)}",
                "isRead": True
            }
        
        if not self.inbox:
            logger.error("收件箱未初始化")
            return {}
        
        try:
            mail = self.namespace.GetItemFromID(email_id)
            if not mail:
                return {}
            
            sender = mail.Sender
            sender_name = sender.Name if sender else ""
            sender_address = ""
            
            # 调试日志：记录发件人对象信息
            logger.debug(f"邮件详情发件人对象: {sender}, 类型: {type(sender) if sender else 'None'}")
            
            if sender:
                # 方法1: 尝试通过SenderEmailAddress属性获取
                if hasattr(mail, 'SenderEmailAddress') and mail.SenderEmailAddress:
                    sender_address = mail.SenderEmailAddress
                    logger.debug(f"通过SenderEmailAddress获取发件人地址: {sender_address}")
                
                # 方法2: 如果方法1失败，尝试通过AddressEntry获取
                if not sender_address and hasattr(sender, 'AddressEntry') and sender.AddressEntry:
                    try:
                        if hasattr(sender.AddressEntry, 'Type') and sender.AddressEntry.Type == "EX":
                            exchange_user = sender.AddressEntry.GetExchangeUser()
                            if exchange_user and hasattr(exchange_user, 'PrimarySmtpAddress'):
                                sender_address = exchange_user.PrimarySmtpAddress
                                logger.debug(f"通过ExchangeUser获取发件人地址: {sender_address}")
                            else:
                                sender_address = sender.AddressEntry.Address if hasattr(sender.AddressEntry, 'Address') else ""
                                logger.debug(f"通过AddressEntry.Address获取发件人地址: {sender_address}")
                        else:
                            sender_address = sender.AddressEntry.Address if hasattr(sender.AddressEntry, 'Address') else ""
                            logger.debug(f"通过AddressEntry.Address获取发件人地址: {sender_address}")
                    except Exception as e:
                        logger.debug(f"获取邮件详情发件人地址失败: {e}")
                        sender_address = sender.AddressEntry.Address if hasattr(sender.AddressEntry, 'Address') and sender.AddressEntry.Address else ""
                
                # 方法3: 如果以上方法都失败，尝试从发件人名称中提取邮箱
                if not sender_address and sender_name:
                    # 尝试从名称中提取邮箱格式（如 "张三 <zhangsan@example.com>"）
                    import re
                    email_match = re.search(r'<([^>]+)>', sender_name)
                    if email_match:
                        sender_address = email_match.group(1)
                        logger.debug(f"从发件人名称中提取邮箱: {sender_address}")
            
            # 如果仍然没有地址，记录警告
            if not sender_address:
                logger.warning(f"无法提取发件人地址，发件人名称: '{sender_name}', 邮件ID: {mail.EntryID}")
                # 尝试最后的手段：使用发件人名称作为地址（如果包含@符号）
                if '@' in sender_name:
                    sender_address = sender_name
                    logger.debug(f"使用发件人名称作为地址: {sender_address}")
            
            to_recipients = []
            try:
                for recipient in mail.Recipients:
                    to_recipients.append({
                        "name": recipient.Name,
                        "address": recipient.Address
                    })
            except:
                pass
            
            return {
                "id": mail.EntryID,
                "subject": mail.Subject,
                "body": mail.Body,
                "sender": {
                    "name": sender_name,
                    "address": sender_address
                },
                "receivedDateTime": mail.ReceivedTime.isoformat() if hasattr(mail.ReceivedTime, 'isoformat') else str(mail.ReceivedTime),
                "toRecipients": to_recipients,
                "conversationId": mail.ConversationID if hasattr(mail, 'ConversationID') else "",
                "isRead": mail.UnRead == False
            }
            
        except Exception as e:
            logger.error(f"获取邮件详情失败: {e}")
            return {}

    def mark_as_read(self, email_id: str) -> bool:
        """
        标记邮件为已读

        Args:
            email_id: 邮件EntryID

        Returns:
            是否成功
        """
        # 模拟模式：记录操作但不实际执行
        if self.mock_mode:
            logger.info(f"[模拟模式] 邮件标记为已读: {email_id}")
            return True
        
        try:
            mail = self.namespace.GetItemFromID(email_id)
            if mail:
                mail.UnRead = False
                mail.Save()
                logger.debug(f"邮件标记为已读: {email_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"标记已读失败: {e}")
            return False

    def get_access_token(self) -> str:
        """
        获取访问令牌（COM模式不需要令牌，返回空字符串）

        Returns:
            空字符串
        """
        return ""

    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """
        发送HTTP请求（COM模式不需要，仅为接口兼容性而存在）

        Args:
            method: HTTP方法（忽略）
            endpoint: API端点（忽略）
            **kwargs: 请求参数（忽略）

        Returns:
            空字典
        """
        logger.warning("COM模式不支持HTTP请求，此方法仅为接口兼容性而存在")
        return {}


if __name__ == "__main__":
    # 测试代码
    print("OutlookCOMService 模块测试")
    # 简单测试导入
    if WIN32_AVAILABLE:
        print("pywin32 已安装")
    else:
        print("pywin32 未安装")
    print("模块加载成功")