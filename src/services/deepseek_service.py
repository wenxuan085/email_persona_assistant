#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DeepSeek API服务封装
负责调用DeepSeek API生成自然语言回复
"""

import logging
import os
import json
import time
import re
from typing import Dict, Any, List, Optional
import requests

logger = logging.getLogger(__name__)


class DeepSeekService:
    def __init__(self, api_key: str = None, base_url: str = "https://api.deepseek.com"):
        """
        初始化DeepSeek服务
        
        Args:
            api_key: DeepSeek API密钥，如为None则从环境变量读取
            base_url: API基础URL
        """
        self.api_key = api_key or os.getenv("DEEPSEEK_API_KEY")
        if not self.api_key:
            logger.warning("DeepSeek API密钥未设置，请设置DEEPSEEK_API_KEY环境变量")
        
        self.base_url = base_url
        self.model = "deepseek-chat"  # 使用最新模型
        self.max_tokens = 2000
        self.temperature = 0.7
        
        logger.info("DeepSeek服务初始化完成")

    def generate_response(self, prompt: str, system_prompt: str = None,
                         max_tokens: int = None, temperature: float = None) -> str:
        """
        生成回复
        
        Args:
            prompt: 用户提示词
            system_prompt: 系统提示词，如为None则使用默认
            max_tokens: 最大token数
            temperature: 温度参数
            
        Returns:
            生成的回复文本
        """
        if not self.api_key:
            logger.error("DeepSeek API密钥未设置，无法生成回复")
            return "抱歉，AI服务暂时不可用。"
        
        # 准备请求数据
        messages = []
        
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        
        messages.append({"role": "user", "content": prompt})
        
        data = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens or self.max_tokens,
            "temperature": temperature or self.temperature,
            "stream": False
        }
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        # API调用监控：记录开始时间
        start_time = time.time()
        prompt_length = len(prompt)
        logger.info(f"开始DeepSeek API调用，提示词长度: {prompt_length}字符，模型: {self.model}")
        
        # 发送请求，使用重试机制
        max_retries = 3  # 增加重试次数
        last_error = None
        
        for attempt in range(max_retries):
            attempt_start = time.time()
            try:
                logger.debug(f"DeepSeek API调用尝试 {attempt+1}/{max_retries}...")
                
                response = requests.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=data,
                    timeout=30  # 从60秒减少到30秒
                )
                
                attempt_time = time.time() - attempt_start
                
                if response.status_code == 200:
                    result = response.json()
                    content = result["choices"][0]["message"]["content"]
                    total_time = time.time() - start_time
                    
                    # 记录成功日志
                    logger.info(f"[OK] DeepSeek API调用成功，尝试 {attempt+1}，总耗时: {total_time:.2f}秒，本次尝试: {attempt_time:.2f}秒")
                    logger.debug(f"回复长度: {len(content)}字符，提示词token估算: {prompt_length//4}")
                    
                    # 记录性能指标
                    if total_time > 10:
                        logger.warning(f"DeepSeek API响应较慢，耗时: {total_time:.2f}秒")
                    
                    return content.strip()
                else:
                    # 记录失败日志
                    error_msg = f"DeepSeek API请求失败 (尝试 {attempt+1}/{max_retries}): 状态码 {response.status_code}"
                    logger.warning(f"{error_msg}，响应时间: {attempt_time:.2f}秒")
                    logger.debug(f"API错误响应: {response.text[:200]}")
                    last_error = error_msg
                    
                    if attempt < max_retries - 1:
                        retry_delay = 2 ** attempt  # 指数退避：1, 2, 4秒
                        logger.info(f"等待 {retry_delay} 秒后重试...")
                        time.sleep(retry_delay)
                        
            except requests.Timeout as e:
                attempt_time = time.time() - attempt_start
                error_msg = f"DeepSeek API请求超时 (尝试 {attempt+1}/{max_retries}): {e}"
                logger.warning(f"{error_msg}，耗时: {attempt_time:.2f}秒")
                last_error = error_msg
                
                if attempt < max_retries - 1:
                    retry_delay = 2 ** attempt
                    logger.info(f"等待 {retry_delay} 秒后重试...")
                    time.sleep(retry_delay)
                    
            except requests.ConnectionError as e:
                attempt_time = time.time() - attempt_start
                error_msg = f"DeepSeek API连接失败 (尝试 {attempt+1}/{max_retries}): {e}"
                logger.warning(f"{error_msg}，耗时: {attempt_time:.2f}秒")
                last_error = error_msg
                
                if attempt < max_retries - 1:
                    retry_delay = 2 ** attempt
                    logger.info(f"等待 {retry_delay} 秒后重试...")
                    time.sleep(retry_delay)
                    
            except requests.RequestException as e:
                attempt_time = time.time() - attempt_start
                error_msg = f"DeepSeek API请求异常 (尝试 {attempt+1}/{max_retries}): {e}"
                logger.warning(f"{error_msg}，耗时: {attempt_time:.2f}秒")
                last_error = error_msg
                
                if attempt < max_retries - 1:
                    retry_delay = 2 ** attempt
                    logger.info(f"等待 {retry_delay} 秒后重试...")
                    time.sleep(retry_delay)
                    
            except KeyError as e:
                attempt_time = time.time() - attempt_start
                error_msg = f"DeepSeek API响应解析失败 (尝试 {attempt+1}/{max_retries}): {e}"
                logger.error(f"{error_msg}，耗时: {attempt_time:.2f}秒")
                logger.debug(f"原始响应: {response.text[:200] if 'response' in locals() else '无响应'}")
                last_error = error_msg
                
                if attempt < max_retries - 1:
                    retry_delay = 2 ** attempt
                    logger.info(f"等待 {retry_delay} 秒后重试...")
                    time.sleep(retry_delay)
                    
            except Exception as e:
                attempt_time = time.time() - attempt_start
                error_msg = f"DeepSeek API未知错误 (尝试 {attempt+1}/{max_retries}): {e}"
                logger.error(f"{error_msg}，耗时: {attempt_time:.2f}秒")
                last_error = error_msg
                
                if attempt < max_retries - 1:
                    retry_delay = 2 ** attempt
                    logger.info(f"等待 {retry_delay} 秒后重试...")
                    time.sleep(retry_delay)
        
        # 所有重试都失败
        total_time = time.time() - start_time
        logger.error(f"[ERROR] DeepSeek API所有重试失败，总耗时: {total_time:.2f}秒，最后错误: {last_error}")
        
        # 返回降级回复
        fallback_response = "抱歉，AI服务暂时不可用，请稍后再试。"
        logger.warning(f"使用降级回复: {fallback_response}")
        
        return fallback_response

    def generate_email_content(self, context: Dict[str, Any]) -> Dict[str, str]:
        """
        生成邮件内容（主题和正文）
        
        Args:
            context: 上下文字典，包含收件人、话题、历史等信息
            
        Returns:
            包含subject和body的字典
        """
        # 构建专用提示词
        prompt = self._build_email_prompt(context)
        
        # 调用API
        full_response = self.generate_response(prompt)
        
        # 解析响应（假设响应包含主题和正文）
        subject, body = self._parse_email_response(full_response)
        
        return {
            "subject": subject,
            "body": body
        }

    def _build_email_prompt(self, context: Dict[str, Any]) -> str:
        """构建邮件生成提示词"""
        recipient = context.get("recipient", "朋友")
        topic = context.get("topic", "日常分享")
        history = context.get("history", "无历史对话")
        persona = context.get("persona", "友好、亲切的助手")
        email_type = context.get("type", "proactive")  # proactive, reply, festival
        
        prompt = f"""
