#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
性能优化器
实现缓存、批量处理、数据库优化等性能优化功能
"""

import logging
import time
import sqlite3
import threading
from typing import Dict, Any, List, Optional, Callable
from datetime import datetime, timedelta
from functools import wraps
import hashlib
import json

logger = logging.getLogger(__name__)


class CacheManager:
    """缓存管理器"""
    
    def __init__(self, max_size: int = 1000, default_ttl: int = 300):
        """
        初始化缓存管理器
        
        Args:
            max_size: 最大缓存条目数
            default_ttl: 默认缓存时间（秒）
        """
        self.max_size = max_size
        self.default_ttl = default_ttl
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.access_times: Dict[str, float] = {}
        self.lock = threading.RLock()
        
        # 缓存统计
        self.stats = {
            "hits": 0,
            "misses": 0,
            "evictions": 0,
            "size": 0
        }
        
        logger.info(f"缓存管理器初始化完成，最大大小: {max_size}，默认TTL: {default_ttl}秒")
    
    def get(self, key: str) -> Optional[Any]:
        """
        获取缓存值
        
        Args:
            key: 缓存键
            
        Returns:
            缓存值，如果不存在或已过期则返回None
        """
        with self.lock:
            if key not in self.cache:
                self.stats["misses"] += 1
                return None
            
            entry = self.cache[key]
            
            # 检查是否过期
            if time.time() > entry["expires_at"]:
                del self.cache[key]
                del self.access_times[key]
                self.stats["misses"] += 1
                self.stats["size"] = len(self.cache)
                return None
            
            # 更新访问时间
            self.access_times[key] = time.time()
            self.stats["hits"] += 1
            
            return entry["value"]
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None):
        """
        设置缓存值
        
        Args:
            key: 缓存键
            value: 缓存值
            ttl: 缓存时间（秒），None则使用默认值
        """
        with self.lock:
            # 如果缓存已满，淘汰最久未使用的条目
            if len(self.cache) >= self.max_size and key not in self.cache:
                self._evict_lru()
            
            expires_at = time.time() + (ttl or self.default_ttl)
            self.cache[key] = {
                "value": value,
                "expires_at": expires_at,
                "created_at": time.time()
            }
            self.access_times[key] = time.time()
            self.stats["size"] = len(self.cache)
    
    def delete(self, key: str):
        """删除缓存条目"""
        with self.lock:
            if key in self.cache:
                del self.cache[key]
                if key in self.access_times:
                    del self.access_times[key]
                self.stats["size"] = len(self.cache)
    
    def clear(self):
        """清空缓存"""
        with self.lock:
            self.cache.clear()
            self.access_times.clear()
            self.stats["size"] = 0
            logger.info("缓存已清空")
    
    def _evict_lru(self):
        """淘汰最久未使用的条目"""
        if not self.access_times:
            return
        
        # 找到最久未访问的键
        lru_key = min(self.access_times.items(), key=lambda x: x[1])[0]
        
        # 删除
        if lru_key in self.cache:
            del self.cache[lru_key]
        if lru_key in self.access_times:
            del self.access_times[lru_key]
        
        self.stats["evictions"] += 1
        logger.debug(f"淘汰LRU缓存条目: {lru_key}")
    
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息"""
        with self.lock:
            total_requests = self.stats["hits"] + self.stats["misses"]
            hit_rate = self.stats["hits"] / total_requests if total_requests > 0 else 0
            
            return {
                "size": self.stats["size"],
                "max_size": self.max_size,
                "hits": self.stats["hits"],
                "misses": self.stats["misses"],
                "evictions": self.stats["evictions"],
                "hit_rate": round(hit_rate, 3),
                "timestamp": datetime.now().isoformat()
            }
    
    def cleanup_expired(self):
        """清理过期条目"""
        with self.lock:
            current_time = time.time()
            expired_keys = []
            
            for key, entry in self.cache.items():
                if current_time > entry["expires_at"]:
                    expired_keys.append(key)
            
            for key in expired_keys:
                del self.cache[key]
                if key in self.access_times:
                    del self.access_times[key]
            
            if expired_keys:
                logger.debug(f"清理了 {len(expired_keys)} 个过期缓存条目")
                self.stats["size"] = len(self.cache)


