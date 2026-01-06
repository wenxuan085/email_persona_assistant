#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Outlook服务封装（工厂类）
根据配置模式选择Graph API或COM接口实现
"""

import logging
import json
import os
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class OutlookService:
    def __init__(self, config_path: str):
        """
        初始化Outlook服务（工厂）

        Args:
            config_path: outlook_config.json 文件路径
        """
        self.config_path = config_path
        self.config = self._load_config()
        self.mode = self.config.get("mode", "graph").lower()
        
        # 添加模拟模式标志
        self.is_simulation_mode = False
        
        # 根据模式选择实现
        if self.mode == "com":
            try:
                from .outlook_com_service import OutlookCOMService
                self._impl = OutlookCOMService(config_path)
                logger.info("Outlook服务模式: COM (桌面客户端)")
                
                # 检查是否在模拟模式下
                if hasattr(self._impl, 'mock_mode') and self._impl.mock_mode:
                    self.is_simulation_mode = True
                    logger.info("Outlook服务处于模拟模式")
            except Exception as e:
                logger.error(f"Outlook COM初始化失败: {e}")
                logger.info("进入模拟模式，仅提供配置界面")
                self.is_simulation_mode = True
                self._impl = None
        else:
            try:
                # 默认使用Graph API
                self._impl = OutlookGraphService(config_path)
                logger.info("Outlook服务模式: Graph API")
            except Exception as e:
                logger.error(f"Outlook Graph初始化失败: {e}")
                logger.info("进入模拟模式，仅提供配置界面")
                self.is_simulation_mode = True
                self._impl = None
    
    def _load_config(self) -> Dict[str, Any]:
        """加载配置"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            # 设置默认模式
            config.setdefault("mode", "graph")
            return config
        except FileNotFoundError:
            logger.error(f"Outlook配置文件不存在: {self.config_path}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Outlook配置文件JSON格式错误: {e}")
            raise
    
    # 委托所有公共方法到内部实现，支持模拟模式
    def get_recent_emails(self, top: int = 10, skip: int = 0) -> List[Dict[str, Any]]:
        if self.is_simulation_mode or not self._impl:
            logger.info(f"[模拟模式] 获取最近邮件: top={top}, skip={skip}")
            return []
        return self._impl.get_recent_emails(top, skip)
    
    def send_email(self, recipient_email: str, subject: str, body: str,
                   is_html: bool = False) -> bool:
        if self.is_simulation_mode or not self._impl:
            logger.info(f"[模拟模式] 跳过邮件发送: {recipient_email}, 主题: {subject[:50]}...")
            # 模拟成功发送
            return True
        return self._impl.send_email(recipient_email, subject, body, is_html)
    
    def reply_to_email(self, original_email_id: str, reply_content: str,
                       is_html: bool = False) -> bool:
        if self.is_simulation_mode or not self._impl:
            logger.info(f"[模拟模式] 跳过邮件回复: {original_email_id}")
            return True
        return self._impl.reply_to_email(original_email_id, reply_content, is_html)
    
    def create_subscription(self, notification_url: str,
                           expiry_hours: int = 24) -> Optional[str]:
        if self.is_simulation_mode or not self._impl:
            logger.info(f"[模拟模式] 跳过订阅创建: {notification_url}")
            return f"mock_subscription_{int(time.time())}"
        return self._impl.create_subscription(notification_url, expiry_hours)
    
    def renew_subscription(self, subscription_id: str,
                          expiry_hours: int = 24) -> bool:
        if self.is_simulation_mode or not self._impl:
            logger.info(f"[模拟模式] 跳过订阅续订: {subscription_id}")
            return True
        return self._impl.renew_subscription(subscription_id, expiry_hours)
    
    def get_email_details(self, email_id: str) -> Dict[str, Any]:
        if self.is_simulation_mode or not self._impl:
            logger.info(f"[模拟模式] 获取邮件详情: {email_id}")
            return {}
        return self._impl.get_email_details(email_id)
    
    def mark_as_read(self, email_id: str) -> bool:
        if self.is_simulation_mode or not self._impl:
            logger.info(f"[模拟模式] 跳过标记已读: {email_id}")
            return True
        return self._impl.mark_as_read(email_id)
    
    def get_access_token(self) -> str:
        if self.is_simulation_mode or not self._impl:
            return ""
        return self._impl.get_access_token()
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        if self.is_simulation_mode or not self._impl:
            logger.info(f"[模拟模式] 跳过HTTP请求: {method} {endpoint}")
            return {}
        return self._impl._make_request(method, endpoint, **kwargs)


