#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
人设解析引擎
负责加载人设配置，生成符合人设的提示词，管理动态状态
支持 JSON 和 Markdown（YAML front matter）格式的人设文件
"""

import json
import os
import logging
import yaml
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

logger = logging.getLogger(__name__)


def parse_markdown_persona(file_path: str) -> Tuple[Dict[str, Any], str]:
    """
    解析 Markdown 人设文件，提取 YAML front matter 和提示词内容
    
    Args:
        file_path: .md 文件路径
        
    Returns:
        (config_dict, prompt_text) 元组
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # 检测 front matter 分隔符
    if content.startswith('---'):
        parts = content.split('---', 2)
        if len(parts) >= 3:
            # parts[0] 为空字符串，parts[1] 是 YAML 内容，parts[2] 是剩余的提示词内容
            yaml_content = parts[1].strip()
            prompt_content = parts[2].strip()
        else:
            # 没有第二个分隔符，整个文件视为提示词
            yaml_content = ''
            prompt_content = parts[1].strip() if len(parts) > 1 else ''
    else:
        # 无 front matter，整个文件视为提示词
        yaml_content = ''
        prompt_content = content.strip()
    
    config = {}
    if yaml_content:
        try:
            config = yaml.safe_load(yaml_content)
            if config is None:
                config = {}
        except yaml.YAMLError as e:
            logger.error(f"YAML front matter 解析错误: {e}")
            raise ValueError(f"YAML front matter 解析错误: {e}")
    else:
        # 如果没有YAML front matter，尝试从内容中提取人设名称
        # 查找标题行，如 "# 应星角色设定" 或 "应星"
        import re
        # 尝试从文件内容中提取角色名称
        # 常见模式：标题中包含角色名
        title_match = re.search(r'#\s*(.+?)(?:\n|$)', content)
        if title_match:
            title = title_match.group(1).strip()
            # 如果标题包含"角色设定"等词，提取角色名
            if "角色设定" in title:
                role_name = title.replace("角色设定", "").strip()
                if role_name:
                    config["name"] = role_name
            elif "任务" in title:
                # 跳过"任务"标题，继续查找
                pass
            else:
                config["name"] = title
        
        # 如果仍未找到名称，使用文件名
        if "name" not in config:
            base_name = os.path.basename(file_path)
            name_without_ext = os.path.splitext(base_name)[0]
            config["name"] = name_without_ext
        
        logger.debug(f"从纯Markdown文件中提取人设名称: {config.get('name')}")
    
    return config, prompt_content