你是一个{persona}，现在需要写一封邮件。

## 邮件类型
{email_type}

## 收件人
{recipient}

## 话题/上下文
{topic}

## 对话历史
{history}

## 要求
请生成一封完整的邮件，包括：
1. 邮件主题（简洁明了，不超过20字）
2. 邮件正文（自然、亲切，符合人设）

请按照以下格式输出：
【主题】<邮件主题>
【正文】
<邮件正文>
"""
        return prompt

    def _parse_email_response(self, response: str) -> tuple:
        """解析邮件响应，过滤主题行标记和时间戳信息"""
        lines = response.split('\n')
        subject = "分享与问候"
        body_lines = []
        
        in_subject = False
        in_body = False
        
        # 时间戳模式，用于过滤邮件结尾的时间戳
        timestamp_patterns = [
            r'\[当前时间\]',
            r'当前时间[:：]\s*',
            r'时间[:：]\s*',
            r'时间戳[:：]\s*',
            r'\(发送于.*\)',
            r'发送时间[:：]\s*',
            r'于\d{4}年\d{1,2}月\d{1,2}日',
            r'\d{4}[-/]\d{1,2}[-/]\d{1,2}',
            r'\d{1,2}[:：]\d{1,2}',
        ]
        
        for line in lines:
            # 检查是否包含主题行标记（包括加粗格式）
            line_lower = line.lower()
            if line.startswith("【主题】") or "【主题】" in line:
                # 提取主题内容，移除标记
                subject = line.replace("【主题】", "").strip()
                # 移除加粗标记
                subject = subject.replace("**", "")
                in_subject = True
            elif line.startswith("【正文】") or "【正文】" in line:
                in_body = True
                continue
            elif in_body:
                # 过滤正文中的主题行标记
                if "主题：" in line_lower or "subject:" in line_lower:
                    # 跳过包含主题行标记的行
                    continue
                
                # 过滤时间戳信息
                is_timestamp = False
                for pattern in timestamp_patterns:
                    if re.search(pattern, line, re.IGNORECASE):
                        is_timestamp = True
                        logger.debug(f"过滤时间戳行: {line[:50]}...")
                        break
                
                if not is_timestamp:
                    body_lines.append(line)
            else:
                # 在正文开始前，检查是否包含主题行标记
                if "主题：" in line_lower or "subject:" in line_lower:
                    # 尝试提取主题
                    cleaned_line = line
                    cleaned_line = cleaned_line.replace("**", "")
                    # 移除主题标记
                    cleaned_line = re.sub(r'主题：\s*', '', cleaned_line, flags=re.IGNORECASE)
                    cleaned_line = re.sub(r'subject:\s*', '', cleaned_line, flags=re.IGNORECASE)
                    if cleaned_line.strip() and not subject:
                        subject = cleaned_line.strip()
        
        body = '\n'.join(body_lines).strip()
        if not body:
            # 如果没有解析出格式，使用整个响应作为正文
            # 但需要过滤掉主题行标记和时间戳
            filtered_lines = []
            for line in response.strip().split('\n'):
                line_lower = line.lower()
                if "主题：" in line_lower or "subject:" in line_lower:
                    continue
                
                # 过滤时间戳信息
                is_timestamp = False
                for pattern in timestamp_patterns:
                    if re.search(pattern, line, re.IGNORECASE):
                        is_timestamp = True
                        break
                
                if not is_timestamp:
                    filtered_lines.append(line)
            body = '\n'.join(filtered_lines).strip()
        
        # 如果主题太长，截断
        if len(subject) > 100:
            subject = subject[:100] + "..."
        
        # 最后检查并清理正文中的时间戳（处理可能漏掉的情况）
        body = self._clean_timestamps_from_body(body)
        
        return subject, body
    
    def _clean_timestamps_from_body(self, body: str) -> str:
        """清理正文中的时间戳信息"""
        if not body:
            return body
        
        lines = body.split('\n')
        cleaned_lines = []
        
        # 时间戳模式，用于过滤邮件结尾的时间戳
        timestamp_patterns = [
            r'^\[当前时间\]$',
            r'^当前时间[:：]\s*.*$',
            r'^时间[:：]\s*.*$',
            r'^时间戳[:：]\s*.*$',
            r'^\(发送于.*\)$',
            r'^发送时间[:：]\s*.*$',
            r'^于\d{4}年\d{1,2}月\d{1,2}日.*$',
            r'^\d{4}[-/]\d{1,2}[-/]\d{1,2}.*$',
            r'^.*\d{1,2}[:：]\d{1,2}.*$',  # 包含时间格式的行
        ]
        
        for line in lines:
            line_stripped = line.strip()
            is_timestamp = False
            
            # 检查是否匹配时间戳模式
            for pattern in timestamp_patterns:
                if re.match(pattern, line_stripped, re.IGNORECASE):
                    is_timestamp = True
                    logger.debug(f"清理时间戳行: {line_stripped[:50]}...")
                    break
            
            # 检查是否包含常见的时间戳关键词
            timestamp_keywords = ['当前时间', '时间戳', '发送于', '发送时间', '于', '时间：', '时间:', 'timestamp']
            if not is_timestamp:
                for keyword in timestamp_keywords:
                    if keyword in line_stripped and len(line_stripped) < 50:  # 短行更可能是时间戳
                        is_timestamp = True
                        logger.debug(f"清理时间戳关键词行: {line_stripped[:50]}...")
                        break
            
            if not is_timestamp:
                cleaned_lines.append(line)
        
        cleaned_body = '\n'.join(cleaned_lines).strip()
        
        # 移除结尾的空白行和可能的时间戳
        if cleaned_body:
            # 检查最后几行是否包含时间戳
            last_lines = cleaned_body.split('\n')[-3:]  # 检查最后3行
            new_last_lines = []
            for line in last_lines:
                line_stripped = line.strip()
                is_timestamp_line = False
                
                # 检查是否时间戳行
                for keyword in ['当前时间', '时间戳', '发送于', '发送时间']:
                    if keyword in line_stripped:
                        is_timestamp_line = True
                        break
                
                if not is_timestamp_line:
                    new_last_lines.append(line)
            
            if len(new_last_lines) < len(last_lines):
                # 重新构建正文，排除时间戳行
                all_lines = cleaned_body.split('\n')
                cleaned_body = '\n'.join(all_lines[:-len(last_lines)] + new_last_lines).strip()
        
        return cleaned_body

    def generate_festival_greeting(self, festival_name: str, recipient: str = "朋友") -> str:
        """
        生成节日祝福
        
        Args:
            festival_name: 节日名称
            recipient: 收件人
            
        Returns:
            祝福语
        """
        prompt = f"""
