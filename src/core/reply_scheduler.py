#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
回复调度器
负责根据邮件内容、人设和当前时间决定最佳回复时间
"""

import logging
import json
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import re

logger = logging.getLogger(__name__)


class ReplyScheduler:
    def __init__(self, persona_engine, deepseek_service):
        """
        初始化回复调度器
        
        Args:
            persona_engine: 人设引擎实例
            deepseek_service: DeepSeek服务实例
        """
        self.persona = persona_engine
        self.deepseek = deepseek_service
        logger.debug("回复调度器初始化完成")

    def decide_reply_time(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        决定回复时间
        
        Args:
            email_data: 邮件数据，包含以下字段：
                - sender: 发件人信息（字典）
                - subject: 主题
                - body: 正文
                - received_time: 接收时间（可选）
                
        Returns:
            包含以下字段的字典：
                - scheduled_reply_time: datetime对象，计划回复时间
                - reason: 决定原因（字符串）
                - priority: 优先级（normal, high, urgent）
                - confidence: 置信度（0-1）
        """
        try:
            # 构建提示词
            prompt = self._build_decision_prompt(email_data)
            
            # 调用AI
            response = self.deepseek.generate_response(prompt)
            
            # 解析AI响应
            result = self._parse_ai_response(response)
            
            # 验证结果
            validated_result = self._validate_result(result, email_data)
            
            logger.debug(f"回复时间决策完成: {validated_result}")
            return validated_result
            
        except Exception as e:
            logger.error(f"回复时间决策失败: {e}", exc_info=True)
            # 回退策略：默认2小时后回复
            return self._fallback_decision(email_data)

    def _build_decision_prompt(self, email_data: Dict[str, Any]) -> str:
        """构建决策提示词"""
        # 处理 sender 字段（可能是字典或字符串）
        sender = email_data.get("sender", {})
        if isinstance(sender, dict):
            sender_email = sender.get("emailAddress", {}).get("address", "")
            sender_name = sender.get("emailAddress", {}).get("name", "")
        else:
            # 如果是字符串，直接作为邮箱地址
            sender_email = str(sender)
            sender_name = ""
        
        # 处理 body 字段（可能是字典或字符串）
        body_data = email_data.get("body", {})
        if isinstance(body_data, dict):
            body = body_data.get("content", "")
        else:
            # 如果是字符串，直接作为正文内容
            body = str(body_data)
        
        subject = email_data.get("subject", "")
        received_time = email_data.get("receivedDateTime", "")
        
        # 获取人设信息
        persona_summary = self.persona.get_persona_summary() if self.persona else {}
        persona_name = persona_summary.get("name", "助手") if persona_summary else "助手"
        persona_personality = persona_summary.get("personality", {}) if persona_summary else {}
        
        # 当前时间
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # 安全获取性格和风格
        tone = "友好"
        style = "口语化"
        if persona_personality:
            tone = persona_personality.get('tone', '友好')
            style = persona_personality.get('style', '口语化')
        
        prompt = f"""你是一个{persona_name}的邮件助手，你需要决定何时回复这封邮件。

## 你的人设信息
名称：{persona_name}
性格：{tone}
风格：{style}

## 邮件信息
发件人：{sender_name} ({sender_email})
主题：{subject}
接收时间：{received_time if received_time else '未知'}
当前时间：{current_time}

邮件内容：
{body[:1000]}  # 限制长度

## 决策要求
请根据以下因素决定一个合适的回复时间：
1. 你的人设特征（例如：学生上课时间、上班族工作时间、周末安排等）
2. 邮件的紧急程度和内容
3. 当前时间和日期（工作日/周末、白天/夜晚）
4. 你希望维持的回复形象（例如：及时回复但不过于急切）
5. 考虑发件人的期待（例如：如果是重要邮件，可能需要尽快回复）

## 输出格式
你必须输出一个JSON对象，格式如下：
{{
  "scheduled_reply_time": "YYYY-MM-DD HH:MM:SS",
  "reason": "解释原因，例如：'因为是周末，所以安排在周一上午回复'",
  "priority": "normal",  // 可选值：normal, high, urgent
  "confidence": 0.85     // 置信度，0-1之间
}}

注意：
- 时间格式必须严格遵循 "YYYY-MM-DD HH:MM:SS"
- 时间应该合理，不能是过去的时间
- 如果邮件非常紧急，可以设置较高优先级和较早的回复时间
- 如果你不确定，可以设置较低的置信度

请直接输出JSON，不要包含其他内容。"""
        
        return prompt

    def _parse_ai_response(self, response: str) -> Dict[str, Any]:
        """解析AI响应，提取JSON"""
        # 尝试从响应中提取JSON
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            json_str = json_match.group(0)
            try:
                result = json.loads(json_str)
                return result
            except json.JSONDecodeError as e:
                logger.warning(f"AI响应JSON解析失败: {e}，原始响应: {response}")
        
        # 如果无法解析JSON，尝试手动提取关键信息
        logger.warning("无法从AI响应中解析JSON，尝试手动提取")
        
        # 查找时间模式
        time_pattern = r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}'
        time_match = re.search(time_pattern, response)
        scheduled_time_str = time_match.group(0) if time_match else None
        
        # 查找优先级关键词
        priority = "normal"
        if "urgent" in response.lower():
            priority = "urgent"
        elif "high" in response.lower():
            priority = "high"
        
        # 构建默认结果
        default_time = datetime.now() + timedelta(hours=2)
        
        return {
            "scheduled_reply_time": scheduled_time_str or default_time.strftime("%Y-%m-%d %H:%M:%S"),
            "reason": "AI响应解析失败，使用默认时间",
            "priority": priority,
            "confidence": 0.5
        }

    def _validate_result(self, result: Dict[str, Any], email_data: Dict[str, Any]) -> Dict[str, Any]:
        """验证并修正AI决策结果"""
        try:
            # 解析计划回复时间
            time_str = result.get("scheduled_reply_time")
            if not time_str:
                raise ValueError("未提供计划回复时间")
            
            scheduled_time = datetime.strptime(time_str, "%Y-%m-%d %H:%M:%S")
            
            # 确保不是过去的时间（至少是当前时间之后5分钟）
            now = datetime.now()
            if scheduled_time < now + timedelta(minutes=5):
                # 调整到5分钟后
                scheduled_time = now + timedelta(minutes=5)
                result["reason"] = f"原定时间过早，调整为5分钟后。原因：{result.get('reason', '')}"
            
            # 限制最大延迟（最多7天）
            max_delay = now + timedelta(days=7)
            if scheduled_time > max_delay:
                scheduled_time = max_delay
                result["reason"] = f"原定时间过远，限制为7天内。原因：{result.get('reason', '')}"
            
            # 更新结果
            result["scheduled_reply_time"] = scheduled_time
            result["confidence"] = min(max(result.get("confidence", 0.5), 0.0), 1.0)
            
            # 确保优先级有效
            valid_priorities = ["normal", "high", "urgent"]
            if result.get("priority") not in valid_priorities:
                result["priority"] = "normal"
            
            return result
            
        except Exception as e:
            logger.warning(f"AI决策结果验证失败: {e}，使用回退决策")
            return self._fallback_decision(email_data)

    def _fallback_decision(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """回退决策策略"""
        # 简单策略：根据邮件长度和发件人决定
        
        # 处理 body 字段（可能是字典或字符串）
        body_data = email_data.get("body", {})
        if isinstance(body_data, dict):
            body = body_data.get("content", "")
        else:
            # 如果是字符串，直接作为正文内容
            body = str(body_data)
        
        # 处理 sender 字段（可能是字典或字符串）
        sender = email_data.get("sender", {})
        if isinstance(sender, dict):
            sender_email = sender.get("emailAddress", {}).get("address", "")
        else:
            # 如果是字符串，直接作为邮箱地址
            sender_email = str(sender)
        
        # 基础延迟：2小时
        base_delay = timedelta(hours=2)
        
        # 根据邮件长度调整（长邮件可能更复杂，需要更多时间）
        if len(body) > 500:
            base_delay += timedelta(hours=1)
        
        # 如果是熟悉发件人（包含在历史中），可以稍快回复（TODO：需要记忆管理器）
        # 暂时忽略
        
        # 如果是周末，延迟到周一上午
        now = datetime.now()
        if now.weekday() >= 5:  # 5=周六, 6=周日
            # 计算下一个周一上午9点
            days_until_monday = (7 - now.weekday()) % 7
            if days_until_monday == 0:
                days_until_monday = 7  # 如果是周日，下周一是1天后
            next_monday = now + timedelta(days=days_until_monday)
            scheduled_time = datetime(next_monday.year, next_monday.month, next_monday.day, 9, 0, 0)
            reason = "今天是周末，安排在周一上午回复"
        else:
            # 工作日，在当前时间基础上加基础延迟
            scheduled_time = now + base_delay
            reason = f"基础延迟策略：{base_delay.seconds//3600}小时后回复"
        
        return {
            "scheduled_reply_time": scheduled_time,
            "reason": reason,
            "priority": "normal",
            "confidence": 0.6
        }

    def should_merge_replies(self, emails: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        判断是否合并回复多封邮件
        
        Args:
            emails: 邮件列表，每封邮件包含subject, body, received_time等
            
        Returns:
            包含以下字段的字典：
                - should_merge: 是否合并
                - reason: 合并/分开的原因
                - suggested_reply_structure: 合并回复的结构建议
        """
        if len(emails) <= 1:
            return {
                "should_merge": False,
                "reason": "只有一封邮件，无需合并",
                "suggested_reply_structure": None
            }
        
        try:
            # 构建提示词
            prompt = self._build_merge_prompt(emails)
            
            # 调用AI
            response = self.deepseek.generate_response(prompt)
            
            # 解析响应
            result = self._parse_merge_response(response)
            
            logger.debug(f"合并判断完成: {result}")
            return result
            
        except Exception as e:
            logger.error(f"合并判断失败: {e}", exc_info=True)
            # 回退策略：根据时间间隔决定
            return self._fallback_merge_decision(emails)

    def _build_merge_prompt(self, emails: List[Dict[str, Any]]) -> str:
        """构建合并判断提示词"""
        prompt = "以下是来自同一发件人的多封待回复邮件：\n\n"
        
        for i, email in enumerate(emails, 1):
            subject = email.get("subject", "")
            body_preview = email.get("body", {}).get("content", "")[:200]
            received = email.get("received_time", "")
            
            prompt += f"邮件{i}:\n"
            prompt += f"主题: {subject}\n"
            prompt += f"接收时间: {received}\n"
            prompt += f"内容预览: {body_preview}...\n\n"
        
        prompt += """请判断是否应该合并为一封回复，还是分开回复。
考虑因素：
1. 话题相关性（是否讨论同一主题）
2. 时间间隔（如果时间很近，合并可能更合适）
3. 邮件重要性（重要邮件可能需要单独回复）
4. 发件人偏好（如果发件人习惯分开发送，可能希望分开回复）

输出格式必须是JSON：
{
  "should_merge": true/false,
  "reason": "合并/分开的原因",
  "suggested_reply_structure": "如果合并，建议的回复结构（例如：先回复第一封，再回复第二封）"
}

请直接输出JSON，不要包含其他内容。"""
        
        return prompt

    def _parse_merge_response(self, response: str) -> Dict[str, Any]:
        """解析合并判断响应"""
        try:
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group(0))
        except (json.JSONDecodeError, AttributeError) as e:
            logger.warning(f"合并判断响应解析失败: {e}")
        
        # 默认不合并
        return {
            "should_merge": False,
            "reason": "AI响应解析失败，默认分开回复",
            "suggested_reply_structure": None
        }

    def _fallback_merge_decision(self, emails: List[Dict[str, Any]]) -> Dict[str, Any]:
        """回退合并决策"""
        # 简单策略：如果邮件间隔小于2小时且主题相似，则合并
        if len(emails) < 2:
            return {"should_merge": False, "reason": "邮件数量不足", "suggested_reply_structure": None}
        
        # 检查时间间隔
        times = []
        for email in emails:
            received = email.get("received_time")
            if received:
                try:
                    if isinstance(received, str):
                        dt = datetime.fromisoformat(received.replace('Z', '+00:00'))
                    else:
                        dt = received
                    times.append(dt)
                except:
                    pass
        
        if len(times) >= 2:
            times.sort()
            max_interval = max((times[i+1] - times[i] for i in range(len(times)-1)), default=timedelta(0))
            
            if max_interval < timedelta(hours=2):
                # 检查主题相似性（简单字符串匹配）
                subjects = [email.get("subject", "").lower() for email in emails]
                common_words = set(subjects[0].split()) & set(subjects[1].split()) if len(subjects) >= 2 else set()
                
                if len(common_words) >= 1:
                    return {
                        "should_merge": True,
                        "reason": f"邮件间隔小于2小时且主题相似（共同词: {common_words}）",
                        "suggested_reply_structure": "按时间顺序逐一回复邮件中的问题"
                    }
        
        return {
            "should_merge": False,
            "reason": "邮件间隔较大或主题不相似",
            "suggested_reply_structure": None
        }


if __name__ == "__main__":
    # 简单测试
    print("ReplyScheduler 模块导入成功")