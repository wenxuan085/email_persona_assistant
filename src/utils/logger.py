#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
日志系统配置
提供统一的日志配置和管理
"""

import logging
import logging.handlers
import os
import sys
from typing import Optional, Dict, Any
import json
from datetime import datetime


def setup_logging(config_path: Optional[str] = None) -> logging.Logger:
    """
    设置日志系统
    
    Args:
        config_path: 服务配置文件路径
        
    Returns:
        根日志记录器
    """
    # 加载配置
    config = _load_logging_config(config_path)
    
    # 创建日志目录
    log_dir = config.get("log_dir", "./logs")
    os.makedirs(log_dir, exist_ok=True)
    
    # 配置根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, config.get("log_level", "INFO").upper()))
    
    # 清除现有处理器
    root_logger.handlers.clear()
    
    # 控制台处理器
    console_handler = logging.StreamHandler(sys.stdout)
    console_format = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    console_handler.setFormatter(console_format)
    console_handler.setLevel(getattr(logging, config.get("console_level", "INFO").upper()))
    root_logger.addHandler(console_handler)
    
    # 文件处理器（按大小轮转）
    log_file = os.path.join(log_dir, "email_assistant.log")
    file_handler = logging.handlers.RotatingFileHandler(
        filename=log_file,
        maxBytes=config.get("max_log_size_mb", 10) * 1024 * 1024,  # MB to bytes
        backupCount=config.get("backup_count", 5),
        encoding='utf-8'
    )
    file_format = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(module)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_format)
    file_handler.setLevel(getattr(logging, config.get("file_level", "DEBUG").upper()))
    root_logger.addHandler(file_handler)
    
    # Windows事件日志处理器（如果启用且是Windows系统）
    if config.get("windows_event_log", {}).get("enabled", False) and sys.platform == "win32":
        try:
            import win32evtlogutil
            import win32evtlog
            win32_handler = WindowsEventLogHandler(
                source=config["windows_event_log"].get("source", "EmailPersonaAssistant"),
                log_type=config["windows_event_log"].get("log_name", "Application")
            )
            win32_handler.setLevel(getattr(logging, config.get("event_log_level", "WARNING").upper()))
            root_logger.addHandler(win32_handler)
        except ImportError:
            logging.warning("Windows事件日志模块未安装，跳过Windows事件日志配置")
    
    # JSON日志处理器（可选）
    if config.get("json_logging", False):
        json_handler = logging.FileHandler(
            os.path.join(log_dir, "email_assistant.json.log"),
            encoding='utf-8'
        )
        json_handler.setFormatter(JSONFormatter())
        json_handler.setLevel(getattr(logging, config.get("json_level", "INFO").upper()))
        root_logger.addHandler(json_handler)
    
    # 捕获未处理异常
    def handle_exception(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        
        root_logger.error("未捕获的异常", exc_info=(exc_type, exc_value, exc_traceback))
    
    sys.excepthook = handle_exception
    
    # 记录日志系统启动
    root_logger.info("日志系统初始化完成")
    root_logger.info(f"日志目录: {log_dir}")
    root_logger.info(f"日志级别: {config.get('log_level', 'INFO')}")
    
    return root_logger


def _load_logging_config(config_path: Optional[str]) -> Dict[str, Any]:
    """加载日志配置"""
    default_config = {
        "log_level": "INFO",
        "console_level": "INFO",
        "file_level": "DEBUG",
        "event_log_level": "WARNING",
        "json_level": "INFO",
        "log_dir": "./logs",
        "max_log_size_mb": 10,
        "backup_count": 5,
        "json_logging": False,
        "windows_event_log": {
            "enabled": True,
            "source": "EmailPersonaAssistant",
            "log_name": "Application"
        }
    }
    
    if config_path and os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                service_config = json.load(f)
            
            # 合并配置
            config = {**default_config}
            
            if "log_level" in service_config:
                config["log_level"] = service_config["log_level"]
            if "log_dir" in service_config:
                config["log_dir"] = service_config["log_dir"]
            if "max_log_size_mb" in service_config:
                config["max_log_size_mb"] = service_config["max_log_size_mb"]
            if "backup_count" in service_config:
                config["backup_count"] = service_config["backup_count"]
            if "windows_event_log" in service_config:
                config["windows_event_log"].update(service_config["windows_event_log"])
            
            return config
        except (json.JSONDecodeError, KeyError) as e:
            logging.warning(f"服务配置文件解析失败，使用默认日志配置: {e}")
    
    return default_config


class JSONFormatter(logging.Formatter):
    """JSON格式的日志格式化器"""
    
    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "message": record.getMessage(),
        }
        
        # 添加异常信息
        if record.exc_info:
            log_obj["exception"] = self.formatException(record.exc_info)
        
        # 添加额外字段
        if hasattr(record, "extra_fields"):
            log_obj.update(record.extra_fields)
        
        return json.dumps(log_obj, ensure_ascii=False)


class WindowsEventLogHandler(logging.Handler):
    """Windows事件日志处理器"""
    
    def __init__(self, source: str = "EmailPersonaAssistant", log_type: str = "Application"):
        try:
            import win32evtlog
            import win32evtlogutil
        except ImportError:
            raise ImportError("pywin32未安装，无法使用Windows事件日志")
        
        super().__init__()
        self.source = source
        self.log_type = log_type
        
        # 注册事件源（如果不存在）
        try:
            win32evtlogutil.AddSourceToRegistry(source, "%systemroot%\\system32\\eventcreate.exe", log_type)
        except Exception:
            # 可能已存在或无权限，忽略
            pass
    
    def emit(self, record: logging.LogRecord):
        try:
            import win32evtlog
            import win32evtlogutil
            
            # 映射日志级别到Windows事件类型
            level_map = {
                logging.DEBUG: win32evtlog.EVENTLOG_INFORMATION_TYPE,
                logging.INFO: win32evtlog.EVENTLOG_INFORMATION_TYPE,
                logging.WARNING: win32evtlog.EVENTLOG_WARNING_TYPE,
                logging.ERROR: win32evtlog.EVENTLOG_ERROR_TYPE,
                logging.CRITICAL: win32evtlog.EVENTLOG_ERROR_TYPE,
            }
            
            event_type = level_map.get(record.levelno, win32evtlog.EVENTLOG_INFORMATION_TYPE)
            
            # 格式化消息
            msg = self.format(record)
            
            # 记录到Windows事件日志
            win32evtlogutil.ReportEvent(
                self.source,
                1,  # 事件ID
                eventType=event_type,
                strings=[msg],
                data=None
            )
        except Exception as e:
            # 避免日志记录失败导致递归
            print(f"Windows事件日志记录失败: {e}", file=sys.stderr)


def get_logger(name: str) -> logging.Logger:
    """
    获取指定名称的日志记录器
    
    Args:
        name: 日志记录器名称
        
    Returns:
        日志记录器实例
    """
    return logging.getLogger(name)


def log_performance(func):
    """性能日志装饰器"""
    import functools
    import time
    
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        logger = logging.getLogger(func.__module__)
        start_time = time.perf_counter()
        
        try:
            result = func(*args, **kwargs)
            elapsed = time.perf_counter() - start_time
            
            if elapsed > 1.0:  # 超过1秒记录警告
                logger.warning(f"函数 {func.__name__} 执行时间较长: {elapsed:.2f}秒")
            else:
                logger.debug(f"函数 {func.__name__} 执行时间: {elapsed:.2f}秒")
            
            return result
        except Exception as e:
            elapsed = time.perf_counter() - start_time
            logger.error(f"函数 {func.__name__} 执行失败，耗时 {elapsed:.2f}秒: {e}")
            raise
    
    return wrapper


if __name__ == "__main__":
    # 测试代码
    logger = setup_logging()
    
    logger.debug("调试信息")
    logger.info("普通信息")
    logger.warning("警告信息")
    logger.error("错误信息")
    
    print("日志系统测试完成")