class OutlookGraphService:
    """
    Graph API 实现（原有逻辑）
    """
    
    def __init__(self, config_path: str):
        self.config_path = config_path
        self.config = self._load_config()
        self.access_token = None
        self.token_expiry = None
        self.app = None
        
        self._init_msal_app()
        logger.info("Outlook Graph服务初始化完成")

    def _load_config(self) -> Dict[str, Any]:
        """加载配置"""
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"Outlook配置文件不存在: {self.config_path}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"Outlook配置文件JSON格式错误: {e}")
            raise

    def _init_msal_app(self):
        """初始化MSAL应用"""
        import requests
        from msal import ConfidentialClientApplication
        
        self.app = ConfidentialClientApplication(
            client_id=self.config["client_id"],
            client_credential=self.config["client_secret"],
            authority=self.config["authority"] + self.config["tenant_id"]
        )

    def get_access_token(self) -> str:
        """
        获取访问令牌
        
        Returns:
            访问令牌字符串
        """
        # 检查令牌是否有效
        if self.access_token and self.token_expiry:
            if datetime.now() < self.token_expiry - timedelta(minutes=5):
                return self.access_token
        
        # 获取新令牌
        result = self.app.acquire_token_silent(
            scopes=self.config["scopes"],
            account=None
        )
        
        if not result:
            # 需要交互式登录（首次运行）
            logger.warning("需要交互式登录，请运行OAuth认证脚本")
            raise Exception("需要OAuth认证，请运行scripts/setup_oauth.bat")
        
        self.access_token = result["access_token"]
        expires_in = result.get("expires_in", 3600)
        self.token_expiry = datetime.now() + timedelta(seconds=expires_in)
        
        logger.debug("访问令牌已刷新")
        return self.access_token

    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        """
        发送HTTP请求到Graph API
        
        Args:
            method: HTTP方法
            endpoint: API端点（相对路径）
            **kwargs: 请求参数
            
        Returns:
            响应JSON
        """
        import requests
        
        token = self.get_access_token()
        url = self.config["api_endpoint"] + endpoint
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }
        
        # 添加重试逻辑
        max_retries = self.config.get("max_retries", 3)
        for attempt in range(max_retries):
            try:
                response = requests.request(
                    method=method,
                    url=url,
                    headers=headers,
                    **kwargs
                )
                
                if response.status_code == 401:
                    # 令牌可能过期，强制刷新
                    self.access_token = None
                    token = self.get_access_token()
                    headers["Authorization"] = f"Bearer {token}"
                    continue
                
                response.raise_for_status()
                
                if response.content:
                    return response.json()
                else:
                    return {}
                    
            except requests.RequestException as e:
                logger.error(f"Graph API请求失败 (尝试 {attempt+1}/{max_retries}): {e}")
                if attempt == max_retries - 1:
                    raise
                time.sleep(2 ** attempt)  # 指数退避
        
        return {}

    def get_recent_emails(self, top: int = 10, skip: int = 0) -> List[Dict[str, Any]]:
        """
        获取最近邮件
        
        Args:
            top: 返回数量
            skip: 跳过数量
            
        Returns:
            邮件列表
        """
        endpoint = f"/me/mailfolders/inbox/messages"
        params = {
            "$top": top,
            "$skip": skip,
            "$orderby": "receivedDateTime DESC",
            "$select": "subject,body,from,toRecipients,receivedDateTime,id"
        }
        
        response = self._make_request("GET", endpoint, params=params)
        return response.get("value", [])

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
        endpoint = "/me/sendmail"
        
        email_data = {
            "message": {
                "subject": subject,
                "body": {
                    "contentType": "HTML" if is_html else "Text",
                    "content": body
                },
                "toRecipients": [
                    {
                        "emailAddress": {
                            "address": recipient_email
                        }
                    }
                ]
            },
            "saveToSentItems": "true"
        }
        
        try:
            self._make_request("POST", endpoint, json=email_data)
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
            original_email_id: 原邮件ID
            reply_content: 回复内容
            is_html: 是否为HTML格式
            
        Returns:
            是否回复成功
        """
        endpoint = f"/me/messages/{original_email_id}/reply"
        
        reply_data = {
            "comment": reply_content,
            "message": {}  # 可以添加附件等
        }
        
        try:
            self._make_request("POST", endpoint, json=reply_data)
            logger.info(f"邮件回复成功: {original_email_id}")
            return True
        except Exception as e:
            logger.error(f"邮件回复失败: {e}")
            return False

    def create_subscription(self, notification_url: str, 
                           expiry_hours: int = 24) -> Optional[str]:
        """
        创建邮件变更订阅
        
        Args:
            notification_url: 通知URL
            expiry_hours: 订阅过期时间（小时）
            
        Returns:
            订阅ID
        """
        if not self.config.get("subscription_enabled", True):
            logger.info("订阅功能已禁用")
            return None
        
        endpoint = "/subscriptions"
        
        expiry_time = (datetime.utcnow() + timedelta(hours=expiry_hours)).isoformat() + "Z"
        
        subscription_data = {
            "changeType": "created",
            "notificationUrl": notification_url,
            "resource": "/me/mailfolders/inbox/messages",
            "expirationDateTime": expiry_time,
            "clientState": "email_persona_assistant"
        }
        
        try:
            response = self._make_request("POST", endpoint, json=subscription_data)
            subscription_id = response.get("id")
            logger.info(f"订阅创建成功: {subscription_id}")
            return subscription_id
        except Exception as e:
            logger.error(f"订阅创建失败: {e}")
            return None

    def renew_subscription(self, subscription_id: str, 
                          expiry_hours: int = 24) -> bool:
        """
        续订订阅
        
        Args:
            subscription_id: 订阅ID
            expiry_hours: 新的过期时间（小时）
            
        Returns:
            是否续订成功
        """
        endpoint = f"/subscriptions/{subscription_id}"
        
        expiry_time = (datetime.utcnow() + timedelta(hours=expiry_hours)).isoformat() + "Z"
        
        update_data = {
            "expirationDateTime": expiry_time
        }
        
        try:
            self._make_request("PATCH", endpoint, json=update_data)
            logger.info(f"订阅续订成功: {subscription_id}")
            return True
        except Exception as e:
            logger.error(f"订阅续订失败: {e}")
            return False

    def get_email_details(self, email_id: str) -> Dict[str, Any]:
        """
        获取邮件详情
        
        Args:
            email_id: 邮件ID
            
        Returns:
            邮件详情
        """
        endpoint = f"/me/messages/{email_id}"
        params = {
            "$select": "subject,body,from,toRecipients,receivedDateTime,conversationId"
        }
        
        return self._make_request("GET", endpoint, params=params)

    def mark_as_read(self, email_id: str) -> bool:
        """
        标记邮件为已读
        
        Args:
            email_id: 邮件ID
            
        Returns:
            是否成功
        """
        endpoint = f"/me/messages/{email_id}"
        
        update_data = {
            "isRead": True
        }
        
        try:
            self._make_request("PATCH", endpoint, json=update_data)
            logger.debug(f"邮件标记为已读: {email_id}")
            return True
        except Exception as e:
            logger.error(f"标记已读失败: {e}")
            return False


if __name__ == "__main__":
    # 测试代码
    print("OutlookService 模块测试")
    # 简单测试导入
    try:
        service = OutlookService("../../config/outlook_config.json")
        print(f"服务模式: {service.mode}")
    except Exception as e:
        print(f"初始化失败: {e}")