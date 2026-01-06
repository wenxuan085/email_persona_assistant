#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
记忆系统管理器
负责与MCP Memory Server交互，管理对话历史和用户偏好
"""

import logging
import json
import os
import sqlite3
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
import requests

logger = logging.getLogger(__name__)


class MemoryManager:
    def __init__(self, config_dir: str, mcp_server_url: str = "http://localhost:8000",
                 account_suffix: str = ""):
        """
        初始化记忆管理器
        
        Args:
            config_dir: 配置文件目录
            mcp_server_url: MCP Memory Server地址
            account_suffix: 账户后缀，用于区分不同账户的记忆数据库
        """
        self.config_dir = config_dir
        self.mcp_url = mcp_server_url
        self.account_suffix = account_suffix
        
        # 初始化本地SQLite数据库作为缓存/后备
        db_name = "email_history.db"
        if account_suffix:
            db_name = f"email_history_{account_suffix}.db"
        self.db_path = os.path.join(config_dir, "../data", db_name)
        self._init_database()
        
        # 测试MCP服务器连接
        self.mcp_available = self._check_mcp_connection()
        
        logger.info(f"记忆管理器初始化完成，MCP可用: {self.mcp_available}, 数据库: {db_name}")

    def _init_database(self):
        """初始化SQLite数据库"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 创建对话历史表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS conversation_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_email TEXT NOT NULL,
                conversation_type TEXT NOT NULL,  -- incoming, proactive, festival
                content_summary TEXT,
                ai_response TEXT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                mcp_id TEXT  -- MCP服务器中的记录ID
            )
        ''')
        
        # 创建用户偏好表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_preferences (
                email TEXT PRIMARY KEY,
                preferences_json TEXT,
                last_updated DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建人设状态表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS persona_state (
                key TEXT PRIMARY KEY,
                value_json TEXT,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 创建回复队列表（扩展版，支持延时回复）
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS reply_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT NOT NULL,
                email_id TEXT NOT NULL,
                sender_email TEXT NOT NULL,
                subject TEXT,
                body TEXT,
                received_time DATETIME,
                scheduled_reply_time DATETIME,
                actual_reply_time DATETIME,
                status TEXT DEFAULT 'pending',
                priority INTEGER DEFAULT 2,
                reply_content TEXT,
                temp_reply_sent BOOLEAN DEFAULT 0,
                merge_group_id TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                -- 延时回复相关字段
                reply_strategy TEXT DEFAULT 'ai_scheduled',
                urgency_score REAL DEFAULT 0.0,
                sender_importance INTEGER DEFAULT 1,
                reassessment_count INTEGER DEFAULT 0,
                last_reassessment_time DATETIME,
                next_check_time DATETIME,
                temp_reply_count INTEGER DEFAULT 0,
                context_json TEXT,
                decision_factors_json TEXT
            )
        ''')
        
        # 创建索引
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_reply_queue_status ON reply_queue(status)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_reply_queue_scheduled ON reply_queue(scheduled_reply_time)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_reply_queue_sender ON reply_queue(sender_email)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_reply_queue_account ON reply_queue(account_id)')
        cursor.execute('CREATE INDEX IF NOT EXISTS idx_reply_queue_composite ON reply_queue(status, scheduled_reply_time, urgency_score)')
        
        conn.commit()
        conn.close()
        logger.debug(f"数据库初始化完成: {self.db_path}")

    def _check_mcp_connection(self) -> bool:
        """检查MCP服务器连接"""
        try:
            response = requests.get(f"{self.mcp_url}/health", timeout=5)
            return response.status_code == 200
        except requests.RequestException as e:
            logger.warning(f"MCP服务器连接失败: {e}")
            return False

    def record_conversation(self, sender_email: str, conversation_type: str, 
                           content_summary: str, ai_response: str) -> str:
        """
        记录对话历史
        
        Args:
            sender_email: 发件人邮箱
            conversation_type: 对话类型
            content_summary: 内容摘要
            ai_response: AI回复内容摘要
            
        Returns:
            记录ID
        """
        # 本地数据库记录
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO conversation_history 
            (sender_email, conversation_type, content_summary, ai_response)
            VALUES (?, ?, ?, ?)
        ''', (sender_email, conversation_type, content_summary, ai_response))
        
        record_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        # 如果MCP可用，同步到MCP服务器
        if self.mcp_available:
            try:
                mcp_record = {
                    "type": "conversation",
                    "email": sender_email,
                    "conversation_type": conversation_type,
                    "content": content_summary,
                    "ai_response": ai_response,
                    "timestamp": datetime.now().isoformat()
                }
                
                response = requests.post(
                    f"{self.mcp_url}/memory",
                    json=mcp_record,
                    timeout=10
                )
                
                if response.status_code == 200:
                    mcp_id = response.json().get("id")
                    # 更新本地记录的MCP ID
                    conn = sqlite3.connect(self.db_path)
                    cursor = conn.cursor()
                    cursor.execute(
                        "UPDATE conversation_history SET mcp_id = ? WHERE id = ?",
                        (mcp_id, record_id)
                    )
                    conn.commit()
                    conn.close()
                    
            except requests.RequestException as e:
                logger.error(f"MCP同步失败: {e}")
        
        logger.debug(f"对话记录已保存: {record_id}")
        return str(record_id)

    def get_conversation_context(self, sender_email: str, limit: int = 5) -> Dict[str, Any]:
        """
        获取对话上下文
        
        Args:
            sender_email: 发件人邮箱
            limit: 返回的历史记录数量
            
        Returns:
            上下文字典
        """
        # 从本地数据库获取
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT conversation_type, content_summary, ai_response, timestamp
            FROM conversation_history
            WHERE sender_email = ?
            ORDER BY timestamp DESC
            LIMIT ?
        ''', (sender_email, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        # 构建上下文摘要
        conversations = []
        for row in rows:
            conv_type, content_summary, ai_response, timestamp = row
            conversations.append({
                "type": conv_type,
                "content": content_summary,
                "response": ai_response,
                "time": timestamp
            })
        
        # 获取用户偏好
        preferences = self.get_user_preferences(sender_email)
        
        return {
            "recent_conversations": conversations,
            "preferences": preferences,
            "summary": self._generate_summary(conversations)
        }

    def _generate_summary(self, conversations: List[Dict[str, Any]]) -> str:
        """生成对话摘要"""
        if not conversations:
            return "这是第一次对话。"
        
        summary_parts = []
        for conv in conversations[-3:]:  # 最近3条
            if conv["type"] == "incoming":
                summary_parts.append(f"用户提到：{conv['content'][:50]}...")
            elif conv["type"] == "proactive":
                summary_parts.append(f"主动分享了：{conv['content'][:50]}...")
        
        return " | ".join(summary_parts) if summary_parts else "有历史对话记录。"

    def get_user_preferences(self, email: str) -> Dict[str, Any]:
        """
        获取用户偏好
        
        Args:
            email: 用户邮箱
            
        Returns:
            偏好字典
        """
        # 本地数据库查询
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT preferences_json FROM user_preferences WHERE email = ?
        ''', (email,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row and row[0]:
            try:
                return json.loads(row[0])
            except json.JSONDecodeError:
                logger.warning(f"用户偏好JSON解析失败: {email}")
        
        # 默认偏好
        return {
            "topics_of_interest": [],
            "communication_frequency": "medium",
            "preferred_greeting": "友好",
            "important_dates": []
        }
    
    def get_user_salutation(self, email: str) -> str:
        """
        获取用户偏好称呼
        
        优先级：
        1. 记忆中的用户偏好称呼 (preferred_salutation)
        2. 记忆中的用户偏好问候 (preferred_greeting)
        3. 默认称呼
        
        Args:
            email: 用户邮箱
            
        Returns:
            合适的称呼字符串
        """
        preferences = self.get_user_preferences(email)
        
        # 1. 检查preferred_salutation字段
        preferred_salutation = preferences.get("preferred_salutation", "")
        if preferred_salutation and isinstance(preferred_salutation, str) and preferred_salutation.strip():
            logger.debug(f"使用用户偏好称呼: {preferred_salutation}")
            return preferred_salutation.strip()
        
        # 2. 检查preferred_greeting字段（旧版本兼容）
        preferred_greeting = preferences.get("preferred_greeting", "")
        if preferred_greeting and isinstance(preferred_greeting, str) and preferred_greeting.strip():
            logger.debug(f"使用用户偏好问候: {preferred_greeting}")
            return preferred_greeting.strip()
        
        # 3. 默认称呼
        logger.debug(f"使用默认称呼: 朋友 (用户: {email})")
        return "朋友"

    def update_user_preferences(self, email: str, preferences: Dict[str, Any]):
        """
        更新用户偏好
        
        Args:
            email: 用户邮箱
            preferences: 偏好字典
        """
        # 更新本地数据库
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        preferences_json = json.dumps(preferences, ensure_ascii=False)
        
        cursor.execute('''
            INSERT OR REPLACE INTO user_preferences (email, preferences_json)
            VALUES (?, ?)
        ''', (email, preferences_json))
        
        conn.commit()
        conn.close()
        
        # 同步到MCP服务器
        if self.mcp_available:
            try:
                mcp_data = {
                    "type": "user_preferences",
                    "email": email,
                    "preferences": preferences,
                    "timestamp": datetime.now().isoformat()
                }
                
                requests.post(
                    f"{self.mcp_url}/memory",
                    json=mcp_data,
                    timeout=10
                )
            except requests.RequestException as e:
                logger.error(f"MCP偏好同步失败: {e}")
        
        logger.debug(f"用户偏好已更新: {email}")

    def get_persona_state(self, key: str) -> Optional[Any]:
        """
        获取人设状态
        
        Args:
            key: 状态键名
            
        Returns:
            状态值
        """
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT value_json FROM persona_state WHERE key = ?
        ''', (key,))
        
        row = cursor.fetchone()
        conn.close()
        
        if row and row[0]:
            try:
                return json.loads(row[0])
            except json.JSONDecodeError:
                logger.warning(f"人设状态JSON解析失败: {key}")
        
        return None

    def update_persona_state(self, key: str, value: Any):
        """
        更新人设状态
        
        Args:
            key: 状态键名
            value: 状态值
        """
        value_json = json.dumps(value, ensure_ascii=False)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT OR REPLACE INTO persona_state (key, value_json)
            VALUES (?, ?)
        ''', (key, value_json))
        
        conn.commit()
        conn.close()
        
        logger.debug(f"人设状态已更新: {key}")

    def add_important_date(self, email: str, date_info: Dict[str, Any]) -> str:
        """
        添加用户重要日期
        
        Args:
            email: 用户邮箱
            date_info: 日期信息，包含id、type、date等字段
            
        Returns:
            日期ID
        """
        # 获取当前偏好
        preferences = self.get_user_preferences(email)
        important_dates = preferences.get("important_dates", [])
        
        # 检查是否已存在相同ID的日期
        date_id = date_info.get("id")
        if not date_id:
            date_id = f"date_{int(datetime.now().timestamp())}"
            date_info["id"] = date_id
        
        # 移除可能存在的同ID记录
        important_dates = [d for d in important_dates if d.get("id") != date_id]
        
        # 添加新记录
        important_dates.append(date_info)
        preferences["important_dates"] = important_dates
        
        # 更新偏好
        self.update_user_preferences(email, preferences)
        
        logger.debug(f"用户重要日期已添加: {email} - {date_id}")
        return date_id

    def remove_important_date(self, email: str, date_id: str) -> bool:
        """
        移除用户重要日期
        
        Args:
            email: 用户邮箱
            date_id: 日期ID
            
        Returns:
            是否成功移除
        """
        preferences = self.get_user_preferences(email)
        important_dates = preferences.get("important_dates", [])
        
        original_count = len(important_dates)
        important_dates = [d for d in important_dates if d.get("id") != date_id]
        
        if len(important_dates) < original_count:
            preferences["important_dates"] = important_dates
            self.update_user_preferences(email, preferences)
            logger.debug(f"用户重要日期已移除: {email} - {date_id}")
            return True
        else:
            logger.debug(f"未找到用户重要日期: {email} - {date_id}")
            return False

    def get_important_dates(self, email: str) -> List[Dict[str, Any]]:
        """
        获取用户所有重要日期
        
        Args:
            email: 用户邮箱
            
        Returns:
            重要日期列表
        """
        preferences = self.get_user_preferences(email)
        return preferences.get("important_dates", [])

    def get_today_important_dates(self, email: str, date: datetime = None) -> List[Dict[str, Any]]:
        """
        获取用户今天的重要日期
        
        Args:
            email: 用户邮箱
            date: 检查日期，如为None则使用当前日期
            
        Returns:
            今天的重要日期列表
        """
        if date is None:
            date = datetime.now()
        
        important_dates = self.get_important_dates(email)
        today_dates = []
        
        for date_item in important_dates:
            # 简化检查：仅检查日期部分（忽略时间）
            item_date_str = date_item.get("date")
            if not item_date_str:
                continue
                
            try:
                item_date = datetime.strptime(item_date_str, "%Y-%m-%d")
                if item_date.month == date.month and item_date.day == date.day:
                    today_dates.append(date_item)
            except ValueError:
                logger.warning(f"日期格式错误: {item_date_str}")
        
        return today_dates

    def get_upcoming_important_dates(self, email: str, days_ahead: int = 7) -> List[Dict[str, Any]]:
        """
        获取用户未来几天内的重要日期
        
        Args:
            email: 用户邮箱
            days_ahead: 向前看的天数
            
        Returns:
            即将到来的重要日期列表，包含距离天数
        """
        today = datetime.now()
        important_dates = self.get_important_dates(email)
        upcoming = []
        
        for date_item in important_dates:
            item_date_str = date_item.get("date")
            if not item_date_str:
                continue
                
            try:
                item_date = datetime.strptime(item_date_str, "%Y-%m-%d")
                # 调整年份为今年
                item_date_this_year = item_date.replace(year=today.year)
                
                # 如果今年已过，考虑明年
                if item_date_this_year < today:
                    item_date_this_year = item_date_this_year.replace(year=today.year + 1)
                
                days_until = (item_date_this_year - today).days
                if 0 <= days_until <= days_ahead:
                    date_item_copy = date_item.copy()
                    date_item_copy["days_until"] = days_until
                    date_item_copy["actual_date"] = item_date_this_year.strftime("%Y-%m-%d")
                    upcoming.append(date_item_copy)
            except ValueError:
                logger.warning(f"日期格式错误: {item_date_str}")
        
        # 按距离天数排序
        upcoming.sort(key=lambda x: x.get("days_until", 999))
        return upcoming

    def search_memories(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        搜索记忆
        
        Args:
            query: 搜索查询
            limit: 返回结果数量
            
        Returns:
            记忆列表
        """
        # 本地数据库搜索
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT sender_email, content_summary, ai_response, timestamp
            FROM conversation_history
            WHERE content_summary LIKE ? OR ai_response LIKE ?
            ORDER BY timestamp DESC
            LIMIT ?
        ''', (f'%{query}%', f'%{query}%', limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        results = []
        for row in rows:
            sender_email, content_summary, ai_response, timestamp = row
            results.append({
                "email": sender_email,
                "content": content_summary,
                "response": ai_response,
                "time": timestamp,
                "relevance": 0.8  # 简单实现
            })
        
        return results


if __name__ == "__main__":
    # 测试代码
    mm = MemoryManager("../../config")
    print("MemoryManager 模块测试")