class BatchProcessor:
    """批量处理器"""
    
    def __init__(self, batch_size: int = 50, flush_interval: int = 60):
        """
        初始化批量处理器
        
        Args:
            batch_size: 批量大小
            flush_interval: 刷新间隔（秒）
        """
        self.batch_size = batch_size
        self.flush_interval = flush_interval
        self.batch: List[Any] = []
        self.last_flush_time = time.time()
        self.lock = threading.RLock()
        self.flush_callback: Optional[Callable] = None
        
        # 统计
        self.stats = {
            "processed_count": 0,
            "batch_count": 0,
            "last_flush_time": self.last_flush_time
        }
        
        logger.info(f"批量处理器初始化完成，批量大小: {batch_size}，刷新间隔: {flush_interval}秒")
    
    def add(self, item: Any):
        """
        添加项目到批量
        
        Args:
            item: 要添加的项目
        """
        with self.lock:
            self.batch.append(item)
            
            # 检查是否需要刷新
            if len(self.batch) >= self.batch_size:
                self._flush()
            elif time.time() - self.last_flush_time >= self.flush_interval:
                self._flush()
    
    def set_flush_callback(self, callback: Callable[[List[Any]], None]):
        """
        设置刷新回调函数
        
        Args:
            callback: 回调函数，接收批量数据列表
        """
        self.flush_callback = callback
    
    def _flush(self):
        """刷新批量数据"""
        if not self.batch or not self.flush_callback:
            return
        
        with self.lock:
            batch_to_process = self.batch.copy()
            self.batch.clear()
            self.last_flush_time = time.time()
            
            try:
                # 执行回调
                self.flush_callback(batch_to_process)
                
                # 更新统计
                self.stats["processed_count"] += len(batch_to_process)
                self.stats["batch_count"] += 1
                self.stats["last_flush_time"] = self.last_flush_time
                
                logger.debug(f"批量处理完成，处理了 {len(batch_to_process)} 个项目")
                
            except Exception as e:
                logger.error(f"批量处理失败: {e}")
                # 失败时重新添加项目到批量
                self.batch.extend(batch_to_process)
    
    def force_flush(self):
        """强制刷新"""
        self._flush()
    
    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self.lock:
            return {
                "current_batch_size": len(self.batch),
                "processed_count": self.stats["processed_count"],
                "batch_count": self.stats["batch_count"],
                "last_flush_time": datetime.fromtimestamp(self.stats["last_flush_time"]).isoformat(),
                "batch_size": self.batch_size,
                "flush_interval": self.flush_interval
            }


