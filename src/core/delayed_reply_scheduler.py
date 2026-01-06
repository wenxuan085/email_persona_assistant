#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
延时回复定时任务系统
基于APScheduler实现可靠的定时任务调度，支持任务持久化、重试机制和健康检查
"""

import logging
import json
import sqlite3
import threading
import time
import uuid
from typing import Dict, Any, Optional, List, Callable, Union
from datetime import datetime, timedelta
from dataclasses import dataclass, field, asdict
from enum import Enum

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.executors.pool import ThreadPoolExecutor, ProcessPoolExecutor
from apscheduler.events import EVENT_JOB_EXECUTED, EVENT_JOB_ERROR, EVENT_JOB_MISSED

logger = logging.getLogger(__name__)


class TaskStatus(Enum):
    """任务状态枚举"""
    PENDING = "pending"
    SCHEDULED = "scheduled"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    RETRYING = "retrying"


class TaskPriority(Enum):
    """任务优先级枚举"""
    HIGH = 1
    MEDIUM = 2
    LOW = 3


@dataclass
class TaskMetadata:
    """任务元数据"""
    task_id: str
    task_type: str
    queue_id: Optional[int] = None
    email_id: Optional[str] = None
    sender_email: Optional[str] = None
    account_id: str = "default"
    priority: TaskPriority = TaskPriority.MEDIUM
    scheduled_time: Optional[datetime] = None
    max_retries: int = 3
    retry_count: int = 0
    last_attempt: Optional[datetime] = None
    next_retry: Optional[datetime] = None
    status: TaskStatus = TaskStatus.PENDING
    error_message: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = asdict(self)
        data["priority"] = self.priority.value
        data["status"] = self.status.value
        data["scheduled_time"] = self.scheduled_time.isoformat() if self.scheduled_time else None
        data["last_attempt"] = self.last_attempt.isoformat() if self.last_attempt else None
        data["next_retry"] = self.next_retry.isoformat() if self.next_retry else None
        data["created_at"] = self.created_at.isoformat()
        data["updated_at"] = self.updated_at.isoformat()
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TaskMetadata':
        """从字典创建实例"""
        # 处理枚举字段
        if "priority" in data:
            data["priority"] = TaskPriority(data["priority"])
        if "status" in data:
            data["status"] = TaskStatus(data["status"])
        
        # 处理时间字段
        time_fields = ["scheduled_time", "last_attempt", "next_retry", "created_at", "updated_at"]
        for field_name in time_fields:
            if field_name in data and data[field_name]:
                data[field_name] = datetime.fromisoformat(data[field_name].replace('Z', '+00:00'))
        
        return cls(**data)


class DelayedReplyScheduler:
    """延时回复调度器"""
    
    def __init__(self, db_path: str, config_dir: str = "config"):
        """
        初始化延时回复调度器
        
        Args:
            db_path: 数据库文件路径
            config_dir: 配置目录路径
        """
        self.db_path = db_path
        self.config_dir = config_dir
        
        # 初始化任务存储
        self.task_store = {}
        self.job_store = {}
        
        # 初始化APScheduler
        self.scheduler = self._init_scheduler()
        
        # 注册事件监听器
        self._register_event_listeners()
        
        # 任务处理器注册表
        self.task_handlers = {}
        
        # 重试策略配置
        self.retry_policy = {
            "max_retries": 3,
            "retry_delays": [60, 300, 1800],  # 1分钟, 5分钟, 30分钟
            "backoff_factor": 2.0
        }
        
        # 健康检查配置
        self.health_check_interval = 300  # 5分钟
        
        # 确保数据库表存在
        self._ensure_table_exists()
        
        logger.info(f"延时回复调度器初始化完成，数据库: {db_path}")
    
    def _init_scheduler(self) -> BackgroundScheduler:
        """初始化APScheduler"""
        # 配置作业存储
        jobstores = {
            'default': MemoryJobStore(),
            'sqlite': SQLAlchemyJobStore(url=f'sqlite:///{self.db_path}')
        }
        
        # 配置执行器
        executors = {
            'default': ThreadPoolExecutor(20),
            'processpool': ProcessPoolExecutor(5)
        }
        
        # 配置作业选项
        job_defaults = {
            'coalesce': True,  # 合并错过的作业
            'max_instances': 3,  # 最大并发实例数
            'misfire_grace_time': 60  # 错过执行的宽限时间（秒）
        }
        
        # 创建调度器
        scheduler = BackgroundScheduler(
            jobstores=jobstores,
            executors=executors,
            job_defaults=job_defaults,
            timezone='Asia/Shanghai'
        )
        
        return scheduler
    
    def _register_event_listeners(self):
        """注册事件监听器"""
        self.scheduler.add_listener(self._on_job_executed, EVENT_JOB_EXECUTED)
        self.scheduler.add_listener(self._on_job_error, EVENT_JOB_ERROR)
        self.scheduler.add_listener(self._on_job_missed, EVENT_JOB_MISSED)
    
    def _on_job_executed(self, event):
        """作业执行成功事件处理"""
        job_id = event.job_id
        logger.debug(f"作业执行成功: {job_id}")
        
        # 更新任务状态
        if job_id in self.task_store:
            task_meta = self.task_store[job_id]
            task_meta.status = TaskStatus.COMPLETED
            task_meta.updated_at = datetime.now()
            self._save_task_metadata(task_meta)
    
    def _on_job_error(self, event):
        """作业执行错误事件处理"""
        job_id = event.job_id
        exception = event.exception
        traceback = event.traceback
        
        logger.error(f"作业执行失败: {job_id}, 异常: {exception}")
        
        # 处理任务重试
        if job_id in self.task_store:
            task_meta = self.task_store[job_id]
            self._handle_task_failure(task_meta, str(exception))
    
    def _on_job_missed(self, event):
        """作业错过执行事件处理"""
        job_id = event.job_id
        logger.warning(f"作业错过执行: {job_id}")
        
        # 可以重新调度错过的作业
        if job_id in self.task_store:
            task_meta = self.task_store[job_id]
            if task_meta.retry_count < task_meta.max_retries:
                self._reschedule_task(task_meta)
    
    def _handle_task_failure(self, task_meta: TaskMetadata, error_message: str):
        """处理任务失败"""
        task_meta.error_message = error_message
        task_meta.retry_count += 1
        task_meta.last_attempt = datetime.now()
        
        if task_meta.retry_count <= task_meta.max_retries:
            # 计算下次重试时间
            delay_seconds = self._calculate_retry_delay(task_meta.retry_count)
            task_meta.next_retry = datetime.now() + timedelta(seconds=delay_seconds)
            task_meta.status = TaskStatus.RETRYING
            
            # 重新调度任务
            self._reschedule_task(task_meta)
            logger.info(f"任务 {task_meta.task_id} 将在 {delay_seconds} 秒后重试 (第 {task_meta.retry_count} 次)")
        else:
            # 达到最大重试次数
            task_meta.status = TaskStatus.FAILED
            logger.error(f"任务 {task_meta.task_id} 已达到最大重试次数，标记为失败")
        
        task_meta.updated_at = datetime.now()
        self._save_task_metadata(task_meta)
    
    def _calculate_retry_delay(self, retry_count: int) -> int:
        """计算重试延迟时间"""
        if retry_count <= len(self.retry_policy["retry_delays"]):
            return self.retry_policy["retry_delays"][retry_count - 1]
        else:
            # 指数退避
            base_delay = self.retry_policy["retry_delays"][-1]
            return int(base_delay * (self.retry_policy["backoff_factor"] ** (retry_count - len(self.retry_policy["retry_delays"]))))
    
    def _reschedule_task(self, task_meta: TaskMetadata):
        """重新调度任务"""
        if task_meta.next_retry:
            # 移除原有作业
            if task_meta.task_id in self.job_store:
                try:
                    self.scheduler.remove_job(task_meta.task_id)
                except:
                    pass
            
            # 创建新的作业
            job = self.scheduler.add_job(
                func=self._execute_task_wrapper,
                trigger='date',
                run_date=task_meta.next_retry,
                args=[task_meta.task_id],
                id=task_meta.task_id,
                name=f"retry_{task_meta.task_type}_{task_meta.task_id}",
                misfire_grace_time=30
            )
            
            self.job_store[task_meta.task_id] = job
            logger.debug(f"任务 {task_meta.task_id} 已重新调度到 {task_meta.next_retry}")
    
    def _execute_task_wrapper(self, task_id: str):
        """任务执行包装器"""
        if task_id not in self.task_store:
            logger.error(f"任务不存在: {task_id}")
            return
        
        task_meta = self.task_store[task_id]
        task_meta.status = TaskStatus.RUNNING
        task_meta.last_attempt = datetime.now()
        task_meta.updated_at = datetime.now()
        
        try:
            # 执行任务
            if task_meta.task_type in self.task_handlers:
                handler = self.task_handlers[task_meta.task_type]
                result = handler(task_meta)
                logger.info(f"任务执行成功: {task_id}, 类型: {task_meta.task_type}")
                return result
            else:
                raise ValueError(f"未注册的任务处理器: {task_meta.task_type}")
                
        except Exception as e:
            # 错误处理在事件监听器中完成
            raise
    
    def _ensure_table_exists(self):
        """确保任务元数据表存在"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 创建任务元数据表（如果不存在）
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS task_metadata (
                    task_id TEXT PRIMARY KEY,
                    task_type TEXT NOT NULL,
                    queue_id INTEGER,
                    email_id TEXT,
                    sender_email TEXT,
                    account_id TEXT NOT NULL,
                    priority INTEGER NOT NULL,
                    scheduled_time DATETIME,
                    max_retries INTEGER DEFAULT 3,
                    retry_count INTEGER DEFAULT 0,
                    last_attempt DATETIME,
                    next_retry DATETIME,
                    status TEXT NOT NULL,
                    error_message TEXT,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL
                )
            ''')
            
            # 创建索引
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_task_metadata_status
                ON task_metadata(status, scheduled_time)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_task_metadata_account
                ON task_metadata(account_id, status)
            ''')
            cursor.execute('''
                CREATE INDEX IF NOT EXISTS idx_task_metadata_scheduled
                ON task_metadata(scheduled_time)
            ''')
            
            conn.commit()
            conn.close()
            logger.debug("任务元数据表已确保存在")
            
        except Exception as e:
            logger.error(f"确保任务元数据表存在失败: {e}")
            # 不抛出异常，让调用者决定如何处理
    
    def _save_task_metadata(self, task_meta: TaskMetadata):
        """保存任务元数据到数据库"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 插入或更新任务元数据
            data = task_meta.to_dict()
            cursor.execute('''
                INSERT OR REPLACE INTO task_metadata
                (task_id, task_type, queue_id, email_id, sender_email, account_id, priority,
                 scheduled_time, max_retries, retry_count, last_attempt, next_retry,
                 status, error_message, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                data["task_id"],
                data["task_type"],
                data["queue_id"],
                data["email_id"],
                data["sender_email"],
                data["account_id"],
                data["priority"],
                data["scheduled_time"],
                data["max_retries"],
                data["retry_count"],
                data["last_attempt"],
                data["next_retry"],
                data["status"],
                data["error_message"],
                data["created_at"],
                data["updated_at"]
            ))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"保存任务元数据失败: {e}")
    
    def _load_task_metadata(self, task_id: str) -> Optional[TaskMetadata]:
        """从数据库加载任务元数据"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM task_metadata WHERE task_id = ?
            ''', (task_id,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row:
                data = dict(row)
                return TaskMetadata.from_dict(data)
            
        except sqlite3.OperationalError as e:
            # 检查是否是"no such table"错误
            if "no such table" in str(e) or "no such table: task_metadata" in str(e):
                logger.warning(f"任务元数据表不存在，无法加载任务: {e}")
                # 不记录为错误，只是警告
            else:
                logger.error(f"加载任务元数据失败: {e}")
        except Exception as e:
            logger.error(f"加载任务元数据失败: {e}")
        
        return None
    
    def start(self):
        """启动调度器"""
        if self.scheduler.running:
            logger.warning("调度器已在运行")
            return
        
        # 加载未完成的任务
        self._load_pending_tasks()
        
        # 启动调度器
        self.scheduler.start()
        
        # 安排健康检查任务
        self.scheduler.add_job(
            func=self._health_check,
            trigger='interval',
            seconds=self.health_check_interval,
            id='health_check',
            name='系统健康检查'
        )
        
        logger.info("延时回复调度器已启动")
    
    def stop(self):
        """停止调度器"""
        if not self.scheduler.running:
            logger.warning("调度器未在运行")
            return
        
        self.scheduler.shutdown(wait=True)
        logger.info("延时回复调度器已停止")
    
    def _load_pending_tasks(self):
        """加载未完成的任务"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT * FROM task_metadata
                WHERE status IN (?, ?, ?)
                ORDER BY scheduled_time ASC
            ''', (TaskStatus.PENDING.value, TaskStatus.SCHEDULED.value, TaskStatus.RETRYING.value))
            
            rows = cursor.fetchall()
            conn.close()
            
            for row in rows:
                data = dict(row)
                task_meta = TaskMetadata.from_dict(data)
                self.task_store[task_meta.task_id] = task_meta
                
                # 如果任务应该在未来执行，重新调度
                if task_meta.scheduled_time and task_meta.scheduled_time > datetime.now():
                    self._schedule_task_internal(task_meta)
            
            logger.info(f"已加载 {len(rows)} 个未完成任务")
            
        except sqlite3.OperationalError as e:
            # 检查是否是"no such table"错误
            if "no such table" in str(e) or "no such table: task_metadata" in str(e):
                logger.warning(f"任务元数据表不存在，尝试创建: {e}")
                try:
                    self._ensure_table_exists()
                    # 表创建后不需要重试加载，因为新表是空的
                    logger.info("表创建成功，无需加载任务")
                except Exception as create_error:
                    logger.error(f"创建表失败: {create_error}")
            else:
                logger.error(f"加载未完成任务失败: {e}")
        except Exception as e:
            logger.error(f"加载未完成任务失败: {e}")
    
    def _health_check(self):
        """系统健康检查"""
        try:
            # 检查调度器状态
            scheduler_running = self.scheduler.running
            
            # 检查作业数量
            job_count = len(self.scheduler.get_jobs())
            
            # 检查任务存储状态
            task_count = len(self.task_store)
            
            # 检查数据库连接
            db_ok = False
            try:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                db_ok = True
                conn.close()
            except:
                pass
            
            health_status = {
                "timestamp": datetime.now().isoformat(),
                "scheduler_running": scheduler_running,
                "job_count": job_count,
                "task_count": task_count,
                "database_ok": db_ok,
                "pending_tasks": self.get_pending_task_count(),
                "failed_tasks": self.get_failed_task_count()
            }
            
            logger.debug(f"健康检查: {health_status}")
            
            # 如果发现问题，记录警告
            if not scheduler_running:
                logger.warning("调度器未运行")
            if not db_ok:
                logger.warning("数据库连接失败")
            
            return health_status
            
        except Exception as e:
            logger.error(f"健康检查失败: {e}")
            return {"error": str(e)}
    
    def schedule_reply_task(self, queue_id: int, email_data: Dict[str, Any],
                           scheduled_time: datetime, priority: TaskPriority = TaskPriority.MEDIUM) -> str:
        """
        安排回复任务
        
        Args:
            queue_id: 队列ID
            email_data: 邮件数据
            scheduled_time: 计划回复时间
            priority: 任务优先级
            
        Returns:
            任务ID
        """
        # 生成任务ID
        task_id = f"reply_{queue_id}_{uuid.uuid4().hex[:8]}"
        
        # 创建任务元数据
        task_meta = TaskMetadata(
            task_id=task_id,
            task_type="reply_email",
            queue_id=queue_id,
            email_id=email_data.get("email_id"),
            sender_email=email_data.get("sender_email"),
            account_id=email_data.get("account_id", "default"),
            priority=priority,
            scheduled_time=scheduled_time,
            status=TaskStatus.SCHEDULED
        )
        
        # 保存任务元数据
        self._save_task_metadata(task_meta)
        
        # 调度任务
        self._schedule_task_internal(task_meta)
        
        logger.info(f"回复任务已安排，ID: {task_id}, 队列ID: {queue_id}, 时间: {scheduled_time}")
        
        return task_id
    
    def _schedule_task_internal(self, task_meta: TaskMetadata):
        """内部任务调度方法"""
        if task_meta.scheduled_time <= datetime.now():
            # 如果时间已过，立即执行
            job = self.scheduler.add_job(
                func=self._execute_task_wrapper,
                trigger='date',
                run_date=datetime.now() + timedelta(seconds=1),
                args=[task_meta.task_id],
                id=task_meta.task_id,
                name=f"{task_meta.task_type}_{task_meta.task_id}",
                misfire_grace_time=30
            )
        else:
            # 按计划时间执行
            job = self.scheduler.add_job(
                func=self._execute_task_wrapper,
                trigger='date',
                run_date=task_meta.scheduled_time,
                args=[task_meta.task_id],
                id=task_meta.task_id,
                name=f"{task_meta.task_type}_{task_meta.task_id}",
                misfire_grace_time=30
            )
        
        self.task_store[task_meta.task_id] = task_meta
        self.job_store[task_meta.task_id] = job
    
    def cancel_task(self, task_id: str) -> bool:
        """
        取消任务
        
        Args:
            task_id: 任务ID
            
        Returns:
            是否成功取消
        """
        try:
            # 从调度器中移除作业
            if task_id in self.job_store:
                self.scheduler.remove_job(task_id)
                del self.job_store[task_id]
            
            # 更新任务状态
            if task_id in self.task_store:
                task_meta = self.task_store[task_id]
                task_meta.status = TaskStatus.CANCELLED
                task_meta.updated_at = datetime.now()
                self._save_task_metadata(task_meta)
                del self.task_store[task_id]
            
            logger.info(f"任务已取消: {task_id}")
            return True
            
        except Exception as e:
            logger.error(f"取消任务失败: {task_id}, 错误: {e}")
            return False
    
    def reschedule_task(self, task_id: str, new_time: datetime) -> bool:
        """
        重新安排任务时间
        
        Args:
            task_id: 任务ID
            new_time: 新的计划时间
            
        Returns:
            是否成功重新安排
        """
        try:
            if task_id not in self.task_store:
                logger.error(f"任务不存在: {task_id}")
                return False
            
            # 取消原有作业
            if task_id in self.job_store:
                self.scheduler.remove_job(task_id)
                del self.job_store[task_id]
            
            # 更新任务元数据
            task_meta = self.task_store[task_id]
            task_meta.scheduled_time = new_time
            task_meta.status = TaskStatus.SCHEDULED
            task_meta.updated_at = datetime.now()
            
            # 重新调度
            self._schedule_task_internal(task_meta)
            
            # 保存更新
            self._save_task_metadata(task_meta)
            
            logger.info(f"任务已重新安排: {task_id}, 新时间: {new_time}")
            return True
            
        except Exception as e:
            logger.error(f"重新安排任务失败: {task_id}, 错误: {e}")
            return False
    
    def register_task_handler(self, task_type: str, handler: Callable):
        """
        注册任务处理器
        
        Args:
            task_type: 任务类型
            handler: 处理函数
        """
        self.task_handlers[task_type] = handler
        logger.info(f"任务处理器已注册: {task_type} -> {handler.__name__}")
    
    def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """
        获取任务状态
        
        Args:
            task_id: 任务ID
            
        Returns:
            任务状态信息
        """
        if task_id in self.task_store:
            task_meta = self.task_store[task_id]
            return task_meta.to_dict()
        
        # 尝试从数据库加载
        task_meta = self._load_task_metadata(task_id)
        if task_meta:
            self.task_store[task_id] = task_meta
            return task_meta.to_dict()
        
        return None
    
    def get_pending_tasks(self, account_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        获取待处理任务列表
        
        Args:
            account_id: 账户ID（可选）
            
        Returns:
            任务列表
        """
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            if account_id:
                cursor.execute('''
                    SELECT * FROM task_metadata
                    WHERE status IN (?, ?, ?) AND account_id = ?
                    ORDER BY scheduled_time ASC
                ''', (TaskStatus.PENDING.value, TaskStatus.SCHEDULED.value, TaskStatus.RETRYING.value, account_id))
            else:
                cursor.execute('''
                    SELECT * FROM task_metadata
                    WHERE status IN (?, ?, ?)
                    ORDER BY scheduled_time ASC
                ''', (TaskStatus.PENDING.value, TaskStatus.SCHEDULED.value, TaskStatus.RETRYING.value))
            
            rows = cursor.fetchall()
            conn.close()
            
            tasks = []
            for row in rows:
                data = dict(row)
                task_meta = TaskMetadata.from_dict(data)
                tasks.append(task_meta.to_dict())
            
            return tasks
            
        except sqlite3.OperationalError as e:
            # 检查是否是"no such table"错误
            if "no such table" in str(e) or "no such table: task_metadata" in str(e):
                logger.warning(f"任务元数据表不存在，尝试创建: {e}")
                try:
                    self._ensure_table_exists()
                    # 表创建后重试查询
                    return self.get_pending_tasks(account_id)
                except Exception as create_error:
                    logger.error(f"创建表后重试查询失败: {create_error}")
                    return []
            else:
                logger.error(f"获取待处理任务失败: {e}")
                return []
        except Exception as e:
            logger.error(f"获取待处理任务失败: {e}")
            return []
    
    def get_pending_task_count(self, account_id: Optional[str] = None) -> int:
        """
        获取待处理任务数量
        
        Args:
            account_id: 账户ID（可选）
            
        Returns:
            任务数量
        """
        tasks = self.get_pending_tasks(account_id)
        return len(tasks)
    
    def get_failed_task_count(self, account_id: Optional[str] = None) -> int:
        """
        获取失败任务数量
        
        Args:
            account_id: 账户ID（可选）
            
        Returns:
            任务数量
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            if account_id:
                cursor.execute('''
                    SELECT COUNT(*) FROM task_metadata
                    WHERE status = ? AND account_id = ?
                ''', (TaskStatus.FAILED.value, account_id))
            else:
                cursor.execute('''
                    SELECT COUNT(*) FROM task_metadata
                    WHERE status = ?
                ''', (TaskStatus.FAILED.value,))
            
            count = cursor.fetchone()[0]
            conn.close()
            
            return count
            
        except sqlite3.OperationalError as e:
            # 检查是否是"no such table"错误
            if "no such table" in str(e) or "no such table: task_metadata" in str(e):
                logger.warning(f"任务元数据表不存在，尝试创建: {e}")
                try:
                    self._ensure_table_exists()
                    # 表创建后重试查询
                    return self.get_failed_task_count(account_id)
                except Exception as create_error:
                    logger.error(f"创建表后重试查询失败: {create_error}")
                    return 0
            else:
                logger.error(f"获取失败任务数量失败: {e}")
                return 0
        except Exception as e:
            logger.error(f"获取失败任务数量失败: {e}")
            return 0
    
    def cleanup_old_tasks(self, days_old: int = 30):
        """
        清理旧任务记录
        
        Args:
            days_old: 保留天数
        """
        try:
            cutoff_date = (datetime.now() - timedelta(days=days_old)).isoformat()
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                DELETE FROM task_metadata
                WHERE created_at < ? AND status IN (?, ?, ?)
            ''', (cutoff_date, TaskStatus.COMPLETED.value, TaskStatus.FAILED.value, TaskStatus.CANCELLED.value))
            
            deleted_count = cursor.rowcount
            conn.commit()
            conn.close()
            
            logger.info(f"清理了 {deleted_count} 条旧任务记录")
            
        except sqlite3.OperationalError as e:
            # 检查是否是"no such table"错误
            if "no such table" in str(e) or "no such table: task_metadata" in str(e):
                logger.warning(f"任务元数据表不存在，跳过清理: {e}")
                # 不记录为错误，只是警告
            else:
                logger.error(f"清理旧任务失败: {e}")
        except Exception as e:
            logger.error(f"清理旧任务失败: {e}")
    
    def get_scheduler_stats(self) -> Dict[str, Any]:
        """
        获取调度器统计信息
        
        Returns:
            统计字典
        """
        # 获取APScheduler统计
        jobs = self.scheduler.get_jobs()
        
        # 按状态统计任务
        status_counts = {}
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT status, COUNT(*) FROM task_metadata GROUP BY status
            ''')
            
            for row in cursor.fetchall():
                status_counts[row[0]] = row[1]
            
            conn.close()
        except sqlite3.OperationalError as e:
            # 检查是否是"no such table"错误
            if "no such table" in str(e) or "no such table: task_metadata" in str(e):
                logger.warning(f"任务元数据表不存在，跳过统计: {e}")
                # 不记录为错误，只是警告
            else:
                logger.error(f"获取任务统计失败: {e}")
        except Exception as e:
            logger.error(f"获取任务统计失败: {e}")
        
        # 健康检查结果
        health_status = self._health_check()
        
        return {
            "scheduler_running": self.scheduler.running,
            "job_count": len(jobs),
            "task_store_size": len(self.task_store),
            "job_store_size": len(self.job_store),
            "task_handlers": len(self.task_handlers),
            "status_counts": status_counts,
            "health_status": health_status,
            "timestamp": datetime.now().isoformat()
        }
    
    def force_execute_task(self, task_id: str) -> bool:
        """
        强制立即执行任务
        
        Args:
            task_id: 任务ID
            
        Returns:
            是否成功执行
        """
        try:
            if task_id not in self.task_store:
                logger.error(f"任务不存在: {task_id}")
                return False
            
            # 立即执行任务
            self._execute_task_wrapper(task_id)
            return True
            
        except Exception as e:
            logger.error(f"强制执行任务失败: {task_id}, 错误: {e}")
            return False


if __name__ == "__main__":
    # 简单测试
    print("DelayedReplyScheduler 模块导入成功")
    print("主要功能:")
    print("- schedule_reply_task: 安排回复任务")
    print("- cancel_task: 取消任务")
    print("- reschedule_task: 重新安排任务")
    print("- get_scheduler_stats: 获取调度器统计")
    print("- start/stop: 启动/停止调度器")
    
    # 创建测试实例
    scheduler = DelayedReplyScheduler("data/email_history.db")
    print(f"调度器初始化完成，数据库: {scheduler.db_path}")
    
    # 测试任务处理器注册
    def test_handler(task_meta):
        print(f"测试处理器执行: {task_meta.task_id}")
        return {"success": True}
    
    scheduler.register_task_handler("reply_email", test_handler)
    print("测试处理器已注册")
