#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
邮件处理核心
负责邮件收发、过滤、生成回复等核心逻辑
"""

import logging
import re
import time
import json
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta
import sqlite3
import os

from .queue_manager import QueueManager
from .reply_scheduler import ReplyScheduler
from .interruption_handler import InterruptionHandler
from .prompt_builder import PromptBuilder
from .delayed_reply_integrator import DelayedReplyIntegrator
# 修复导入问题：使用更灵活的方法
import sys
import os

# 尝试多种导入方式
def import_lunar_calendar():
    """导入LunarCalendar"""
    try:
        # 方式1：尝试从 src.utils 导入
        from src.utils.lunar_calendar import LunarCalendar
        return LunarCalendar
    except ImportError:
        try:
            # 方式2：尝试从 ..utils 导入（相对导入）
            from ..utils.lunar_calendar import LunarCalendar
            return LunarCalendar
        except ImportError:
            try:
                # 方式3：尝试从 utils 导入（如果 sys.path 已设置）
                from utils.lunar_calendar import LunarCalendar
                return LunarCalendar
            except ImportError:
                # 方式4：尝试直接添加路径并导入
                # 获取当前文件的目录
                current_dir = os.path.dirname(os.path.abspath(__file__))
                # 获取项目根目录（src的父目录）
                project_root = os.path.dirname(current_dir)
                # 添加 utils 目录到 sys.path
                utils_path = os.path.join(project_root, "utils")
                if utils_path not in sys.path:
                    sys.path.insert(0, utils_path)
                # 再次尝试导入
                from lunar_calendar import LunarCalendar
                return LunarCalendar

def import_special_date_checker():
    """导入SpecialDateChecker"""
    try:
        # 方式1：尝试从 src.utils 导入
        from src.utils.special_date_checker import SpecialDateChecker
        return SpecialDateChecker
    except ImportError:
        try:
            # 方式2：尝试从 ..utils 导入（相对导入）
            from ..utils.special_date_checker import SpecialDateChecker
            return SpecialDateChecker
        except ImportError:
            try:
                # 方式3：尝试从 utils 导入（如果 sys.path 已设置）
                from utils.special_date_checker import SpecialDateChecker
                return SpecialDateChecker
            except ImportError:
                # 方式4：尝试直接添加路径并导入
                # 获取当前文件的目录
                current_dir = os.path.dirname(os.path.abspath(__file__))
                # 获取项目根目录（src的父目录）
                project_root = os.path.dirname(current_dir)
                # 添加 utils 目录到 sys.path
                utils_path = os.path.join(project_root, "utils")
                if utils_path not in sys.path:
                    sys.path.insert(0, utils_path)
                # 再次尝试导入
                from special_date_checker import SpecialDateChecker
                return SpecialDateChecker

# 动态导入类
LunarCalendar = import_lunar_calendar()
SpecialDateChecker = import_special_date_checker()

logger = logging.getLogger(__name__)


class EmailHandler:
    def __init__(self, config_dir: str, persona_engine, memory_manager, outlook_service, deepseek_service, whitelist_path: str = None, account_id: str = "default", enable_queue: bool = True, enable_delayed_reply: bool = True):
        """
        初始化邮件处理器
        
        Args:
            config_dir: 配置文件目录
            persona_engine: 人设引擎实例
            memory_manager: 记忆管理器实例
            outlook_service: Outlook服务实例
            deepseek_service: DeepSeek服务实例
            whitelist_path: 白名单文件路径，如为None则使用config_dir下的senders.txt
            account_id: 账户标识符，用于区分多账户队列
            enable_queue: 是否启用排队功能，如为False则立即回复
            enable_delayed_reply: 是否启用延时回复系统，如为True则使用新的延时回复逻辑
        """
        self.config_dir = config_dir
        self.persona = persona_engine
        self.memory = memory_manager
        self.outlook = outlook_service
        self.deepseek = deepseek_service
        self.account_id = account_id
        self.enable_queue = enable_queue
        self.enable_delayed_reply = enable_delayed_reply
        
        # 白名单路径
        self.whitelist_path = whitelist_path if whitelist_path else os.path.join(config_dir, "senders.txt")
        
        # 加载白名单
        self.whitelist = self._load_whitelist()
        
        # 初始化延时回复集成器
        self.delayed_reply_integrator = None
        if self.enable_delayed_reply:
            try:
                # 获取数据库路径
                db_path = getattr(memory_manager, 'db_path', None)
                if not db_path:
                    # 构造数据库路径
                    db_name = f"email_history_{account_id}.db" if account_id != "default" else "email_history.db"
                    db_path = os.path.join(config_dir, "../data", db_name)
                
                # 初始化延时回复集成器
                self.delayed_reply_integrator = DelayedReplyIntegrator(
                    db_path=db_path,
                    config_dir=config_dir,
                    persona_engine=persona_engine,
                    deepseek_service=deepseek_service
                )
                logger.info(f"延时回复系统已启用，账户: {account_id}")
            except Exception as e:
                logger.error(f"延时回复系统初始化失败: {e}，将回退到传统队列模式")
                self.enable_delayed_reply = False
        
        # 初始化队列相关组件（传统队列，用于向后兼容）
        self.queue_manager = None
        self.reply_scheduler = None
        self.interruption_handler = None
        
        if self.enable_queue and not self.enable_delayed_reply:
            try:
                # 获取记忆管理器的数据库路径
                db_path = getattr(memory_manager, 'db_path', None)
                if db_path:
                    self.queue_manager = QueueManager(db_path, account_id)
                else:
                    # 回退：构造数据库路径
                    db_name = f"email_history_{account_id}.db" if account_id != "default" else "email_history.db"
                    db_path = os.path.join(config_dir, "../data", db_name)
                    self.queue_manager = QueueManager(db_path, account_id)
                
                self.reply_scheduler = ReplyScheduler(persona_engine, deepseek_service)
                self.interruption_handler = InterruptionHandler(deepseek_service, persona_engine)
                logger.info(f"传统排队功能已启用，账户: {account_id}")
            except Exception as e:
                logger.error(f"队列组件初始化失败: {e}，将回退到立即回复模式")
                self.enable_queue = False
        
        # 初始化提示词构建器
        try:
            festivals_config_path = os.path.join(self.config_dir, "festivals.json")
            self.lunar_calendar = LunarCalendar(festivals_config_path)
            self.special_date_checker = SpecialDateChecker(self.persona, self.memory)
            self.prompt_builder = PromptBuilder(
                persona_engine=self.persona,
                memory_manager=self.memory,
                lunar_calendar=self.lunar_calendar,
                special_date_checker=self.special_date_checker
            )
            logger.debug("提示词构建器初始化成功")
        except Exception as e:
            logger.warning(f"提示词构建器初始化失败: {e}，将使用旧版提示词")
            self.prompt_builder = None
        
        # 发送频率控制
        self._last_send_time = None
        self._min_send_interval = 30  # 最小发送间隔（秒），避免触发反垃圾邮件
        self._max_emails_per_hour = 20  # 每小时最大发送数量
        self._send_count_last_hour = 0
        self._send_count_reset_time = time.time()
        
        # 反垃圾邮件错误处理
        self._spam_error_count = 0
        self._last_spam_error_time = None
        self._spam_error_cooldown = 3600  # 反垃圾邮件错误冷却时间（秒）
        
        logger.info(f"邮件处理器初始化完成，白名单数量: {len(self.whitelist)}，路径: {self.whitelist_path}，排队功能: {'启用' if self.enable_queue else '禁用'}，延时回复系统: {'启用' if self.enable_delayed_reply else '禁用'}")

    def _load_whitelist(self) -> List[str]:
        """加载发件人白名单"""
        try:
            with open(self.whitelist_path, 'r', encoding='utf-8') as f:
                emails = [line.strip() for line in f if line.strip() and not line.startswith('#')]
            return emails
        except FileNotFoundError:
            logger.warning(f"白名单文件不存在: {self.whitelist_path}")
            return []

    def _extract_sender_email(self, sender: Any) -> str:
        """
        从发件人数据结构中提取邮箱地址（支持多种数据结构）
        
        Args:
            sender: 发件人数据，可以是dict、str或其他类型
            
        Returns:
            提取到的邮箱地址，如果无法提取则返回空字符串
        """
        try:
            # 记录原始sender类型用于调试
            logger.debug(f"发件人数据提取调试 - 原始sender类型: {type(sender)}, 值预览: {str(sender)[:100]}...")
            
            if isinstance(sender, dict):
                # 方式1: Graph API结构
                if "emailAddress" in sender and isinstance(sender["emailAddress"], dict):
                    email = sender["emailAddress"].get("address", "")
                    if email:
                        logger.debug(f"[OK] 提取发件人地址（Graph API结构）: {email}")
                        return email
                
                # 方式2: Outlook COM结构
                if "address" in sender:
                    email = sender.get("address", "")
                    if email:
                        logger.debug(f"[OK] 提取发件人地址（Outlook COM结构）: {email}")
                        return email
                
                # 方式3: 其他可能的结构
                if "email" in sender:
                    email = sender.get("email", "")
                    if email:
                        logger.debug(f"[OK] 提取发件人地址（email字段）: {email}")
                        return email
                
                # 方式4: 尝试从其他字段提取
                for key in ["Email", "emailAddress", "EmailAddress", "mail", "Mail"]:
                    if key in sender:
                        email = sender.get(key, "")
                        if email and isinstance(email, str) and "@" in email:
                            logger.debug(f"[OK] 提取发件人地址（{key}字段）: {email}")
                            return email
            
            # 方式5: 直接是字符串
            elif isinstance(sender, str):
                if "@" in sender:
                    logger.debug(f"[OK] 提取发件人地址（字符串）: {sender}")
                    return sender
            
            # 方式6: 其他类型，尝试转换为字符串
            elif sender is not None:
                # 尝试转换为字符串并检查是否包含@
                sender_str = str(sender)
                if "@" in sender_str:
                    logger.debug(f"[OK] 提取发件人地址（转换字符串）: {sender_str}")
                    return sender_str
        
        except Exception as e:
            logger.error(f"[ERROR] 提取发件人地址时发生异常: {e}")
            logger.debug(f"异常详情 - sender类型: {type(sender)}")
        
        # 无法提取
        logger.warning(f"[WARN] 无法从发件人数据中提取邮箱地址: {type(sender)} - {sender}")
        return ""

    def _extract_email_body(self, email_data: Dict[str, Any]) -> str:
        """
        从邮件数据中提取正文内容（支持多种数据结构）
        
        Args:
            email_data: 邮件数据字典
            
        Returns:
            提取到的正文内容，如果无法提取则返回空字符串
        """
        try:
            # 防御性检查：确保email_data不为None
            if email_data is None:
                logger.warning("[WARN] email_data为None，无法提取邮件正文")
                return ""
            
            # 确保email_data是字典类型
            if not isinstance(email_data, dict):
                logger.warning(f"[WARN] email_data不是字典类型: {type(email_data)}，无法提取邮件正文")
                return ""
            
            body = email_data.get("body", "")
            
            # 记录原始body类型用于调试
            logger.debug(f"邮件正文提取调试 - 原始body类型: {type(body)}, 值预览: {str(body)[:100] if body else 'None'}...")
            
            if isinstance(body, dict):
                # 方式1: 标准字典结构
                content = body.get("content", "")
                if content:
                    logger.debug(f"[OK] 提取邮件正文（字典结构）成功: 长度 {len(content)} 字符")
                    return content
                
                # 方式2: 其他可能的键
                for key in ["body", "text", "html", "plain", "contentText", "Content", "Body"]:
                    if key in body:
                        content = body.get(key, "")
                        if content:
                            logger.debug(f"[OK] 提取邮件正文（{key}字段）成功: 长度 {len(content)} 字符")
                            return content
                
                # 如果字典为空或没有找到内容
                logger.warning(f"⚠️ 邮件正文字典结构但未找到内容字段: 可用键: {list(body.keys())}")
                return ""
            
            elif isinstance(body, str):
                # 直接是字符串
                logger.debug(f"[OK] 提取邮件正文（字符串）成功: 长度 {len(body)} 字符")
                return body
            
            elif body is None:
                logger.warning("[WARN] 邮件正文为None")
                return ""
            
            else:
                # 其他类型，尝试转换为字符串
                logger.warning(f"[WARN] 邮件正文为未知类型: {type(body)}，尝试转换为字符串")
                return str(body)
                
        except Exception as e:
            logger.error(f"[ERROR] 提取邮件正文时发生异常: {e}")
            # 记录更多调试信息
            try:
                if email_data and isinstance(email_data, dict):
                    logger.debug(f"异常详情 - email_data keys: {list(email_data.keys())}")
                else:
                    logger.debug(f"异常详情 - email_data类型: {type(email_data)}")
            except:
                logger.debug("异常详情 - 无法获取email_data信息")
            return ""

    def _filter_subject_line(self, content: str) -> str:
        """
        过滤内容中的主题行标记
        
        支持多种主题行格式变体：
        1. 中文：主题：、主题:、主题、标题：、标题:、标题
        2. 英文：Subject:、Subject、Topic:、Topic
        3. 可能包含加粗标记：**主题：**、**Subject:** 等
        4. 可能包含空格和特殊字符
        
        Args:
            content: 原始内容
            
        Returns:
            过滤后的内容，移除主题行标记
        """
        if not content:
            return content
        
        lines = content.split('\n')
        filtered_lines = []
        
        # 定义主题行模式（正则表达式）
        subject_patterns = [
            # 中文模式（包含冒号、全角冒号或无冒号）
            r'^\s*\**\s*主题[:：]\s*\**\s*',
            r'^\s*\**\s*主题\s*\**\s*',
            r'^\s*\**\s*标题[:：]\s*\**\s*',
            r'^\s*\**\s*标题\s*\**\s*',
            # 英文模式
            r'^\s*\**\s*Subject:\s*\**\s*',
            r'^\s*\**\s*Subject\s*\**\s*',
            r'^\s*\**\s*Topic:\s*\**\s*',
            r'^\s*\**\s*Topic\s*\**\s*',
            # 混合模式（可能包含中英文）
            r'^\s*\**\s*主题\s*\(Subject\)[:：]?\s*\**\s*',
            r'^\s*\**\s*标题\s*\(Title\)[:：]?\s*\**\s*',
        ]
        
        for line in lines:
            original_line = line
            line_stripped = line.strip()
            
            # 检查是否匹配任何主题行模式
            is_subject_line = False
            cleaned_line = line
            
            for pattern in subject_patterns:
                if re.match(pattern, line_stripped, re.IGNORECASE):
                    is_subject_line = True
                    # 移除匹配的模式
                    cleaned_line = re.sub(pattern, '', line, flags=re.IGNORECASE)
                    # 移除加粗标记（如果还有剩余）
                    cleaned_line = cleaned_line.replace("**", "")
                    break
            
            # 如果没有匹配模式，但包含主题行关键词，也尝试清理
            if not is_subject_line:
                # 检查是否包含主题行关键词（不一定是行首）
                subject_keywords = ['主题', '标题', 'Subject', 'Topic']
                line_lower = line.lower()
                for keyword in subject_keywords:
                    if keyword.lower() in line_lower:
                        # 尝试清理关键词及其后的冒号
                        # 移除加粗标记
                        cleaned_line = line.replace("**", "")
                        # 移除主题关键词和冒号
                        cleaned_line = re.sub(rf'{keyword}[:：]?\s*', '', cleaned_line, flags=re.IGNORECASE)
                        # 如果清理后与原始行不同，说明是主题行
                        if cleaned_line != line:
                            is_subject_line = True
                            break
            
            if is_subject_line:
                # 清理后的行如果还有内容，保留
                cleaned_line = cleaned_line.strip()
                if cleaned_line:
                    filtered_lines.append(cleaned_line)
                # 记录日志
                logger.debug(f"过滤主题行: '{original_line[:50]}...' -> '{cleaned_line[:50]}...'")
            else:
                filtered_lines.append(line)
        
        filtered_content = '\n'.join(filtered_lines).strip()
        
        # 额外检查：如果过滤后内容为空，返回原始内容
        if not filtered_content:
            return content
        
        return filtered_content
    
    def _clean_subject(self, subject: str) -> str:
        """
        清理邮件主题中的回复前缀
        
        移除常见的回复前缀，如：
        - 中文：回复：, Re:, 答复：, 回覆：, 【回复】, [回复]
        - 英文：Re:, Fw:, Fwd:, Reply:, Response:
        
        Args:
            subject: 原始邮件主题
            
        Returns:
            清理后的邮件主题
        """
        if not subject:
            return subject
        
        # 定义回复前缀模式（按优先级排序）
        reply_prefixes = [
            # 中文前缀
            r'^回复[:：]\s*',
            r'^答复[:：]\s*',
            r'^回覆[:：]\s*',
            r'^【回复】\s*',
            r'^\[回复\]\s*',
            r'^\(回复\)\s*',
            # 英文前缀
            r'^Re:\s*',
            r'^RE:\s*',
            r'^re:\s*',
            r'^Fw:\s*',
            r'^FW:\s*',
            r'^Fwd:\s*',
            r'^FWD:\s*',
            r'^Reply:\s*',
            r'^Response:\s*',
            # 混合前缀（可能有多层）
            r'^Re:\s*回复[:：]\s*',
            r'^回复[:：]\s*Re:\s*',
            r'^Fw:\s*转发[:：]\s*',
        ]
        
        cleaned_subject = subject
        for pattern in reply_prefixes:
            # 使用正则表达式移除前缀
            cleaned_subject = re.sub(pattern, '', cleaned_subject, flags=re.IGNORECASE)
        
        # 移除多余的空格
        cleaned_subject = cleaned_subject.strip()
        
        # 如果清理后为空，返回原始主题
        if not cleaned_subject:
            return subject
        
        # 记录清理日志
        if cleaned_subject != subject:
            logger.debug(f"主题清理: '{subject}' -> '{cleaned_subject}'")
        
        return cleaned_subject
    
    def _generate_reply_subject(self, original_subject: str) -> str:
        """
        生成回复邮件主题
        
        统一生成回复邮件主题，避免重复前缀。
        规则：
        1. 先清理原始主题中的回复前缀
        2. 如果清理后的主题为空或太短，使用默认主题
        3. 添加"Re: "前缀（英文格式，符合邮件客户端惯例）
        
        Args:
            original_subject: 原始邮件主题
            
        Returns:
            生成的回复邮件主题
        """
        if not original_subject:
            return "Re: 邮件回复"
        
        # 清理原始主题中的回复前缀
        cleaned_subject = self._clean_subject(original_subject)
        
        # 如果清理后主题为空或太短，使用默认主题
        if not cleaned_subject or len(cleaned_subject.strip()) < 2:
            cleaned_subject = "邮件回复"
        
        # 检查清理后的主题是否已经以"Re: "开头（避免重复）
        cleaned_subject_stripped = cleaned_subject.strip()
        if cleaned_subject_stripped.lower().startswith("re: "):
            # 已经包含Re:前缀，直接返回
            return cleaned_subject_stripped
        
        # 添加"Re: "前缀
        reply_subject = f"Re: {cleaned_subject_stripped}"
        
        logger.debug(f"生成回复主题: '{original_subject}' -> '{reply_subject}'")
        return reply_subject
    
    def _filter_timestamps(self, content: str) -> str:
        """
        过滤内容中的时间戳信息
        
        Args:
            content: 原始内容
            
        Returns:
            过滤后的内容，移除时间戳标记（如"[当前时间]"、"当前时间："等）
        """
        if not content:
            return content
        
        lines = content.split('\n')
        filtered_lines = []
        
        # 时间戳模式
        timestamp_patterns = [
            r'^\[当前时间\]$',
            r'^当前时间[:：]\s*.*$',
            r'^时间[:：]\s*.*$',
            r'^时间戳[:：]\s*.*$',
            r'^\(发送于.*\)$',
            r'^发送时间[:：]\s*.*$',
            r'^于\d{4}年\d{1,2}月\d{1,2}日.*$',
            r'^\d{4}[-/]\d{1,2}[-/]\d{1,2}.*$',
        ]
        
        # 时间戳关键词（短行中包含这些关键词很可能是时间戳）
        timestamp_keywords = ['当前时间', '时间戳', '发送于', '发送时间', '于', '时间：', '时间:', 'timestamp']
        
        for line in lines:
            line_stripped = line.strip()
            is_timestamp = False
            
            # 检查是否匹配时间戳模式
            for pattern in timestamp_patterns:
                if re.match(pattern, line_stripped, re.IGNORECASE):
                    is_timestamp = True
                    logger.debug(f"过滤时间戳行（模式匹配）: {line_stripped[:50]}...")
                    break
            
            # 检查是否包含时间戳关键词且是短行
            if not is_timestamp and len(line_stripped) < 50:
                for keyword in timestamp_keywords:
                    if keyword in line_stripped:
                        is_timestamp = True
                        logger.debug(f"过滤时间戳行（关键词匹配）: {line_stripped[:50]}...")
                        break
            
            if not is_timestamp:
                filtered_lines.append(line)
        
        filtered_content = '\n'.join(filtered_lines).strip()
        
        # 额外检查：移除结尾可能的时间戳
        if filtered_content:
            # 检查最后3行是否包含时间戳
            last_lines = filtered_content.split('\n')[-3:]
            new_last_lines = []
            for line in last_lines:
                line_stripped = line.strip()
                is_timestamp_line = False
                
                for keyword in ['当前时间', '时间戳', '发送于', '发送时间']:
                    if keyword in line_stripped:
                        is_timestamp_line = True
                        break
                
                if not is_timestamp_line:
                    new_last_lines.append(line)
            
            if len(new_last_lines) < len(last_lines):
                # 重新构建内容，排除时间戳行
                all_lines = filtered_content.split('\n')
                filtered_content = '\n'.join(all_lines[:-len(last_lines)] + new_last_lines).strip()
        
        return filtered_content

    def _check_send_frequency(self) -> Tuple[bool, str]:
        """
        检查发送频率是否在限制范围内
        
        Returns:
            (是否允许发送, 原因说明)
        """
        current_time = time.time()
        
        # 检查最小发送间隔
        if self._last_send_time is not None:
            time_since_last_send = current_time - self._last_send_time
            if time_since_last_send < self._min_send_interval:
                wait_time = self._min_send_interval - time_since_last_send
                return False, f"发送频率过高，请等待 {wait_time:.1f} 秒后再试"
        
        # 检查每小时发送限制
        if current_time - self._send_count_reset_time > 3600:  # 超过1小时，重置计数器
            self._send_count_last_hour = 0
            self._send_count_reset_time = current_time
        
        if self._send_count_last_hour >= self._max_emails_per_hour:
            time_to_reset = 3600 - (current_time - self._send_count_reset_time)
            return False, f"已达到每小时发送限制 ({self._max_emails_per_hour}封)，请等待 {time_to_reset:.0f} 秒"
        
        # 检查反垃圾邮件错误冷却
        if self._last_spam_error_time is not None:
            time_since_spam_error = current_time - self._last_spam_error_time
            if time_since_spam_error < self._spam_error_cooldown:
                wait_time = self._spam_error_cooldown - time_since_spam_error
                return False, f"反垃圾邮件错误冷却中，请等待 {wait_time:.0f} 秒"
        
        return True, "频率检查通过"

    def _record_send_attempt(self, success: bool, error_message: str = ""):
        """
        记录发送尝试
        
        Args:
            success: 是否发送成功
            error_message: 错误信息（如果发送失败）
        """
        current_time = time.time()
        
        if success:
            # 更新发送时间
            self._last_send_time = current_time
            
            # 更新发送计数器
            if current_time - self._send_count_reset_time > 3600:
                self._send_count_last_hour = 1
                self._send_count_reset_time = current_time
            else:
                self._send_count_last_hour += 1
            
            # 重置反垃圾邮件错误计数（如果连续成功）
            if self._spam_error_count > 0:
                self._spam_error_count = 0
                logger.info("[OK] 连续发送成功，重置反垃圾邮件错误计数")
        else:
            # 检查是否是反垃圾邮件错误
            error_lower = error_message.lower()
            spam_keywords = ["spam", "suspend", "verdict", "wascl", "antispam", "垃圾邮件"]
            is_spam_error = any(keyword in error_lower for keyword in spam_keywords)
            
            if is_spam_error:
                self._spam_error_count += 1
                self._last_spam_error_time = current_time
                
                # 根据错误次数调整冷却时间（指数退避）
                if self._spam_error_count >= 3:
                    self._spam_error_cooldown = 7200  # 2小时
                elif self._spam_error_count >= 2:
                    self._spam_error_cooldown = 1800  # 30分钟
                
                logger.warning(f"[WARN] 反垃圾邮件错误计数: {self._spam_error_count}，冷却时间: {self._spam_error_cooldown}秒")
            else:
                # 非反垃圾邮件错误，轻微增加冷却时间
                self._spam_error_cooldown = min(self._spam_error_cooldown + 300, 3600)  # 最多1小时

    def _handle_spam_error(self, email_id: str, error_message: str, queue_manager) -> str:
        """
        处理反垃圾邮件错误
        
        Args:
            email_id: 邮件ID
            error_message: 错误信息
            queue_manager: 队列管理器
            
        Returns:
            建议的操作状态
        """
        error_lower = error_message.lower()
        
        # 检测特定的反垃圾邮件错误类型
        if "suspend" in error_lower and "showtierupgrade" in error_lower:
            logger.error(f"[ERROR] 严重反垃圾邮件错误: 邮件被暂停，需要升级发件人层级")
            return "failed_spam_critical"
        elif "wascl" in error_lower and "verdict" in error_lower:
            logger.error(f"[ERROR] WASCL反垃圾邮件策略阻止: {error_message[:100]}")
            return "failed_spam_wascl"
        elif "spam" in error_lower:
            logger.warning(f"[WARN] 一般反垃圾邮件阻止: {error_message[:100]}")
            return "failed_spam_general"
        else:
            logger.warning(f"[WARN] 疑似反垃圾邮件错误: {error_message[:100]}")
            return "failed_spam_suspected"

    def _handle_send_failure(self, queue_id: int, email: Dict[str, Any], error_message: str):
        """
        处理发送失败，使用退避策略避免重复处理
        
        Args:
            queue_id: 队列记录ID
            email: 邮件数据
            error_message: 错误信息
        """
        try:
            # 获取当前重试次数（从priority字段或其他字段获取）
            # 这里我们使用一个简单的策略：每次失败后延迟更长时间
            
            # 获取当前时间
            current_time = datetime.now()
            
            # 计算退避延迟（指数退避）
            # 第一次失败：1小时后重试
            # 第二次失败：3小时后重试
            # 第三次失败：6小时后重试
            # 第四次失败：12小时后重试
            # 第五次失败：24小时后重试（最大延迟）
            
            # 从邮件中获取重试次数（如果存在）
            retry_count = email.get("retry_count", 0) if isinstance(email, dict) else 0
            
            # 增加重试次数
            retry_count += 1
            
            # 计算延迟时间（小时）
            if retry_count == 1:
                delay_hours = 1
            elif retry_count == 2:
                delay_hours = 3
            elif retry_count == 3:
                delay_hours = 6
            elif retry_count == 4:
                delay_hours = 12
            else:
                delay_hours = 24  # 最大延迟
            
            # 计算新的计划回复时间
            new_scheduled_time = current_time + timedelta(hours=delay_hours)
            
            # 更新队列状态，设置新的计划时间和重试次数
            self.queue_manager.update_status(
                queue_id,
                "pending",
                scheduled_reply_time=new_scheduled_time,
                priority=min(5, retry_count + 1)  # 使用priority字段存储重试次数（限制在1-5之间）
            )
            
            logger.warning(f"邮件 {queue_id} 发送失败，第 {retry_count} 次重试，计划 {delay_hours} 小时后重试，新时间: {new_scheduled_time}")
            
            # 如果重试次数过多，标记为需要人工干预
            if retry_count >= 5:
                logger.error(f"邮件 {queue_id} 重试次数过多（{retry_count}次），标记为需要人工干预")
                self.queue_manager.update_status(
                    queue_id,
                    "failed_retry_exceeded",
                    reply_content=f"[重试次数过多] 已尝试 {retry_count} 次发送均失败: {error_message[:200]}"
                )
                
        except Exception as e:
            logger.error(f"处理发送失败时发生异常: {e}")
            # 回退：简单地将状态重置为pending
            self.queue_manager.update_status(queue_id, "pending")

    def is_whitelisted(self, sender_email: str) -> bool:
        """
        检查发件人是否在白名单中
        
        Args:
            sender_email: 发件人邮箱
            
        Returns:
            bool: 是否在白名单中
        """
        # 规范化发件人邮箱（转换为小写，去除空格）
        normalized_sender = sender_email.strip().lower() if sender_email else ""
        
        # 如果发件人地址为空，直接返回False
        if not normalized_sender:
            logger.warning(f"发件人地址为空，无法进行白名单验证")
            return False
        
        # 简单匹配（大小写不敏感）
        for email in self.whitelist:
            normalized_email = email.strip().lower()
            if normalized_sender == normalized_email:
                logger.debug(f"白名单精确匹配: {normalized_sender} == {normalized_email}")
                return True
        
        # 支持模糊匹配（域名匹配）
        sender_domain = normalized_sender.split('@')[-1] if '@' in normalized_sender else ''
        if sender_domain:
            for email in self.whitelist:
                normalized_email = email.strip().lower()
                if normalized_email.endswith('@' + sender_domain):
                    logger.debug(f"白名单域名匹配: {normalized_sender} 域名 {sender_domain} 匹配 {normalized_email}")
                    return True
        
        logger.info(f"发件人不在白名单中: {normalized_sender} (原始: {sender_email})")
        return False

    def process_incoming_email(self, email_data: Dict[str, Any]) -> Optional[str]:
        """
        处理收到的邮件
        
        Args:
            email_data: 邮件数据，包含 subject, body, sender, received_time 等
            
        Returns:
            生成的回复内容，如果不需要回复则返回 None
        """
        try:
            # 邮件处理开始日志
            email_id = email_data.get("id", "unknown")
            sender = email_data.get("sender", {})
            
            # 使用统一的提取方法获取发件人地址
            sender_email = self._extract_sender_email(sender)
            subject = email_data.get("subject", "")
            
            logger.info(f"[EMAIL] 开始处理邮件，ID: {email_id}，发件人: {sender_email}，主题: {subject[:50]}...")
            
            # 检查发件人地址是否有效
            if not sender_email or "@" not in sender_email:
                logger.warning(f"⚠️ 无效的发件人地址: {sender_email}，跳过处理")
                return None
            
            # 检查白名单
            if not self.is_whitelisted(sender_email):
                logger.info(f"[SKIP] 发件人不在白名单中，跳过处理: {sender_email}")
                return None
            
            logger.info(f"[OK] 白名单检查通过: {sender_email}")
            
            # 使用统一的提取方法获取邮件正文
            body = self._extract_email_body(email_data)
            received_time = email_data.get("receivedDateTime", "")
            
            logger.info(f"[NOTE] 处理白名单邮件: 发件人={sender_email}, 主题={subject[:50]}...，正文长度: {len(body)}字符")
            
            # 优先使用延时回复系统
            if self.enable_delayed_reply and self.delayed_reply_integrator:
                logger.info(f"[ROCKET] 使用延时回复系统处理邮件")
                try:
                    result = self.delayed_reply_integrator.process_email(email_data)
                    logger.info(f"[OK] 延时回复系统处理完成，结果: {result.get('status', 'unknown') if isinstance(result, dict) else 'processed'}")
                    
                    # 根据结果类型返回相应的回复内容
                    if isinstance(result, dict):
                        if result.get("action") == "immediate_reply":
                            return result.get("reply_content")
                        elif result.get("action") == "scheduled_reply":
                            logger.info(f"[CALENDAR] 邮件已安排延时回复，计划时间: {result.get('scheduled_time')}")
                            return None
                        elif result.get("action") == "queued":
                            logger.info(f"[INBOX] 邮件已加入延时队列")
                            return None
                    # 如果返回的是字符串，则直接返回
                    elif isinstance(result, str):
                        return result
                    
                    # 默认返回None
                    return None
                    
                except Exception as e:
                    logger.error(f"[ERROR] 延时回复系统处理失败: {e}，将回退到传统队列逻辑")
                    # 继续执行传统队列逻辑
            
            # 如果未启用排队功能或延时回复系统不可用，使用传统队列逻辑
            if not self.enable_queue or not self.queue_manager:
                logger.info(f"[FLASH] 排队功能未启用或队列管理器未初始化，立即回复")
                reply = self._reply_immediately(email_data, sender_email, subject, body, received_time)
                logger.info(f"[OK] 邮件处理完成，已生成回复，长度: {len(reply) if reply else 0}字符")
                return reply
            
            # 检查同一发件人是否有待回复邮件
            try:
                existing_emails = self.queue_manager.get_emails_by_sender(sender_email, include_sent=False)
            except Exception as e:
                logger.error(f"[ERROR] 检查待回复邮件失败: {e}，将立即回复")
                # 队列查询失败，立即回复
                reply = self._reply_immediately(email_data, sender_email, subject, body, received_time)
                return reply
            
            if existing_emails:
                logger.info(f"[LOOP] 发现同一发件人待回复邮件: {len(existing_emails)}封，进入打断处理逻辑")
                # 处理打断逻辑
                result = self._handle_interruption(email_data, existing_emails)
                logger.info(f"[LOOP] 打断处理完成，结果: {'已处理' if result else '无回复'}")
                return result
            else:
                logger.info(f"📥 新发件人，加入队列处理")
                # 新发件人，加入队列
                result = self._add_to_queue(email_data)
                logger.info(f"📥 队列加入完成，结果: {'已加入队列' if result is None else '立即回复'}")
                return result
                
        except Exception as e:
            logger.error(f"[ERROR] 邮件处理过程中发生未预期异常: {e}")
            logger.debug(f"异常详情 - email_data keys: {list(email_data.keys()) if isinstance(email_data, dict) else 'N/A'}")
            # 记录异常但不影响其他邮件处理
            return None

    def _get_smart_salutation(self, sender_email: str, sender_name: str, context: Dict[str, Any]) -> str:
        """获取智能称呼
        
        优先级：
        1. 记忆中的用户偏好称呼
        2. 人设文件中的默认称呼
        3. 发件人名称
        4. 邮箱地址
        
        Args:
            sender_email: 发件人邮箱
            sender_name: 发件人名称
            context: 对话上下文
            
        Returns:
            合适的称呼字符串
        """
        try:
            # 1. 检查记忆中的用户偏好称呼
            if context and isinstance(context, dict):
                preferences = context.get("preferences", {})
                if isinstance(preferences, dict):
                    # 检查是否有preferred_salutation字段
                    preferred_salutation = preferences.get("preferred_salutation", "")
                    if preferred_salutation and isinstance(preferred_salutation, str) and preferred_salutation.strip():
                        logger.debug(f"使用记忆中的用户偏好称呼: {preferred_salutation}")
                        return preferred_salutation.strip()
                    
                    # 检查是否有preferred_greeting字段（旧版本兼容）
                    preferred_greeting = preferences.get("preferred_greeting", "")
                    if preferred_greeting and isinstance(preferred_greeting, str) and preferred_greeting.strip():
                        logger.debug(f"使用记忆中的用户偏好问候: {preferred_greeting}")
                        return preferred_greeting.strip()
            
            # 2. 检查人设文件中的默认称呼
            try:
                if self.persona and hasattr(self.persona, 'persona'):
                    persona_data = self.persona.persona
                    if isinstance(persona_data, dict):
                        # 检查人设中是否有默认称呼设置
                        if "default_salutation" in persona_data:
                            default_salutation = persona_data.get("default_salutation", "")
                            if default_salutation and isinstance(default_salutation, str) and default_salutation.strip():
                                logger.debug(f"使用人设中的默认称呼: {default_salutation}")
                                return default_salutation.strip()
                        
                        # 检查greeting_templates中是否有默认称呼
                        greeting_templates = persona_data.get("greeting_templates", {})
                        if isinstance(greeting_templates, dict) and "default" in greeting_templates:
                            default_greeting = greeting_templates.get("default", "")
                            if default_greeting and isinstance(default_greeting, str) and default_greeting.strip():
                                logger.debug(f"使用人设中的默认问候: {default_greeting}")
                                return default_greeting.strip()
            except Exception as e:
                logger.debug(f"从人设获取默认称呼时出错: {e}")
            
            # 3. 使用发件人名称
            if sender_name and isinstance(sender_name, str) and sender_name.strip():
                # 提取名字部分（如果有空格或特殊字符）
                name_parts = sender_name.strip().split()
                if name_parts:
                    first_name = name_parts[0]
                    # 如果是中文名，直接使用全名
                    if any('\u4e00' <= char <= '\u9fff' for char in first_name):
                        logger.debug(f"使用中文发件人名称: {sender_name.strip()}")
                        return sender_name.strip()
                    else:
                        logger.debug(f"使用发件人名字: {first_name}")
                        return first_name
            
            # 4. 使用邮箱地址的用户名部分
            if sender_email and "@" in sender_email:
                username = sender_email.split("@")[0]
                # 清理用户名中的特殊字符
                username_clean = ''.join(c for c in username if c.isalnum() or c in ['.', '_', '-'])
                if username_clean:
                    logger.debug(f"使用邮箱用户名: {username_clean}")
                    return username_clean
            
            # 5. 默认称呼
            logger.debug("使用默认称呼: 朋友")
            return "朋友"
            
        except Exception as e:
            logger.error(f"获取智能称呼时出错: {e}")
            return "朋友"
    
    def _build_reply_prompt(self, email_data: Dict[str, Any], context: Dict[str, Any]) -> str:
        """构建回复提示词"""
        try:
            # 防御性检查：确保email_data不为None
            if email_data is None:
                logger.error("[ERROR] email_data为None，无法构建回复提示词")
                return "请生成一封友好的回复邮件。邮件主题: 未知主题，邮件内容: 无内容。请用中文回复，长度300-500字。"
            
            # 确保persona不为None
            if self.persona is None:
                logger.error("[ERROR] persona为None，无法获取提示词模板")
                return "请生成一封友好的回复邮件。邮件主题: 未知主题，邮件内容: 无内容。请用中文回复，长度300-500字。"
            
            sender = email_data.get("sender", {}) if isinstance(email_data, dict) else {}
            
            # 提取发件人信息
            sender_email = self._extract_sender_email(sender)
            
            # 提取发件人名称（支持多种数据结构）
            sender_name = ""
            if isinstance(sender, dict):
                # 方式1: Graph API结构
                if "emailAddress" in sender and isinstance(sender["emailAddress"], dict):
                    sender_name = sender["emailAddress"].get("name", "")
                # 方式2: Outlook COM结构
                elif "name" in sender:
                    sender_name = sender.get("name", "")
                # 方式3: 其他可能的结构
                elif "displayName" in sender:
                    sender_name = sender.get("displayName", "")
            
            subject = email_data.get("subject", "") if isinstance(email_data, dict) else ""
            # 使用统一的提取方法获取邮件正文
            body = self._extract_email_body(email_data)
            
            # 获取智能称呼
            salutation = self._get_smart_salutation(sender_email, sender_name, context)
            
            # 基础人设提示词
            prompt = self.persona.get_prompt_template("reply")
            
            # 添加邮件上下文
            prompt += f"""

