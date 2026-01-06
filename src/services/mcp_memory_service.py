#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MCP Memory Server 服务接口
负责与MCP Memory Server通信，实现长期记忆存储
"""

import logging
import json
import requests
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


class MCPMemoryService:
    def __init__(self, server_url: str = "http://localhost:8000", namespace: str = None):
        """
        初始化MCP记忆服务
        
        Args:
            server_url: MCP Memory Server地址
            namespace: 命名空间，用于用户隔离（可选）
        """
        self.server_url = server_url
        self.namespace = namespace
        self.available = self._check_connection()
        
        if self.available:
            logger.info(f"MCP记忆服务连接成功: {server_url}, namespace: {namespace}")
        else:
            logger.warning(f"MCP记忆服务不可用: {server_url}，将使用本地存储")

    def _check_connection(self) -> bool:
        """检查服务器连接"""
        try:
            response = requests.get(f"{self.server_url}/health", timeout=5)
            return response.status_code == 200
        except requests.RequestException as e:
            logger.debug(f"MCP服务器连接检查失败: {e}")
            return False

    def store_memory(self, memory_data: Dict[str, Any]) -> Optional[str]:
        """
        存储记忆
        
        Args:
            memory_data: 记忆数据，需要包含type字段
            
        Returns:
            记忆ID，如存储失败返回None
        """
        if not self.available:
            logger.debug("MCP服务不可用，跳过存储")
            return None
        
        try:
            # 确保有timestamp
            if "timestamp" not in memory_data:
                memory_data["timestamp"] = datetime.now().isoformat()
            
            # 添加命名空间（如果存在）
            if self.namespace:
                memory_data["namespace"] = self.namespace
            
            response = requests.post(
                f"{self.server_url}/memory",
                json=memory_data,
                timeout=10
            )
            
            if response.status_code == 200:
                result = response.json()
                memory_id = result.get("id")
                logger.debug(f"记忆存储成功: {memory_id}, namespace: {self.namespace}")
                return memory_id
            else:
                logger.error(f"记忆存储失败: {response.status_code}, {response.text}")
                return None
                
        except requests.RequestException as e:
            logger.error(f"MCP存储请求失败: {e}")
            return None

    def retrieve_memories(self, query: Dict[str, Any], limit: int = 10) -> List[Dict[str, Any]]:
        """
        检索记忆
        
        Args:
            query: 查询条件
            limit: 返回数量限制
            
        Returns:
            记忆列表
        """
        if not self.available:
            logger.debug("MCP服务不可用，返回空列表")
            return []
        
        try:
            # 添加limit参数
            query_with_limit = {**query, "limit": limit}
            
            # 添加命名空间（如果存在）
            if self.namespace:
                query_with_limit["namespace"] = self.namespace
            
            response = requests.post(
                f"{self.server_url}/memory/query",
                json=query_with_limit,
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json().get("memories", [])
            else:
                logger.error(f"记忆检索失败: {response.status_code}, {response.text}")
                return []
                
        except requests.RequestException as e:
            logger.error(f"MCP检索请求失败: {e}")
            return []

    def search_memories_by_text(self, text: str, memory_type: str = None, 
                               limit: int = 10) -> List[Dict[str, Any]]:
        """
        通过文本搜索记忆
        
        Args:
            text: 搜索文本
            memory_type: 记忆类型筛选
            limit: 返回数量限制
            
        Returns:
            记忆列表
        """
        query = {"text": text}
        if memory_type:
            query["type"] = memory_type
        
        return self.retrieve_memories(query, limit)

    def get_conversation_history(self, email: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        获取对话历史
        
        Args:
            email: 邮箱地址
            limit: 返回数量限制
            
        Returns:
            对话历史列表
        """
        query = {
            "type": "conversation",
            "email": email
        }
        
        memories = self.retrieve_memories(query, limit)
        
        # 按时间排序
        memories.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        
        return memories

    def update_user_profile(self, email: str, profile_data: Dict[str, Any]) -> bool:
        """
        更新用户画像
        
        Args:
            email: 邮箱地址
            profile_data: 画像数据
            
        Returns:
            是否成功
        """
        memory_data = {
            "type": "user_profile",
            "email": email,
            "profile": profile_data,
            "timestamp": datetime.now().isoformat()
        }
        
        memory_id = self.store_memory(memory_data)
        return memory_id is not None

    def get_user_profile(self, email: str) -> Optional[Dict[str, Any]]:
        """
        获取用户画像
        
        Args:
            email: 邮箱地址
            
        Returns:
            用户画像，如不存在返回None
        """
        query = {
            "type": "user_profile",
            "email": email
        }
        
        memories = self.retrieve_memories(query, limit=1)
        
        if memories:
            return memories[0].get("profile", {})
        else:
            return None

    def store_conversation(self, email: str, conversation_type: str, 
                          content: str, ai_response: str) -> Optional[str]:
        """
        存储对话记录
        
        Args:
            email: 邮箱地址
            conversation_type: 对话类型
            content: 内容
            ai_response: AI回复
            
        Returns:
            记忆ID
        """
        memory_data = {
            "type": "conversation",
            "email": email,
            "conversation_type": conversation_type,
            "content": content,
            "ai_response": ai_response,
            "timestamp": datetime.now().isoformat()
        }
        
        return self.store_memory(memory_data)

    def get_related_memories(self, email: str, current_topic: str, 
                            limit: int = 5) -> List[Dict[str, Any]]:
        """
        获取相关记忆
        
        Args:
            email: 邮箱地址
            current_topic: 当前话题
            limit: 返回数量限制
            
        Returns:
            相关记忆列表
        """
        # 简单实现：搜索包含话题关键词的记忆
        return self.search_memories_by_text(current_topic, "conversation", limit)

    def cleanup_old_memories(self, days: int = 90) -> int:
        """
        清理旧记忆（需要MCP服务器支持）
        
        Args:
            days: 保留天数
            
        Returns:
            清理的记忆数量
        """
        if not self.available:
            return 0
        
        try:
            # 构建清理请求数据
            cleanup_data = {"days": days}
            
            # 添加命名空间（如果存在）
            if self.namespace:
                cleanup_data["namespace"] = self.namespace
            
            response = requests.post(
                f"{self.server_url}/memory/cleanup",
                json=cleanup_data,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                count = result.get("cleaned_count", 0)
                logger.info(f"清理了 {count} 条旧记忆, namespace: {self.namespace}")
                return count
            else:
                logger.error(f"记忆清理失败: {response.status_code}")
                return 0
                
        except requests.RequestException as e:
            logger.error(f"MCP清理请求失败: {e}")
            return 0

    def get_statistics(self) -> Dict[str, Any]:
        """
        获取记忆统计信息
        
        Returns:
            统计信息字典
        """
        if not self.available:
            return {"available": False}
        
        try:
            response = requests.get(f"{self.server_url}/memory/stats", timeout=10)
            
            if response.status_code == 200:
                return response.json()
            else:
                return {"available": True, "error": f"HTTP {response.status_code}"}
                
        except requests.RequestException as e:
            return {"available": False, "error": str(e)}


if __name__ == "__main__":
    # 测试代码
    service = MCPMemoryService()
    print(f"MCP服务可用: {service.available}")