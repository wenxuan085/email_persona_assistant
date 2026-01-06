#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基于人设的自动邮件助手主程序
集成Outlook API、DeepSeek API和MCP记忆服务器
"""

import os
import sys
import signal
import time
import logging
from pathlib import Path
from typing import Optional

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from src.core.persona_engine import PersonaEngine
from src.core.email_handler import EmailHandler
from src.core.memory_manager import MemoryManager
from src.services.outlook_service import OutlookService
from src.services.deepseek_service import DeepSeekService
from src.services.mcp_memory_service import MCPMemoryService
from src.utils.lunar_calendar import LunarCalendar
from src.utils.special_date_checker import SpecialDateChecker
from src.utils.scheduler import TaskScheduler
from src.utils.logger import setup_logging, get_logger
from src.utils.config_validator import validate_configs_on_startup
from src.core.account_manager import UnifiedAccountManager, Account

# 延时回复系统组件
from src.core.delayed_reply_integrator import DelayedReplyIntegrator
from src.core.delayed_reply_scheduler import DelayedReplyScheduler
from src.core.dynamic_reply_scheduler import DynamicReplyScheduler
from src.core.queue_manager import QueueManager


class EmailPersonaAssistant:
    def __init__(self, config_dir: str = None):
        """
        初始化邮件助手
        
        Args:
            config_dir: 配置文件目录，如为None则使用默认目录
        """
        if config_dir is None:
            config_dir = project_root / "config"
        self.config_dir = str(config_dir)
        
        # 设置日志
        service_config_path = os.path.join(self.config_dir, "service_config.json")
        self.logger = setup_logging(service_config_path)
        
        self.logger.info("=" * 60)
        self.logger.info("基于人设的自动邮件助手启动")
        self.logger.info(f"配置文件目录: {self.config_dir}")
        self.logger.info("=" * 60)
        
        # 验证配置文件
        self.logger.info("验证配置文件...")
        if not validate_configs_on_startup(self.config_dir):
            self.logger.error("配置文件验证失败，请检查配置后重启服务")
            raise RuntimeError("配置文件验证失败")
        self.logger.info("配置文件验证通过")
        
        # 初始化组件
        self.persona_engine = None
        self.memory_manager = None
        self.outlook_service = None
        self.deepseek_service = None
        self.mcp_service = None
        self.lunar_calendar = None
        self.email_handler = None
        self.scheduler = None
        
        # 延时回复系统组件
        self.delayed_reply_integrator = None
        self.delayed_reply_scheduler = None
        
        # 降级模式标志
        self.degraded_mode = False
        self.degraded_reason = ""
        self.web_service = None
        
        self.running = False
        self._init_components()
        
        # 注册信号处理
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)

    def _init_components(self):
        """初始化所有组件（支持多账户）"""
        try:
            # 初始化账户管理器（支持新旧两种模式）
            self.account_manager = UnifiedAccountManager(self.config_dir)
            self.accounts = self.account_manager.get_enabled_accounts()
            if not self.accounts:
                raise RuntimeError("没有启用的账户")
            
            self.logger.info(f"初始化 {len(self.accounts)} 个账户")
            
            # 农历日历（全局共享）
            festivals_config = os.path.join(self.config_dir, "festivals.json")
            self.lunar_calendar = LunarCalendar(festivals_config)
            self.logger.info("农历日历初始化完成")
            
            # 为每个账户初始化独立组件
            self.account_components = {}
            self.failed_accounts = []  # 记录初始化失败的账户
            
            for account in self.accounts:
                try:
                    self.logger.info(f"初始化账户: {account.id} ({account.name})")
                    
                    # 人设引擎
                    persona_engine = PersonaEngine(account.persona_config_path)
                    self.logger.info(f"  人设引擎初始化完成: {account.persona_config_path}")
                    # 记录加载的人设详情
                    persona_summary = persona_engine.get_persona_summary()
                    self.logger.info(f"  加载人设: {persona_summary.get('name', '未知')}，配置文件: {os.path.basename(account.persona_config_path)}")
                    
                    # 记忆管理器（使用账户后缀区分数据库）
                    memory_manager = MemoryManager(self.config_dir, account_suffix=account.memory_db_suffix)
                    self.logger.info(f"  记忆管理器初始化完成，后缀: {account.memory_db_suffix}")
                    
                    # Outlook服务 - 可能抛出 pywintypes.com_error 异常
                    outlook_service = OutlookService(account.outlook_config_path)
                    self.logger.info(f"  Outlook服务初始化完成: {account.outlook_config_path}")
                    
                    # DeepSeek服务（账户独立）
                    deepseek_service = DeepSeekService(
                        api_key=account.deepseek_api_key,
                        base_url=account.deepseek_base_url
                    )
                    if deepseek_service.check_api_status():
                        self.logger.info(f"  DeepSeek服务初始化完成（账户: {account.id}）")
                    else:
                        self.logger.warning(f"  DeepSeek API可能不可用（账户: {account.id}）")
                    
                    # MCP记忆服务（账户独立）
                    mcp_service = MCPMemoryService(
                        server_url=account.mcp_server_url,
                        namespace=account.mcp_namespace
                    )
                    if mcp_service.available:
                        self.logger.info(f"  MCP记忆服务连接成功（账户: {account.id}, namespace: {account.mcp_namespace}）")
                    else:
                        self.logger.warning(f"  MCP记忆服务不可用，将使用本地存储（账户: {account.id}）")
                    
                    # 邮件处理器（使用账户特定的服务）
                    # 注意：在简化模型中，白名单功能已移除，使用user_email作为收件人
                    # whitelist_path参数保留用于向后兼容，但实际不再使用白名单文件
                    email_handler = EmailHandler(
                        config_dir=self.config_dir,
                        persona_engine=persona_engine,
                        memory_manager=memory_manager,
                        outlook_service=outlook_service,
                        deepseek_service=deepseek_service,
                        whitelist_path=None,  # 白名单功能已移除
                        account_id=account.id,
                        enable_queue=True
                    )
                    self.logger.info("  邮件处理器初始化完成（排队功能已启用）")
                    
                    # 延时回复集成器（账户独立）
                    # 构建数据库路径
                    db_path = os.path.join(project_root, "data", f"email_history_{account.memory_db_suffix}.db")
                    
                    delayed_reply_integrator = DelayedReplyIntegrator(
                        db_path=db_path,
                        config_dir=self.config_dir,
                        persona_engine=persona_engine,
                        deepseek_service=deepseek_service
                    )
                    self.logger.info("  延时回复集成器初始化完成")
                    
                    # 存储组件
                    self.account_components[account.id] = {
                        "account": account,
                        "persona_engine": persona_engine,
                        "memory_manager": memory_manager,
                        "outlook_service": outlook_service,
                        "deepseek_service": deepseek_service,
                        "mcp_service": mcp_service,
                        "email_handler": email_handler,
                        "delayed_reply_integrator": delayed_reply_integrator
                    }
                    
                    self.logger.info(f"账户 {account.id} 初始化成功")
                    
                except ImportError as e:
                    # pywin32未安装
                    error_msg = f"账户 {account.id} 初始化失败: pywin32未安装，无法使用Outlook COM服务。错误: {e}"
                    self.logger.error(error_msg, exc_info=True)
                    self.failed_accounts.append({
                        "account_id": account.id,
                        "account_name": account.name,
                        "error_type": "ImportError",
                        "error_message": str(e),
                        "component": "Outlook COM"
                    })
                    
                except Exception as e:
                    # 捕获所有其他异常，包括 pywintypes.com_error
                    error_type = type(e).__name__
                    error_msg = f"账户 {account.id} 初始化失败: {error_type}: {e}"
                    
                    # 检查是否为COM相关错误
                    if "com_error" in error_type.lower() or "com" in str(e).lower():
                        error_msg += " (Outlook COM初始化失败，请确保Microsoft Outlook已安装且COM组件可用)"
                        component = "Outlook COM"
                    else:
                        component = "General"
                    
                    self.logger.error(error_msg, exc_info=True)
                    self.failed_accounts.append({
                        "account_id": account.id,
                        "account_name": account.name,
                        "error_type": error_type,
                        "error_message": str(e),
                        "component": component
                    })
                    continue  # 继续初始化下一个账户
            
            # 检查是否有成功初始化的账户
            if not self.account_components:
                # 所有账户都初始化失败，进入降级模式
                self.degraded_mode = True
                self.degraded_reason = "所有账户初始化都失败了"
                
                # 记录详细的错误信息
                self.logger.error("=" * 60)
                self.logger.error("所有账户初始化失败，进入降级模式")
                self.logger.error("降级模式下只提供Web配置界面，无法处理邮件")
                self.logger.error("=" * 60)
                
                # 记录每个失败账户的详细信息
                self.logger.error("账户初始化失败详情:")
                for failed in self.failed_accounts:
                    self.logger.error(f"  - 账户: {failed['account_id']} ({failed['account_name']})")
                    self.logger.error(f"    错误类型: {failed['error_type']}")
                    self.logger.error(f"    错误信息: {failed['error_message']}")
                    self.logger.error(f"    失败组件: {failed['component']}")
                
                # 提供解决指导
                self._log_degradation_guidance()
                
                # 在降级模式下，我们仍然初始化农历日历和调度器（但不会使用）
                self._init_degraded_components()
                
            else:
                # 有成功初始化的账户，正常模式
                # 报告初始化结果
                success_count = len(self.account_components)
                failed_count = len(self.failed_accounts)
                self.logger.info(f"账户初始化完成: {success_count} 个成功, {failed_count} 个失败")
                
                if self.failed_accounts:
                    self.logger.warning("以下账户初始化失败:")
                    for failed in self.failed_accounts:
                        self.logger.warning(f"  - {failed['account_id']} ({failed['account_name']}): {failed['error_type']} - {failed['error_message']}")
                
                # 特殊日期检测器（使用默认账户的人设引擎和记忆管理器）
                default_account = self.account_manager.get_default_account()
                if default_account and default_account.id in self.account_components:
                    default_components = self.account_components[default_account.id]
                    self.special_date_checker = SpecialDateChecker(
                        persona_engine=default_components["persona_engine"],
                        memory_manager=default_components["memory_manager"]
                    )
                    self.logger.info("特殊日期检测器初始化完成")
                else:
                    self.logger.warning("无法初始化特殊日期检测器，使用第一个账户")
                    first_acc = list(self.account_components.values())[0]
                    self.special_date_checker = SpecialDateChecker(
                        persona_engine=first_acc["persona_engine"],
                        memory_manager=first_acc["memory_manager"]
                    )
                
                # 任务调度器（使用默认账户的触发器配置）
                if default_account and default_account.id in self.account_components:
                    triggers_config = self.account_components[default_account.id]["account"].triggers_config_path
                else:
                    triggers_config = os.path.join(self.config_dir, "triggers.json")
                self.scheduler = TaskScheduler(triggers_config)
                self.logger.info("任务调度器初始化完成")
                
                self.logger.info("所有组件初始化完成")
            
        except Exception as e:
            self.logger.error(f"组件初始化失败: {e}", exc_info=True)
            raise

    def _log_degradation_guidance(self):
        """记录降级模式的解决指导"""
        self.logger.error("=" * 60)
        self.logger.error("降级模式解决指导:")
        self.logger.error("1. Outlook COM 初始化失败的可能原因:")
        self.logger.error("   - Microsoft Outlook 未安装或未正确安装")
        self.logger.error("   - pywin32 库未安装 (运行: pip install pywin32)")
        self.logger.error("   - Outlook COM 组件不可用或权限不足")
        self.logger.error("2. 解决方案:")
        self.logger.error("   - 安装 Microsoft Outlook 桌面版")
        self.logger.error("   - 安装 pywin32: pip install pywin32")
        self.logger.error("   - 检查 Outlook 是否已启动并登录")
        self.logger.error("   - 考虑切换到 Graph API 模式 (需要配置 OAuth)")
        self.logger.error("3. 配置选项:")
        self.logger.error("   - 可以在 Web 界面中检查和修改配置")
        self.logger.error("   - 访问 http://localhost:5000 查看详细错误信息")
        self.logger.error("4. 临时解决方案:")
        self.logger.error("   - 降级模式下仍可访问 Web 配置界面")
        self.logger.error("   - 可以修改配置后重启服务")
        self.logger.error("=" * 60)
    
    def _init_degraded_components(self):
        """在降级模式下初始化基本组件"""
        try:
            # 农历日历（仍然初始化，Web界面可能用到）
            festivals_config = os.path.join(self.config_dir, "festivals.json")
            if os.path.exists(festivals_config):
                self.lunar_calendar = LunarCalendar(festivals_config)
                self.logger.info("农历日历初始化完成（降级模式）")
            
            # 任务调度器（降级模式下不启动，但创建实例用于Web界面）
            triggers_config = os.path.join(self.config_dir, "triggers.json")
            if os.path.exists(triggers_config):
                self.scheduler = TaskScheduler(triggers_config)
                self.logger.info("任务调度器初始化完成（降级模式，不启动）")
            
            self.logger.info("降级模式组件初始化完成")
            
        except Exception as e:
            self.logger.warning(f"降级模式组件初始化失败: {e}")

    def _get_persona_config_path(self):
        """获取人设配置文件路径，支持多persona选择"""
        import json
        import os
        
        # 默认路径
        default_path = os.path.join(self.config_dir, "persona.json")
        
        # 检查选择配置文件
        selection_path = os.path.join(self.config_dir, "persona_selection.json")
        if not os.path.exists(selection_path):
            self.logger.debug(f"persona_selection.json 不存在，使用默认配置: {default_path}")
            return default_path
        
        try:
            with open(selection_path, 'r', encoding='utf-8') as f:
                selection = json.load(f)
            
            selected = selection.get("selected_persona")
            if not selected:
                self.logger.warning("persona_selection.json 中未指定 selected_persona，使用默认配置")
                return default_path
            
            # 路径规范化：将Windows反斜杠转换为正斜杠
            if "\\" in selected:
                self.logger.warning(f"检测到Windows路径分隔符，正在规范化: {selected}")
                normalized_selected = selected.replace("\\", "/")
                self.logger.info(f"路径已规范化: {normalized_selected}")
                selected = normalized_selected
            
            personas_dir = selection.get("personas_dir", "personas")
            # 确保personas_dir也使用正斜杠
            if "\\" in personas_dir:
                personas_dir = personas_dir.replace("\\", "/")
            
            # 构建路径
            persona_path = os.path.join(self.config_dir, personas_dir, selected)
            
            # 额外诊断：记录路径解析详情
            self.logger.debug(f"路径解析详情: config_dir={self.config_dir}, personas_dir={personas_dir}, selected={selected}")
            self.logger.debug(f"完整路径: {persona_path}")
            
            if os.path.exists(persona_path):
                self.logger.info(f"成功找到人设文件: {persona_path}")
                return persona_path
            else:
                # 尝试使用原始路径（如果规范化后找不到）
                original_path = os.path.join(self.config_dir, selection.get("personas_dir", "personas"), selection.get("selected_persona"))
                if os.path.exists(original_path):
                    self.logger.warning(f"规范化路径不存在，但原始路径存在: {original_path}")
                    return original_path
                
                self.logger.warning(f"选择的persona文件不存在: {persona_path}，使用默认配置")
                self.logger.debug(f"尝试的原始路径: {original_path}")
                return default_path
                
        except Exception as e:
            self.logger.error(f"读取persona_selection.json失败: {e}，使用默认配置", exc_info=True)
            return default_path

    def start(self):
        """启动助手"""
        if self.running:
            self.logger.warning("助手已在运行")
            return
        
        if self.degraded_mode:
            # 降级模式：只启动Web服务
            self.logger.info("启动降级模式...")
            self.logger.info("降级模式下只提供Web配置界面，无法处理邮件")
            self.logger.info(f"Web界面地址: http://localhost:5000")
            
            # 启动Web服务
            self._start_web_service()
            
            # 设置运行标志
            self.running = True
            
            # 降级模式下的主循环（只保持Web服务运行）
            self._degraded_main_loop()
        else:
            # 正常模式
            self.logger.info("启动邮件助手...")
            
            # 启动调度器
            if self.scheduler:
                self.scheduler.start()
            self.running = True
            
            # 启动延时回复集成器
            self._start_delayed_reply_systems()
            
            # 注册任务处理器
            self._register_task_handlers()
            
            # 立即执行一次邮件检查
            if self.scheduler:
                self.scheduler.add_immediate_task("check_emails", {})
            
            # 立即执行一次队列处理
            if self.scheduler:
                self.scheduler.add_immediate_task("process_queue", {})
            
            self.logger.info("邮件助手已启动，等待任务...")
            
            # 主循环
            self._main_loop()

    def _start_delayed_reply_systems(self):
        """启动延时回复系统"""
        self.logger.info("启动延时回复系统...")
        
        for account_id, components in self.account_components.items():
            try:
                delayed_reply_integrator = components.get("delayed_reply_integrator")
                if delayed_reply_integrator:
                    success = delayed_reply_integrator.start()
                    if success:
                        self.logger.info(f"[{account_id}] 延时回复系统启动成功")
                    else:
                        self.logger.warning(f"[{account_id}] 延时回复系统启动失败")
                else:
                    self.logger.warning(f"[{account_id}] 未找到延时回复集成器")
                    
            except Exception as e:
                self.logger.error(f"[{account_id}] 启动延时回复系统失败: {e}")
        
        self.logger.info("延时回复系统启动完成")
    
    def _stop_delayed_reply_systems(self):
        """停止延时回复系统"""
        self.logger.info("停止延时回复系统...")
        
        for account_id, components in self.account_components.items():
            try:
                delayed_reply_integrator = components.get("delayed_reply_integrator")
                if delayed_reply_integrator:
                    delayed_reply_integrator.stop()
                    self.logger.info(f"[{account_id}] 延时回复系统已停止")
                    
            except Exception as e:
                self.logger.error(f"[{account_id}] 停止延时回复系统失败: {e}")
        
        self.logger.info("延时回复系统停止完成")
    
    def stop(self):
        """停止助手"""
        if not self.running:
            return
        
        self.logger.info("停止邮件助手...")
        
        self.running = False
        
        # 停止延时回复系统
        self._stop_delayed_reply_systems()
        
        # 停止调度器
        if self.scheduler:
            self.scheduler.stop()
        
        # 停止Web服务（如果存在）
        if hasattr(self, 'web_server') and self.web_server:
            try:
                self.web_server.shutdown()
                self.logger.info("Web服务已停止")
            except:
                pass
        
        self.logger.info("邮件助手已停止")

    def _start_web_service(self):
        """启动Web服务"""
        try:
            # 导入Web应用
            from src.web.app import app
            
            # 设置应用上下文以显示降级状态
            @app.context_processor
            def inject_degraded_status():
                return {
                    'degraded_mode': self.degraded_mode,
                    'degraded_reason': self.degraded_reason,
                    'failed_accounts': self.failed_accounts,
                    'account_components_count': len(self.account_components)
                }
            
            # 添加降级状态API端点
            @app.route('/api/degraded/status', methods=['GET'])
            def api_degraded_status():
                return {
                    'degraded_mode': self.degraded_mode,
                    'degraded_reason': self.degraded_reason,
                    'failed_accounts': self.failed_accounts,
                    'failed_count': len(self.failed_accounts),
                    'success_count': len(self.account_components),
                    'guidance': {
                        'outlook_com_issue': 'Outlook COM初始化失败，请检查Microsoft Outlook是否安装',
                        'pywin32_missing': 'pywin32库未安装，运行: pip install pywin32',
                        'outlook_not_running': 'Outlook未运行或未登录',
                        'graph_api_alternative': '考虑切换到Graph API模式（需要OAuth配置）'
                    }
                }
            
            # 在单独的线程中启动Flask应用
            import threading
            from werkzeug.serving import make_server
            
            class WebServerThread(threading.Thread):
                def __init__(self, app):
                    threading.Thread.__init__(self)
                    self.server = make_server('127.0.0.1', 5000, app)
                    self.ctx = app.app_context()
                    self.ctx.push()
                
                def run(self):
                    self.server.serve_forever()
                
                def shutdown(self):
                    self.server.shutdown()
            
            self.web_server = WebServerThread(app)
            self.web_server.daemon = True
            self.web_server.start()
            
            self.logger.info("Web服务已启动: http://localhost:5000")
            
        except ImportError as e:
            self.logger.error(f"无法导入Web应用: {e}")
            self.logger.error("Web服务启动失败，降级模式无法提供配置界面")
        except Exception as e:
            self.logger.error(f"Web服务启动失败: {e}")
    
    def _degraded_main_loop(self):
        """降级模式下的主循环（只保持Web服务运行）"""
        self.logger.info("降级模式主循环启动，按Ctrl+C退出")
        
        try:
            while self.running:
                # 在降级模式下，只需要保持进程运行
                # 定期记录状态（每30秒）
                time.sleep(30)
                self.logger.info("降级模式运行中... Web界面: http://localhost:5000")
                
        except KeyboardInterrupt:
            self.logger.info("收到键盘中断信号，停止降级模式")
        except Exception as e:
            self.logger.error(f"降级模式主循环异常: {e}")
        finally:
            self.stop()
    
    def _main_loop(self):
        """主循环"""
        while self.running:
            try:
                # 处理调度器任务
                if self.scheduler:
                    task = self.scheduler.get_next_task(timeout=1.0)
                    if task:
                        self._process_task(task)
                
                # 定期检查（每60秒）
                time.sleep(1)
                
            except KeyboardInterrupt:
                self.logger.info("收到键盘中断信号")
                break
            except Exception as e:
                self.logger.error(f"主循环异常: {e}", exc_info=True)
                time.sleep(5)

    def _register_task_handlers(self):
        """注册任务处理器"""
        # 这里可以扩展为更灵活的任务路由
        # 目前直接在 _process_task 中处理
        pass

    def _process_task(self, task: dict):
        """处理任务"""
        task_type = task.get("type")
        task_data = task.get("data", {})
        
        self.logger.info(f"处理任务: {task_type}")
        
        try:
            if task_type == "check_emails":
                self._check_emails()
            elif task_type == "proactive_email":
                self._send_proactive_email()
            elif task_type == "check_festivals":
                self._check_festivals()
            elif task_type == "check_special_dates":
                self._check_special_dates()
            elif task_type == "health_check":
                self._health_check()
            elif task_type == "process_queue":
                self._process_queue()
            else:
                self.logger.warning(f"未知任务类型: {task_type}")
                
        except Exception as e:
            self.logger.error(f"任务处理失败: {task_type}, 错误: {e}", exc_info=True)

    def _check_emails(self):
        """检查所有账户的邮件"""
        self.logger.info("开始检查所有账户的邮件...")
        
        for account_id, components in self.account_components.items():
            self.logger.info(f"处理账户: {account_id}")
            try:
                outlook_service = components["outlook_service"]
                email_handler = components["email_handler"]
                delayed_reply_integrator = components.get("delayed_reply_integrator")
                
                # 记录Outlook服务状态
                service_mode = "模拟模式" if hasattr(outlook_service, 'mock_mode') and outlook_service.mock_mode else "COM模式"
                self.logger.info(f"[{account_id}] Outlook服务模式: {service_mode}")
                
                # 获取最近邮件
                self.logger.info(f"[{account_id}] 开始获取最近邮件...")
                emails = outlook_service.get_recent_emails(top=20)
                self.logger.info(f"[{account_id}] 获取到 {len(emails)} 封邮件")
                
                # 记录每封邮件的详细信息
                for i, email in enumerate(emails):
                    email_id = email.get("id", "未知ID")
                    subject = email.get("subject", "无主题")
                    sender_name = email.get("sender", {}).get("name", "未知发件人")
                    sender_address = email.get("sender", {}).get("address", "未知地址")
                    received_time = email.get("receivedDateTime", "未知时间")
                    is_read = email.get("isRead", "未知")
                    
                    self.logger.info(f"[{account_id}] 邮件 {i+1}/{len(emails)}:")
                    self.logger.info(f"  ID: {email_id}")
                    self.logger.info(f"  主题: {subject}")
                    self.logger.info(f"  发件人: {sender_name} <{sender_address}>")
                    self.logger.info(f"  接收时间: {received_time}")
                    self.logger.info(f"  已读状态: {is_read}")
                    
                    # 使用延时回复集成器处理邮件（如果可用）
                    if delayed_reply_integrator:
                        try:
                            self.logger.info(f"[{account_id}] 使用延时回复集成器处理邮件...")
                            result = delayed_reply_integrator.process_email(email)
                            
                            if result.get("success"):
                                strategy = result.get("strategy", {})
                                execution = result.get("execution", {})
                                strategy_type = strategy.get("strategy", "unknown")
                                action = execution.get("action", "unknown")
                                
                                self.logger.info(f"[{account_id}] 延时回复处理成功 - 策略: {strategy_type}, 动作: {action}")
                                
                                if strategy_type == "immediate" and action == "immediate_reply":
                                    # 立即回复，需要发送邮件
                                    if email_id and email_id != "未知ID":
                                        reply = email_handler.process_incoming_email(email)
                                        if reply:
                                            self.logger.info(f"[{account_id}] 生成回复内容，长度: {len(reply)} 字符")
                                            if outlook_service.reply_to_email(email_id, reply):
                                                self.logger.info(f"[{account_id}] 立即回复已发送: {email_id}")
                                            else:
                                                self.logger.warning(f"[{account_id}] 立即回复发送失败: {email_id}")
                                        else:
                                            self.logger.warning(f"[{account_id}] 无法生成回复内容")
                                    else:
                                        self.logger.warning(f"[{account_id}] 邮件ID无效，无法回复")
                                
                                elif strategy_type == "scheduled" and action == "added_to_queue":
                                    # 邮件已加入队列，安排定时回复
                                    queue_id = execution.get("queue_id")
                                    task_id = execution.get("task_id")
                                    scheduled_time = strategy.get("scheduled_time")
                                    self.logger.info(f"[{account_id}] 邮件已安排延时回复，队列ID: {queue_id}, 任务ID: {task_id}, 时间: {scheduled_time}")
                                
                                else:
                                    # 其他处理结果
                                    self.logger.info(f"[{account_id}] 邮件处理完成: {action}")
                                    
                            else:
                                # 延时回复系统处理失败，回退到原有逻辑
                                error_msg = result.get('error', 'unknown error')
                                self.logger.warning(f"[{account_id}] 延时回复系统处理失败，使用原有逻辑: {error_msg}")
                                self._process_email_with_legacy_logic(email_handler, outlook_service, email, account_id)
                                
                        except Exception as e:
                            self.logger.error(f"[{account_id}] 延时回复处理异常，使用原有逻辑: {e}", exc_info=True)
                            self._process_email_with_legacy_logic(email_handler, outlook_service, email, account_id)
                    else:
                        # 没有延时回复集成器，使用原有逻辑
                        self.logger.info(f"[{account_id}] 未找到延时回复集成器，使用原有逻辑处理")
                        self._process_email_with_legacy_logic(email_handler, outlook_service, email, account_id)
                
                if len(emails) == 0:
                    self.logger.info(f"[{account_id}] 未找到新邮件")
                else:
                    self.logger.info(f"[{account_id}] 邮件检查完成，处理了 {len(emails)} 封邮件")
                
            except Exception as e:
                self.logger.error(f"[{account_id}] 邮件检查失败: {e}", exc_info=True)
                # 记录更详细的错误信息
                import traceback
                error_details = traceback.format_exc()
                self.logger.error(f"[{account_id}] 错误详情:\n{error_details}")

    def _process_email_with_legacy_logic(self, email_handler, outlook_service, email, account_id):
        """使用原有逻辑处理邮件"""
        try:
            reply = email_handler.process_incoming_email(email)
            
            if reply:
                email_id = email.get("id")
                if email_id and outlook_service.reply_to_email(email_id, reply):
                    self.logger.info(f"[{account_id}] 邮件回复已发送: {email_id}")
                else:
                    self.logger.warning(f"[{account_id}] 邮件回复发送失败: {email_id}")
        except Exception as e:
            self.logger.error(f"[{account_id}] 原有逻辑处理邮件失败: {e}")

    def _send_proactive_email(self):
        """为每个账户发送主动邮件"""
        self.logger.info("开始为所有账户发送主动邮件...")
        
        for account_id, components in self.account_components.items():
            self.logger.info(f"处理账户: {account_id}")
            try:
                account = components["account"]
                outlook_service = components["outlook_service"]
                email_handler = components["email_handler"]
                
                # 在简化模型中，使用user_email作为收件人，白名单功能已移除
                if not account.user_email:
                    self.logger.warning(f"[{account_id}] 收件邮箱(user_email)未设置，跳过主动发送")
                    continue
                
                # 使用user_email作为收件人
                recipient = account.user_email
                
                # 生成邮件
                subject, body = email_handler.generate_proactive_email(recipient)
                
                # 发送邮件
                if outlook_service.send_email(recipient, subject, body):
                    self.logger.info(f"[{account_id}] 主动邮件发送成功: {recipient}")
                else:
                    self.logger.error(f"[{account_id}] 主动邮件发送失败: {recipient}")
                
            except Exception as e:
                self.logger.error(f"[{account_id}] 主动邮件发送失败: {e}", exc_info=True)

    def _check_festivals(self):
        """检查节日并为每个账户发送问候"""
        self.logger.info("检查节日...")
        
        try:
            # 获取今天的节日（全局）
            festivals = self.lunar_calendar.get_today_festivals()
            
            lunar_fests = festivals.get("lunar_festivals", [])
            solar_fests = festivals.get("solar_festivals", [])
            
            all_fests = lunar_fests + solar_fests
            
            if not all_fests:
                self.logger.info("今天没有节日")
                return
            
            # 为每个账户处理
            for account_id, components in self.account_components.items():
                self.logger.info(f"为账户 {account_id} 发送节日问候")
                account = components["account"]
                outlook_service = components["outlook_service"]
                email_handler = components["email_handler"]
                
                # 在简化模型中，使用user_email作为收件人，白名单功能已移除
                if not account.user_email:
                    self.logger.warning(f"[{account_id}] 收件邮箱(user_email)未设置，跳过节日问候")
                    continue
                
                # 使用user_email作为收件人
                recipients = [account.user_email]
                
                # 为每个节日和每个收件人发送问候
                for festival in all_fests:
                    festival_name = festival.get("name")
                    priority = festival.get("priority", "medium")
                    
                    self.logger.info(f"[{account_id}] 发送节日问候: {festival_name} (优先级: {priority})")
                    
                    for recipient in recipients:
                        subject, body = email_handler.process_festival_greeting(festival_name, recipient)
                        
                        if outlook_service.send_email(recipient, subject, body):
                            self.logger.info(f"[{account_id}] 节日问候发送成功: {recipient}")
                        else:
                            self.logger.error(f"[{account_id}] 节日问候发送失败: {recipient}")
            
        except Exception as e:
            self.logger.error(f"节日检查失败: {e}", exc_info=True)

    def _check_special_dates(self):
        """检查特殊日期并为每个账户发送邮件"""
        self.logger.info("开始检查特殊日期...")
        
        for account_id, components in self.account_components.items():
            self.logger.info(f"为账户 {account_id} 检查特殊日期")
            try:
                account = components["account"]
                outlook_service = components["outlook_service"]
                email_handler = components["email_handler"]
                persona_engine = components["persona_engine"]
                memory_manager = components["memory_manager"]
                
                # 创建该账户的特殊日期检测器
                from src.utils.special_date_checker import SpecialDateChecker
                special_date_checker = SpecialDateChecker(
                    persona_engine=persona_engine,
                    memory_manager=memory_manager
                )
                
                # 在简化模型中，使用user_email作为收件人，白名单功能已移除
                if not account.user_email:
                    self.logger.warning(f"[{account_id}] 收件邮箱(user_email)未设置，跳过特殊日期检查")
                    continue
                
                # 使用user_email作为收件人
                recipients = [account.user_email]
                
                # 检查今天的特殊日期（基于该账户的人设和记忆）
                matched_dates = special_date_checker.check_date()
                
                if not matched_dates:
                    self.logger.info(f"[{account_id}] 今天没有特殊日期")
                    continue
                
                self.logger.info(f"[{account_id}] 今天有 {len(matched_dates)} 个特殊日期")
                
                # 为每个收件人发送邮件
                for recipient in recipients:
                    # 获取该用户相关的特殊日期
                    user_matched_dates = special_date_checker.check_date_for_user(recipient)
                    all_dates = matched_dates + user_matched_dates  # 合并
                    
                    if not all_dates:
                        continue
                    
                    # 为每个特殊日期发送邮件
                    for date_info in all_dates:
                        date_name = date_info.get("name", "特殊日子")
                        self.logger.info(f"[{account_id}] 为 {recipient} 发送特殊日期邮件: {date_name}")
                        
                        subject, body = email_handler.process_special_date_greeting(date_info, recipient)
                        
                        if outlook_service.send_email(recipient, subject, body):
                            self.logger.info(f"[{account_id}] 特殊日期邮件发送成功: {recipient} - {date_name}")
                        else:
                            self.logger.error(f"[{account_id}] 特殊日期邮件发送失败: {recipient} - {date_name}")
                
                self.logger.info(f"[{account_id}] 特殊日期检查完成")
                
            except Exception as e:
                self.logger.error(f"[{account_id}] 特殊日期检查失败: {e}", exc_info=True)

    def _process_queue(self):
        """处理所有账户的邮件队列"""
        self.logger.info("开始处理所有账户的邮件队列...")
        
        for account_id, components in self.account_components.items():
            self.logger.info(f"处理账户队列: {account_id}")
            try:
                email_handler = components["email_handler"]
                outlook_service = components["outlook_service"]
                
                # 处理队列中的到期邮件
                processed_count = email_handler.process_queue()
                
                if processed_count > 0:
                    self.logger.info(f"[{account_id}] 队列处理完成，发送了 {processed_count} 封回复")
                else:
                    self.logger.debug(f"[{account_id}] 队列中没有到期邮件")
                
                # 获取队列统计信息
                stats = email_handler.get_queue_stats()
                if stats:
                    self.logger.debug(f"[{account_id}] 队列统计: {stats}")
                
            except Exception as e:
                self.logger.error(f"[{account_id}] 队列处理失败: {e}", exc_info=True)
    
    def _health_check(self):
        """健康检查（包括所有账户）"""
        try:
            # 收集所有账户的服务状态
            accounts_status = {}
            deepseek_any_available = False
            mcp_any_available = False
            
            for account_id, components in self.account_components.items():
                deepseek_ok = components["deepseek_service"].check_api_status() if components["deepseek_service"] else False
                mcp_ok = components["mcp_service"].available if components["mcp_service"] else False
                outlook_ok = components["outlook_service"] is not None
                
                accounts_status[account_id] = {
                    "deepseek": deepseek_ok,
                    "mcp": mcp_ok,
                    "outlook": outlook_ok,
                    "status": "active"
                }
                
                if deepseek_ok:
                    deepseek_any_available = True
                if mcp_ok:
                    mcp_any_available = True
                    
                if not outlook_ok:
                    self.logger.warning(f"[{account_id}] Outlook服务不可用")
            
            # 添加失败账户的状态
            for failed in self.failed_accounts:
                account_id = failed["account_id"]
                accounts_status[account_id] = {
                    "deepseek": False,
                    "mcp": False,
                    "outlook": False,
                    "status": "failed",
                    "error_type": failed["error_type"],
                    "error_message": failed["error_message"][:100],  # 截断以避免日志过长
                    "component": failed["component"]
                }
            
            components_status = {
                "deepseek_any": deepseek_any_available,
                "mcp_any": mcp_any_available,
                "scheduler": self.scheduler.running if self.scheduler else False,
                "accounts": accounts_status,
                "failed_accounts_count": len(self.failed_accounts),
                "active_accounts_count": len(self.account_components)
            }
            
            self.logger.info(f"健康检查: {len(self.account_components)} 个活跃账户, {len(self.failed_accounts)} 个失败账户")
            self.logger.debug(f"健康检查详情: {components_status}")
            
            # 全局警告
            if not deepseek_any_available:
                self.logger.warning("所有账户的DeepSeek API均不可用")
            if not mcp_any_available:
                self.logger.debug("所有账户的MCP服务均不可用")
            if self.failed_accounts:
                self.logger.warning(f"有 {len(self.failed_accounts)} 个账户初始化失败，这些账户将不会处理邮件")
                
        except Exception as e:
            self.logger.error(f"健康检查失败: {e}")

    def _signal_handler(self, signum, frame):
        """信号处理"""
        self.logger.info(f"收到信号 {signum}，准备关闭...")
        self.stop()


def main():
    """主函数"""
    # 解析命令行参数
    import argparse
    parser = argparse.ArgumentParser(description="基于人设的自动邮件助手")
    parser.add_argument("--config", "-c", default=None, help="配置文件目录")
    parser.add_argument("--test", "-t", action="store_true", help="测试模式")
    args = parser.parse_args()
    
    try:
        # 创建助手实例
        assistant = EmailPersonaAssistant(args.config)
        
        if args.test:
            # 测试模式
            print("测试模式：检查组件初始化...")
            print("所有组件初始化成功")
            return 0
        
        # 启动助手
        assistant.start()
        
    except Exception as e:
        logging.error(f"助手启动失败: {e}", exc_info=True)
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main())