## 邮件信息
发件人: {sender_name} ({sender_email})
智能称呼: {salutation}
主题: {subject}
内容:
{body}

## 对话历史
{context.get('summary', '无历史对话') if isinstance(context, dict) else '无历史对话'}

## 要求
请生成一封友好的回复邮件，保持人设一致，回应邮件中的内容，并适当展开话题。
回复语言：中文
回复长度：300-500字
"""
            return prompt
            
        except Exception as e:
            logger.error(f"[ERROR] 构建回复提示词时发生异常: {e}")
            # 返回一个基本的提示词
            try:
                subject = email_data.get("subject", "无主题") if email_data and isinstance(email_data, dict) else "无主题"
                body_preview = self._extract_email_body(email_data)[:500] if email_data else ""
                return f"""请生成一封友好的回复邮件。
邮件主题: {subject}
邮件内容: {body_preview}
请用中文回复，长度300-500字。"""
            except:
                return "请生成一封友好的回复邮件。邮件主题: 未知主题，邮件内容: 无内容。请用中文回复，长度300-500字。"

    def generate_proactive_email(self, recipient_email: str, topic: Optional[str] = None) -> Tuple[str, str]:
        """
        生成主动发送的邮件
        
        Args:
            recipient_email: 收件人邮箱
            topic: 指定话题，如为None则自动选择
        
        Returns:
            (subject, body) 元组
        """
        # 选择话题
        if not topic:
            topic = self._select_topic(recipient_email)
        
        # 构建提示词
        if hasattr(self, 'prompt_builder') and self.prompt_builder is not None:
            # 使用动态提示词构建器
            trigger_info = {
                "trigger_type": "proactive",
                "notes": f"主动发送邮件，话题: {topic}"
            }
            prompt = self.prompt_builder.build_prompt(
                context_type="proactive",
                recipient_email=recipient_email,
                trigger_info=trigger_info
            )
        else:
            # 回退到旧逻辑
            context = self.memory.get_conversation_context(recipient_email)
            prompt = self._build_proactive_prompt(recipient_email, context, topic)
        
        # 生成内容
        content = self.deepseek.generate_response(prompt)
        
        # 提取主题和正文（简化处理）
        subject = self._extract_subject(content)
        body = content
        
        # 过滤时间戳信息
        filtered_body = self._filter_timestamps(body)
        
        # 更新记忆
        self.memory.record_conversation(
            sender_email=recipient_email,
            conversation_type="proactive",
            content_summary=f"主动发送: {topic}",
            ai_response=content[:100]
        )
        
        return subject, filtered_body

    def _build_proactive_prompt(self, recipient_email: str, context: Dict[str, Any], topic: str) -> str:
        """构建主动发送提示词"""
        prompt = self.persona.get_prompt_template("proactive")
        
        prompt += f"""

