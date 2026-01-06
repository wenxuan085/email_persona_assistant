#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
动态提示词构建器
根据人设、记忆、时间、触发条件等动态生成个性化提示词
"""

import logging
from typing import Dict, Any, Optional, List
from datetime import datetime

logger = logging.getLogger(__name__)


class PromptBuilder:
    def __init__(self, persona_engine, memory_manager, lunar_calendar=None, special_date_checker=None):
        """
        初始化提示词构建器
        
        Args:
            persona_engine: 人设引擎实例
            memory_manager: 记忆管理器实例
            lunar_calendar: 农历日历实例（可选）
            special_date_checker: 特殊日期检测器实例（可选）
        """
        self.persona = persona_engine
        self.memory = memory_manager
        self.lunar_calendar = lunar_calendar
        self.special_date_checker = special_date_checker
        logger.debug("提示词构建器初始化完成")

    def build_prompt(self,
                    context_type: str,
                    email_data: Optional[Dict[str, Any]] = None,
                    recipient_email: Optional[str] = None,
                    trigger_info: Optional[Dict[str, Any]] = None) -> str:
        """
        构建动态提示词
        
        Args:
            context_type: 上下文类型，可选值:
                - "reply": 回复邮件
                - "proactive": 主动发送邮件
                - "festival": 节日问候
                - "special_date": 特殊日期问候
                - "random_date": 随机日期主动发送
            email_data: 邮件数据（回复邮件时必需）
            recipient_email: 收件人邮箱（主动发送时必需）
            trigger_info: 触发信息，包含触发条件和时间等
            
        Returns:
            完整的提示词字符串
        """
        # 收集基础上下文
        context = self._collect_context(context_type, email_data, recipient_email, trigger_info)
        
        # 防御性检查：确保context不是None
        if context is None:
            logger.warning("_collect_context返回了None，使用空字典")
            context = {}
        
        # 确保context是字典
        if not isinstance(context, dict):
            logger.warning(f"_collect_context返回了非字典类型: {type(context)}，使用空字典")
            context = {}
        
        # 构建提示词部分
        parts = []
        
        # 1. 时间上下文
        time_context = self._build_time_context(context)
        if time_context:
            parts.append(time_context)
        
        # 2. 人设上下文
        persona_context = self._build_persona_context(context)
        parts.append(persona_context)
        
        # 3. 记忆上下文（对话历史）
        memory_context = self._build_memory_context(context)
        if memory_context:
            parts.append(memory_context)
        
        # 4. 邮件上下文（如果有）
        email_context = self._build_email_context(context)
        if email_context:
            parts.append(email_context)
        
        # 5. 触发条件上下文
        trigger_context = self._build_trigger_context(context)
        if trigger_context:
            parts.append(trigger_context)
        
        # 6. 指令部分
        instruction = self._build_instruction(context)
        parts.append(instruction)
        
        # 合并所有部分
        prompt = "\n\n".join(parts)
        logger.debug(f"构建的提示词长度: {len(prompt)}")
        
        return prompt

    def _collect_context(self,
                        context_type: str,
                        email_data: Optional[Dict[str, Any]],
                        recipient_email: Optional[str],
                        trigger_info: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """收集所有上下文信息"""
        context = {
            "context_type": context_type,
            "current_time": datetime.now(),
            "trigger_info": trigger_info or {}
        }
        
        # 时间相关上下文
        context.update(self._collect_time_context())
        
        # 人设上下文
        persona_summary = {}
        if self.persona:
            try:
                persona_summary = self.persona.get_persona_summary() or {}
            except (AttributeError, TypeError):
                persona_summary = {}
        # 确保persona_summary不是None且是字典
        if persona_summary is None or not isinstance(persona_summary, dict):
            persona_summary = {}
        context["persona"] = persona_summary
        
        # 记忆上下文（如果知道收件人或发件人）
        if context_type == "reply" and email_data:
            # 处理 sender 字段（可能是字典或字符串）
            sender = email_data.get("sender", {}) if email_data else {}
            if isinstance(sender, dict) and sender:
                # 防御性检查：确保emailAddress存在且是字典
                email_address = sender.get("emailAddress", {})
                if isinstance(email_address, dict):
                    sender_email = email_address.get("address", "")
                else:
                    sender_email = ""
            else:
                # 如果是字符串，直接作为邮箱地址
                sender_email = str(sender) if sender else ""
            context["recipient_email"] = sender_email
            context["memory"] = self.memory.get_conversation_context(sender_email) if sender_email else {"recent_conversations": [], "preferences": {}, "summary": "无历史对话"}
        elif recipient_email:
            context["recipient_email"] = recipient_email
            context["memory"] = self.memory.get_conversation_context(recipient_email)
        else:
            context["memory"] = {"recent_conversations": [], "preferences": {}, "summary": "无历史对话"}
        
        # 邮件数据
        if email_data:
            context["email_data"] = email_data
            # 提取关键信息
            
            # 处理 sender 字段（可能是字典或字符串）
            sender = email_data.get("sender", {})
            if isinstance(sender, dict) and sender:
                # 防御性检查：确保emailAddress存在且是字典
                email_address = sender.get("emailAddress", {})
                if isinstance(email_address, dict):
                    context["sender_email"] = email_address.get("address", "")
                    context["sender_name"] = email_address.get("name", "")
                else:
                    context["sender_email"] = ""
                    context["sender_name"] = ""
            else:
                # 如果是字符串，直接作为邮箱地址
                context["sender_email"] = str(sender) if sender else ""
                context["sender_name"] = ""
            
            context["subject"] = email_data.get("subject", "")
            
            # 处理 body 字段（可能是字典或字符串）
            body_data = email_data.get("body", {})
            if isinstance(body_data, dict) and body_data:
                context["body"] = body_data.get("content", "")
            else:
                # 如果是字符串，直接作为正文内容
                context["body"] = str(body_data) if body_data else ""
        
        return context

    def _collect_time_context(self) -> Dict[str, Any]:
        """收集时间相关上下文"""
        now = datetime.now()
        time_context = {
            "date": now.strftime("%Y年%m月%d日"),
            "weekday": now.strftime("%A"),
            "time": now.strftime("%H:%M"),
            "is_weekend": now.weekday() >= 5,
            "special_dates": [],
            "festivals": []
        }
        
        # 检测节日
        if self.lunar_calendar:
            try:
                festivals = self.lunar_calendar.get_today_festivals(now)
                if festivals.get("lunar_festivals") or festivals.get("solar_festivals"):
                    time_context["festivals"] = festivals
            except Exception as e:
                logger.warning(f"节日检测失败: {e}")
        
        # 检测特殊日期
        if self.special_date_checker:
            try:
                special_dates = self.special_date_checker.check_date(now)
                time_context["special_dates"] = special_dates
            except Exception as e:
                logger.warning(f"特殊日期检测失败: {e}")
        
        # 构建时间描述
        time_context["description"] = self._describe_time(now, time_context)
        
        return time_context

    def _describe_time(self, date: datetime, time_context: Dict[str, Any]) -> str:
        """生成时间描述文本（仅供AI了解当前时间上下文，不应出现在最终回复中）"""
        parts = []
        
        # 基础日期信息
        date_str = time_context.get('date', '当前日期')
        parts.append(f"当前日期是{date_str}")
        
        # 处理节日信息
        festivals = time_context.get("festivals", {})
        lunar_fests = []
        solar_fests = []
        solar_term = None
        
        if isinstance(festivals, dict) and festivals:
            lunar_fests = festivals.get("lunar_festivals", []) or []
            solar_fests = festivals.get("solar_festivals", []) or []
            solar_term = festivals.get("solar_term")
        elif isinstance(festivals, list):
            # 兼容旧格式（列表）
            lunar_fests = festivals or []
            solar_fests = []
        
        festival_names = []
        for fest in lunar_fests + solar_fests:
            if isinstance(fest, dict):
                name = fest.get("name", "") if fest else ""
            else:
                name = str(fest) if fest else ""
            if name:
                festival_names.append(name)
        
        if festival_names:
            parts.append(f"，今天是{', '.join(festival_names)}")
        
        # 添加特殊日期信息
        special_dates = time_context.get("special_dates", []) or []
        special_names = []
        for sd in special_dates:
            if isinstance(sd, dict):
                name = sd.get("name", "") if sd else ""
            else:
                name = str(sd) if sd else ""
            if name and name not in festival_names:
                special_names.append(name)
        
        if special_names:
            parts.append(f"，也是{', '.join(special_names)}")
        
        # 添加节气
        if solar_term:
            parts.append(f"，今天是{solar_term}")
        
        return "".join(parts)

    def _build_time_context(self, context: Dict[str, Any]) -> str:
        """构建时间上下文部分（仅供AI了解当前时间，不应出现在最终回复中）"""
        time_info = context.get("time_context", {})
        description = time_info.get("description", f"当前日期是{time_info.get('date', '当前日期')}")
        
        # 根据触发类型调整时间描述
        trigger_info = context.get("trigger_info", {})
        if trigger_info.get("trigger_type") == "festival":
            # 节日触发，强调节日
            festivals = time_info.get("festivals", {})
            if festivals:
                return f"## 时间与节日（上下文信息，请勿在回复中提及）\n\n{description}\n\n注意：这是时间上下文信息，用于帮助你了解当前日期和节日，请不要在邮件回复中提及这个时间信息。"
        
        return f"## 时间与日期（上下文信息，请勿在回复中提及）\n\n{description}\n\n注意：这是时间上下文信息，用于帮助你了解当前日期，请不要在邮件回复中提及这个时间信息。"

    def _build_persona_context(self, context: Dict[str, Any]) -> str:
        """构建人设上下文部分 - 使用PersonaEngine的完整提示词模板"""
        try:
            # 获取上下文类型，用于确定提示词模板的变体
            context_type = context.get("context_type", "general")
            
            # 映射上下文类型到PersonaEngine支持的context_type参数
            # PersonaEngine支持: general, reply, proactive, festival, special_date
            persona_context_type = "general"
            if context_type in ["reply", "proactive", "festival", "special_date", "random_date"]:
                # 映射random_date到proactive，因为PersonaEngine没有random_date类型
                if context_type == "random_date":
                    persona_context_type = "proactive"
                else:
                    persona_context_type = context_type
            
            # 使用PersonaEngine获取完整的提示词模板
            if self.persona and hasattr(self.persona, 'get_prompt_template'):
                try:
                    prompt_template = self.persona.get_prompt_template(persona_context_type)
                    if prompt_template and prompt_template.strip():
                        # 确保返回的提示词有适当的标题
                        if prompt_template.startswith("##"):
                            # 如果已经有标题，直接返回
                            return prompt_template.strip()
                        else:
                            # 添加标题
                            return f"## 人设信息\n\n{prompt_template.strip()}"
                    else:
                        logger.warning("PersonaEngine返回的提示词模板为空，使用默认人设")
                        return self._get_default_persona_context()
                except Exception as e:
                    logger.error(f"调用PersonaEngine.get_prompt_template时出错: {e}")
                    # 回退到旧方法
                    return self._build_persona_context_fallback(context)
            else:
                logger.warning("PersonaEngine不可用或没有get_prompt_template方法，使用回退方法")
                return self._build_persona_context_fallback(context)
                
        except Exception as e:
            logger.error(f"构建人设上下文时发生意外错误: {e}")
            return self._get_default_persona_context()
    
    def _build_persona_context_fallback(self, context: Dict[str, Any]) -> str:
        """回退方法：当PersonaEngine不可用时使用旧的人设构建逻辑"""
        try:
            # 从上下文中获取人设信息
            persona_info = context.get("persona", {})
            
            # 如果人设信息为空或无效，使用默认人设
            if not persona_info or not isinstance(persona_info, dict):
                logger.warning("人设信息为空或无效，使用默认人设")
                return self._get_default_persona_context()
            
            # 提取人设信息
            name = persona_info.get("name", "个性化助手")
            personality = persona_info.get("personality", {})
            
            # 构建人设描述
            persona_text = f"## 人设信息\n\n你是一个AI助手，你的人设如下：\n\n"
            persona_text += f"- 名称：{name}\n"
            
            # 添加性格描述
            if isinstance(personality, dict):
                tone = personality.get("tone", "友好")
                style = personality.get("style", "口语化")
                persona_text += f"- 性格：{tone}，{style}\n"
            elif isinstance(personality, str):
                persona_text += f"- 性格：{personality}\n"
            else:
                persona_text += "- 性格：友好，口语化\n"
            
            # 尝试从self.persona获取完整的knowledge信息（如果可用）
            try:
                # 检查self.persona是否有persona属性（PersonaEngine实例）
                if hasattr(self.persona, 'persona') and self.persona.persona:
                    full_persona = self.persona.persona
                    if isinstance(full_persona, dict) and "knowledge" in full_persona:
                        knowledge = full_persona["knowledge"]
                        interests = knowledge.get("interests", [])
                        expertise = knowledge.get("expertise", [])
                        
                        if interests and isinstance(interests, list):
                            persona_text += f"- 兴趣：{', '.join(interests)}\n"
                        if expertise and isinstance(expertise, list):
                            persona_text += f"- 专长：{', '.join(expertise)}\n"
            except (AttributeError, KeyError, TypeError) as e:
                logger.debug(f"从persona引擎获取知识信息时出错: {e}")
            
            # 如果上面没有获取到，尝试从persona_info获取knowledge
            try:
                if "knowledge" in persona_info and isinstance(persona_info["knowledge"], dict):
                    knowledge = persona_info["knowledge"]
                    interests = knowledge.get("interests", [])
                    expertise = knowledge.get("expertise", [])
                    
                    if interests and isinstance(interests, list):
                        persona_text += f"- 兴趣：{', '.join(interests)}\n"
                    if expertise and isinstance(expertise, list):
                        persona_text += f"- 专长：{', '.join(expertise)}\n"
            except (KeyError, TypeError, AttributeError) as e:
                logger.debug(f"处理人设知识信息时出错: {e}")
            
            # 添加状态信息（如果可用）
            try:
                state = persona_info.get("state", {})
                if state and isinstance(state, dict):
                    recent_experiences = state.get("recent_experiences", [])
                    if recent_experiences and isinstance(recent_experiences, list):
                        latest_exp = recent_experiences[-1] if recent_experiences else {}
                        if isinstance(latest_exp, dict) and "experience" in latest_exp:
                            persona_text += f"- 近期经历：{latest_exp['experience']}\n"
            except (KeyError, TypeError, AttributeError, IndexError) as e:
                logger.debug(f"处理人设状态信息时出错: {e}")
            
            return persona_text.strip()
            
        except Exception as e:
            logger.error(f"回退方法构建人设上下文时发生错误: {e}")
            return self._get_default_persona_context()
    
    def _get_default_persona_context(self) -> str:
        """获取默认人设上下文"""
        return """## 人设信息