请生成一段关于{festival_name}的节日祝福语，收件人是{recipient}。
祝福语应该：
1. 诚挚、温暖
2. 符合节日氛围
3. 适当个性化
4. 长度在100-300字之间

请直接输出祝福语内容，不需要其他说明。
"""
        
        return self.generate_response(prompt)

    def check_api_status(self) -> bool:
        """
        检查API状态
        
        Returns:
            API是否可用
        """
        if not self.api_key:
            logger.warning("DeepSeek API密钥未设置，API状态检查失败")
            return False
        
        try:
            # 使用更可靠的测试请求：发送一个简单的聊天请求
            test_messages = [{"role": "user", "content": "Hello"}]
            test_data = {
                "model": self.model,
                "messages": test_messages,
                "max_tokens": 10,
                "temperature": 0.1,
                "stream": False
            }
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            logger.debug("开始DeepSeek API状态检查...")
            start_time = time.time()
            
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=test_data,
                timeout=15
            )
            
            elapsed_time = time.time() - start_time
            
            if response.status_code == 200:
                logger.info(f"DeepSeek API状态检查成功，响应时间: {elapsed_time:.2f}秒")
                return True
            else:
                logger.warning(f"DeepSeek API状态检查失败，状态码: {response.status_code}，响应时间: {elapsed_time:.2f}秒")
                logger.debug(f"API响应内容: {response.text[:200]}")
                return False
                
        except requests.Timeout:
            logger.error("DeepSeek API状态检查超时（15秒）")
            return False
        except requests.ConnectionError as e:
            logger.error(f"DeepSeek API连接失败: {e}")
            return False
        except requests.RequestException as e:
            logger.error(f"DeepSeek API请求异常: {e}")
            return False
        except Exception as e:
            logger.error(f"DeepSeek API状态检查未知错误: {e}")
            return False


if __name__ == "__main__":
    # 测试代码
    service = DeepSeekService()
    print("DeepSeekService 模块测试")