## 收件人
{recipient_email}

## 话题
{topic}

## 对话历史
{context.get('summary', '无历史对话')}

## 要求
请生成一封主动发送的邮件，分享关于{topic}的内容，表达关心和问候。
邮件应该自然、亲切，符合人设。
邮件语言：中文
邮件长度：400-600字
"""
        return prompt

    def _select_topic(self, recipient_email: str) -> str:
        """
        智能选择话题
        基于近期对话、用户偏好和人设兴趣
        """
        import random
        from collections import Counter
        
        # 1. 获取对话历史
        context = self.memory.get_conversation_context(recipient_email)
        recent_conversations = context.get("recent_conversations", [])
        
        # 2. 提取历史话题关键词（简单实现）
        historical_topics = []
        for conv in recent_conversations[-3:]:  # 最近3条对话
            content = conv.get("content", "")
            # 简单关键词提取（实际可以使用更复杂的NLP）
            if "Python" in content or "编程" in content:
                historical_topics.append("编程")
            if "旅行" in content or "旅游" in content:
                historical_topics.append("旅行")
            if "美食" in content or "吃饭" in content:
                historical_topics.append("美食")
            if "音乐" in content or "歌曲" in content:
                historical_topics.append("音乐")
            if "阅读" in content or "读书" in content:
                historical_topics.append("阅读")
            if "科技" in content or "技术" in content:
                historical_topics.append("科技")
        
        # 3. 获取用户偏好话题
        preferences = context.get("preferences", {})
        preferred_topics = preferences.get("topics_of_interest", [])
        
        # 4. 获取人设兴趣
        persona_interests = self.persona.persona.get("knowledge", {}).get("interests", ["科技", "阅读", "旅行"])
        
        # 5. 构建候选话题池，加权优先级
        candidates = []
        
        # 历史话题权重最高（如果存在）
        for topic in historical_topics:
            candidates.append((topic, 3))
        
        # 用户偏好话题权重中等
        for topic in preferred_topics:
            candidates.append((topic, 2))
        
        # 人设兴趣作为后备
        for topic in persona_interests:
            candidates.append((topic, 1))
        
        if not candidates:
            return random.choice(persona_interests)
        
        # 加权随机选择
        weighted_candidates = []
        for topic, weight in candidates:
            weighted_candidates.extend([topic] * weight)
        
        return random.choice(weighted_candidates)

    def _extract_subject(self, content: str) -> str:
        """从内容中提取主题"""
        # 简单实现：取第一行或前50个字符
        lines = content.strip().split('\n')
        first_line = lines[0].strip()
        if len(first_line) > 100:
            first_line = first_line[:100] + "..."
        return first_line or "分享与问候"

    def process_festival_greeting(self, festival_name: str, recipient_email: str) -> Tuple[str, str]:
        """
        处理节日问候邮件
        
        Args:
            festival_name: 节日名称
            recipient_email: 收件人邮箱
        
        Returns:
            (subject, body) 元组
        """
        # 构建提示词
        if hasattr(self, 'prompt_builder') and self.prompt_builder is not None:
            trigger_info = {
                "trigger_type": "festival",
                "festival_name": festival_name,
                "notes": f"节日祝福: {festival_name}"
            }
            prompt = self.prompt_builder.build_prompt(
                context_type="festival",
                recipient_email=recipient_email,
                trigger_info=trigger_info
            )
        else:
            # 回退到旧逻辑
            prompt = self.persona.get_prompt_template("festival")
            prompt += f"""