你是一个AI助手，你的人设如下：

- 名称：个性化助手
- 性格：友好，口语化
- 兴趣：科技，阅读，旅行
- 专长：Python编程，自动化"""

    def _build_memory_context(self, context: Dict[str, Any]) -> str:
        """构建记忆上下文部分"""
        memory = context.get("memory", {})
        recent_conversations = memory.get("recent_conversations", [])
        
        if not recent_conversations:
            return "## 对话历史\n\n这是第一次对话。"
        
        memory_text = "## 对话历史\n\n"
        
        # 显示最近3条对话
        for i, conv in enumerate(recent_conversations[:3], 1):
            conv_type = conv.get("type", "未知")
            content = conv.get("content", "")[:100]
            response = conv.get("response", "")[:100]
            time = conv.get("time", "")
            
            memory_text += f"{i}. {time} - {conv_type}:\n"
            memory_text += f"   用户提到：{content}...\n"
            if response:
                memory_text += f"   你的回复：{response}...\n"
            memory_text += "\n"
        
        # 添加用户偏好
        preferences = memory.get("preferences", {})
        if preferences.get("topics_of_interest"):
            memory_text += f"用户感兴趣的话题：{', '.join(preferences['topics_of_interest'])}\n"
        
        return memory_text.strip()

    def _get_smart_salutation(self, context: Dict[str, Any]) -> str:
        """获取智能称呼
        
        优先级：
        1. 记忆中的用户偏好称呼
        2. 人设文件中的默认称呼
        3. 发件人名称
        4. 邮箱地址
        
        Args:
            context: 上下文字典
            
        Returns:
            合适的称呼字符串
        """
        sender_email = context.get("sender_email", "")
        sender_name = context.get("sender_name", "")
        memory = context.get("memory", {})
        
        # 1. 检查记忆中的用户偏好称呼
        if memory and isinstance(memory, dict):
            preferences = memory.get("preferences", {})
            if isinstance(preferences, dict):
                # 检查是否有preferred_salutation字段
                preferred_salutation = preferences.get("preferred_salutation", "")
                if preferred_salutation and isinstance(preferred_salutation, str) and preferred_salutation.strip():
                    logger.debug(f"使用记忆中的用户偏好称呼: {preferred_salutation}")
                    return preferred_salutation.strip()
                
                # 检查是否有preferred_greeting字段（旧版本兼容）
                preferred_greeting = preferences.get("preferred_greeting", "")
                if preferred_greeting and isinstance(preferred_greeting, str) and preferred_greeting.strip():
                    logger.debug(f"使用记忆中的用户偏好问候: {preferred_greeting}")
                    return preferred_greeting.strip()
        
        # 2. 检查人设文件中的默认称呼
        try:
            if self.persona and hasattr(self.persona, 'persona'):
                persona_data = self.persona.persona
                if isinstance(persona_data, dict):
                    # 检查人设中是否有默认称呼设置
                    if "default_salutation" in persona_data:
                        default_salutation = persona_data.get("default_salutation", "")
                        if default_salutation and isinstance(default_salutation, str) and default_salutation.strip():
                            logger.debug(f"使用人设中的默认称呼: {default_salutation}")
                            return default_salutation.strip()
                    
                    # 检查greeting_templates中是否有默认称呼
                    greeting_templates = persona_data.get("greeting_templates", {})
                    if isinstance(greeting_templates, dict) and "default" in greeting_templates:
                        default_greeting = greeting_templates.get("default", "")
                        if default_greeting and isinstance(default_greeting, str) and default_greeting.strip():
                            logger.debug(f"使用人设中的默认问候: {default_greeting}")
                            return default_greeting.strip()
        except Exception as e:
            logger.debug(f"从人设获取默认称呼时出错: {e}")
        
        # 3. 使用发件人名称
        if sender_name and isinstance(sender_name, str) and sender_name.strip():
            # 提取名字部分（如果有空格或特殊字符）
            name_parts = sender_name.strip().split()
            if name_parts:
                first_name = name_parts[0]
                # 如果是中文名，直接使用全名
                if any('\u4e00' <= char <= '\u9fff' for char in first_name):
                    logger.debug(f"使用中文发件人名称: {sender_name.strip()}")
                    return sender_name.strip()
                else:
                    logger.debug(f"使用发件人名字: {first_name}")
                    return first_name
        
        # 4. 使用邮箱地址的用户名部分
        if sender_email and "@" in sender_email:
            username = sender_email.split("@")[0]
            # 清理用户名中的特殊字符
            username_clean = ''.join(c for c in username if c.isalnum() or c in ['.', '_', '-'])
            if username_clean:
                logger.debug(f"使用邮箱用户名: {username_clean}")
                return username_clean
        
        # 5. 默认称呼
        logger.debug("使用默认称呼: 朋友")
        return "朋友"
    
    def _build_email_context(self, context: Dict[str, Any]) -> str:
        """构建邮件上下文部分"""
        context_type = context.get("context_type")
        
        if context_type != "reply" or "email_data" not in context:
            return ""
        
        email_data = context["email_data"]
        sender_name = context.get("sender_name", "")
        sender_email = context.get("sender_email", "")
        subject = context.get("subject", "")
        body = context.get("body", "")
        
        # 获取智能称呼
        salutation = self._get_smart_salutation(context)
        
        email_text = f"""## 邮件信息