class DatabaseOptimizer:
    """数据库优化器"""
    
    def __init__(self, db_path: str):
        """
        初始化数据库优化器
        
        Args:
            db_path: 数据库文件路径
        """
        self.db_path = db_path
        
        # 优化配置
        self.optimization_config = {
            "vacuum_interval_hours": 24,  # 24小时执行一次VACUUM
            "analyze_interval_hours": 12,  # 12小时执行一次ANALYZE
            "wal_checkpoint_interval": 1000,  # 每1000页检查点
            "cache_size_kb": 2000,  # 2MB缓存
            "journal_mode": "WAL",  # 使用WAL模式
            "synchronous": "NORMAL"  # 正常同步模式
        }
        
        # 上次优化时间
        self.last_vacuum_time = 0
        self.last_analyze_time = 0
        
        logger.info(f"数据库优化器初始化完成，数据库: {db_path}")
    
    def apply_optimizations(self):
        """应用数据库优化"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 1. 设置PRAGMA优化
            cursor.execute(f"PRAGMA cache_size = -{self.optimization_config['cache_size_kb']}")
            cursor.execute(f"PRAGMA journal_mode = {self.optimization_config['journal_mode']}")
            cursor.execute(f"PRAGMA synchronous = {self.optimization_config['synchronous']}")
            cursor.execute(f"PRAGMA wal_checkpoint({self.optimization_config['wal_checkpoint_interval']})")
            
            # 2. 设置页面大小（如果数据库为空）
            cursor.execute("PRAGMA page_size")
            page_size = cursor.fetchone()[0]
            if page_size < 4096:
                cursor.execute("PRAGMA page_size = 4096")
            
            # 3. 启用外键
            cursor.execute("PRAGMA foreign_keys = ON")
            
            conn.commit()
            conn.close()
            
            logger.info("数据库优化设置已应用")
            return True
            
        except Exception as e:
            logger.error(f"数据库优化失败: {e}")
            return False
    
    def vacuum_if_needed(self):
        """如果需要则执行VACUUM"""
        current_time = time.time()
        hours_since_last_vacuum = (current_time - self.last_vacuum_time) / 3600
        
        if hours_since_last_vacuum >= self.optimization_config["vacuum_interval_hours"]:
            return self.vacuum()
        
        return False
    
    def vacuum(self):
        """执行VACUUM操作"""
        try:
            start_time = time.time()
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 获取优化前的大小
            cursor.execute("PRAGMA page_count")
            before_pages = cursor.fetchone()[0]
            
            cursor.execute("PRAGMA page_size")
            page_size = cursor.fetchone()[0]
            before_size_mb = (before_pages * page_size) / (1024 * 1024)
            
            # 执行VACUUM
            logger.info("开始执行VACUUM操作...")
            cursor.execute("VACUUM")
            
            # 获取优化后的大小
            cursor.execute("PRAGMA page_count")
            after_pages = cursor.fetchone()[0]
            after_size_mb = (after_pages * page_size) / (1024 * 1024)
            
            conn.close()
            
            elapsed_time = time.time() - start_time
            self.last_vacuum_time = time.time()
            
            logger.info(f"VACUUM完成，耗时: {elapsed_time:.2f}秒")
            logger.info(f"数据库大小: {before_size_mb:.2f}MB -> {after_size_mb:.2f}MB，节省: {before_size_mb - after_size_mb:.2f}MB")
            
            return True
            
        except Exception as e:
            logger.error(f"VACUUM操作失败: {e}")
            return False
    
    def analyze_if_needed(self):
        """如果需要则执行ANALYZE"""
        current_time = time.time()
        hours_since_last_analyze = (current_time - self.last_analyze_time) / 3600
        
        if hours_since_last_analyze >= self.optimization_config["analyze_interval_hours"]:
            return self.analyze()
        
        return False
    
    def analyze(self):
        """执行ANALYZE操作"""
        try:
            start_time = time.time()
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            logger.info("开始执行ANALYZE操作...")
            cursor.execute("ANALYZE")
            
            conn.close()
            
            elapsed_time = time.time() - start_time
            self.last_analyze_time = time.time()
            
            logger.info(f"ANALYZE完成，耗时: {elapsed_time:.2f}秒")
            return True
            
        except Exception as e:
            logger.error(f"ANALYZE操作失败: {e}")
            return False
    
    def get_database_stats(self) -> Dict[str, Any]:
        """获取数据库统计信息"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            stats = {}
            
            # 获取页面信息
            cursor.execute("PRAGMA page_count")
            stats["page_count"] = cursor.fetchone()[0]
            
            cursor.execute("PRAGMA page_size")
            stats["page_size"] = cursor.fetchone()[0]
            
            stats["database_size_mb"] = (stats["page_count"] * stats["page_size"]) / (1024 * 1024)
            
            # 获取表信息
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = cursor.fetchall()
            stats["table_count"] = len(tables)
            
            # 获取WAL信息
            cursor.execute("PRAGMA wal_checkpoint")
            wal_info = cursor.fetchone()
            if wal_info:
                stats["wal_checkpoint"] = {
                    "busy": wal_info[0],
                    "log": wal_info[1],
                    "checkpointed": wal_info[2]
                }
            
            # 获取缓存信息
            cursor.execute("PRAGMA cache_size")
            stats["cache_size_kb"] = abs(cursor.fetchone()[0])
            
            conn.close()
            
            # 添加优化时间信息
            stats["last_vacuum_time"] = datetime.fromtimestamp(self.last_vacuum_time).isoformat() if self.last_vacuum_time > 0 else "从未"
            stats["last_analyze_time"] = datetime.fromtimestamp(self.last_analyze_time).isoformat() if self.last_analyze_time > 0 else "从未"
            
            return stats
            
        except Exception as e:
            logger.error(f"获取数据库统计失败: {e}")
            return {"error": str(e)}