## 节日信息
节日：{festival_name}
收件人：{recipient_email}

## 要求
请生成一封节日祝福邮件，表达诚挚的节日问候。
邮件语言：中文
邮件长度：200-400字
"""
        
        content = self.deepseek.generate_response(prompt)
        subject = f"{festival_name}快乐！"
        body = content
        
        # 过滤时间戳信息
        filtered_body = self._filter_timestamps(body)
        
        return subject, filtered_body

    def process_special_date_greeting(self, date_info: Dict[str, Any], recipient_email: str) -> Tuple[str, str]:
        """
        处理特殊日期问候邮件
        
        Args:
            date_info: 特殊日期信息
            recipient_email: 收件人邮箱
        
        Returns:
            (subject, body) 元组
        """
        date_name = date_info.get("name", "特殊日子")
        
        # 构建提示词
        if hasattr(self, 'prompt_builder') and self.prompt_builder is not None:
            trigger_info = {
                "trigger_type": "special_date",
                "date_name": date_name,
                "date_info": date_info,
                "notes": f"特殊日期: {date_name}"
            }
            prompt = self.prompt_builder.build_prompt(
                context_type="special_date",
                recipient_email=recipient_email,
                trigger_info=trigger_info
            )
        else:
            # 回退到旧逻辑
            prompt = self.persona.get_prompt_template("special_date")
            date_type = date_info.get("type", "persona_rule")
            prompt += f"""

