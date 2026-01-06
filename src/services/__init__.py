"""
服务模块 - Outlook、DeepSeek、MCP等服务接口
"""

from .outlook_service import OutlookService
from .deepseek_service import DeepSeekService
from .mcp_memory_service import MCPMemoryService

__all__ = ["OutlookService", "DeepSeekService", "MCPMemoryService"]