发件人：{sender_name} ({sender_email})
智能称呼：{salutation}
主题：{subject}

邮件内容：
{body[:1000]}  # 限制长度
"""
        return email_text

    def _build_trigger_context(self, context: Dict[str, Any]) -> str:
        """构建触发条件上下文"""
        trigger_info = context.get("trigger_info", {})
        trigger_type = trigger_info.get("trigger_type", "")
        
        if not trigger_type:
            return ""
        
        trigger_text = "## 触发条件\n\n"
        
        if trigger_type == "festival":
            festival_name = trigger_info.get("festival_name", "节日")
            trigger_text += f"今天是{festival_name}，这是一个节日，你需要发送节日祝福邮件。"
        elif trigger_type == "special_date":
            date_name = trigger_info.get("date_name", "特殊日期")
            trigger_text += f"今天是{date_name}，这是一个特殊日期，请发送相关的问候邮件。"
        elif trigger_type == "random_date":
            trigger_text += "这是定期发送的主动问候邮件，请分享一些近况或关心对方。"
        elif trigger_type == "proactive":
            trigger_text += "这是主动发送的邮件，请分享一些生活趣事或关心对方近况。"
        elif trigger_type == "reply":
            trigger_text += "这是对收到邮件的回复，请友好、得体地回应。"
        
        # 添加触发备注
        notes = trigger_info.get("notes", "")
        if notes:
            trigger_text += f"\n备注：{notes}"
        
        return trigger_text

    def _build_instruction(self, context: Dict[str, Any]) -> str:
        """构建指令部分"""
        context_type = context.get("context_type")
        
        instruction = "## 要求\n\n"
        
        if context_type == "reply":
            instruction += """请生成一封友好的回复邮件，保持人设一致，回应邮件中的内容，并适当展开话题。
