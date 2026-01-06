#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
延时回复系统监控模块
负责监控延时回复系统的运行状态、性能指标收集和告警
"""

import logging
import time
import json
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import threading
import psutil
import os

logger = logging.getLogger(__name__)


class DelayedReplyMonitor:
    """延时回复系统监控器"""
    
    def __init__(self, db_path: str, config_dir: str = "config"):
        """
        初始化监控器
        
        Args:
            db_path: 数据库路径
            config_dir: 配置文件目录
        """
        self.db_path = db_path
        self.config_dir = config_dir
        self.monitoring_enabled = True
        self.metrics_interval = 60  # 指标收集间隔（秒）
        self.alert_thresholds = {
            "pending_tasks": 100,
            "failed_tasks_24h": 10,
            "avg_processing_time": 300,
            "memory_usage_mb": 500,
        }
        
        # 监控线程
        self.monitor_thread = None
        self.stop_monitoring_flag = threading.Event()
        
        # 告警历史
        self.alerts_history = []
        
        logger.info(f"延时回复监控器初始化完成，数据库: {db_path}")
    
    def start_monitoring(self) -> bool:
        """启动监控"""
        if self.monitor_thread and self.monitor_thread.is_alive():
            logger.warning("监控线程已在运行")
            return False
        
        self.stop_monitoring_flag.clear()
        self.monitor_thread = threading.Thread(
            target=self._monitoring_loop,
            daemon=True,
            name="DelayedReplyMonitor"
        )
        self.monitor_thread.start()
        logger.info("延时回复监控已启动")
        return True
    
    def stop_monitoring(self) -> bool:
        """停止监控"""
        if not self.monitor_thread or not self.monitor_thread.is_alive():
            logger.warning("监控线程未运行")
            return False
        
        self.stop_monitoring_flag.set()
        self.monitor_thread.join(timeout=5)
        logger.info("延时回复监控已停止")
        return True
    
    def _monitoring_loop(self):
        """监控循环"""
        logger.info("监控循环开始运行")
        
        while not self.stop_monitoring_flag.is_set():
            try:
                metrics = self.collect_system_metrics()
                alerts = self.check_alerts(metrics)
                
                for alert in alerts:
                    self.record_alert(alert)
                
                if metrics:
                    self._save_metrics_to_db(metrics)
                
                time.sleep(self.metrics_interval)
                
            except Exception as e:
                logger.error(f"监控循环发生异常: {e}")
                time.sleep(self.metrics_interval)
        
        logger.info("监控循环结束")
    
    def collect_system_metrics(self) -> Dict[str, Any]:
        """收集系统指标"""
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "system": {},
            "tasks": {},
            "performance": {},
            "database": {}
        }
        
        try:
            metrics["system"] = self._collect_system_metrics()
            metrics["tasks"] = self._collect_task_metrics()
            metrics["performance"] = self._collect_performance_metrics()
            metrics["database"] = self._collect_database_metrics()
            
        except Exception as e:
            logger.error(f"收集系统指标失败: {e}")
            metrics["error"] = str(e)
        
        return metrics
    
    def _collect_system_metrics(self) -> Dict[str, Any]:
        """收集系统级指标"""
        try:
            cpu_percent = psutil.cpu_percent(interval=0.1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage(os.path.dirname(self.db_path))
            process = psutil.Process()
            process_memory = process.memory_info()
            
            return {
                "cpu_percent": cpu_percent,
                "memory_total_mb": memory.total / (1024 * 1024),
                "memory_used_mb": memory.used / (1024 * 1024),
                "memory_percent": memory.percent,
                "disk_total_gb": disk.total / (1024 * 1024 * 1024),
                "disk_used_gb": disk.used / (1024 * 1024 * 1024),
                "disk_percent": disk.percent,
                "process_memory_rss_mb": process_memory.rss / (1024 * 1024),
                "process_memory_vms_mb": process_memory.vms / (1024 * 1024),
                "process_threads": process.num_threads(),
                "process_cpu_percent": process.cpu_percent(interval=0.1)
            }
        except Exception as e:
            logger.error(f"收集系统指标失败: {e}")
            return {"error": str(e)}
    
    def _collect_task_metrics(self) -> Dict[str, Any]:
        """收集任务指标"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 任务状态统计
            cursor.execute("SELECT status, COUNT(*) FROM delayed_reply_tasks GROUP BY status")
            status_counts = {row[0]: row[1] for row in cursor.fetchall()}
            
            # 24小时内创建的任务
            twenty_four_hours_ago = (datetime.now() - timedelta(hours=24)).isoformat()
            cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE created_at >= ?", (twenty_four_hours_ago,))
            tasks_24h = cursor.fetchone()[0]
            
            # 24小时内失败的任务
            cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE status = 'failed' AND created_at >= ?", (twenty_four_hours_ago,))
            failed_tasks_24h = cursor.fetchone()[0]
            
            # 平均处理时间
            cursor.execute("""
                SELECT AVG((julianday(completed_at) - julianday(started_at)) * 24 * 60 * 60)
                FROM delayed_reply_tasks 
                WHERE status = 'completed' AND started_at IS NOT NULL AND completed_at IS NOT NULL
            """)
            avg_processing_time = cursor.fetchone()[0] or 0
            
            # 即将到期的任务
            one_hour_from_now = (datetime.now() + timedelta(hours=1)).isoformat()
            cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE status = 'pending' AND scheduled_time <= ?", (one_hour_from_now,))
            due_soon_tasks = cursor.fetchone()[0]
            
            conn.close()
            
            return {
                "status_counts": status_counts,
                "total_tasks": sum(status_counts.values()),
                "pending_tasks": status_counts.get("pending", 0),
                "processing_tasks": status_counts.get("processing", 0),
                "completed_tasks": status_counts.get("completed", 0),
                "failed_tasks": status_counts.get("failed", 0),
                "tasks_24h": tasks_24h,
                "failed_tasks_24h": failed_tasks_24h,
                "avg_processing_time_seconds": avg_processing_time,
                "due_soon_tasks": due_soon_tasks
            }
            
        except Exception as e:
            logger.error(f"收集任务指标失败: {e}")
            return {"error": str(e)}
    
    def _collect_performance_metrics(self) -> Dict[str, Any]:
        """收集性能指标"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 最近1小时的任务处理速率
            one_hour_ago = (datetime.now() - timedelta(hours=1)).isoformat()
            cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE completed_at >= ?", (one_hour_ago,))
            tasks_completed_1h = cursor.fetchone()[0]
            
            # 队列处理延迟
            cursor.execute("""
                SELECT AVG((julianday(started_at) - julianday(created_at)) * 24 * 60 * 60)
                FROM delayed_reply_tasks 
                WHERE started_at IS NOT NULL AND created_at IS NOT NULL
            """)
            avg_queue_delay = cursor.fetchone()[0] or 0
            
            # 成功率
            cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE status = 'completed'")
            completed = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE status = 'failed'")
            failed = cursor.fetchone()[0]
            
            total_processed = completed + failed
            success_rate = (completed / total_processed * 100) if total_processed > 0 else 100
            
            conn.close()
            
            return {
                "tasks_completed_1h": tasks_completed_1h,
                "avg_queue_delay_seconds": avg_queue_delay,
                "success_rate_percent": success_rate,
                "total_processed": total_processed,
                "completed_count": completed,
                "failed_count": failed
            }
            
        except Exception as e:
            logger.error(f"收集性能指标失败: {e}")
            return {"error": str(e)}
    
    def _collect_database_metrics(self) -> Dict[str, Any]:
        """收集数据库指标"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 数据库大小
            cursor.execute("SELECT page_count * page_size FROM pragma_page_count(), pragma_page_size()")
            db_size_bytes = cursor.fetchone()[0]
            
            # 表统计
            cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks")
            task_count = cursor.fetchone()[0]
            
            cursor.execute("SELECT COUNT(*) FROM delayed_reply_logs")
            log_count = cursor.fetchone()[0]
            
            conn.close()
            
            return {
                "database_size_mb": db_size_bytes / (1024 * 1024),
                "task_count": task_count,
                "log_count": log_count,
                "connection_count": 1
            }
            
        except Exception as e:
            logger.error(f"收集数据库指标失败: {e}")
            return {"error": str(e)}
    
    def check_alerts(self, metrics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """检查告警条件"""
        alerts = []
        
        try:
            # 检查待处理任务阈值
            pending_tasks = metrics.get("tasks", {}).get("pending_tasks", 0)
            if pending_tasks > self.alert_thresholds["pending_tasks"]:
                alerts.append({
                    "level": "WARNING",
                    "type": "PENDING_TASKS_HIGH",
                    "message": f"待处理任务过多: {pending_tasks}",
                    "timestamp": datetime.now().isoformat(),
                    "metric": "pending_tasks",
                    "value": pending_tasks,
                    "threshold": self.alert_thresholds["pending_tasks"]
                })
            
            # 检查24小时失败任务阈值
            failed_tasks_24h = metrics.get("tasks", {}).get("failed_tasks_24h", 0)
            if failed_tasks_24h > self.alert_thresholds["failed_tasks_24h"]:
                alerts.append({
                    "level": "ERROR",
                    "type": "FAILED_TASKS_HIGH",
                    "message": f"24小时内失败任务过多: {failed_tasks_24h}",
                    "timestamp": datetime.now().isoformat(),
                    "metric": "failed_tasks_24h",
                    "value": failed_tasks_24h,
                    "threshold": self.alert_thresholds["failed_tasks_24h"]
                })
            
            # 检查平均处理时间阈值
            avg_processing_time = metrics.get("tasks", {}).get("avg_processing_time_seconds", 0)
            if avg_processing_time > self.alert_thresholds["avg_processing_time"]:
                alerts.append({
                    "level": "WARNING",
                    "type": "PROCESSING_TIME_HIGH",
                    "message": f"平均处理时间过长: {avg_processing_time:.1f}秒",
                    "timestamp": datetime.now().isoformat(),
                    "metric": "avg_processing_time",
                    "value": avg_processing_time,
                    "threshold": self.alert_thresholds["avg_processing_time"]
                })
            
            # 检查内存使用阈值
            memory_used_mb = metrics.get("system", {}).get("process_memory_rss_mb", 0)
            if memory_used_mb > self.alert_thresholds["memory_usage_mb"]:
                alerts.append({
                    "level": "WARNING",
                    "type": "MEMORY_USAGE_HIGH",
                    "message": f"内存使用过高: {memory_used_mb:.1f}MB",
                    "timestamp": datetime.now().isoformat(),
                    "metric": "memory_usage",
                    "value": memory_used_mb,
                    "threshold": self.alert_thresholds["memory_usage_mb"]
                })
            
        except Exception as e:
            logger.error(f"检查告警条件失败: {e}")
        
        return alerts
    
    def record_alert(self, alert: Dict[str, Any]):
        """记录告警"""
        try:
            self.alerts_history.append(alert)
            
            if len(self.alerts_history) > 1000:
                self.alerts_history = self.alerts_history[-1000:]
            
            log_message = f"[{alert['level']}] {alert['type']}: {alert['message']}"
            if alert['level'] == 'ERROR':
                logger.error(log_message)
            elif alert['level'] == 'WARNING':
                logger.warning(log_message)
            else:
                logger.info(log_message)
            
        except Exception as e:
            logger.error(f"记录告警失败: {e}")
    
    def _save_metrics_to_db(self, metrics: Dict[str, Any]):
        """保存指标到数据库"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS delayed_reply_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    metrics_json TEXT NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            cursor.execute("INSERT INTO delayed_reply_metrics (timestamp, metrics_json) VALUES (?, ?)",
                          (metrics["timestamp"], json.dumps(metrics)))
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            logger.error(f"保存指标到数据库失败: {e}")
    
    def get_system_status(self) -> Dict[str, Any]:
        """获取系统状态摘要"""
        try:
            metrics = self.collect_system_metrics()
            alerts = self.check_alerts(metrics)
            
            return {
                "timestamp": datetime.now().isoformat(),
                "metrics": metrics,
                "alerts": alerts,
                "alerts_count": len(alerts),
                "monitoring_active": self.monitor_thread and self.monitor_thread.is_alive(),
                "alert_history_count": len(self.alerts_history)
            }
            
        except Exception as e:
            logger.error(f"获取系统状态失败: {e}")
            return {"error": str(e)}
    
    def get_alert_history(self, limit: int = 100) -> List[Dict[str, Any]]:
        """获取告警历史"""
        return self.alerts_history[-limit:] if self.alerts_history else []
    
    def clear_alert_history(self):
        """清空告警历史"""
        self.alerts_history = []
        logger.info("告警历史已清空")


if __name__ == "__main__":
    # 测试代码
    logging.basicConfig(level=logging.INFO)
    
    monitor = DelayedReplyMonitor("test_delayed_reply.db")
    status = monitor.get_system_status()
    print(json.dumps(status, indent=2, ensure_ascii=False))