def cache_result(ttl: int = 300):
    """
    缓存装饰器
    
    Args:
        ttl: 缓存时间（秒）
    
    Returns:
        装饰器函数
    """
    def decorator(func):
        # 为每个函数创建独立的缓存管理器
        cache = CacheManager(max_size=100, default_ttl=ttl)
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            # 生成缓存键
            key_parts = [func.__name__]
            
            # 添加位置参数
            for arg in args:
                key_parts.append(str(arg)[:50])
            
            # 添加关键字参数
            for k, v in sorted(kwargs.items()):
                key_parts.append(f"{k}={v}"[:50])
            
            key_string = ":".join(key_parts)
            # 使用MD5生成短键
            key = hashlib.md5(key_string.encode()).hexdigest()
            
            # 尝试从缓存获取
            cached_result = cache.get(key)
            if cached_result is not None:
                logger.debug(f"缓存命中: {func.__name__}")
                return cached_result
            
            # 执行函数
            result = func(*args, **kwargs)
            
            # 缓存结果
            cache.set(key, result, ttl)
            
            return result
        
        # 添加缓存管理方法到包装函数
        wrapper.clear_cache = cache.clear
        wrapper.get_cache_stats = cache.get_stats
        
        return wrapper
    
    return decorator


class PerformanceMonitor:
    """性能监控器"""
    
    def __init__(self):
        self.metrics: Dict[str, List[float]] = {
            "response_times": [],
            "cache_hit_rates": [],
            "batch_sizes": []
        }
        self.max_metrics = 1000  # 保留最近1000个指标
        
        logger.info("性能监控器初始化完成")
    
    def record_response_time(self, func_name: str, response_time: float):
        """记录响应时间"""
        key = f"response_time_{func_name}"
        if key not in self.metrics:
            self.metrics[key] = []
        
        self.metrics[key].append(response_time)
        
        # 限制指标数量
        if len(self.metrics[key]) > self.max_metrics:
            self.metrics[key] = self.metrics[key][-self.max_metrics:]
    
    def record_cache_hit_rate(self, cache_name: str, hit_rate: float):
        """记录缓存命中率"""
        key = f"cache_hit_rate_{cache_name}"
        if key not in self.metrics:
            self.metrics[key] = []
        
        self.metrics[key].append(hit_rate)
        
        # 限制指标数量
        if len(self.metrics[key]) > self.max_metrics:
            self.metrics[key] = self.metrics[key][-self.max_metrics:]
    
    def record_batch_size(self, processor_name: str, batch_size: int):
        """记录批量大小"""
        key = f"batch_size_{processor_name}"
        if key not in self.metrics:
            self.metrics[key] = []
        
        self.metrics[key].append(batch_size)
        
        # 限制指标数量
        if len(self.metrics[key]) > self.max_metrics:
            self.metrics[key] = self.metrics[key][-self.max_metrics:]
    
    def get_performance_report(self) -> Dict[str, Any]:
        """获取性能报告"""
        report = {
            "timestamp": datetime.now().isoformat(),
            "metrics": {}
        }
        
        # 计算每个指标的统计信息
        for key, values in self.metrics.items():
            if not values:
                continue
            
            report["metrics"][key] = {
                "count": len(values),
                "avg": sum(values) / len(values),
                "min": min(values),
                "max": max(values),
                "latest": values[-1] if values else None
            }
        
        return report
    
    def clear_metrics(self):
        """清空指标"""
        self.metrics.clear()
        logger.info("性能指标已清空")


if __name__ == "__main__":
    # 简单测试
    print("PerformanceOptimizer 模块导入成功")
    print("主要组件:")
    print("- CacheManager: 缓存管理")
    print("- BatchProcessor: 批量处理")
    print("- DatabaseOptimizer: 数据库优化")
    print("- cache_result: 缓存装饰器")
    print("- PerformanceMonitor: 性能监控")
    
    # 测试缓存管理器
    cache = CacheManager(max_size=10)
    cache.set("test_key", "test_value", ttl=10)
    value = cache.get("test_key")
    print(f"缓存测试: 设置值='test_value'，获取值='{value}'")
    
    # 测试缓存装饰器
    @cache_result(ttl=60)
    def expensive_operation(x):
        time.sleep(0.1)  # 模拟耗时操作
        return x * 2
    
    result1 = expensive_operation(5)
    result2 = expensive_operation(5)  # 应该从缓存获取
    print(f"缓存装饰器测试: 第一次结果={result1}，第二次结果={result2}")
    
    print("性能优化器模块测试完成")