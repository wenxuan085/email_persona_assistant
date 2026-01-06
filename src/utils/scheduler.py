#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
任务调度器
负责管理定时任务：邮件检查、主动发送、节日触发等
"""

import logging
import threading
import time
import random
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime, timedelta
from queue import Queue, Empty
import schedule

logger = logging.getLogger(__name__)


class TaskScheduler:
    def __init__(self, config_path: str):
        """
        初始化任务调度器
        
        Args:
            config_path: triggers.json 配置文件路径
        """
        self.config_path = config_path
        self.config = self._load_config()
        self.running = False
        self.thread = None
        self.task_queue = Queue()
        self.scheduled_tasks = []
        
        logger.info("任务调度器初始化完成")

    def _load_config(self) -> Dict[str, Any]:
        """加载配置"""
        import json
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.error(f"调度器配置文件不存在: {self.config_path}")
            raise
        except json.JSONDecodeError as e:
            logger.error(f"调度器配置文件JSON格式错误: {e}")
            raise

    def start(self):
        """启动调度器"""
        if self.running:
            logger.warning("调度器已在运行")
            return
        
        self.running = True
        self.thread = threading.Thread(target=self._run_scheduler, daemon=True)
        self.thread.start()
        logger.info("任务调度器已启动")

    def stop(self):
        """停止调度器"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info("任务调度器已停止")

    def _run_scheduler(self):
        """调度器主循环"""
        # 清理现有任务
        schedule.clear()
        
        # 安排邮件检查任务
        if self.config.get("reply", {}).get("enabled", True):
            check_interval = self.config["reply"].get("check_interval_minutes", 5)
            schedule.every(check_interval).minutes.do(
                self._enqueue_task, "check_emails", {"type": "check_emails"}
            )
            logger.info(f"邮件检查任务已安排，间隔 {check_interval} 分钟")
        
        # 安排主动发送任务
        if self.config.get("proactive", {}).get("enabled", True):
            self._schedule_proactive_tasks()
        
        # 安排节日检查任务
        if self.config.get("festival_triggers", {}).get("enabled", True):
            schedule.every().day.at("09:00").do(
                self._enqueue_task, "check_festivals", {"type": "check_festivals"}
            )
            logger.info("节日检查任务已安排，每天 09:00")
        
        # 安排特殊日期检查任务
        if self.config.get("special_date_triggers", {}).get("enabled", True):
            check_time = self.config["special_date_triggers"].get("check_time", "08:00")
            schedule.every().day.at(check_time).do(
                self._enqueue_task, "check_special_dates", {"type": "check_special_dates"}
            )
            logger.info(f"特殊日期检查任务已安排，每天 {check_time}")
        
        # 安排队列处理任务
        if self.config.get("queue_processing", {}).get("enabled", True):
            process_interval = self.config.get("queue_processing", {}).get("process_interval_minutes", 1)
            schedule.every(process_interval).minutes.do(
                self._enqueue_task, "process_queue", {"type": "process_queue"}
            )
            logger.info(f"队列处理任务已安排，间隔 {process_interval} 分钟")
        
        # 安排健康检查任务
        schedule.every().hour.do(
            self._enqueue_task, "health_check", {"type": "health_check"}
        )
        
        # 主循环
        while self.running:
            try:
                schedule.run_pending()
                time.sleep(1)
            except Exception as e:
                logger.error(f"调度器循环异常: {e}")
                time.sleep(5)

    def _schedule_proactive_tasks(self):
        """安排主动发送任务"""
        proactive_config = self.config.get("proactive", {})
        
        # 计算下一次发送时间（随机间隔）
        min_days = proactive_config.get("min_interval_days", 2)
        max_days = proactive_config.get("max_interval_days", 7)
        
        # 安排第一次任务
        self._schedule_next_proactive(min_days, max_days)
        
        logger.info(f"主动发送任务已安排，间隔 {min_days}-{max_days} 天")

    def _schedule_next_proactive(self, min_days: int, max_days: int):
        """安排下一次主动发送任务"""
        # 随机选择间隔天数
        interval_days = random.randint(min_days, max_days)
        
        # 计算具体时间（避免深夜）
        hour = random.randint(9, 20)  # 9点到20点之间
        
        # 安排任务
        schedule.every(interval_days).days.at(f"{hour:02d}:00").do(
            self._enqueue_task, "proactive_email", {"type": "proactive_email"}
        ).tag("proactive")
        
        logger.debug(f"下一次主动发送安排在 {interval_days} 天后 {hour:02d}:00")
        
        # 安排再下一次任务（链式安排）
        schedule.every(interval_days).days.at(f"{hour:02d}:00").do(
            self._schedule_next_proactive, min_days, max_days
        ).tag("proactive_scheduler")

    def _enqueue_task(self, task_type: str, task_data: Dict[str, Any]):
        """将任务加入队列"""
        task = {
            "type": task_type,
            "data": task_data,
            "timestamp": datetime.now().isoformat()
        }
        self.task_queue.put(task)
        logger.debug(f"任务已加入队列: {task_type}")

    def get_next_task(self, timeout: float = 1.0) -> Optional[Dict[str, Any]]:
        """
        获取下一个任务
        
        Args:
            timeout: 等待超时时间
            
        Returns:
            任务字典，如无任务则返回None
        """
        try:
            return self.task_queue.get(timeout=timeout)
        except Empty:
            return None

    def add_immediate_task(self, task_type: str, task_data: Dict[str, Any]):
        """
        添加立即执行的任务
        
        Args:
            task_type: 任务类型
            task_data: 任务数据
        """
        task = {
            "type": task_type,
            "data": task_data,
            "immediate": True,
            "timestamp": datetime.now().isoformat()
        }
        self.task_queue.put(task)
        logger.info(f"立即任务已添加: {task_type}")

    def register_task_handler(self, task_type: str, handler: Callable):
        """
        注册任务处理器
        
        Args:
            task_type: 任务类型
            handler: 处理函数
        """
        # 这里可以扩展为任务路由
        logger.debug(f"任务处理器已注册: {task_type} -> {handler.__name__}")

    def get_scheduled_tasks(self) -> List[Dict[str, Any]]:
        """
        获取已安排的任务列表
        
        Returns:
            任务列表
        """
        jobs = schedule.get_jobs()
        task_list = []
        
        for job in jobs:
            task_list.append({
                "next_run": job.next_run.isoformat() if job.next_run else None,
                "interval": str(job.interval) if hasattr(job, 'interval') else None,
                "tags": job.tags,
                "job_func": job.job_func.__name__ if hasattr(job.job_func, '__name__') else str(job.job_func)
            })
        
        return task_list

    def cancel_task(self, task_type: str):
        """
        取消特定类型的任务
        
        Args:
            task_type: 任务类型
        """
        schedule.clear(task_type)
        logger.info(f"任务已取消: {task_type}")

    def get_queue_size(self) -> int:
        """
        获取任务队列大小
        
        Returns:
            队列中的任务数量
        """
        return self.task_queue.qsize()

    def clear_queue(self):
        """清空任务队列"""
        while not self.task_queue.empty():
            try:
                self.task_queue.get_nowait()
            except Empty:
                break
        logger.info("任务队列已清空")


if __name__ == "__main__":
    # 测试代码
    scheduler = TaskScheduler("../../config/triggers.json")
    scheduler.start()
    
    try:
        time.sleep(10)
        print(f"队列大小: {scheduler.get_queue_size()}")
        print(f"已安排任务: {len(scheduler.get_scheduled_tasks())}")
    finally:
        scheduler.stop()