## 特殊日期信息
日期名称：{date_name}
日期类型：{date_type}
收件人：{recipient_email}

## 日期详情
{json.dumps(date_info, ensure_ascii=False, indent=2)}

## 要求
请生成一封关于{date_name}的邮件，表达关心或分享心情。
邮件应该自然、亲切，符合人设，并提及这个特殊日子的意义。
邮件语言：中文
邮件长度：300-500字
"""
        
        content = self.deepseek.generate_response(prompt)
        subject = f"关于{date_name}的问候"
        body = content
        
        # 过滤时间戳信息
        filtered_body = self._filter_timestamps(body)
        
        # 更新记忆
        self.memory.record_conversation(
            sender_email=recipient_email,
            conversation_type="special_date",
            content_summary=f"特殊日期: {date_name}",
            ai_response=content[:100]
        )
        
        return subject, filtered_body


    def _reply_immediately(self, email_data: Dict[str, Any], sender_email: str, subject: str, body: str, received_time: str) -> Optional[str]:
        """立即回复邮件（支持动态提示词）"""
        try:
            # 参数验证和防御性检查
            if email_data is None:
                logger.error("❌ email_data参数为None，无法处理立即回复")
                return "抱歉，邮件数据异常，无法处理您的请求。"
            
            if self.deepseek is None:
                logger.error("❌ DeepSeek服务未初始化，无法生成回复")
                return "抱歉，AI服务未初始化，请稍后再试。"
            
            if self.persona is None:
                logger.error("❌ 人设引擎未初始化，无法生成回复")
                return "抱歉，人设配置异常，无法处理您的请求。"
            
            logger.info(f"[ROBOT] 开始生成DeepSeek回复，发件人: {sender_email}，主题: {subject[:50]}...")
            
            # 构建提示词
            prompt = None
            try:
                if hasattr(self, 'prompt_builder') and self.prompt_builder is not None:
                    trigger_info = {
                        "trigger_type": "reply",
                        "notes": f"回复邮件: {subject}"
                    }
                    prompt = self.prompt_builder.build_prompt(
                        context_type="reply",
                        email_data=email_data,
                        trigger_info=trigger_info
                    )
                    logger.debug(f"📝 使用动态提示词构建器，提示词长度: {len(prompt)}字符")
                else:
                    # 回退到旧逻辑
                    try:
                        # 检查memory是否可用
                        if self.memory is not None:
                            context = self.memory.get_conversation_context(sender_email)
                        else:
                            logger.warning("⚠️ 记忆管理器未初始化，使用空上下文")
                            context = {}
                    except Exception as e:
                        logger.warning(f"⚠️ 获取对话上下文失败: {e}，使用空上下文")
                        context = {}
                    
                    # 构建提示词，确保email_data不为None
                    prompt = self._build_reply_prompt(email_data, context)
                    logger.debug(f"📝 使用旧版提示词构建，提示词长度: {len(prompt)}字符")
            except Exception as e:
                logger.error(f"[ERROR] 构建提示词失败: {e}")
                # 使用最基本的提示词
                prompt = f"""请生成一封友好的回复邮件。
