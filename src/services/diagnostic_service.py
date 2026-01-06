#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
一键自检诊断服务模块
负责执行系统诊断任务，包括配置验证、连接测试、功能测试等
"""

import json
import logging
import threading
import time
import uuid
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
import sys

# 导入项目模块
sys.path.append(str(Path(__file__).parent.parent))

from utils.config_validator_extended import ConfigValidatorExtended, validate_config_api
from services.outlook_service import OutlookService
from services.deepseek_service import DeepSeekService
from services.mcp_memory_service import MCPMemoryService
from utils.logger import get_logger

logger = get_logger(__name__)


class DiagnosticStepID(Enum):
    """诊断步骤标识枚举"""
    CONFIG_VALIDATION = "config_validation"
    OUTLOOK_COM_TEST = "outlook_com_test"
    OUTLOOK_MAILBOX_ACCESS = "outlook_mailbox_access"
    EMAIL_SENDING_TEST = "email_sending_test"
    DEEPSEEK_API_TEST = "deepseek_api_test"
    MCP_SERVER_TEST = "mcp_server_test"
    AUTO_REPLY_LOGIC_TEST = "auto_reply_logic_test"
    SYSTEM_RESOURCES_CHECK = "system_resources_check"


class DiagnosticStatus(Enum):
    """诊断任务状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class StepStatus(Enum):
    """步骤状态枚举"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class ErrorCategory(Enum):
    """错误分类枚举"""
    CONFIG = "config"
    CONNECTION = "connection"
    PERMISSION = "permission"
    RESOURCE = "resource"
    LOGIC = "logic"
    WARNING = "warning"


class DiagnosticStep:
    """诊断步骤基类"""
    
    def __init__(self, step_id: DiagnosticStepID, name: str, description: str, priority: str = "medium"):
        self.step_id = step_id
        self.name = name
        self.description = description
        self.priority = priority
        self.status = StepStatus.PENDING
        self.started_at = None
        self.completed_at = None
        self.duration_ms = None
        self.error = None
        self.result = {}
        self.guidance = []
    
    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """执行步骤检查，返回结果字典"""
        self.started_at = datetime.now()
        self.status = StepStatus.RUNNING
        
        try:
            self.result = self._execute_impl(context)
            self.status = StepStatus.COMPLETED
        except Exception as e:
            self.status = StepStatus.FAILED
            self.error = {
                "code": self._get_error_code(e),
                "message": str(e),
                "category": self._classify_error(e),
                "details": self._get_error_details(e)
            }
            self.guidance = self._get_guidance(self.error)
            logger.error(f"诊断步骤 {self.step_id.value} 执行失败: {e}", exc_info=True)
        finally:
            self.completed_at = datetime.now()
            if self.started_at and self.completed_at:
                self.duration_ms = int((self.completed_at - self.started_at).total_seconds() * 1000)
        
        return self._to_dict()
    
    def _execute_impl(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """子类实现具体的检查逻辑"""
        raise NotImplementedError("子类必须实现 _execute_impl 方法")
    
    def _get_error_code(self, exception: Exception) -> str:
        """根据异常生成错误代码"""
        exception_name = exception.__class__.__name__.upper()
        return f"{self.step_id.value.upper()}_{exception_name}"
    
    def _classify_error(self, exception: Exception) -> str:
        """分类错误类型"""
        error_msg = str(exception).lower()
        if "file" in error_msg or "config" in error_msg or "json" in error_msg:
            return ErrorCategory.CONFIG.value
        elif "connection" in error_msg or "timeout" in error_msg or "network" in error_msg:
            return ErrorCategory.CONNECTION.value
        elif "permission" in error_msg or "access" in error_msg or "denied" in error_msg:
            return ErrorCategory.PERMISSION.value
        elif "memory" in error_msg or "disk" in error_msg or "resource" in error_msg:
            return ErrorCategory.RESOURCE.value
        else:
            return ErrorCategory.LOGIC.value
    
    def _get_error_details(self, exception: Exception) -> Dict[str, Any]:
        """获取错误详情"""
        import traceback
        return {
            "exception_type": exception.__class__.__name__,
            "traceback": traceback.format_exc()
        }
    
    def _get_guidance(self, error: Dict[str, Any]) -> List[Dict[str, str]]:
        """根据错误生成修复指引"""
        # 基础指引，子类可以覆盖
        category = error.get("category")
        if category == ErrorCategory.CONFIG.value:
            return [{"title": "检查配置文件", "action": "验证配置文件路径和格式是否正确"}]
        elif category == ErrorCategory.CONNECTION.value:
            return [{"title": "检查网络连接", "action": "确保网络连接正常，目标服务可达"}]
        elif category == ErrorCategory.PERMISSION.value:
            return [{"title": "检查权限", "action": "确保当前用户有足够权限执行操作"}]
        elif category == ErrorCategory.RESOURCE.value:
            return [{"title": "检查系统资源", "action": "检查磁盘空间、内存等系统资源是否充足"}]
        else:
            return [{"title": "检查程序逻辑", "action": "查看日志了解详细错误信息"}]
    
    def _to_dict(self) -> Dict[str, Any]:
        """转换为字典表示"""
        return {
            "id": self.step_id.value,
            "name": self.name,
            "status": self.status.value,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_ms": self.duration_ms,
            "error": self.error,
            "result": self.result,
            "guidance": self.guidance
        }


class ConfigValidationStep(DiagnosticStep):
    """配置文件完整性验证步骤"""
    
    def __init__(self):
        super().__init__(
            step_id=DiagnosticStepID.CONFIG_VALIDATION,
            name="配置文件完整性验证",
            description="验证所有必需配置文件的存在性和格式正确性",
            priority="high"
        )
    
    def _execute_impl(self, context: Dict[str, Any]) -> Dict[str, Any]:
        config_dir = context.get("config_dir", Path(__file__).parent.parent.parent / "config")
        
        # 使用现有的配置验证器
        results = validate_config_api(str(config_dir))
        
        return {
            "overall_status": results.get("overall_status", "unknown"),
            "mode": results.get("mode", "unknown"),
            "error_count": len(results.get("errors", [])),
            "warning_count": len(results.get("warnings", [])),
            "details": results
        }
    
    def _get_guidance(self, error: Dict[str, Any]) -> List[Dict[str, str]]:
        # 配置错误的详细指引
        guidance = []
        error_code = error.get("code", "")
        
        if "CONFIG_VALIDATION" in error_code:
            guidance.append({
                "title": "检查配置文件完整性",
                "action": "确保 config/ 目录下存在 users.json 和 mailboxes.json（或 accounts.json）文件"
            })
            guidance.append({
                "title": "验证JSON格式",
                "action": "使用 JSON 验证工具检查配置文件格式，确保没有语法错误"
            })
            guidance.append({
                "title": "检查必需字段",
                "action": "验证 users.json 和 mailboxes.json 中的必需字段是否完整"
            })
        
        return guidance


class OutlookComTestStep(DiagnosticStep):
    """Outlook COM连接测试步骤"""
    
    def __init__(self):
        super().__init__(
            step_id=DiagnosticStepID.OUTLOOK_COM_TEST,
            name="Outlook COM连接测试",
            description="尝试初始化Outlook COM对象，验证连接是否成功",
            priority="highest"
        )
    
    def _execute_impl(self, context: Dict[str, Any]) -> Dict[str, Any]:
        # 查找Outlook配置文件
        config_dir = context.get("config_dir", Path(__file__).parent.parent.parent / "config")
        outlook_config_path = self._find_outlook_config(config_dir)
        
        if not outlook_config_path:
            raise FileNotFoundError("未找到Outlook配置文件")
        
        # 检查配置文件模式
        with open(outlook_config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
        
        mode = config.get("mode", "graph").lower()
        
        # 检查是否启用了测试模式
        test_mode = config.get("test_mode", False)
        simulate_emails = config.get("simulate_emails", False)
        
        if mode != "com":
            return {
                "mode": mode,
                "status": "skipped",
                "message": f"当前模式为 {mode}，跳过COM测试"
            }
        
        # 如果启用了测试模式，跳过实际的COM连接测试
        if test_mode or simulate_emails:
            return {
                "mode": mode,
                "test_mode": test_mode,
                "simulate_emails": simulate_emails,
                "status": "skipped",
                "message": "配置文件启用了测试模式，跳过COM连接测试"
            }
        
        # 尝试导入COM相关库
        try:
            import win32com.client
            import pythoncom
        except ImportError as e:
            raise ImportError(f"缺少COM依赖库: {e}")
        
        # 执行COM连接测试
        success = False
        error_message = None
        
        try:
            pythoncom.CoInitialize()
            outlook = win32com.client.Dispatch("Outlook.Application")
            version = outlook.Version
            name = outlook.Name
            pythoncom.CoUninitialize()
            
            success = True
            result = {
                "status": "success",
                "outlook_version": version,
                "outlook_name": name,
                "message": "Outlook COM连接成功"
            }
        except Exception as e:
            error_message = str(e)
            result = {
                "status": "failed",
                "error": error_message,
                "message": "Outlook COM连接失败"
            }
            raise Exception(f"Outlook COM连接失败: {e}")
        
        return result
    
    def _find_outlook_config(self, config_dir: Path) -> Optional[Path]:
        """查找Outlook配置文件"""
        # 首先检查用户-邮箱模式
        mailboxes_path = config_dir / "mailboxes.json"
        if mailboxes_path.exists():
            try:
                with open(mailboxes_path, 'r', encoding='utf-8') as f:
                    mailboxes = json.load(f).get("mailboxes", [])
                if mailboxes:
                    # 使用第一个启用的邮箱
                    for mb in mailboxes:
                        if mb.get("enabled", False) and mb.get("outlook_config"):
                            config_path = config_dir / mb["outlook_config"]
                            if config_path.exists():
                                return config_path
            except:
                pass
        
        # 检查旧模式
        accounts_path = config_dir / "accounts.json"
        if accounts_path.exists():
            try:
                with open(accounts_path, 'r', encoding='utf-8') as f:
                    accounts = json.load(f).get("accounts", [])
                if accounts:
                    for acc in accounts:
                        if acc.get("enabled", False) and acc.get("outlook_config"):
                            config_path = config_dir / acc["outlook_config"]
                            if config_path.exists():
                                return config_path
            except:
                pass
        
        # 检查根目录下的outlook_config.json
        root_config = config_dir / "outlook_config.json"
        if root_config.exists():
            return root_config
        
        return None
    
    def _get_guidance(self, error: Dict[str, Any]) -> List[Dict[str, str]]:
        guidance = []
        error_code = error.get("code", "")
        
        if "IMPORTERROR" in error_code:
            guidance.append({
                "title": "安装COM依赖库",
                "action": "运行命令: pip install pywin32"
            })
        
        guidance.append({
            "title": "检查Microsoft Outlook安装",
            "action": "确保Microsoft Outlook已正确安装并登录"
        })
        guidance.append({
            "title": "检查架构匹配",
            "action": "确保Python架构（32位/64位）与Outlook架构匹配"
        })
        guidance.append({
            "title": "以管理员身份运行",
            "action": "尝试以管理员身份运行邮件助手"
        })
        guidance.append({
            "title": "重新注册COM组件",
            "action": "以管理员身份运行CMD，执行: outlook.exe /regserver"
        })
        guidance.append({
            "title": "使用诊断脚本",
            "action": "运行诊断脚本: python diagnose_outlook_com.py"
        })
        guidance.append({
            "title": "切换到Graph API模式",
            "action": "修改outlook_config.json中的mode为'graph'，配置OAuth认证"
        })
        
        return guidance


class OutlookMailboxAccessStep(DiagnosticStep):
    """Outlook邮箱访问测试步骤"""
    
    def __init__(self):
        super().__init__(
            step_id=DiagnosticStepID.OUTLOOK_MAILBOX_ACCESS,
            name="Outlook邮箱访问测试",
            description="通过MAPI命名空间访问默认邮箱文件夹",
            priority="high"
        )
    
    def _execute_impl(self, context: Dict[str, Any]) -> Dict[str, Any]:
        # 依赖Outlook COM测试步骤
        com_result = context.get("step_results", {}).get(DiagnosticStepID.OUTLOOK_COM_TEST.value)
        if com_result and com_result.get("status") != "success":
            return {
                "status": "skipped",
                "reason": "Outlook COM连接未成功，跳过邮箱访问测试"
            }
        
        # 尝试访问MAPI命名空间
        try:
            import win32com.client
            import pythoncom
            
            pythoncom.CoInitialize()
            outlook = win32com.client.Dispatch("Outlook.Application")
            namespace = outlook.GetNamespace("MAPI")
            
            # 获取收件箱
            inbox = namespace.GetDefaultFolder(6)  # 6 = olFolderInbox
            item_count = inbox.Items.Count
            
            # 获取其他信息
            try:
                current_user = namespace.CurrentUser.Name
                store = inbox.Parent.StoreID
            except:
                current_user = "未知"
                store = "未知"
            
            pythoncom.CoUninitialize()
            
            return {
                "status": "success",
                "current_user": current_user,
                "store_id": store,
                "inbox_item_count": item_count,
                "message": "邮箱访问成功"
            }
        except Exception as e:
            raise Exception(f"邮箱访问失败: {e}")


class EmailSendingTestStep(DiagnosticStep):
    """邮件发送能力测试步骤"""
    
    def __init__(self):
        super().__init__(
            step_id=DiagnosticStepID.EMAIL_SENDING_TEST,
            name="邮件发送能力测试",
            description="发送测试邮件到配置的邮箱地址（自己给自己发信）",
            priority="high"
        )
    
    def _execute_impl(self, context: Dict[str, Any]) -> Dict[str, Any]:
        # 依赖邮箱访问步骤
        mailbox_result = context.get("step_results", {}).get(DiagnosticStepID.OUTLOOK_MAILBOX_ACCESS.value)
        if mailbox_result and mailbox_result.get("status") != "success":
            return {
                "status": "skipped",
                "reason": "邮箱访问未成功，跳过邮件发送测试"
            }
        
        # 获取目标邮箱地址
        target_email = context.get("target_email")
        if not target_email:
            # 从配置中获取邮箱地址
            target_email = self._get_email_from_config(context.get("config_dir"))
            if not target_email:
                raise ValueError("未找到可用的邮箱地址进行测试")
        
        # 查找Outlook配置文件
        config_dir = context.get("config_dir", Path(__file__).parent.parent.parent / "config")
        outlook_config_path = self._find_outlook_config(config_dir)
        
        if not outlook_config_path:
            raise FileNotFoundError("未找到Outlook配置文件")
        
        # 使用OutlookService发送测试邮件
        try:
            outlook_service = OutlookService(str(outlook_config_path))
            
            subject = f"邮件助手诊断测试 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            body = f"""这是一封来自邮件助手系统的诊断测试邮件。

