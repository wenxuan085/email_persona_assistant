#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
回复队列管理器
负责管理待回复邮件的队列，包括添加、查询、更新、删除等操作
"""

import sqlite3
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

# 失败状态列表 - 这些状态表示邮件处理失败，不应计入待回复邮件
FAILED_STATUSES = [
    'failed',                    # 一般失败
    'failed_timeout',           # 处理超时失败
    'failed_spam',              # 反垃圾邮件阻止失败
    'failed_spam_critical',     # 严重反垃圾邮件错误
    'failed_spam_wascl',        # WASCL反垃圾邮件策略阻止
    'failed_retry_exceeded',    # 重试次数过多失败
    'cancelled',                # 已取消
    'sent_simulation'           # 模拟发送（测试模式）
]

# 待处理状态列表 - 这些状态表示邮件需要被处理
PENDING_STATUSES = [
    'pending',                  # 普通待处理
    'urgent_pending',           # 加急待处理
    'processing',               # 处理中
    'retrying'                  # 重试中
]


class QueueManager:
    def __init__(self, db_path: str, account_id: str = "default"):
        """
        初始化队列管理器
        
        Args:
            db_path: SQLite数据库文件路径
            account_id: 账户标识符，用于多账户区分
        """
        self.db_path = db_path
        self.account_id = account_id
        logger.debug(f"队列管理器初始化完成，账户: {account_id}，数据库: {db_path}")

    def _get_connection(self):
        """获取数据库连接"""
        return sqlite3.connect(self.db_path)

    def add_email(self, email_data: Dict[str, Any], scheduled_reply_time: datetime) -> int:
        """
        添加邮件到队列
        
        Args:
            email_data: 邮件数据，应包含以下字段：
                - email_id: Outlook邮件ID
                - sender_email: 发件人邮箱
                - subject: 邮件主题
                - body: 邮件正文（可摘要）
                - received_time: 邮件接收时间
            scheduled_reply_time: 计划回复时间
            
        Returns:
            队列记录的ID
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        email_id = email_data.get("email_id", "")
        
        # 检查是否已存在相同的邮件ID且状态不是已发送或失败状态
        # 使用预定义的失败状态列表
        if email_id:
            failed_statuses_str = ', '.join([f"'{status}'" for status in FAILED_STATUSES])
            cursor.execute(f'''
                SELECT id, status FROM reply_queue
                WHERE account_id = ? AND email_id = ?
                AND status NOT IN ('sent', {failed_statuses_str})
                LIMIT 1
            ''', (self.account_id, email_id))
            
            existing = cursor.fetchone()
            if existing:
                queue_id = existing[0]
                existing_status = existing[1]
                
                # 如果邮件已存在，更新计划回复时间和状态
                cursor.execute('''
                    UPDATE reply_queue
                    SET scheduled_reply_time = ?, updated_at = ?, status = ?
                    WHERE id = ? AND account_id = ?
                ''', (
                    scheduled_reply_time.isoformat(),
                    datetime.now().isoformat(),
                    "pending",  # 重置为pending状态，确保会被处理
                    queue_id,
                    self.account_id
                ))
                
                conn.commit()
                conn.close()
                
                logger.debug(f"邮件已存在，更新队列记录，ID: {queue_id}，原状态: {existing_status}，新计划回复时间: {scheduled_reply_time}")
                return queue_id
        
        # 插入新记录
        cursor.execute('''
            INSERT INTO reply_queue (
                account_id, email_id, sender_email, subject, body,
                received_time, scheduled_reply_time, status, priority
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            self.account_id,
            email_id,
            email_data.get("sender_email", ""),
            email_data.get("subject", ""),
            email_data.get("body", ""),
            email_data.get("received_time", datetime.now().isoformat()),
            scheduled_reply_time.isoformat(),
            "pending",
            email_data.get("priority", 2)  # 默认正常优先级
        ))
        
        queue_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        logger.debug(f"邮件已加入队列，ID: {queue_id}，计划回复时间: {scheduled_reply_time}")
        return queue_id

    def get_pending_emails(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        获取待处理的邮件（状态为pending且计划时间已到或未到）
        
        Args:
            limit: 返回的最大记录数
            
        Returns:
            邮件列表
        """
        conn = self._get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # 获取状态为pending的邮件，按计划时间排序
        cursor.execute('''
            SELECT * FROM reply_queue
            WHERE account_id = ? AND status = 'pending'
            ORDER BY scheduled_reply_time ASC
            LIMIT ?
        ''', (self.account_id, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        emails = []
        for row in rows:
            emails.append(dict(row))
        
        return emails

    def get_due_emails(self, limit: int = 50, include_urgent: bool = True) -> List[Dict[str, Any]]:
        """
        获取到期的邮件（状态为pending且计划时间 <= 当前时间）
        
        Args:
            limit: 返回的最大记录数
            include_urgent: 是否包含加急邮件
            
        Returns:
            邮件列表
        """
        conn = self._get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        now = datetime.now().isoformat()
        
        if include_urgent:
            # 包含加急邮件，优先返回加急邮件
            cursor.execute('''
                SELECT * FROM reply_queue
                WHERE account_id = ? AND status IN ('pending', 'urgent_pending')
                AND scheduled_reply_time <= ?
                ORDER BY
                    CASE
                        WHEN status = 'urgent_pending' THEN 0
                        ELSE 1
                    END,
                    scheduled_reply_time ASC
                LIMIT ?
            ''', (self.account_id, now, limit))
        else:
            # 只包含普通待处理邮件
            cursor.execute('''
                SELECT * FROM reply_queue
                WHERE account_id = ? AND status = 'pending'
                AND scheduled_reply_time <= ?
                ORDER BY scheduled_reply_time ASC
                LIMIT ?
            ''', (self.account_id, now, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        emails = []
        for row in rows:
            emails.append(dict(row))
        
        return emails

    def get_emails_by_sender(self, sender_email: str, include_sent: bool = False) -> List[Dict[str, Any]]:
        """
        获取指定发件人的所有队列邮件
        
        Args:
            sender_email: 发件人邮箱
            include_sent: 是否包含已发送的邮件
            
        Returns:
            邮件列表
        """
        conn = self._get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if include_sent:
            cursor.execute('''
                SELECT * FROM reply_queue
                WHERE account_id = ? AND sender_email = ?
                ORDER BY scheduled_reply_time ASC
            ''', (self.account_id, sender_email))
        else:
            # 排除所有失败状态和已发送状态，只返回真正需要处理的邮件
            # 使用预定义的失败状态列表
            failed_statuses_str = ', '.join([f"'{status}'" for status in FAILED_STATUSES])
            cursor.execute(f'''
                SELECT * FROM reply_queue
                WHERE account_id = ? AND sender_email = ?
                AND status NOT IN ('sent', {failed_statuses_str})
                ORDER BY scheduled_reply_time ASC
            ''', (self.account_id, sender_email))
        
        rows = cursor.fetchall()
        conn.close()
        
        emails = []
        for row in rows:
            emails.append(dict(row))
        
        return emails

    def update_status(self, queue_id: int, status: str, **kwargs):
        """
        更新邮件状态
        
        Args:
            queue_id: 队列记录ID
            status: 新状态（pending, processing, sent, cancelled, urgent_pending）
            **kwargs: 其他可更新字段，如：
                - reply_content: 回复内容
                - actual_reply_time: 实际回复时间
                - temp_reply_sent: 是否已发送临时回复
                - priority: 优先级
                - scheduled_reply_time: 新的计划回复时间
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # 构建更新语句
        update_fields = ["status = ?", "updated_at = ?"]
        params = [status, datetime.now().isoformat()]
        
        if "reply_content" in kwargs:
            update_fields.append("reply_content = ?")
            params.append(kwargs["reply_content"])
        
        if "actual_reply_time" in kwargs:
            update_fields.append("actual_reply_time = ?")
            params.append(kwargs["actual_reply_time"])
        
        if "temp_reply_sent" in kwargs:
            update_fields.append("temp_reply_sent = ?")
            params.append(1 if kwargs["temp_reply_sent"] else 0)
        
        if "priority" in kwargs:
            update_fields.append("priority = ?")
            params.append(kwargs["priority"])
        
        if "scheduled_reply_time" in kwargs:
            update_fields.append("scheduled_reply_time = ?")
            params.append(kwargs["scheduled_reply_time"].isoformat())
        
        # 添加队列ID到参数列表
        params.append(queue_id)
        
        update_sql = f'''
            UPDATE reply_queue 
            SET {', '.join(update_fields)}
            WHERE id = ? AND account_id = ?
        '''
        params.append(self.account_id)
        
        cursor.execute(update_sql, params)
        conn.commit()
        conn.close()
        
        logger.debug(f"队列记录状态已更新，ID: {queue_id}，新状态: {status}")

    def remove_email(self, queue_id: int):
        """
        从队列中移除邮件（软删除：更新状态为cancelled）
        
        Args:
            queue_id: 队列记录ID
        """
        self.update_status(queue_id, "cancelled")

    def reschedule(self, queue_id: int, new_time: datetime):
        """
        重新安排回复时间
        
        Args:
            queue_id: 队列记录ID
            new_time: 新的计划回复时间
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE reply_queue 
            SET scheduled_reply_time = ?, updated_at = ?
            WHERE id = ? AND account_id = ?
        ''', (new_time.isoformat(), datetime.now().isoformat(), queue_id, self.account_id))
        
        conn.commit()
        conn.close()
        
        logger.debug(f"队列记录重新安排，ID: {queue_id}，新时间: {new_time}")

    def get_queue_stats(self) -> Dict[str, Any]:
        """
        获取队列统计信息
        
        Returns:
            统计字典
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        stats = {}
        
        # 各状态计数
        cursor.execute('''
            SELECT status, COUNT(*) as count FROM reply_queue
            WHERE account_id = ?
            GROUP BY status
        ''', (self.account_id,))
        
        for row in cursor.fetchall():
            stats[row[0]] = row[1]
        
        # 生成排除失败状态的SQL条件
        failed_statuses_str = ', '.join([f"'{status}'" for status in FAILED_STATUSES])
        
        # 待处理邮件总数（包括普通和加急，排除失败状态）
        cursor.execute(f'''
            SELECT COUNT(*) FROM reply_queue
            WHERE account_id = ? AND status IN ('pending', 'urgent_pending')
            AND status NOT IN ({failed_statuses_str})
        ''', (self.account_id,))
        
        stats["pending_count"] = cursor.fetchone()[0]
        
        # 加急邮件数量（排除失败状态）
        cursor.execute(f'''
            SELECT COUNT(*) FROM reply_queue
            WHERE account_id = ? AND status = 'urgent_pending'
            AND status NOT IN ({failed_statuses_str})
        ''', (self.account_id,))
        
        stats["urgent_count"] = cursor.fetchone()[0]
        
        # 最早的计划回复时间（排除失败状态）
        cursor.execute(f'''
            SELECT MIN(scheduled_reply_time) FROM reply_queue
            WHERE account_id = ? AND status IN ('pending', 'urgent_pending')
            AND status NOT IN ({failed_statuses_str})
        ''', (self.account_id,))
        
        min_time = cursor.fetchone()[0]
        stats["earliest_scheduled"] = min_time
        
        # 平均等待时间（小时）（排除失败状态）
        if stats["pending_count"] > 0:
            cursor.execute(f'''
                SELECT AVG(
                    (julianday(scheduled_reply_time) - julianday(received_time)) * 24
                ) FROM reply_queue
                WHERE account_id = ? AND status IN ('pending', 'urgent_pending')
                AND status NOT IN ({failed_statuses_str})
            ''', (self.account_id,))
            
            avg_hours = cursor.fetchone()[0]
            stats["avg_wait_hours"] = round(avg_hours, 2) if avg_hours else 0
        else:
            stats["avg_wait_hours"] = 0
        
        # 按优先级统计（排除失败状态）
        cursor.execute(f'''
            SELECT priority, COUNT(*) as count FROM reply_queue
            WHERE account_id = ? AND status IN ('pending', 'urgent_pending')
            AND status NOT IN ({failed_statuses_str})
            GROUP BY priority
        ''', (self.account_id,))
        
        priority_stats = {}
        for row in cursor.fetchall():
            priority_stats[row[0]] = row[1]
        stats["priority_stats"] = priority_stats
        
        conn.close()
        return stats

    def cleanup_old_records(self, days_old: int = 30):
        """
        清理旧记录（保留最近N天的记录）
        
        Args:
            days_old: 保留天数
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cutoff_date = (datetime.now() - timedelta(days=days_old)).isoformat()
        
        cursor.execute('''
            DELETE FROM reply_queue
            WHERE account_id = ? AND created_at < ?
        ''', (self.account_id, cutoff_date))
        
        deleted_count = cursor.rowcount
        conn.commit()
        conn.close()
        
        logger.info(f"清理了 {deleted_count} 条旧队列记录")
    
    def cleanup_failed_emails(self, days_old: int = 7):
        """
        清理失败状态的邮件记录
        
        Args:
            days_old: 保留天数，默认清理7天前的失败邮件
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cutoff_date = (datetime.now() - timedelta(days=days_old)).isoformat()
        
        # 生成失败状态列表
        failed_statuses_str = ', '.join([f"'{status}'" for status in FAILED_STATUSES])
        
        # 删除指定天数前的失败状态邮件
        cursor.execute(f'''
            DELETE FROM reply_queue
            WHERE account_id = ? AND status IN ({failed_statuses_str})
            AND created_at < ?
        ''', (self.account_id, cutoff_date))
        
        deleted_count = cursor.rowcount
        conn.commit()
        conn.close()
        
        if deleted_count > 0:
            logger.info(f"清理了 {deleted_count} 条失败状态邮件记录（{days_old}天前）")
        else:
            logger.debug(f"没有需要清理的失败状态邮件记录")
        
        return deleted_count

    def search(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        搜索队列邮件
        
        Args:
            query: 搜索关键词
            limit: 返回的最大记录数
            
        Returns:
            邮件列表
        """
        conn = self._get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM reply_queue
            WHERE account_id = ? AND (
                sender_email LIKE ? OR
                subject LIKE ? OR
                body LIKE ?
            )
            ORDER BY scheduled_reply_time DESC
            LIMIT ?
        ''', (self.account_id, f'%{query}%', f'%{query}%', f'%{query}%', limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        emails = []
        for row in rows:
            emails.append(dict(row))
        
        return emails
    
    def mark_as_urgent(self, queue_id: int, reason: str = ""):
        """
        标记邮件为加急
        
        Args:
            queue_id: 队列记录ID
            reason: 加急原因
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE reply_queue
            SET status = 'urgent_pending', priority = 1, updated_at = ?, urgent_reason = ?
            WHERE id = ? AND account_id = ?
        ''', (datetime.now().isoformat(), reason, queue_id, self.account_id))
        
        conn.commit()
        conn.close()
        
        logger.info(f"邮件标记为加急，ID: {queue_id}，原因: {reason}")
    
    def get_urgent_emails(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        获取加急邮件
        
        Args:
            limit: 返回的最大记录数
            
        Returns:
            加急邮件列表
        """
        conn = self._get_connection()
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT * FROM reply_queue
            WHERE account_id = ? AND status = 'urgent_pending'
            ORDER BY scheduled_reply_time ASC
            LIMIT ?
        ''', (self.account_id, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        emails = []
        for row in rows:
            emails.append(dict(row))
        
        return emails
    
    def adjust_priority_dynamically(self, queue_id: int, urgency_score: float, sender_importance: float) -> int:
        """
        动态调整优先级
        
        Args:
            queue_id: 队列记录ID
            urgency_score: 紧急程度分数 (0-1)
            sender_importance: 发件人重要性分数 (0-1)
            
        Returns:
            新的优先级 (1-5，1为最高)
        """
        # 计算动态优先级
        # 紧急程度权重: 0.6，发件人重要性权重: 0.4
        combined_score = urgency_score * 0.6 + sender_importance * 0.4
        
        # 将分数映射到优先级 (1-5)
        if combined_score >= 0.8:
            new_priority = 1  # 最高优先级
        elif combined_score >= 0.6:
            new_priority = 2  # 高优先级
        elif combined_score >= 0.4:
            new_priority = 3  # 中等优先级
        elif combined_score >= 0.2:
            new_priority = 4  # 低优先级
        else:
            new_priority = 5  # 最低优先级
        
        # 更新数据库
        conn = self._get_connection()
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE reply_queue
            SET priority = ?, updated_at = ?
            WHERE id = ? AND account_id = ?
        ''', (new_priority, datetime.now().isoformat(), queue_id, self.account_id))
        
        conn.commit()
        conn.close()
        
        logger.debug(f"动态调整优先级，ID: {queue_id}，新优先级: {new_priority}，综合分数: {combined_score:.2f}")
        return new_priority
    
    def reassess_sender_emails(self, sender_email: str, new_email_urgency: float) -> List[int]:
        """
        重新评估同一发件人的所有待回复邮件
        
        Args:
            sender_email: 发件人邮箱
            new_email_urgency: 新邮件的紧急程度分数
            
        Returns:
            被重新安排的邮件ID列表
        """
        # 获取该发件人的所有待回复邮件
        pending_emails = self.get_emails_by_sender(sender_email, include_sent=False)
        
        reassessed_ids = []
        
        for email in pending_emails:
            queue_id = email["id"]
            current_time = datetime.fromisoformat(email["scheduled_reply_time"].replace('Z', '+00:00'))
            
            # 如果新邮件紧急程度高，提前回复时间
            if new_email_urgency >= 0.7:  # 高紧急程度
                # 提前到1-6小时内回复
                new_time = datetime.now() + timedelta(hours=max(1, 6 * (1 - new_email_urgency)))
                
                # 确保新时间不晚于原定时间
                if new_time < current_time:
                    self.reschedule(queue_id, new_time)
                    reassessed_ids.append(queue_id)
                    logger.info(f"重新安排邮件 {queue_id}，原时间: {current_time}，新时间: {new_time}")
            
            # 如果新邮件显示用户着急，调整所有相关邮件的优先级
            if new_email_urgency >= 0.5:
                # 提高优先级
                conn = self._get_connection()
                cursor = conn.cursor()
                
                cursor.execute('''
                    UPDATE reply_queue
                    SET priority = MAX(1, priority - 1), updated_at = ?
                    WHERE id = ? AND account_id = ? AND priority > 1
                ''', (datetime.now().isoformat(), queue_id, self.account_id))
                
                conn.commit()
                conn.close()
        
        return reassessed_ids
    
    def log_status_distribution(self):
        """
        记录邮件状态分布日志
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        # 获取所有状态计数
        cursor.execute('''
            SELECT status, COUNT(*) as count FROM reply_queue
            WHERE account_id = ?
            GROUP BY status
            ORDER BY count DESC
        ''', (self.account_id,))
        
        status_counts = {}
        total_emails = 0
        for row in cursor.fetchall():
            status = row[0]
            count = row[1]
            status_counts[status] = count
            total_emails += count
        
        # 计算失败状态邮件数量
        failed_count = 0
        for status in FAILED_STATUSES:
            failed_count += status_counts.get(status, 0)
        
        # 计算待处理状态邮件数量
        pending_count = 0
        for status in PENDING_STATUSES:
            pending_count += status_counts.get(status, 0)
        
        # 记录详细日志
        logger.info(f"邮件状态分布统计 - 账户: {self.account_id}")
        logger.info(f"  邮件总数: {total_emails}")
        logger.info(f"  待处理邮件: {pending_count} (状态: {PENDING_STATUSES})")
        logger.info(f"  失败状态邮件: {failed_count} (状态: {FAILED_STATUSES})")
        
        # 记录各状态详细数量
        if status_counts:
            logger.info("  各状态详细分布:")
            for status, count in sorted(status_counts.items(), key=lambda x: x[1], reverse=True):
                percentage = (count / total_emails * 100) if total_emails > 0 else 0
                logger.info(f"    {status}: {count} ({percentage:.1f}%)")
        
        # 记录清理建议
        if failed_count > 0:
            logger.info(f"  建议: 有 {failed_count} 条失败状态邮件，可使用 cleanup_failed_emails() 方法清理")
        
        conn.close()
        return status_counts
    
    def get_urgent_queue_stats(self) -> Dict[str, Any]:
        """
        获取加急队列统计信息
        
        Returns:
            加急队列统计字典
        """
        conn = self._get_connection()
        cursor = conn.cursor()
        
        stats = {}
        
        # 加急邮件总数
        cursor.execute('''
            SELECT COUNT(*) FROM reply_queue
            WHERE account_id = ? AND status = 'urgent_pending'
        ''', (self.account_id,))
        
        stats["total_urgent"] = cursor.fetchone()[0]
        
        # 即将到期的加急邮件（1小时内）
        one_hour_later = (datetime.now() + timedelta(hours=1)).isoformat()
        cursor.execute('''
            SELECT COUNT(*) FROM reply_queue
            WHERE account_id = ? AND status = 'urgent_pending'
            AND scheduled_reply_time <= ?
        ''', (self.account_id, one_hour_later))
        
        stats["urgent_due_soon"] = cursor.fetchone()[0]
        
        # 按发件人统计加急邮件
        cursor.execute('''
            SELECT sender_email, COUNT(*) as count FROM reply_queue
            WHERE account_id = ? AND status = 'urgent_pending'
            GROUP BY sender_email
            ORDER BY count DESC
        ''', (self.account_id,))
        
        sender_stats = {}
        for row in cursor.fetchall():
            sender_stats[row[0]] = row[1]
        stats["urgent_by_sender"] = sender_stats
        
        # 平均加急等待时间
        if stats["total_urgent"] > 0:
            cursor.execute('''
                SELECT AVG(
                    (julianday(scheduled_reply_time) - julianday(received_time)) * 24
                ) FROM reply_queue
                WHERE account_id = ? AND status = 'urgent_pending'
            ''', (self.account_id,))
            
            avg_hours = cursor.fetchone()[0]
            stats["avg_urgent_wait_hours"] = round(avg_hours, 2) if avg_hours else 0
        else:
            stats["avg_urgent_wait_hours"] = 0
        
        conn.close()
        return stats


if __name__ == "__main__":
    # 简单测试，检查导入是否正常
    print("QueueManager 模块导入成功")
    print("可用方法:")
    print("- add_email")
    print("- get_pending_emails")
    print("- get_due_emails")
    print("- update_status")
    print("- get_queue_stats")