邮件主题: {subject}
发件人: {sender_email}
请用中文回复，长度300-500字。"""
                logger.warning(f"[WARN] 使用降级提示词，长度: {len(prompt)}字符")
            
            # 确保prompt不为None
            if prompt is None:
                logger.error("❌ 提示词为None，使用默认提示词")
                prompt = "请生成一封友好的回复邮件。请用中文回复，长度300-500字。"
            
            # 生成回复（添加性能监控）
            logger.info(f"[ROCKET] 开始调用DeepSeek API生成回复...")
            start_time = time.time()
            
            try:
                reply = self.deepseek.generate_response(prompt)
                elapsed_time = time.time() - start_time
                
                logger.info(f"[OK] DeepSeek回复生成成功，耗时: {elapsed_time:.2f}秒，回复长度: {len(reply)}字符")
                logger.debug(f"📄 回复内容预览: {reply[:100]}...")
                
            except Exception as e:
                elapsed_time = time.time() - start_time
                logger.error(f"[ERROR] DeepSeek回复生成失败，耗时: {elapsed_time:.2f}秒，错误: {e}")
                # 返回降级回复
                reply = "抱歉，AI服务暂时不可用，请稍后再试。"
                logger.warning(f"[WARN] 使用降级回复，长度: {len(reply)}字符")
            
            # 更新记忆（如果memory可用）
            if self.memory is not None:
                try:
                    self.memory.record_conversation(
                        sender_email=sender_email,
                        conversation_type="incoming",
                        content_summary=f"主题: {subject}",
                        ai_response=reply[:100]  # 存储摘要
                    )
                    logger.debug(f"[DISK] 记忆更新成功")
                except Exception as e:
                    logger.warning(f"[WARN] 更新记忆失败: {e}，继续处理")
            else:
                logger.debug("[WARN] 记忆管理器未初始化，跳过记忆更新")
            
            logger.info(f"[OK] 邮件回复处理完成")
            return reply
            
        except Exception as e:
            logger.error(f"[ERROR] 立即回复过程中发生未预期异常: {e}")
            # 返回友好的错误回复
            return "抱歉，处理您的邮件时出现了技术问题，请稍后再试。"

    def _add_to_queue(self, email_data: Dict[str, Any]) -> Optional[str]:
        """将邮件加入队列
        
        Returns:
            如果加入队列成功返回None，如果失败返回立即回复的内容
        """
        # 检查队列管理器是否可用
        if not self.queue_manager:
            logger.error("队列管理器未初始化，无法加入队列")
            # 立即回复
            sender = email_data.get("sender", {})
            sender_email = self._extract_sender_email(sender)
            # 使用统一的提取方法获取邮件正文
            body = self._extract_email_body(email_data)
            return self._reply_immediately(email_data, sender_email,
                                          email_data.get("subject", ""),
                                          body,
                                          email_data.get("receivedDateTime", ""))
        
        try:
            logger.info(f"开始将邮件加入队列，邮件ID: {email_data.get('id', 'unknown')}")
            
            # 决定回复时间
            decision = self.reply_scheduler.decide_reply_time(email_data)
            scheduled_time = decision["scheduled_reply_time"]
            priority = decision.get("priority", "normal")
            
            logger.debug(f"队列决策: 计划回复时间={scheduled_time}, 优先级={priority}")
            
            # 构建队列数据
            sender = email_data.get("sender", {})
            sender_email = self._extract_sender_email(sender)
            # 使用统一的提取方法获取邮件正文
            body = self._extract_email_body(email_data)
            
            queue_data = {
                "email_id": email_data.get("id", ""),
                "sender_email": sender_email,
                "subject": email_data.get("subject", ""),
                "body": body,
                "received_time": email_data.get("receivedDateTime", datetime.now().isoformat()),
                "priority": 3 if priority == "urgent" else (2 if priority == "high" else 1)
            }
            
            # 加入队列
            queue_id = self.queue_manager.add_email(queue_data, scheduled_time)
            logger.info(f"[OK] 邮件已加入队列，ID: {queue_id}，计划回复时间: {scheduled_time}，优先级: {priority}")
            
            # 更新记忆（可选）
            self.memory.record_conversation(
                sender_email=queue_data["sender_email"],
                conversation_type="incoming_queued",
                content_summary=f"主题: {queue_data['subject']} (已排队)",
                ai_response=""
            )
            
            logger.debug(f"队列加入完成，邮件ID: {queue_id}，发件人: {queue_data['sender_email']}")
            return None  # 成功加入队列，返回None
            
        except Exception as e:
            logger.error(f"❌ 加入队列失败: {e}，将立即回复")
            # 失败时立即回复
            sender = email_data.get("sender", {})
            sender_email = self._extract_sender_email(sender)
            # 使用统一的提取方法获取邮件正文
            body = self._extract_email_body(email_data)
            return self._reply_immediately(email_data, sender_email,
                                          email_data.get("subject", ""),
                                          body,
                                          email_data.get("receivedDateTime", ""))

    def _handle_interruption(self, email_data: Dict[str, Any], existing_emails: List[Dict[str, Any]]) -> Optional[str]:
        """处理打断逻辑"""
        try:
            # 评估紧急程度
            assessment = self.interruption_handler.assess_urgency(email_data, existing_emails)
            is_urgent = assessment["is_urgent"]
            suggested_action = assessment["suggested_action"]
            
            if not is_urgent:
                # 不紧急，按新邮件加入队列
                logger.info(f"新邮件不紧急，按新邮件加入队列")
                return self._add_to_queue(email_data)
            
            # 紧急情况处理
            if suggested_action == "发送临时回复":
                # 生成并发送临时回复
                subject, body = self.interruption_handler.generate_temp_reply(email_data, assessment["urgency_level"])
                sender = email_data.get("sender", {})
                sender_email = self._extract_sender_email(sender)
                
                # 过滤正文中的主题行标记和时间戳
                filtered_body = self._filter_subject_line(body)
                filtered_body = self._filter_timestamps(filtered_body)
                # 清理临时回复主题（避免重复前缀）
                cleaned_subject = self._clean_subject(subject)
                # 发送临时回复
                if self.outlook.send_email(sender_email, cleaned_subject, filtered_body):
                    logger.info(f"临时回复已发送: {sender_email}")
                    # 标记队列中的邮件已发送临时回复
                    for existing in existing_emails:
                        if existing.get("status") == "pending":
                            self.queue_manager.update_status(existing["id"], "urgent_pending", temp_reply_sent=True)
                else:
                    logger.error(f"临时回复发送失败: {sender_email}")
                
                # 临时回复后，原队列邮件保持不变
                return None
                
            elif suggested_action == "提前回复时间":
                # 提前回复时间
                adjustment = assessment.get("recommended_time_adjustment", 0.5)
                for existing in existing_emails:
                    if existing.get("status") == "pending":
                        original_time = datetime.fromisoformat(existing["scheduled_reply_time"].replace('Z', '+00:00'))
                        new_time = original_time - timedelta(hours=adjustment)
                        self.queue_manager.reschedule(existing["id"], new_time)
                        logger.info(f"队列邮件 {existing['id']} 回复时间提前 {adjustment} 小时，新时间: {new_time}")
                
                # 新邮件加入队列（可能也需要提前）
                return self._add_to_queue(email_data)
                
            else:  # 保持原计划
                return self._add_to_queue(email_data)
                
        except Exception as e:
            logger.error(f"打断处理失败: {e}，将按新邮件加入队列")
            return self._add_to_queue(email_data)

    def process_queue(self, limit: int = 10, timeout_per_email: int = 45) -> int:
        """
        处理到期的队列邮件（支持延时回复系统）
        
        Args:
            limit: 每次处理的最大邮件数量
            timeout_per_email: 每封邮件的最大处理时间（秒）
            
        Returns:
            处理的邮件数量
        """
        # 优先使用延时回复系统处理队列
        if self.enable_delayed_reply and self.delayed_reply_integrator:
            logger.info(f"🚀 使用延时回复系统处理队列，限制: {limit}")
            try:
                processed_count = self.delayed_reply_integrator.process_due_tasks(limit=limit)
                logger.info(f"[OK] 延时回复系统处理完成，共处理 {processed_count} 个任务")
                return processed_count
            except Exception as e:
                logger.error(f"❌ 延时回复系统队列处理失败: {e}，将回退到传统队列处理")
                # 继续执行传统队列逻辑
        
        # 传统队列处理逻辑
        if not self.queue_manager:
            logger.warning("队列管理器未初始化，无法处理队列")
            return 0
        
        try:
            logger.info(f"开始处理传统队列邮件，限制: {limit}，超时: {timeout_per_email}秒")
            
            # 获取到期的邮件
            due_emails = self.queue_manager.get_due_emails(limit)
            logger.info(f"找到 {len(due_emails)} 封到期邮件需要处理")
            
            processed_count = 0
            send_method_stats = {"reply_to_email": 0, "send_email": 0, "fallback": 0}
            
            for email in due_emails:
                email_id = email.get("id", "unknown")
                sender_email = email.get("sender_email", "unknown")
                subject = email.get("subject", "")
                
                logger.info(f"开始处理队列邮件，ID: {email_id}，发件人: {sender_email}，主题: {subject[:50]}...")
                
                try:
                    # 检查是否在模拟模式下
                    if hasattr(self.outlook, 'is_simulation_mode') and self.outlook.is_simulation_mode:
                        logger.info(f"模拟模式下跳过邮件发送: {email_id}")
                        # 标记为已处理（模拟模式）
                        self.queue_manager.update_status(email_id, "sent_simulation",
                                                       reply_content="[模拟模式] 邮件已处理",
                                                       actual_reply_time=datetime.now())
                        processed_count += 1
                        logger.info(f"[OK] 队列邮件 {email_id} 模拟处理完成")
                        continue
                    
                    # 更新状态为处理中
                    self.queue_manager.update_status(email_id, "processing")
                    logger.info(f"📋 队列邮件 {email_id} 状态更新: pending -> processing")
                    logger.debug(f"队列邮件 {email_id} 状态更新为 processing，发件人: {sender_email}")
                    
                    # 使用带超时的处理
                    result = self._process_email_with_timeout(email, timeout_per_email)
                    
                    if result["success"]:
                        reply = result["reply"]
                        logger.info(f"[OK] 队列邮件 {email_id} 回复生成成功，长度: {len(reply)}字符")
                        
                        # 发送回复（添加频率检查和错误处理）
                        try:
                            if self.outlook and hasattr(self.outlook, 'send_email'):
                                # 检查发送频率
                                can_send, reason = self._check_send_frequency()
                                if not can_send:
                                    logger.warning(f"[WARN] 发送频率限制: {reason}，邮件 {email_id} 延迟发送")
                                    # 重置为pending，稍后重试
                                    self.queue_manager.update_status(email_id, "pending")
                                    continue
                                
                                # 过滤回复内容中的主题行标记和时间戳
                                filtered_reply = self._filter_subject_line(reply)
                                filtered_reply = self._filter_timestamps(filtered_reply)
                                # 生成回复邮件主题（避免重复前缀）
                                reply_subject = self._generate_reply_subject(subject)
                                
                                # 检查是否有原始邮件ID，如果有则使用reply_to_email回复原邮件
                                original_email_id = email.get("email_id", "")
                                
                                # 增强email_id有效性检查
                                is_valid_email_id = (
                                    original_email_id and
                                    original_email_id != "unknown" and
                                    original_email_id != "" and
                                    len(original_email_id) > 10  # 基本长度检查，Outlook邮件ID通常较长
                                )
                                
                                if is_valid_email_id:
                                    # 使用reply_to_email回复原邮件
                                    logger.info(f"📧 使用reply_to_email回复原邮件，邮件ID: {original_email_id[:50]}...")
                                    try:
                                        send_result = self.outlook.reply_to_email(original_email_id, filtered_reply)
                                        logger.info(f"✅ reply_to_email调用成功，结果: {send_result}")
                                        send_method_stats["reply_to_email"] += 1
                                    except Exception as reply_error:
                                        logger.error(f"❌ reply_to_email调用失败: {reply_error}，回退到send_email")
                                        # 回退到send_email发送新邮件
                                        send_result = self.outlook.send_email(sender_email, reply_subject, filtered_reply)
                                        logger.warning(f"⚠️ 已回退到send_email发送新邮件")
                                        send_method_stats["fallback"] += 1
                                else:
                                    # 没有有效的原始邮件ID，使用send_email发送新邮件
                                    logger.warning(f"⚠️ 没有有效的原始邮件ID，使用send_email发送新邮件，发件人: {sender_email}")
                                    logger.debug(f"原始email_id值: '{original_email_id}'，长度: {len(original_email_id) if original_email_id else 0}")
                                    send_result = self.outlook.send_email(sender_email, reply_subject, filtered_reply)
                                    send_method_stats["send_email"] += 1
                                
                                # 记录发送尝试
                                if send_result:
                                    self._record_send_attempt(True)
                                    # 更新状态为已发送 - 添加错误处理和日志记录
                                    try:
                                        self.queue_manager.update_status(email_id, "sent",
                                                                       reply_content=reply,
                                                                       actual_reply_time=datetime.now())
                                        processed_count += 1
                                        logger.info(f"[OK] 队列邮件 {email_id} 已发送回复，状态已更新为'sent'")
                                    except Exception as update_error:
                                        # 状态更新失败，记录错误但继续处理
                                        logger.error(f"❌ 队列邮件 {email_id} 状态更新失败: {update_error}")
                                        logger.warning(f"⚠️ 邮件 {email_id} 发送成功但状态未更新，可能导致重复处理")
                                        # 尝试再次更新状态，使用更简单的调用
                                        try:
                                            self.queue_manager.update_status(email_id, "sent")
                                            logger.info(f"[RETRY] 队列邮件 {email_id} 状态重试更新成功")
                                            processed_count += 1
                                        except Exception as retry_error:
                                            logger.error(f"❌ 队列邮件 {email_id} 状态重试更新也失败: {retry_error}")
                                            # 即使状态更新失败，也计入处理计数，避免无限重试
                                            processed_count += 1
                                else:
                                    # 发送失败，记录错误
                                    self._record_send_attempt(False, "Outlook发送返回False")
                                    # 发送失败，使用退避策略
                                    self._handle_send_failure(email_id, email, "Outlook发送返回False")
                                    logger.error(f"❌ 队列邮件 {email_id} 发送失败，已应用退避策略")
                            else:
                                logger.error(f"❌ Outlook服务不可用，无法发送邮件: {email_id}")
                                self._handle_send_failure(email_id, email, "Outlook服务不可用")
                        except Exception as send_error:
                            error_str = str(send_error)
                            logger.error(f"❌ 发送邮件时发生异常: {send_error}")
                            
                            # 记录发送尝试（失败）
                            self._record_send_attempt(False, error_str)
                            
                            # 检查错误类型并处理
                            error_lower = error_str.lower()
                            spam_keywords = ["spam", "suspend", "verdict", "wascl", "antispam", "垃圾邮件"]
                            is_spam_error = any(keyword in error_lower for keyword in spam_keywords)
                            
                            if is_spam_error:
                                # 使用新的反垃圾邮件错误处理方法
                                spam_status = self._handle_spam_error(email_id, error_str, self.queue_manager)
                                
                                # 根据错误严重程度决定下一步操作
                                if "critical" in spam_status:
                                    # 严重错误，标记为需要人工干预
                                    self.queue_manager.update_status(email_id, "failed_spam_critical",
                                                                   reply_content=f"[严重反垃圾邮件错误] {error_str[:200]}")
                                    logger.error(f"❌ 严重反垃圾邮件错误，邮件 {email_id} 需要人工处理")
                                elif "wascl" in spam_status:
                                    # WASCL错误，标记为特定类型
                                    self.queue_manager.update_status(email_id, "failed_spam_wascl",
                                                                   reply_content=f"[WASCL反垃圾邮件阻止] {error_str[:200]}")
                                    logger.warning(f"⚠️ WASCL反垃圾邮件阻止，邮件 {email_id} 标记为失败")
                                else:
                                    # 一般反垃圾邮件错误
                                    self.queue_manager.update_status(email_id, "failed_spam",
                                                                   reply_content=f"[反垃圾邮件阻止] {error_str[:200]}")
                                    logger.warning(f"⚠️ 反垃圾邮件阻止，邮件 {email_id} 标记为失败")
                            else:
                                # 其他错误，使用退避策略
                                self._handle_send_failure(email_id, email, error_str)
                                logger.warning(f"⚠️ 非反垃圾邮件错误，邮件 {email_id} 应用退避策略")
                    else:
                        # 处理超时或失败
                        error_msg = result.get("error", "未知错误")
                        logger.error(f"❌ 队列邮件 {email_id} 处理失败: {error_msg}")
                        
                        if "超时" in error_msg:
                            # 超时邮件标记为失败，避免重复阻塞
                            self.queue_manager.update_status(email_id, "failed_timeout",
                                                           reply_content=f"[处理超时] {error_msg}")
                            logger.warning(f"队列邮件 {email_id} 标记为超时失败")
                        else:
                            # 其他错误，使用退避策略
                            self._handle_send_failure(email_id, email, error_msg)
                            logger.warning(f"队列邮件 {email_id} 应用退避策略")
                            
                except Exception as e:
                    logger.error(f"❌ 处理队列邮件 {email_id} 失败: {e}")
                    # 标记为失败，避免重复阻塞
                    try:
                        self.queue_manager.update_status(email_id, "failed")
                        logger.warning(f"队列邮件 {email_id} 标记为失败状态")
                    except Exception as update_error:
                        logger.error(f"更新队列邮件 {email_id} 状态失败: {update_error}")
            
            # 记录发送方式统计
            total_sends = sum(send_method_stats.values())
            if total_sends > 0:
                logger.info(f"📊 邮件发送方式统计:")
                logger.info(f"  - reply_to_email: {send_method_stats['reply_to_email']} ({send_method_stats['reply_to_email']/total_sends*100:.1f}%)")
                logger.info(f"  - send_email: {send_method_stats['send_email']} ({send_method_stats['send_email']/total_sends*100:.1f}%)")
                logger.info(f"  - fallback: {send_method_stats['fallback']} ({send_method_stats['fallback']/total_sends*100:.1f}%)")
            
            logger.info(f"传统队列处理完成，共处理 {processed_count} 封邮件")
            return processed_count
            
        except Exception as e:
            logger.error(f"❌ 队列处理失败: {e}")
            return 0
    
    def _process_email_with_timeout(self, email: Dict[str, Any], timeout: int) -> Dict[str, Any]:
        """带超时的邮件处理"""
        import threading
        
        result = {"success": False, "reply": None, "error": None}
        
        def process_email():
            try:
                # 防御性检查：确保email不为None且包含必要字段
                if email is None:
                    result["error"] = "邮件数据为None"
                    return
                
                if not isinstance(email, dict):
                    result["error"] = f"邮件数据不是字典类型: {type(email)}"
                    return
                
                # 获取必要字段，提供默认值
                sender_email = email.get("sender_email", "")
                subject = email.get("subject", "")
                body = email.get("body", "")
                received_time = email.get("received_time", "")
                
                # 检查必要字段是否为空
                if not sender_email:
                    result["error"] = "发件人邮箱为空"
                    return
                
                # 构建邮件数据
                email_data = {
                    "sender": {
                        "emailAddress": {
                            "address": sender_email,
                            "name": ""
                        }
                    },
                    "subject": subject,
                    "body": body,  # 直接使用body，可能是字符串或字典
                    "receivedDateTime": received_time
                }
                
                # 生成回复
                reply = self._reply_immediately(email_data, sender_email,
                                               subject, body,
                                               received_time)
                result["success"] = True
                result["reply"] = reply
            except Exception as e:
                result["error"] = str(e)
        
        # 创建线程并设置超时
        thread = threading.Thread(target=process_email)
        thread.daemon = True
        thread.start()
        thread.join(timeout=timeout)
        
        if thread.is_alive():
            # 线程仍在运行，说明超时
            result["error"] = f"处理超时（{timeout}秒）"
            # 尝试中断线程（但Python线程无法真正中断）
            # 记录警告并继续
            logger.warning(f"邮件处理超时: {email.get('id', '未知') if email else '未知'}")
        
        return result

    def get_queue_stats(self) -> Dict[str, Any]:
        """获取队列统计信息"""
        if self.queue_manager:
            return self.queue_manager.get_queue_stats()
        return {}

    def get_delayed_reply_stats(self) -> Dict[str, Any]:
        """获取延时回复系统统计信息"""
        if self.enable_delayed_reply and self.delayed_reply_integrator:
            try:
                return self.delayed_reply_integrator.get_system_stats()
            except Exception as e:
                logger.error(f"获取延时回复系统统计信息失败: {e}")
                return {"error": str(e)}
        return {"status": "disabled", "message": "延时回复系统未启用"}

    def start_delayed_reply_system(self) -> bool:
        """启动延时回复系统"""
        if not self.enable_delayed_reply or not self.delayed_reply_integrator:
            logger.warning("延时回复系统未启用或未初始化，无法启动")
            return False
        
        try:
            success = self.delayed_reply_integrator.start_system()
            if success:
                logger.info("[OK] 延时回复系统已启动")
            else:
                logger.error("❌ 延时回复系统启动失败")
            return success
        except Exception as e:
            logger.error(f"❌ 启动延时回复系统时发生异常: {e}")
            return False

    def stop_delayed_reply_system(self) -> bool:
        """停止延时回复系统"""
        if not self.enable_delayed_reply or not self.delayed_reply_integrator:
            logger.warning("延时回复系统未启用或未初始化，无需停止")
            return True
        
        try:
            success = self.delayed_reply_integrator.stop_system()
            if success:
                logger.info("[OK] 延时回复系统已停止")
            else:
                logger.error("❌ 延时回复系统停止失败")
            return success
        except Exception as e:
            logger.error(f"❌ 停止延时回复系统时发生异常: {e}")
            return False

    def get_combined_stats(self) -> Dict[str, Any]:
        """获取组合统计信息（传统队列 + 延时回复系统）"""
        stats = {
            "timestamp": datetime.now().isoformat(),
            "account_id": self.account_id,
            "whitelist_count": len(self.whitelist),
            "enable_queue": self.enable_queue,
            "enable_delayed_reply": self.enable_delayed_reply
        }
        
        # 传统队列统计
        queue_stats = self.get_queue_stats()
        if queue_stats:
            stats["queue_stats"] = queue_stats
        
        # 延时回复系统统计
        delayed_stats = self.get_delayed_reply_stats()
        if delayed_stats:
            stats["delayed_reply_stats"] = delayed_stats
        
        return stats


if __name__ == "__main__":
    # 测试代码
    print("EmailHandler 模块测试")