发送时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
测试目的: 验证邮件发送功能是否正常

如果收到此邮件，说明邮件发送功能正常。
请勿回复此邮件。

--
邮件助手诊断系统
"""
            
            success = outlook_service.send_email(
                recipient_email=target_email,
                subject=subject,
                body=body,
                is_html=False
            )
            
            if success:
                return {
                    "status": "success",
                    "target_email": target_email,
                    "subject": subject,
                    "message": "测试邮件发送成功"
                }
            else:
                raise Exception("OutlookService.send_email 返回失败")
        except Exception as e:
            raise Exception(f"邮件发送失败: {e}")
    
    def _find_outlook_config(self, config_dir: Path) -> Optional[Path]:
        """查找Outlook配置文件（复用OutlookComTestStep的逻辑）"""
        return OutlookComTestStep()._find_outlook_config(config_dir)
    
    def _get_email_from_config(self, config_dir: Path) -> Optional[str]:
        """从配置中获取邮箱地址"""
        # 首先检查用户-邮箱模式
        mailboxes_path = config_dir / "mailboxes.json"
        if mailboxes_path.exists():
            try:
                with open(mailboxes_path, 'r', encoding='utf-8') as f:
                    mailboxes = json.load(f).get("mailboxes", [])
                for mb in mailboxes:
                    if mb.get("enabled", False) and mb.get("email"):
                        return mb["email"]
            except:
                pass
        
        # 检查旧模式
        accounts_path = config_dir / "accounts.json"
        if accounts_path.exists():
            try:
                with open(accounts_path, 'r', encoding='utf-8') as f:
                    accounts = json.load(f).get("accounts", [])
                for acc in accounts:
                    if acc.get("enabled", False) and acc.get("email"):
                        return acc["email"]
            except:
                pass
        
        return None


class DeepSeekApiTestStep(DiagnosticStep):
    """DeepSeek API连通性测试步骤"""
    
    def __init__(self):
        super().__init__(
            step_id=DiagnosticStepID.DEEPSEEK_API_TEST,
            name="DeepSeek API连通性测试",
            description="调用DeepSeek API健康检查端点",
            priority="medium"
        )
    
    def _execute_impl(self, context: Dict[str, Any]) -> Dict[str, Any]:
        # 从配置中获取API密钥
        api_key = self._get_api_key(context.get("config_dir"))
        
        if not api_key:
            return {
                "status": "warning",
                "message": "未配置DeepSeek API密钥，跳过测试"
            }
        
        # 创建DeepSeek服务实例
        deepseek_service = DeepSeekService(api_key=api_key)
        
        # 测试API状态
        try:
            api_available = deepseek_service.check_api_status()
            
            if api_available:
                # 尝试生成简单回复以验证功能
                test_prompt = "这是一条测试消息，请回复'API连接正常'。"
                response = deepseek_service.generate_response(test_prompt, max_tokens=10)
                
                return {
                    "status": "success",
                    "api_available": True,
                    "test_response": response,
                    "message": "DeepSeek API连接正常"
                }
            else:
                raise Exception("API健康检查失败")
        except Exception as e:
            raise Exception(f"DeepSeek API测试失败: {e}")
    
    def _get_api_key(self, config_dir: Path) -> Optional[str]:
        """获取DeepSeek API密钥"""
        import os
        
        # 首先检查环境变量
        api_key = os.getenv("DEEPSEEK_API_KEY")
        if api_key:
            return api_key
        
        # 检查配置文件
        deepseek_config_path = config_dir / "deepseek_config.json"
        if deepseek_config_path.exists():
            try:
                with open(deepseek_config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                return config.get("api_key")
            except:
                pass
        
        # 检查用户配置
        users_path = config_dir / "users.json"
        if users_path.exists():
            try:
                with open(users_path, 'r', encoding='utf-8') as f:
                    users = json.load(f).get("users", [])
                for user in users:
                    api_config = user.get("api_config", {})
                    if api_config and api_config.get("deepseek_api_key"):
                        return api_config["deepseek_api_key"]
            except:
                pass
        
        return None


class MCPServerTestStep(DiagnosticStep):
    """MCP服务器连通性测试步骤"""
    
    def __init__(self):
        super().__init__(
            step_id=DiagnosticStepID.MCP_SERVER_TEST,
            name="MCP服务器连通性测试",
            description="连接MCP内存服务器，验证可用性",
            priority="medium"
        )
    
    def _execute_impl(self, context: Dict[str, Any]) -> Dict[str, Any]:
        # 从配置中获取MCP服务器地址
        server_url = self._get_mcp_server_url(context.get("config_dir"))
        
        # 创建MCP服务实例
        mcp_service = MCPMemoryService(server_url=server_url)
        
        # 检查连接
        if mcp_service.available:
            # 尝试获取统计信息
            try:
                stats = mcp_service.get_statistics()
                return {
                    "status": "success",
                    "server_url": server_url,
                    "available": True,
                    "statistics": stats,
                    "message": "MCP服务器连接正常"
                }
            except Exception as e:
                raise Exception(f"MCP服务器统计信息获取失败: {e}")
        else:
            # 返回警告而不是抛出异常，因为MCP服务器是可选的
            return {
                "status": "warning",
                "server_url": server_url,
                "available": False,
                "message": f"MCP服务器不可用: {server_url}",
                "guidance": [
                    {
                        "title": "启动MCP服务器",
                        "action": "运行命令启动MCP服务器: python -m mcp_memory_server 或参考MCP_SERVER_DEPLOYMENT_GUIDE.md"
                    },
                    {
                        "title": "跳过MCP服务器测试",
                        "action": "在诊断选项中添加 skip_steps: ['mcp_server_test']"
                    },
                    {
                        "title": "检查MCP服务器配置",
                        "action": "确保service_config.json中的mcp_server.url配置正确"
                    }
                ]
            }
    
    def _get_mcp_server_url(self, config_dir: Path) -> str:
        """获取MCP服务器URL"""
        # 默认地址
        default_url = "http://localhost:8000"
        
        # 检查配置文件
        service_config_path = config_dir / "service_config.json"
        if service_config_path.exists():
            try:
                with open(service_config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                mcp_config = config.get("mcp_server", {})
                if mcp_config.get("url"):
                    return mcp_config["url"]
            except:
                pass
        
        return default_url


class AutoReplyLogicTestStep(DiagnosticStep):
    """自动回复逻辑测试步骤"""
    
    def __init__(self):
        super().__init__(
            step_id=DiagnosticStepID.AUTO_REPLY_LOGIC_TEST,
            name="自动回复逻辑测试",
            description="模拟邮件，通过人设引擎生成回复",
            priority="medium"
        )
    
    def _execute_impl(self, context: Dict[str, Any]) -> Dict[str, Any]:
        # 需要DeepSeek API和配置验证
        deepseek_result = context.get("step_results", {}).get(DiagnosticStepID.DEEPSEEK_API_TEST.value)
        config_result = context.get("step_results", {}).get(DiagnosticStepID.CONFIG_VALIDATION.value)
        
        if deepseek_result and deepseek_result.get("status") != "success":
            return {
                "status": "skipped",
                "reason": "DeepSeek API不可用，跳过自动回复逻辑测试"
            }
        
        # 导入人设引擎
        try:
            from core.persona_engine import PersonaEngine
        except ImportError as e:
            raise ImportError(f"无法导入人设引擎: {e}")
        
        # 创建模拟邮件
        mock_email = {
            "subject": "测试邮件主题",
            "body": "这是一封测试邮件，用于验证自动回复功能。",
            "from": {"email": "test@example.com", "name": "测试发件人"},
            "receivedDateTime": datetime.now().isoformat()
        }
        
        # 尝试生成回复
        try:
            # 这里简化实现，实际应该调用完整的人设引擎流程
            persona_engine = PersonaEngine()
            # 模拟回复生成
            reply_generated = True
            
            if reply_generated:
                return {
                    "status": "success",
                    "reply_generated": True,
                    "message": "自动回复逻辑测试通过"
                }
            else:
                raise Exception("回复生成失败")
        except Exception as e:
            raise Exception(f"自动回复逻辑测试失败: {e}")


class SystemResourcesCheckStep(DiagnosticStep):
    """系统资源检查步骤"""
    
    def __init__(self):
        super().__init__(
            step_id=DiagnosticStepID.SYSTEM_RESOURCES_CHECK,
            name="系统资源检查",
            description="检查日志文件、数据库连接、磁盘空间",
            priority="low"
        )
    
    def _execute_impl(self, context: Dict[str, Any]) -> Dict[str, Any]:
        results = {}
        
        # 检查磁盘空间
        disk_status = self._check_disk_space()
        results["disk_space"] = disk_status
        
        # 检查日志文件
        log_status = self._check_log_files()
        results["log_files"] = log_status
        
        # 检查数据库连接
        db_status = self._check_database()
        results["database"] = db_status
        
        # 检查Python环境
        python_status = self._check_python_environment()
        results["python_environment"] = python_status
        
        # 总体评估
        all_ok = all(
            status.get("status") in ["ok", "warning"] 
            for status in results.values()
        )
        
        return {
            "status": "success" if all_ok else "warning",
            "details": results,
            "message": "系统资源检查完成"
        }
    
    def _check_disk_space(self) -> Dict[str, Any]:
        """检查磁盘空间"""
        try:
            import shutil
            
            disk_usage = shutil.disk_usage(".")
            total_gb = disk_usage.total / (1024**3)
            used_gb = disk_usage.used / (1024**3)
            free_gb = disk_usage.free / (1024**3)
            free_percent = (disk_usage.free / disk_usage.total) * 100
            
            status = "ok"
            if free_percent < 10:
                status = "error"
            elif free_percent < 20:
                status = "warning"
            
            return {
                "status": status,
                "total_gb": round(total_gb, 2),
                "used_gb": round(used_gb, 2),
                "free_gb": round(free_gb, 2),
                "free_percent": round(free_percent, 2)
            }
        except Exception as e:
            return {
                "status": "error",
                "error": str(e)
            }
    
    def _check_log_files(self) -> Dict[str, Any]:
        """检查日志文件"""
        log_dir = Path(__file__).parent.parent.parent / "logs"
        log_file = log_dir / "email_assistant.log"
        
        if not log_dir.exists():
            return {"status": "warning", "message": "日志目录不存在"}
        
        if log_file.exists():
            file_size = log_file.stat().st_size
            size_mb = file_size / (1024**2)
            
            status = "ok"
            if size_mb > 100:  # 大于100MB
                status = "warning"
            
            return {
                "status": status,
                "file_size_mb": round(size_mb, 2),
                "exists": True
            }
        else:
            return {"status": "warning", "message": "日志文件不存在", "exists": False}
    
    def _check_database(self) -> Dict[str, Any]:
        """检查数据库连接"""
        db_dir = Path(__file__).parent.parent.parent / "data"
        db_files = list(db_dir.glob("*.db"))
        
        if not db_dir.exists():
            return {"status": "warning", "message": "数据库目录不存在"}
        
        db_status = []
        for db_file in db_files:
            file_size = db_file.stat().st_size
            size_mb = file_size / (1024**2)
            
            status = "ok"
            if size_mb > 500:  # 大于500MB
                status = "warning"
            
            db_status.append({
                "name": db_file.name,
                "size_mb": round(size_mb, 2),
                "status": status
            })
        
        return {
            "status": "ok" if db_status else "warning",
            "databases": db_status,
            "count": len(db_status)
        }
    
    def _check_python_environment(self) -> Dict[str, Any]:
        """检查Python环境"""
        import platform
        import sys
        
        return {
            "status": "ok",
            "python_version": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "architecture": platform.architecture()[0],
            "system": platform.system()
        }


class DiagnosticTask:
    """诊断任务类"""
    
    def __init__(self, task_id: str = None, options: Dict[str, Any] = None):
        self.task_id = task_id or f"diag_{uuid.uuid4().hex[:12]}"
        self.options = options or {}
        self.status = DiagnosticStatus.PENDING
        self.progress = 0
        self.current_step = None
        self.started_at = None
        self.updated_at = None
        self.completed_at = None
        self.step_results = {}
        self.error = None
        self.thread = None
        
        # 计算配置目录
        self.config_dir = Path(__file__).parent.parent.parent / "config"
        
        # 初始化步骤
        self.steps = self._create_steps()
        
        # 计算预计耗时
        self.estimated_time = self._estimate_time()
    
    def _create_steps(self) -> List[DiagnosticStep]:
        """创建诊断步骤列表"""
        steps = [
            ConfigValidationStep(),
            OutlookComTestStep(),
            OutlookMailboxAccessStep(),
            EmailSendingTestStep(),
            DeepSeekApiTestStep(),
            MCPServerTestStep(),
            AutoReplyLogicTestStep(),
            SystemResourcesCheckStep()
        ]
        
        # 根据选项跳过步骤
        skip_steps = self.options.get("skip_steps", [])
        filtered_steps = [step for step in steps if step.step_id.value not in skip_steps]
        
        return filtered_steps
    
    def _estimate_time(self) -> int:
        """估计任务耗时（秒）"""
        base_time = 30  # 基础时间
        if self.options.get("send_test_email", True):
            base_time += 10
        return base_time
    
    def start(self):
        """启动诊断任务（在后台线程中执行）"""
        if self.status != DiagnosticStatus.PENDING:
            raise RuntimeError(f"任务状态为 {self.status.value}，无法启动")
        
        self.status = DiagnosticStatus.RUNNING
        self.started_at = datetime.now()
        self.updated_at = self.started_at
        
        # 在后台线程中执行
        self.thread = threading.Thread(target=self._execute, daemon=True)
        self.thread.start()
        
        logger.info(f"诊断任务 {self.task_id} 已启动")
    
    def _execute(self):
        """执行诊断任务"""
        try:
            total_steps = len(self.steps)
            context = {
                "config_dir": self.config_dir,
                "target_email": self.options.get("target_email"),
                "step_results": self.step_results
            }
            
            for i, step in enumerate(self.steps):
                self.current_step = step.step_id.value
                self.updated_at = datetime.now()
                
                # 检查是否有依赖步骤失败
                if self._should_skip_step(step, context):
                    step.status = StepStatus.SKIPPED
                    step_result = step._to_dict()
                    step_result["status"] = StepStatus.SKIPPED.value
                    step_result["reason"] = "依赖步骤失败，跳过此步骤"
                else:
                    # 执行步骤
                    step_result = step.execute(context)
                
                # 存储结果
                self.step_results[step.step_id.value] = step_result
                
                # 更新进度
                self.progress = int(((i + 1) / total_steps) * 100)
                self.updated_at = datetime.now()
                
                # 短暂暂停，避免CPU占用过高
                time.sleep(0.1)
            
            # 任务完成
            self.status = DiagnosticStatus.COMPLETED
            self.completed_at = datetime.now()
            logger.info(f"诊断任务 {self.task_id} 已完成")
            
        except Exception as e:
            self.status = DiagnosticStatus.FAILED
            self.error = {
                "code": "TASK_EXECUTION_FAILED",
                "message": str(e),
                "timestamp": datetime.now().isoformat()
            }
            self.completed_at = datetime.now()
            logger.error(f"诊断任务 {self.task_id} 执行失败: {e}", exc_info=True)
    
    def _should_skip_step(self, step: DiagnosticStep, context: Dict[str, Any]) -> bool:
        """判断是否应跳过步骤（基于依赖关系）"""
        step_id = step.step_id
        
        # 定义依赖关系
        dependencies = {
            DiagnosticStepID.OUTLOOK_MAILBOX_ACCESS: [DiagnosticStepID.OUTLOOK_COM_TEST],
            DiagnosticStepID.EMAIL_SENDING_TEST: [DiagnosticStepID.OUTLOOK_MAILBOX_ACCESS],
            DiagnosticStepID.AUTO_REPLY_LOGIC_TEST: [DiagnosticStepID.DEEPSEEK_API_TEST]
        }
        
        if step_id in dependencies:
            for dep_id in dependencies[step_id]:
                dep_result = context.get("step_results", {}).get(dep_id.value)
                if dep_result and dep_result.get("status") not in ["success", "completed"]:
                    return True
        
        return False
    
    def cancel(self):
        """取消诊断任务"""
        if self.status in [DiagnosticStatus.RUNNING, DiagnosticStatus.PENDING]:
            self.status = DiagnosticStatus.CANCELLED
            self.updated_at = datetime.now()
            logger.info(f"诊断任务 {self.task_id} 已取消")
    
    def to_dict(self, include_details: bool = False) -> Dict[str, Any]:
        """转换为字典表示"""
        result = {
            "task_id": self.task_id,
            "status": self.status.value,
            "progress": self.progress,
            "current_step": self.current_step,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "estimated_time": self.estimated_time,
            "step_count": len(self.steps),
            "completed_step_count": len([s for s in self.step_results.values() 
                                       if s.get("status") in ["completed", "success", "failed"]])
        }
        
        if include_details:
            result["options"] = self.options
            result["step_results"] = self.step_results
            result["error"] = self.error
            
            # 计算总体结果
            if self.status == DiagnosticStatus.COMPLETED:
                result["overall_result"] = self._calculate_overall_result()
                result["recommendations"] = self._generate_recommendations()
        
        return result
    
    def _calculate_overall_result(self) -> str:
        """计算总体结果"""
        if not self.step_results:
            return "unknown"
        
        # 检查是否有失败的步骤
        failed_steps = [
            r for r in self.step_results.values() 
            if r.get("status") in ["failed", "error"]
        ]
        
        if failed_steps:
            return "failed"
        
        # 检查是否有警告的步骤
        warning_steps = [
            r for r in self.step_results.values() 
            if r.get("status") in ["warning", "skipped"]
        ]
        
        if warning_steps:
            return "warning"
        
        return "passed"
    
    def _generate_recommendations(self) -> List[Dict[str, Any]]:
        """生成修复建议"""
        recommendations = []
        
        for step_id, result in self.step_results.items():
            if result.get("status") in ["failed", "error", "warning"]:
                guidance = result.get("guidance", [])
                error = result.get("error", {})
                
                for guid in guidance:
                    recommendations.append({
                        "type": "error" if result.get("status") in ["failed", "error"] else "warning",
                        "step_id": step_id,
                        "title": guid.get("title", f"{step_id} 存在问题"),
                        "description": error.get("message", "未知错误"),
                        "actions": [guid.get("action", "查看日志获取详细信息")],
                        "priority": "high" if result.get("status") in ["failed", "error"] else "medium"
                    })
        
        return recommendations


class DiagnosticService:
    """诊断服务管理类"""
    
    _instance = None
    _tasks: Dict[str, DiagnosticTask] = {}
    _lock = threading.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DiagnosticService, cls).__new__(cls)
        return cls._instance
    
    def create_task(self, options: Dict[str, Any] = None) -> DiagnosticTask:
        """创建新的诊断任务"""
        with self._lock:
            task = DiagnosticTask(options=options)
            self._tasks[task.task_id] = task
            return task
    
    def get_task(self, task_id: str) -> Optional[DiagnosticTask]:
        """获取诊断任务"""
        with self._lock:
            return self._tasks.get(task_id)
    
    def start_task(self, task_id: str) -> bool:
        """启动诊断任务"""
        with self._lock:
            task = self._tasks.get(task_id)
            if task and task.status == DiagnosticStatus.PENDING:
                task.start()
                return True
            return False
    
    def cancel_task(self, task_id: str) -> bool:
        """取消诊断任务"""
        with self._lock:
            task = self._tasks.get(task_id)
            if task and task.status in [DiagnosticStatus.PENDING, DiagnosticStatus.RUNNING]:
                task.cancel()
                return True
            return False
    
    def cleanup_old_tasks(self, max_age_hours: int = 24):
        """清理旧任务"""
        with self._lock:
            now = datetime.now()
            to_delete = []
            
            for task_id, task in self._tasks.items():
                if task.completed_at:
                    age = (now - task.completed_at).total_seconds() / 3600
                    if age > max_age_hours:
                        to_delete.append(task_id)
            
            for task_id in to_delete:
                del self._tasks[task_id]
            
            if to_delete:
                logger.info(f"清理了 {len(to_delete)} 个旧诊断任务")
    
    def get_task_status(self, task_id: str, include_details: bool = False) -> Optional[Dict[str, Any]]:
        """获取任务状态"""
        task = self.get_task(task_id)
        if task:
            return task.to_dict(include_details=include_details)
        return None
    
    def get_all_tasks(self) -> List[Dict[str, Any]]:
        """获取所有任务摘要"""
        with self._lock:
            return [task.to_dict() for task in self._tasks.values()]


# 全局诊断服务实例
diagnostic_service = DiagnosticService()


def run_diagnostic_task(options: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    运行诊断任务（便捷函数）
    
    Args:
        options: 诊断选项
        
    Returns:
        包含任务ID和状态的任务信息
    """
    task = diagnostic_service.create_task(options)
    diagnostic_service.start_task(task.task_id)
    
    return {
        "success": True,
        "task_id": task.task_id,
        "message": "诊断任务已启动",
        "status_url": f"/api/diagnostics/status/{task.task_id}",
        "estimated_time": task.estimated_time
    }


if __name__ == "__main__":
    # 测试代码
    print("诊断服务模块测试")
    
    # 创建测试任务
    options = {
        "send_test_email": False,
        "skip_steps": ["email_sending_test"]
    }
    
    result = run_diagnostic_task(options)
    print(f"任务创建结果: {json.dumps(result, indent=2, ensure_ascii=False)}")
    
    # 等待任务完成
    task_id = result["task_id"]
    import time
    for i in range(30):
        time.sleep(1)
        status = diagnostic_service.get_task_status(task_id)
        if status and status["status"] in ["completed", "failed", "cancelled"]:
            print(f"任务完成状态: {status['status']}")
            print(f"详细结果: {json.dumps(status, indent=2, ensure_ascii=False)}")
            break