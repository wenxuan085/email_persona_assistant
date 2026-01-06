#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
打断处理器
负责处理新邮件到达时的打断逻辑，包括催促判断、临时回复生成等
"""

import logging
import json
import re
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class InterruptionHandler:
    def __init__(self, deepseek_service, persona_engine):
        """
        初始化打断处理器
        
        Args:
            deepseek_service: DeepSeek服务实例
            persona_engine: 人设引擎实例
        """
        self.deepseek = deepseek_service
        self.persona = persona_engine
        logger.debug("打断处理器初始化完成")

    def assess_urgency(self, new_email: Dict[str, Any], existing_emails: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        评估新邮件的紧急程度
        
        Args:
            new_email: 新邮件数据
            existing_emails: 同一发件人已有的待回复邮件列表
            
        Returns:
            包含以下字段的字典：
                - is_urgent: 是否紧急
                - urgency_level: 紧急程度（low, medium, high）
                - suggested_action: 建议操作（提前回复时间, 发送临时回复, 保持原计划）
                - reason: 判断依据
                - recommended_time_adjustment: 建议的时间调整（小时）
        """
        try:
            # 构建提示词
            prompt = self._build_urgency_prompt(new_email, existing_emails)
            
            # 调用AI
            response = self.deepseek.generate_response(prompt)
            
            # 解析响应
            result = self._parse_urgency_response(response)
            
            # 验证结果
            validated_result = self._validate_urgency_result(result)
            
            logger.debug(f"紧急程度评估完成: {validated_result}")
            return validated_result
            
        except Exception as e:
            logger.error(f"紧急程度评估失败: {e}", exc_info=True)
            # 回退策略：基于关键词检测
            return self._fallback_urgency_assessment(new_email, existing_emails)

    def _extract_email_body(self, email_data: Any) -> str:
        """
        从邮件数据中提取正文内容（支持多种数据结构）
        
        Args:
            email_data: 邮件数据，可以是字典、字符串或其他类型
            
        Returns:
            提取到的正文内容，如果无法提取则返回空字符串
        """
        try:
            # 如果email_data是字符串，直接返回（可能是邮件正文本身）
            if isinstance(email_data, str):
                return email_data
            
            # 如果email_data是字典，尝试提取body字段
            if isinstance(email_data, dict):
                body = email_data.get("body", "")
                
                # 记录原始body类型用于调试
                logger.debug(f"邮件正文提取调试 - 原始body类型: {type(body)}, 值预览: {str(body)[:100]}...")
                
                if isinstance(body, dict):
                    # 方式1: 标准字典结构
                    content = body.get("content", "")
                    if content:
                        logger.debug(f"[OK] 提取邮件正文（字典结构）成功: 长度 {len(content)} 字符")
                        return content
                    
                    # 方式2: 其他可能的键
                    for key in ["body", "text", "html", "plain", "contentText", "Content", "Body"]:
                        if key in body:
                            content = body.get(key, "")
                            if content:
                                logger.debug(f"[OK] 提取邮件正文（{key}字段）成功: 长度 {len(content)} 字符")
                                return content
                    
                    # 如果字典为空或没有找到内容
                    logger.warning(f"⚠️ 邮件正文字典结构但未找到内容字段: 可用键: {list(body.keys())}")
                    return ""
                
                elif isinstance(body, str):
                    # 直接是字符串
                    logger.debug(f"[OK] 提取邮件正文（字符串）成功: 长度 {len(body)} 字符")
                    return body
                
                elif body is None:
                    logger.warning("⚠️ 邮件正文为None")
                    return ""
                
                else:
                    # 其他类型，尝试转换为字符串
                    logger.warning(f"⚠️ 邮件正文为未知类型: {type(body)}，尝试转换为字符串")
                    return str(body)
            else:
                # 其他类型，尝试转换为字符串
                logger.warning(f"⚠️ 邮件数据为未知类型: {type(email_data)}，尝试转换为字符串")
                return str(email_data)
                
        except Exception as e:
            logger.error(f"[ERROR] 提取邮件正文时发生异常: {e}")
            # 记录更多调试信息
            logger.debug(f"异常详情 - email_data类型: {type(email_data)}")
            return ""

    def _build_urgency_prompt(self, new_email: Dict[str, Any], existing_emails: List[Dict[str, Any]]) -> str:
        """构建紧急程度评估提示词"""
        # 安全提取发件人信息
        sender = {}
        sender_email = ""
        sender_name = ""
        
        if isinstance(new_email, dict):
            sender = new_email.get("sender", {})
            # 支持多种发件人数据结构
            if isinstance(sender, dict):
                # 方式1: Graph API结构
                if "emailAddress" in sender and isinstance(sender["emailAddress"], dict):
                    sender_email = sender["emailAddress"].get("address", "")
                    sender_name = sender["emailAddress"].get("name", "")
                # 方式2: Outlook COM结构
                elif "address" in sender:
                    sender_email = sender.get("address", "")
                    sender_name = sender.get("name", "")
                # 方式3: 其他可能的结构
                elif "email" in sender:
                    sender_email = sender.get("email", "")
                    sender_name = sender.get("name", "")
                else:
                    # 记录未识别的发件人结构
                    logger.debug(f"未识别的发件人结构: 可用键: {list(sender.keys())}")
            elif isinstance(sender, str):
                sender_email = sender
                sender_name = sender
            else:
                logger.debug(f"发件人字段为未知类型: {type(sender)}")
        
        subject = ""
        if isinstance(new_email, dict):
            subject = new_email.get("subject", "")
        elif isinstance(new_email, str):
            # 如果new_email是字符串，尝试解析（简化处理）
            subject = "新邮件"
        
        # 使用统一的提取方法获取邮件正文
        body = self._extract_email_body(new_email)
        
        # 获取人设信息
        persona_summary = self.persona.get_persona_summary()
        persona_name = persona_summary.get("name", "助手")
        
        prompt = f"""你是一个{persona_name}的邮件助手。你之前已经收到来自{sender_name} ({sender_email})的邮件，并计划在稍后回复。
现在你又收到了一封来自同一发件人的新邮件。

## 新邮件信息
主题：{subject}
内容：
{body[:800]}  # 限制长度

## 已有待回复邮件
"""
        
        if existing_emails:
            for i, email in enumerate(existing_emails[:3], 1):  # 最多显示3封
                email_subject = email.get("subject", "")
                scheduled_time = email.get("scheduled_reply_time", "")
                prompt += f"{i}. 主题：{email_subject}，计划回复时间：{scheduled_time}\n"
        else:
            prompt += "无（这是第一封邮件）\n"
        
        prompt += f"""
## 评估要求
请评估这封新邮件的紧急程度：
1. 新邮件是否在催促回复？是否表达急迫情绪？
2. 新邮件的内容是否紧急或重要？
3. 根据人设，你应该如何应对这种打断？

## 输出格式
你必须输出一个JSON对象，格式如下：
{{
  "is_urgent": true/false,
  "urgency_level": "low/medium/high",
  "suggested_action": "提前回复时间/发送临时回复/保持原计划",
  "reason": "判断依据，解释为什么这样评估",
  "recommended_time_adjustment": 0.5  // 如果是提前回复时间，建议调整的小时数（可为小数）
}}

注意：
- "suggested_action" 可选值：
  * "提前回复时间"：将原有邮件的回复时间提前
  * "发送临时回复"：立即发送一个简短的临时回复（如"稍后回复"）
  * "保持原计划"：不影响原有计划
- "recommended_time_adjustment" 仅在 suggested_action 为 "提前回复时间" 时有效

请直接输出JSON，不要包含其他内容。"""
        
        return prompt

    def _parse_urgency_response(self, response: str) -> Dict[str, Any]:
        """解析紧急程度评估响应"""
        # 尝试从响应中提取JSON
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            json_str = json_match.group(0)
            try:
                result = json.loads(json_str)
                return result
            except json.JSONDecodeError as e:
                logger.warning(f"紧急程度评估响应JSON解析失败: {e}，原始响应: {response}")
        
        # 如果无法解析JSON，尝试基于关键词的简单分析
        logger.warning("无法从AI响应中解析JSON，尝试关键词分析")
        
        # 检查关键词
        response_lower = response.lower()
        is_urgent = any(word in response_lower for word in ["urgent", "急", "尽快", "紧急", "asap", "尽快回复"])
        urgency_level = "medium"
        if "high" in response_lower or "非常紧急" in response_lower:
            urgency_level = "high"
        elif "low" in response_lower or "不紧急" in response_lower:
            urgency_level = "low"
        
        suggested_action = "保持原计划"
        if is_urgent:
            suggested_action = "发送临时回复" if "临时" in response_lower else "提前回复时间"
        
        return {
            "is_urgent": is_urgent,
            "urgency_level": urgency_level,
            "suggested_action": suggested_action,
            "reason": "AI响应解析失败，基于关键词分析",
            "recommended_time_adjustment": 0.5 if is_urgent else 0
        }

    def _validate_urgency_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """验证紧急程度评估结果"""
        # 确保字段存在
        result.setdefault("is_urgent", False)
        result.setdefault("urgency_level", "low")
        result.setdefault("suggested_action", "保持原计划")
        result.setdefault("reason", "未提供原因")
        result.setdefault("recommended_time_adjustment", 0.0)
        
        # 验证urgency_level
        valid_levels = ["low", "medium", "high"]
        if result["urgency_level"] not in valid_levels:
            result["urgency_level"] = "low"
        
        # 验证suggested_action
        valid_actions = ["提前回复时间", "发送临时回复", "保持原计划"]
        if result["suggested_action"] not in valid_actions:
            result["suggested_action"] = "保持原计划"
        
        # 确保推荐时间调整是非负数
        if result["recommended_time_adjustment"] < 0:
            result["recommended_time_adjustment"] = 0.0
        
        return result

    def _fallback_urgency_assessment(self, new_email: Dict[str, Any],
                                    existing_emails: List[Dict[str, Any]]) -> Dict[str, Any]:
        """回退紧急程度评估策略"""
        # 使用统一的提取方法获取邮件正文
        body = self._extract_email_body(new_email).lower()
        
        # 安全提取主题
        subject = ""
        if isinstance(new_email, dict):
            subject = new_email.get("subject", "")
        elif isinstance(new_email, str):
            # 如果new_email是字符串，使用默认主题
            subject = "新邮件"
        subject = subject.lower()
        
        # 关键词检测
        urgent_keywords = ["urgent", "急", "尽快", "紧急", "asap", "快点", "立即", "马上", "?", "？", "!!", "！！！"]
        is_urgent = any(keyword in body or keyword in subject for keyword in urgent_keywords)
        
        # 检查是否有多个问号或感叹号（表示急切）
        if body.count('?') >= 3 or body.count('!') >= 3:
            is_urgent = True
        
        # 检查邮件长度（非常短的邮件可能是催促）
        if len(body.strip()) < 50 and ("回复" in body or "reply" in body):
            is_urgent = True
        
        # 决定紧急程度
        if is_urgent:
            # 如果已有待回复邮件，建议发送临时回复
            if existing_emails:
                return {
                    "is_urgent": True,
                    "urgency_level": "medium",
                    "suggested_action": "发送临时回复",
                    "reason": "检测到催促关键词",
                    "recommended_time_adjustment": 0.0
                }
            else:
                return {
                    "is_urgent": True,
                    "urgency_level": "medium",
                    "suggested_action": "提前回复时间",
                    "reason": "检测到催促关键词",
                    "recommended_time_adjustment": 0.5  # 提前0.5小时
                }
        else:
            return {
                "is_urgent": False,
                "urgency_level": "low",
                "suggested_action": "保持原计划",
                "reason": "未检测到紧急特征",
                "recommended_time_adjustment": 0.0
            }

    def generate_temp_reply(self, email_data: Dict[str, Any], 
                           urgency_level: str = "medium") -> Tuple[str, str]:
        """
        生成临时回复
        
        Args:
            email_data: 邮件数据
            urgency_level: 紧急程度（low, medium, high）
            
        Returns:
            (subject, body) 元组
        """
        try:
            # 构建提示词
            prompt = self._build_temp_reply_prompt(email_data, urgency_level)
            
            # 调用AI
            response = self.deepseek.generate_response(prompt)
            
            # 提取主题和正文
            subject, body = self._extract_temp_reply(response)
            
            logger.debug(f"临时回复生成完成，紧急程度: {urgency_level}")
            return subject, body
            
        except Exception as e:
            logger.error(f"临时回复生成失败: {e}", exc_info=True)
            # 回退到模板
            return self._fallback_temp_reply(email_data, urgency_level)

    def _build_temp_reply_prompt(self, email_data: Dict[str, Any], urgency_level: str) -> str:
        """构建临时回复提示词"""
        sender = email_data.get("sender", {})
        sender_name = sender.get("emailAddress", {}).get("name", "")
        sender_email = sender.get("emailAddress", {}).get("address", "")
        subject = email_data.get("subject", "")
        
        # 获取人设信息
        persona_summary = self.persona.get_persona_summary()
        persona_name = persona_summary.get("name", "助手")
        
        prompt = f"""你是一个{persona_name}的邮件助手。你收到了一封来自{sender_name} ({sender_email})的邮件。

原邮件主题：{subject}

由于你目前比较忙，需要稍后才能详细回复。请生成一封简短的临时回复，表达以下意思：
1. 确认已收到邮件
2. 说明稍后会详细回复
3. 保持友好、礼貌的语气

紧急程度：{urgency_level}

根据紧急程度调整语气：
- low: 轻松、友好的语气
- medium: 礼貌、专业的语气
- high: 表达歉意并承诺尽快回复

输出格式：
第一行：主题（以"Re: "开头）
空行
正文内容

示例：
主题：Re: 会议安排

{persona_name}，你好！

收到你的邮件了，我正在处理一些事务，稍后会详细回复你。

祝好，
{persona_name}

请直接输出完整邮件（包含主题和正文），不要包含其他内容。"""
        
        return prompt

    def _extract_temp_reply(self, response: str) -> Tuple[str, str]:
        """从AI响应中提取临时回复的主题和正文"""
        lines = response.strip().split('\n')
        
        # 查找主题行（通常以"主题："或"Subject:"开头，或第一行就是主题）
        subject = ""
        body_start = 0
        
        for i, line in enumerate(lines):
            # 过滤掉主题行标记，包括加粗标记 **主题：**
            line_lower = line.lower()
            if line_lower.startswith(("主题：", "subject:", "re:")) or "主题：" in line_lower or "subject:" in line_lower:
                # 移除所有主题行标记和格式
                cleaned_line = line
                # 移除加粗标记 **
                cleaned_line = cleaned_line.replace("**", "")
                # 移除"主题："标记及其变体
                cleaned_line = re.sub(r'主题：\s*', '', cleaned_line, flags=re.IGNORECASE)
                cleaned_line = re.sub(r'subject:\s*', '', cleaned_line, flags=re.IGNORECASE)
                # 移除"Re:"标记（保留内容）
                if cleaned_line.lower().startswith("re:"):
                    cleaned_line = cleaned_line[3:].strip()
                subject = cleaned_line.strip()
                body_start = i + 1
                break
            elif i == 0 and line.strip():
                # 第一行没有标记，检查是否包含主题行格式
                cleaned_line = line
                # 移除加粗标记 **
                cleaned_line = cleaned_line.replace("**", "")
                # 检查是否包含"主题："标记
                if "主题：" in cleaned_line.lower() or "subject:" in cleaned_line.lower():
                    # 移除主题标记
                    cleaned_line = re.sub(r'主题：\s*', '', cleaned_line, flags=re.IGNORECASE)
                    cleaned_line = re.sub(r'subject:\s*', '', cleaned_line, flags=re.IGNORECASE)
                subject = cleaned_line.strip()
                body_start = 1
        
        # 如果没有找到主题，使用默认主题
        if not subject:
            subject = "收到你的邮件"
        
        # 确保主题以"Re: "开头（临时回复的标准格式），但避免重复前缀
        # 先清理可能已经存在的回复前缀
        cleaned_subject = subject
        # 移除常见的回复前缀
        reply_prefixes = [
            r'^回复[:：]\s*',
            r'^答复[:：]\s*',
            r'^回覆[:：]\s*',
            r'^Re:\s*',
            r'^RE:\s*',
            r'^re:\s*',
            r'^Fw:\s*',
            r'^FW:\s*',
            r'^Fwd:\s*',
            r'^FWD:\s*',
        ]
        
        for pattern in reply_prefixes:
            cleaned_subject = re.sub(pattern, '', cleaned_subject, flags=re.IGNORECASE)
        
        cleaned_subject = cleaned_subject.strip()
        if not cleaned_subject:
            cleaned_subject = "收到你的邮件"
        
        # 确保主题以"Re: "开头
        if not cleaned_subject.lower().startswith("re: "):
            subject = f"Re: {cleaned_subject}"
        else:
            subject = cleaned_subject
        
        # 提取正文（从body_start开始到结束）
        body_lines = lines[body_start:]
        # 跳过空行直到找到正文
        while body_lines and not body_lines[0].strip():
            body_lines.pop(0)
        
        # 过滤正文中的主题行标记
        filtered_body_lines = []
        for line in body_lines:
            # 跳过包含主题行标记的行
            line_lower = line.lower()
            if "主题：" in line_lower or "subject:" in line_lower:
                # 移除主题行标记
                cleaned_line = line
                cleaned_line = cleaned_line.replace("**", "")
                cleaned_line = re.sub(r'主题：\s*', '', cleaned_line, flags=re.IGNORECASE)
                cleaned_line = re.sub(r'subject:\s*', '', cleaned_line, flags=re.IGNORECASE)
                # 如果清理后还有内容，保留
                if cleaned_line.strip():
                    filtered_body_lines.append(cleaned_line)
                continue
            filtered_body_lines.append(line)
        
        body = '\n'.join(filtered_body_lines).strip()
        
        # 如果正文为空，使用默认正文
        if not body:
            body = """你好！

收到你的邮件了，我正在处理一些事务，稍后会详细回复你。

祝好！"""
        
        return subject, body

    def _fallback_temp_reply(self, email_data: Dict[str, Any],
                            urgency_level: str) -> Tuple[str, str]:
        """回退临时回复模板"""
        sender = email_data.get("sender", {})
        sender_name = sender.get("emailAddress", {}).get("name", "你")
        original_subject = email_data.get("subject", "")
        
        # 获取人设名称
        persona_summary = self.persona.get_persona_summary()
        persona_name = persona_summary.get("name", "助手")
        
        # 根据紧急程度选择模板
        if urgency_level == "high":
            body = f"""{sender_name}，你好！

刚刚收到你的邮件。目前我有些紧急事务在处理，但我会尽快给你详细回复。

抱歉让你久等！

祝好，
{persona_name}"""
        elif urgency_level == "medium":
            body = f"""{sender_name}，你好！

收到你的邮件了，我正在处理一些事务，稍后会详细回复你。

祝好，
{persona_name}"""
        else:  # low
            body = f"""{sender_name}，你好！

看到你的邮件了，等我忙完手头的事情就回复你。

祝一切顺利，
{persona_name}"""
        
        # 清理原始主题中的回复前缀，避免重复
        cleaned_subject = original_subject
        if cleaned_subject:
            # 移除常见的回复前缀
            reply_prefixes = [
                r'^回复[:：]\s*',
                r'^答复[:：]\s*',
                r'^回覆[:：]\s*',
                r'^Re:\s*',
                r'^RE:\s*',
                r'^re:\s*',
                r'^Fw:\s*',
                r'^FW:\s*',
                r'^Fwd:\s*',
                r'^FWD:\s*',
            ]
            
            for pattern in reply_prefixes:
                cleaned_subject = re.sub(pattern, '', cleaned_subject, flags=re.IGNORECASE)
            
            cleaned_subject = cleaned_subject.strip()
            if not cleaned_subject:
                cleaned_subject = "邮件回复"
        
        # 生成主题，确保以"Re: "开头
        if cleaned_subject:
            # 检查是否已经以"Re: "开头
            if cleaned_subject.lower().startswith("re: "):
                subject = cleaned_subject
            else:
                subject = f"Re: {cleaned_subject}"
        else:
            subject = "Re: 收到你的邮件"
        
        return subject, body

    def should_interrupt(self, sender_email: str, email_data: Dict[str, Any]) -> bool:
        """
        检查是否应该中断处理
        
        Args:
            sender_email: 发件人邮箱
            email_data: 邮件数据
            
        Returns:
            是否应该中断处理
        """
        try:
            # 检查同一发件人是否有待回复邮件
            # 这里需要查询数据库，暂时返回False
            logger.debug(f"检查中断条件，发件人: {sender_email}")
            return False
            
        except Exception as e:
            logger.error(f"中断检查失败: {e}")
            return False

    def handle_interruption(self, sender_email: str, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理中断
        
        Args:
            sender_email: 发件人邮箱
            email_data: 邮件数据
            
        Returns:
            中断处理结果
        """
        try:
            logger.info(f"处理中断，发件人: {sender_email}")
            
            # 这里可以实现具体的中断处理逻辑
            # 暂时返回一个成功的结果
            return {
                "success": True,
                "action": "interruption_handled",
                "message": "中断处理完成",
                "needs_reassessment": False,
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"中断处理失败: {e}")
            return {
                "success": False,
                "error": str(e),
                "action": "interruption_failed",
                "timestamp": datetime.now().isoformat()
            }


if __name__ == "__main__":
    # 简单测试
    print("InterruptionHandler 模块导入成功")