"""
核心模块 - 人设引擎、邮件处理、记忆管理
"""

from .persona_engine import PersonaEngine
from .email_handler import EmailHandler
from .memory_manager import MemoryManager

__all__ = ["PersonaEngine", "EmailHandler", "MemoryManager"]