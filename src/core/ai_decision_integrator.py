#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI决策集成器
将DeepSeek AI服务集成到多因素决策模型中，用于复杂决策场景
"""

import logging
import json
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta

from .multi_factor_decision_model_fixed import MultiFactorDecisionModel, DecisionFactors
# 修复导入问题：使用更灵活的方法
import sys
import os

# 尝试多种导入方式
try:
    # 方式1：尝试从 src.services 导入
    from src.services.deepseek_service import DeepSeekService
except ImportError:
    try:
        # 方式2：尝试从 ..services 导入（相对导入）
        from ..services.deepseek_service import DeepSeekService
    except ImportError:
        try:
            # 方式3：尝试从 services 导入（如果 sys.path 已设置）
            from services.deepseek_service import DeepSeekService
        except ImportError:
            # 方式4：尝试直接添加路径并导入
            # 获取当前文件的目录
            current_dir = os.path.dirname(os.path.abspath(__file__))
            # 获取项目根目录（src的父目录）
            project_root = os.path.dirname(current_dir)
            # 添加 services 目录到 sys.path
            services_path = os.path.join(project_root, "services")
            if services_path not in sys.path:
                sys.path.insert(0, services_path)
            # 再次尝试导入
            from deepseek_service import DeepSeekService

logger = logging.getLogger(__name__)


class AIDecisionIntegrator:
    """AI决策集成器"""
    
    def __init__(self, db_path: str, persona_engine=None, deepseek_service: DeepSeekService = None):
        """
        初始化AI决策集成器
        
        Args:
            db_path: 数据库文件路径
            persona_engine: 人设引擎实例
            deepseek_service: DeepSeek服务实例
        """
        self.db_path = db_path
        self.persona_engine = persona_engine
        
        # 初始化DeepSeek服务
        self.deepseek_service = deepseek_service or DeepSeekService()
        
        # 初始化多因素决策模型
        self.decision_model = MultiFactorDecisionModel(db_path, persona_engine)
        
        # 缓存AI决策结果
        self.ai_decision_cache = {}
        self.cache_ttl = 600  # 10分钟缓存
        
        logger.info("AI决策集成器初始化完成")
    
    def enhanced_decision(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        增强决策：结合多因素模型和AI分析
        
        Args:
            email_data: 邮件数据
            
        Returns:
            {
                "decision_type": "immediate" | "scheduled" | "urgent_scheduled",
                "confidence": 0.85,
                "reason": "AI分析原因",
                "suggested_time": "2023-12-01 14:30:00",
                "priority": "high",
                "factors": DecisionFactors对象,
                "ai_analysis": "AI分析文本"
            }
        """
        try:
            # 1. 使用多因素决策模型
            decision_factors = self.decision_model.make_decision(email_data)
            
            # 2. 检查是否需要AI增强分析
            if self._needs_ai_enhancement(decision_factors, email_data):
                # 使用AI进行增强分析
                ai_analysis = self._perform_ai_analysis(email_data, decision_factors)
                
                # 基于AI分析调整决策
                enhanced_decision = self._adjust_decision_with_ai(
                    decision_factors, ai_analysis, email_data
                )
                
                logger.info(f"AI增强决策完成，类型: {enhanced_decision['decision_type']}，置信度: {enhanced_decision['confidence']}")
                return enhanced_decision
            else:
                # 使用标准决策
                standard_decision = self._make_standard_decision(decision_factors, email_data)
                logger.info(f"标准决策完成，类型: {standard_decision['decision_type']}")
                return standard_decision
                
        except Exception as e:
            logger.error(f"增强决策失败: {e}")
            return self._get_fallback_decision(email_data)
    
    def _needs_ai_enhancement(self, decision_factors: DecisionFactors, email_data: Dict[str, Any]) -> bool:
        """检查是否需要AI增强分析"""
        # 规则1：紧急程度中等但不确定
        if 0.4 <= decision_factors.urgency_score <= 0.7:
            return True
        
        # 规则2：发件人重要性中等但不确定
        if 0.4 <= decision_factors.sender_importance <= 0.7:
            return True
        
        # 规则3：邮件内容复杂
        if decision_factors.content_complexity >= 0.6:
            return True
        
        # 规则4：历史模式不明确
        if 0.3 <= decision_factors.historical_pattern <= 0.7:
            return True
        
        # 规则5：邮件包含矛盾信号
        body = self._extract_body(email_data).lower()
        conflicting_signals = [
            ("不急", "尽快"),
            ("有空时", "今天内"),
            ("随意", "重要")
        ]
        
        for signal1, signal2 in conflicting_signals:
            if signal1 in body and signal2 in body:
                return True
        
        return False
    
    def _perform_ai_analysis(self, email_data: Dict[str, Any], decision_factors: DecisionFactors) -> str:
        """使用AI进行邮件分析"""
        # 构建分析提示词
        prompt = self._build_analysis_prompt(email_data, decision_factors)
        
        # 检查缓存
        cache_key = self._get_analysis_cache_key(email_data, decision_factors)
        if cache_key in self.ai_decision_cache:
            cached = self.ai_decision_cache[cache_key]
            if datetime.now().timestamp() - cached["timestamp"] < self.cache_ttl:
                logger.debug(f"使用缓存的AI分析: {cache_key}")
                return cached["analysis"]
        
        try:
            # 调用DeepSeek API
            system_prompt = """你是一个专业的邮件分析助手。请分析以下邮件，评估其紧急程度、发件人意图、情绪状态，并给出回复建议。
            请专注于客观分析，不要添加主观评价。"""
            
            analysis = self.deepseek_service.generate_response(
                prompt=prompt,
                system_prompt=system_prompt,
                max_tokens=500,
                temperature=0.3
            )
            
            # 缓存结果
            self.ai_decision_cache[cache_key] = {
                "timestamp": datetime.now().timestamp(),
                "analysis": analysis
            }
            
            logger.debug(f"AI分析完成，长度: {len(analysis)}字符")
            return analysis
            
        except Exception as e:
            logger.error(f"AI分析失败: {e}")
            return "AI分析暂时不可用，使用标准决策。"
    
    def _build_analysis_prompt(self, email_data: Dict[str, Any], decision_factors: DecisionFactors) -> str:
        """构建分析提示词"""
        sender_email = email_data.get("sender_email", "")
        sender_name = email_data.get("sender_name", "")
        subject = email_data.get("subject", "")
        body = self._extract_body(email_data)
        received_time = email_data.get("received_time", "")
        
        prompt = f"""
请分析以下邮件，并给出回复策略建议：

## 邮件信息
- 发件人: {sender_name} ({sender_email})
- 主题: {subject}
- 接收时间: {received_time}
- 正文: {body[:1000]}{'...' if len(body) > 1000 else ''}

## 初步分析结果
- 紧急程度分数: {decision_factors.urgency_score:.2f}
- 发件人重要性: {decision_factors.sender_importance:.2f}
- 内容复杂度: {decision_factors.content_complexity:.2f}
- 时间敏感性: {'是' if decision_factors.time_sensitive else '否'}
- 检测到的关键词: {', '.join(decision_factors.keywords_found) if decision_factors.keywords_found else '无'}

## 分析要求
请从以下角度分析：
1. 发件人的真实意图和紧急程度
2. 邮件中表达的情绪状态（着急、平静、友好等）
3. 是否存在隐含的时间要求
4. 回复的合适时间范围（立即、几小时内、几天内）
5. 建议的回复优先级（高、中、低）

请用简洁的语言给出分析结论和建议。
"""
        return prompt
    
    def _adjust_decision_with_ai(self, decision_factors: DecisionFactors, 
                                ai_analysis: str, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """基于AI分析调整决策"""
        # 解析AI分析中的关键信息
        ai_insights = self._extract_ai_insights(ai_analysis)
        
        # 基于AI洞察调整决策
        decision_type = self._determine_decision_type(decision_factors, ai_insights)
        confidence = self._calculate_confidence(decision_factors, ai_insights)
        
        # 计算建议回复时间
        suggested_time = self._calculate_suggested_time(decision_factors, ai_insights)
        
        # 确定优先级
        priority = self._determine_priority(decision_factors, ai_insights)
        
        return {
            "decision_type": decision_type,
            "confidence": confidence,
            "reason": f"AI分析: {ai_insights.get('summary', '基于多因素和AI分析')}",
            "suggested_time": suggested_time.strftime("%Y-%m-%d %H:%M:%S"),
            "priority": priority,
            "factors": decision_factors,
            "ai_analysis": ai_analysis
        }
    
    def _extract_ai_insights(self, ai_analysis: str) -> Dict[str, Any]:
        """从AI分析中提取关键洞察"""
        insights = {
            "urgency_level": "medium",
            "emotion": "neutral",
            "time_requirement": "flexible",
            "recommended_timing": "within_24_hours",
            "priority": "medium",
            "summary": "标准分析"
        }
        
        # 简单关键词匹配（实际应用中可以使用更复杂的NLP）
        analysis_lower = ai_analysis.lower()
        
        # 紧急程度
        if any(word in analysis_lower for word in ["非常紧急", "urgent", "immediate", "立刻", "马上"]):
            insights["urgency_level"] = "high"
        elif any(word in analysis_lower for word in ["不紧急", "not urgent", "low priority", "随意"]):
            insights["urgency_level"] = "low"
        
        # 情绪状态
        if any(word in analysis_lower for word in ["着急", "焦虑", "anxious", "worried", "concerned"]):
            insights["emotion"] = "anxious"
        elif any(word in analysis_lower for word in ["友好", "友好", "friendly", "polite", "courteous"]):
            insights["emotion"] = "friendly"
        elif any(word in analysis_lower for word in ["生气", "angry", "frustrated", "不满"]):
            insights["emotion"] = "angry"
        
        # 时间要求
        if any(word in analysis_lower for word in ["今天内", "today", "within hours", "尽快"]):
            insights["time_requirement"] = "today"
        elif any(word in analysis_lower for word in ["本周", "this week", "几天内"]):
            insights["time_requirement"] = "this_week"
        elif any(word in analysis_lower for word in ["随时", "anytime", "no rush", "不着急"]):
            insights["time_requirement"] = "flexible"
        
        # 推荐时间
        if "立即回复" in analysis_lower or "reply immediately" in analysis_lower:
            insights["recommended_timing"] = "immediate"
        elif "几小时内" in analysis_lower or "within hours" in analysis_lower:
            insights["recommended_timing"] = "within_hours"
        elif "24小时内" in analysis_lower or "within 24 hours" in analysis_lower:
            insights["recommended_timing"] = "within_24_hours"
        
        # 优先级
        if "高优先级" in analysis_lower or "high priority" in analysis_lower:
            insights["priority"] = "high"
        elif "低优先级" in analysis_lower or "low priority" in analysis_lower:
            insights["priority"] = "low"
        
        return insights
    
    def _determine_decision_type(self, decision_factors: DecisionFactors, ai_insights: Dict[str, Any]) -> str:
        """确定决策类型"""
        # 如果AI分析认为非常紧急
        if ai_insights["urgency_level"] == "high" or ai_insights["recommended_timing"] == "immediate":
            return "immediate"
        
        # 如果发件人情绪焦虑且要求今天回复
        if (ai_insights["emotion"] == "anxious" and 
            ai_insights["time_requirement"] == "today"):
            return "urgent_scheduled"
        
        # 默认使用调度回复
        return "scheduled"
    
    def _calculate_confidence(self, decision_factors: DecisionFactors, ai_insights: Dict[str, Any]) -> float:
        """计算决策置信度"""
        base_confidence = 0.7
        
        # AI分析一致性加分
        urgency_match = (
            (decision_factors.urgency_score >= 0.7 and ai_insights["urgency_level"] == "high") or
            (decision_factors.urgency_score <= 0.3 and ai_insights["urgency_level"] == "low") or
            (0.3 < decision_factors.urgency_score < 0.7 and ai_insights["urgency_level"] == "medium")
        )
        
        if urgency_match:
            base_confidence += 0.15
        
        # AI分析详细程度加分
        if len(ai_insights.get("summary", "")) > 20:
            base_confidence += 0.1
        
        return min(0.95, base_confidence)
    
    def _calculate_suggested_time(self, decision_factors: DecisionFactors, ai_insights: Dict[str, Any]) -> datetime:
        """计算建议回复时间"""
        now = datetime.now()
        
        timing = ai_insights.get("recommended_timing", "within_24_hours")
        
        if timing == "immediate":
            return now + timedelta(minutes=5)  # 5分钟后回复
        elif timing == "within_hours":
            return now + timedelta(hours=2)  # 2小时后
        elif timing == "within_24_hours":
            return now + timedelta(hours=12)  # 12小时后
        else:
            # 使用多因素决策模型的建议
            suggested = self.decision_model.suggest_reply_time({
                "sender_email": "",
                "subject": "",
                "body": ""
            })
            return datetime.strptime(suggested["suggested_time"], "%Y-%m-%d %H:%M:%S")
    
    def _determine_priority(self, decision_factors: DecisionFactors, ai_insights: Dict[str, Any]) -> str:
        """确定优先级"""
        ai_priority = ai_insights.get("priority", "medium")
        
        # 结合AI优先级和决策因素
        if ai_priority == "high" or decision_factors.urgency_score >= 0.7:
            return "high"
        elif ai_priority == "low" or decision_factors.urgency_score <= 0.3:
            return "low"
        else:
            return "medium"
    
    def _make_standard_decision(self, decision_factors: DecisionFactors, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """制作标准决策"""
        suggested = self.decision_model.suggest_reply_time(email_data)
        
        # 确定决策类型
        if decision_factors.urgency_score >= 0.7 or decision_factors.time_sensitive:
            decision_type = "immediate"
        elif decision_factors.urgency_score >= 0.5:
            decision_type = "urgent_scheduled"
        else:
            decision_type = "scheduled"
        
        return {
            "decision_type": decision_type,
            "confidence": 0.8,
            "reason": decision_factors.reason,
            "suggested_time": suggested["suggested_time"],
            "priority": suggested["priority"],
            "factors": decision_factors,
            "ai_analysis": "使用标准多因素决策"
        }
    
    def _get_fallback_decision(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """获取回退决策"""
        now = datetime.now()
        fallback_time = now + timedelta(hours=24)
        
        return {
            "decision_type": "scheduled",
            "confidence": 0.5,
            "reason": "决策系统暂时不可用，使用默认设置",
            "suggested_time": fallback_time.strftime("%Y-%m-%d %H:%M:%S"),
            "priority": "medium",
            "factors": None,
            "ai_analysis": "系统故障，使用回退决策"
        }
    
    def _extract_body(self, email_data: Dict[str, Any]) -> str:
        """从邮件数据中提取正文内容"""
        body_data = email_data.get("body", {})
        if isinstance(body_data, dict):
            return body_data.get("content", "")
        else:
            return str(body_data)
    
    def _get_analysis_cache_key(self, email_data: Dict[str, Any], decision_factors: DecisionFactors) -> str:
        """生成分析缓存键"""
        sender_email = email_data.get("sender_email", "")
        subject = email_data.get("subject", "")[:50]
        urgency_score = round(decision_factors.urgency_score, 2)
        
        return f"{sender_email}:{subject}:{urgency_score}"
    
    def clear_cache(self):
        """清空缓存"""
        self.ai_decision_cache.clear()
        logger.info("AI决策缓存已清空")
    
    def get_integrator_stats(self) -> Dict[str, Any]:
        """获取集成器统计信息"""
        return {
            "cache_size": len(self.ai_decision_cache),
            "deepseek_available": self.deepseek_service.check_api_status() if hasattr(self.deepseek_service, 'check_api_status') else False,
            "timestamp": datetime.now().isoformat()
        }


if __name__ == "__main__":
    # 简单测试
    print("AIDecisionIntegrator 模块导入成功")
    print("主要功能:")
    print("- enhanced_decision: 增强决策")
    print("- get_integrator_stats: 获取统计信息")
    
    # 创建测试实例
    integrator = AIDecisionIntegrator("data/email_history.db")
    print(f"集成器初始化完成，缓存大小: {len(integrator.ai_decision_cache)}")