class PersonaEngine:
    def __init__(self, config_path: str):
        """
        初始化人设引擎
        
        Args:
            config_path: 人设配置文件路径（支持 .json 或 .md）
        """
        self.config_path = config_path
        self.persona, self.prompt_template = self._load_persona()
        self.state = {
            "recent_experiences": [],
            "last_conversation_time": None,
            "topic_counter": {}
        }
        logger.info(f"人设引擎初始化完成: {self.persona.get('name', '未知')}")

    def _load_persona(self) -> Tuple[Dict[str, Any], str]:
        """加载人设配置文件，返回配置字典和提示词模板"""
        if not os.path.exists(self.config_path):
            logger.error(f"人设配置文件不存在: {self.config_path}")
            raise FileNotFoundError(f"人设配置文件不存在: {self.config_path}")
        
        ext = os.path.splitext(self.config_path)[1].lower()
        
        if ext == '.md':
            logger.debug(f"加载 Markdown 人设文件: {self.config_path}")
            config, prompt = parse_markdown_persona(self.config_path)
            
            # 记录加载的人设信息
            persona_name = config.get('name', '未知人设')
            logger.info(f"从文件加载人设: {persona_name}，路径: {self.config_path}")
            
            # 如果配置缺少必要字段，添加默认值
            if 'name' not in config:
                config['name'] = persona_name
            
            # 如果提示词为空，使用文件内容作为提示词
            if not prompt:
                logger.warning(f"人设文件没有提取到提示词内容，使用文件内容作为提示词: {self.config_path}")
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    prompt = f.read().strip()
            
            return config, prompt
        elif ext == '.json':
            logger.debug(f"加载 JSON 人设文件: {self.config_path}")
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            
            # 记录加载的人设信息
            persona_name = config.get('name', '未知人设')
            logger.info(f"从JSON文件加载人设: {persona_name}，路径: {self.config_path}")
            
            # JSON 文件没有单独的提示词，使用默认构建方式
            prompt = self._build_default_prompt(config)
            return config, prompt
        else:
            logger.error(f"不支持的文件扩展名: {ext}")
            raise ValueError(f"不支持的文件扩展名: {ext}")

    def _build_default_prompt(self, config: Dict[str, Any]) -> str:
        """从配置构建默认提示词模板（向后兼容）"""
        base_prompt = f"""
你是一个AI助手，你的人设如下：
名称：{config.get('name', '个性化助手')}
性格：{config.get('personality', {}).get('tone', '友好')}
风格：{config.get('personality', {}).get('style', '口语化')}
兴趣：{', '.join(config.get('knowledge', {}).get('interests', []))}
专长：{', '.join(config.get('knowledge', {}).get('expertise', []))}

请以这个人设进行对话，保持语气自然、亲切。
"""
        return base_prompt.strip()

    def update_experience(self, experience: str):
        """
        更新近期经历
        
        Args:
            experience: 经历描述，如"最近在学烹饪"
        """
        self.state["recent_experiences"].append({
            "timestamp": datetime.now().isoformat(),
            "experience": experience
        })
        # 保留最近10条经历
        if len(self.state["recent_experiences"]) > 10:
            self.state["recent_experiences"] = self.state["recent_experiences"][-10:]
        logger.debug(f"人设经历更新: {experience}")

    def get_prompt_template(self, context_type: str = "general") -> str:
        """
        获取符合人设的提示词模板
        
        Args:
            context_type: 上下文类型，可选值: general, reply, proactive, festival, special_date
        
        Returns:
            提示词模板字符串
        """
        # 使用从文件加载的提示词模板作为基础
        if self.prompt_template:
            base_prompt = self.prompt_template
        else:
            base_prompt = self._build_default_prompt(self.persona)
        
        # 根据上下文类型追加指令
        if context_type == "reply":
            base_prompt += "\n\n你现在正在回复一封邮件，请根据邮件内容进行友好、得体的回复。"
        elif context_type == "proactive":
            base_prompt += "\n\n你现在要主动发送一封邮件，分享一些生活趣事或关心对方近况。"
        elif context_type == "festival":
            base_prompt += "\n\n现在是节日，你需要发送节日祝福，表达诚挚的问候。"
        elif context_type == "special_date":
            base_prompt += "\n\n今天是一个特殊的日子，你需要发送相关主题的邮件，表达关心或分享心情。"
        
        # 添加近期经历
        if self.state["recent_experiences"]:
            recent = self.state["recent_experiences"][-1]["experience"]
            base_prompt += f"\n\n近期经历：{recent}"
        
        # 添加约束（如果配置中存在且基础提示词中未包含）
        constraints = self.persona.get("response_constraints", {})
        if constraints.get("avoid_topics"):
            base_prompt += f"\n\n避免讨论以下话题：{', '.join(constraints['avoid_topics'])}"
        if constraints.get("preferred_topics"):
            base_prompt += f"\n\n建议讨论以下话题：{', '.join(constraints['preferred_topics'])}"
        
        return base_prompt

    def generate_greeting(self, greeting_type: str = "morning") -> str:
        """
        生成问候语
        
        Args:
            greeting_type: 问候类型，可选值: morning, evening, festival
        
        Returns:
            问候语字符串
        """
        templates = self.persona.get("greeting_templates", {})
        greeting = templates.get(greeting_type, "你好！")
        
        # 如果是节日问候，需要后续替换变量
        return greeting

    def get_persona_summary(self) -> Dict[str, Any]:
        """获取人设摘要"""
        return {
            "name": self.persona.get("name"),
            "personality": self.persona.get("personality"),
            "state": self.state
        }

    def get_reply_time_rules(self) -> Dict[str, Any]:
        """
        获取回复时间规则
        
        Returns:
            回复时间规则字典，如果未配置则返回空字典
        """
        return self.persona.get("reply_time_rules", {})

    def get_interruption_handling(self) -> Dict[str, Any]:
        """
        获取打断处理配置
        
        Returns:
            打断处理配置字典，如果未配置则返回默认值
        """
        default = {
            "temp_reply_templates": {
                "busy": "我现在有点忙，{delay_time}后回复你。",
                "acknowledge": "收到你的邮件了，我会尽快处理。"
            },
            "merge_preference": "auto"
        }
        
        interruption_config = self.persona.get("interruption_handling", {})
        # 合并默认值和配置值
        result = default.copy()
        result.update(interruption_config)
        return result


if __name__ == "__main__":
    # 测试代码
    import sys
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    # 测试 JSON 文件
    engine = PersonaEngine("../../config/persona.json")
    print("JSON 人设提示词（reply）:")
    print(engine.get_prompt_template("reply"))
    print("\n")
    
    # 测试 Markdown 文件（如果存在）
    md_path = "../../config/personas/default.md"
    if os.path.exists(md_path):
        engine2 = PersonaEngine(md_path)
        print("Markdown 人设提示词（reply）:")
        print(engine2.get_prompt_template("reply"))
    else:
        print(f"Markdown 文件不存在: {md_path}")