回复语言：中文
回复长度：300-500字
邮件格式：开头称呼，正文内容，结尾祝福"""
        elif context_type == "proactive":
            instruction += """请生成一封主动发送的邮件，分享一些生活趣事或关心对方近况。
邮件语言：中文
邮件长度：400-600字
邮件格式：开头问候，正文分享，结尾祝福"""
        elif context_type == "festival":
            instruction += """请生成一封节日祝福邮件，表达诚挚的节日问候。
邮件语言：中文
邮件长度：200-400字
邮件格式：开头祝福，正文问候，结尾祝愿"""
        elif context_type == "special_date":
            instruction += """请生成一封关于特殊日子的邮件，表达关心或分享心情。
邮件语言：中文
邮件长度：300-500字
邮件格式：开头提及日期，正文表达，结尾祝福"""
        elif context_type == "random_date":
            instruction += """请生成一封定期问候邮件，分享一些近况或关心对方。
邮件语言：中文
邮件长度：300-500字
邮件格式：开头问候，正文分享，结尾祝福"""
        else:
            instruction += """请生成一封友好的邮件。
邮件语言：中文
邮件长度：300-500字"""
        
        return instruction


if __name__ == "__main__":
    # 测试代码
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    print("PromptBuilder 模块测试")
    # 需要模拟依赖进行测试