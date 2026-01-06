#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多因素决策模型
实现AI决策算法的核心组件，包括：
- 紧急程度评估器（关键词检测、时间敏感模式、标点符号分析）
- 发件人重要性评估器
- 人设时间表评估器
- 历史模式分析器
- 内容复杂度评估器
"""

import re
import json
import logging
import sqlite3
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class DecisionFactors:
    """决策因素数据类"""
    urgency_score: float = 0.0
    sender_importance: float = 0.5
    persona_schedule: float = 0.5
    historical_pattern: float = 0.5
    content_complexity: float = 0.5
    time_sensitive: bool = False
    keywords_found: List[str] = field(default_factory=list)
    reason: str = ""


class UrgencyAssessor:
    """紧急程度评估器"""
    
    URGENCY_KEYWORDS = {
        "high": ["urgent", "紧急", "尽快", "asap", "立即", "马上", "急", "!!!", "？？？", "急事", "速回", "火急"],
        "medium": ["important", "重要", "请尽快", "希望尽快", "期待回复", "尽快回复", "请回复", "需要回复"],
        "low": ["when convenient", "有空时", "不着急", "随意", "方便时", "有空再回", "不急"]
    }
    
    TIME_SENSITIVE_PATTERNS = [
        (r"今天\s*[之内内前]", 0.9),
        (r"明天\s*[之内内前]", 0.7),
        (r"本周\s*[之内内前]", 0.5),
        (r"下周\s*[之内内前]", 0.3),
        (r"\d+\s*小时?内", 0.8),
        (r"\d+\s*天?内", 0.6),
        (r"deadline", 0.85),
        (r"截止", 0.8),
        (r"最后期限", 0.8)
    ]
    
    def assess(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        评估邮件紧急程度
        
        Args:
            email_data: 邮件数据，应包含subject和body字段
            
        Returns:
            {
                "score": 0.75,
                "level": "high",
                "keywords_found": ["urgent", "尽快"],
                "time_sensitive": True,
                "reason": "检测到紧急关键词和今天的时间要求"
            }
        """
        body = self._extract_body(email_data).lower()
        subject = email_data.get("subject", "").lower()
        
        score = 0.0
        keywords_found = []
        time_sensitive = False
        time_reason = ""
        
        # 1. 关键词检测
        for level, keywords in self.URGENCY_KEYWORDS.items():
            for keyword in keywords:
                keyword_lower = keyword.lower()
                if keyword_lower in body or keyword_lower in subject:
                    keywords_found.append(keyword)
                    if level == "high":
                        score += 0.4
                    elif level == "medium":
                        score += 0.2
                    elif level == "low":
                        score -= 0.1
        
        # 2. 时间敏感模式检测
        for pattern, pattern_score in self.TIME_SENSITIVE_PATTERNS:
            if re.search(pattern, body) or re.search(pattern, subject):
                time_sensitive = True
                score += pattern_score
                time_reason = f"检测到时间敏感模式: {pattern}"
        
        # 3. 标点符号分析
        question_density = (body.count('?') + subject.count('?')) / max(len(body), 1)
        exclamation_density = (body.count('!') + subject.count('!')) / max(len(body), 1)
        
        if question_density > 0.01:  # 每100字符1个问号
            score += min(question_density * 10, 0.2)
        if exclamation_density > 0.01:
            score += min(exclamation_density * 10, 0.3)
        
        # 4. 邮件长度（短邮件可能更紧急）
        if len(body.strip()) < 50:
            score += 0.1
        
        # 5. 邮件主题长度（短主题可能更紧急）
        if len(subject.strip()) < 10:
            score += 0.05
        
        # 限制分数范围
        score = max(0.0, min(1.0, score))
        
        # 确定紧急级别
        if score >= 0.7:
            level = "high"
        elif score >= 0.4:
            level = "medium"
        else:
            level = "low"
        
        # 生成原因
        reason_parts = []
        if keywords_found:
            reason_parts.append(f"检测到关键词: {', '.join(keywords_found)}")
        if time_sensitive:
            reason_parts.append(time_reason)
        if question_density > 0.01:
            reason_parts.append(f"问号密度较高 ({question_density:.2f})")
        if exclamation_density > 0.01:
            reason_parts.append(f"感叹号密度较高 ({exclamation_density:.2f})")
        
        reason = "；".join(reason_parts) if reason_parts else "未检测到明显紧急特征"
        
        return {
            "score": round(score, 2),
            "level": level,
            "keywords_found": keywords_found,
            "time_sensitive": time_sensitive,
            "reason": reason
        }
    
    def _extract_body(self, email_data: Dict[str, Any]) -> str:
        """从邮件数据中提取正文内容"""
        body_data = email_data.get("body", {})
        if isinstance(body_data, dict):
            return body_data.get("content", "")
        else:
            return str(body_data)


class SenderImportanceAssessor:
    """发件人重要性评估器"""
    
    def __init__(self, db_path: str = "data/email_history.db"):
        """
        初始化发件人重要性评估器
        
        Args:
            db_path: 数据库文件路径
        """
        self.db_path = db_path
    
    def assess(self, sender_email: str, sender_name: str = "") -> Dict[str, Any]:
        """
        评估发件人重要性
        
        Args:
            sender_email: 发件人邮箱
            sender_name: 发件人姓名（可选）
            
        Returns:
            {
                "score": 0.8,
                "level": "high",
                "category": "friend",
                "interaction_count": 15,
                "last_interaction": "2023-12-01 10:30:00",
                "reason": "历史交互频繁，属于朋友类别"
            }
        """
        try:
            # 从数据库获取发件人历史
            history = self._get_sender_history(sender_email)
            
            if not history:
                # 新发件人，使用默认重要性
                return self._assess_new_sender(sender_email, sender_name)
            
            # 基于历史数据计算重要性
            score = self._calculate_importance_score(history)
            
            # 确定重要性级别
            if score >= 0.8:
                level = "high"
                category = "important"
            elif score >= 0.6:
                level = "medium"
                category = "normal"
            else:
                level = "low"
                category = "casual"
            
            return {
                "score": round(score, 2),
                "level": level,
                "category": category,
                "interaction_count": history.get("count", 1),
                "last_interaction": history.get("last_interaction"),
                "reason": f"历史交互{history.get('count', 1)}次，最后交互于{history.get('last_interaction', '未知')}"
            }
            
        except Exception as e:
            logger.error(f"发件人重要性评估失败: {e}")
            return self._get_default_assessment()
    
    def _get_sender_history(self, sender_email: str) -> Optional[Dict[str, Any]]:
        """从数据库获取发件人历史"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 查询发件人历史 - 使用reply_queue表而不是email_history表
            cursor.execute('''
                SELECT COUNT(*) as count, MAX(received_time) as last_interaction
                FROM reply_queue
                WHERE sender_email = ?
            ''', (sender_email,))
            
            row = cursor.fetchone()
            conn.close()
            
            if row and row[0] > 0:
                return {
                    "count": row[0],
                    "last_interaction": row[1]
                }
            
            return None
            
        except Exception as e:
            logger.warning(f"查询发件人历史失败: {e}")
            return None
    
    
    class HistoricalPatternAssessor:
        """历史模式分析器"""
        
        def __init__(self, db_path: str = "data/email_history.db"):
            """
            初始化历史模式分析器
            
            Args:
                db_path: 数据库文件路径
            """
            self.db_path = db_path
        
        def assess(self, sender_email: str) -> Dict[str, Any]:
            """
            分析历史回复模式
            
            Args:
                sender_email: 发件人邮箱
                
            Returns:
                {
                    "score": 0.75,
                    "avg_reply_time_hours": 24.5,
                    "reply_frequency": "daily",
                    "pattern_type": "consistent",
                    "reason": "历史平均回复时间24.5小时，回复频率较高"
                }
            """
            try:
                # 获取历史交互数据
                history = self._get_reply_history(sender_email)
                
                if not history or len(history) < 3:
                    # 数据不足，使用默认模式
                    return self._get_default_assessment()
                
                # 分析回复时间模式
                avg_reply_time = self._calculate_avg_reply_time(history)
                reply_frequency = self._analyze_reply_frequency(history)
                pattern_type = self._determine_pattern_type(history)
                
                # 计算分数：回复时间越短，分数越高
                if avg_reply_time <= 6:
                    score = 0.9
                elif avg_reply_time <= 24:
                    score = 0.7
                elif avg_reply_time <= 48:
                    score = 0.5
                elif avg_reply_time <= 72:
                    score = 0.3
                else:
                    score = 0.1
                
                return {
                    "score": round(score, 2),
                    "avg_reply_time_hours": round(avg_reply_time, 1),
                    "reply_frequency": reply_frequency,
                    "pattern_type": pattern_type,
                    "reason": f"历史平均回复时间{avg_reply_time:.1f}小时，{reply_frequency}频率，{pattern_type}模式"
                }
                
            except Exception as e:
                logger.error(f"历史模式分析失败: {e}")
                return self._get_default_assessment()
        
        def _get_reply_history(self, sender_email: str) -> List[Dict[str, Any]]:
            """获取回复历史"""
            try:
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # 使用reply_queue表而不是email_history表
                cursor.execute('''
                    SELECT received_time, actual_reply_time
                    FROM reply_queue
                    WHERE sender_email = ? AND actual_reply_time IS NOT NULL
                    ORDER BY received_time DESC
                    LIMIT 50
                ''', (sender_email,))
                
                rows = cursor.fetchall()
                conn.close()
                
                history = []
                for row in rows:
                    received_time, reply_time = row
                    if received_time and reply_time:
                        try:
                            received = datetime.fromisoformat(received_time.replace('Z', '+00:00'))
                            replied = datetime.fromisoformat(reply_time.replace('Z', '+00:00'))
                            reply_delta = (replied - received).total_seconds() / 3600  # 转换为小时
                            history.append({
                                "received_time": received,
                                "reply_time": replied,
                                "reply_hours": reply_delta
                            })
                        except Exception:
                            continue
                
                return history
                
            except Exception as e:
                logger.warning(f"获取回复历史失败: {e}")
                return []
        
        def _calculate_avg_reply_time(self, history: List[Dict[str, Any]]) -> float:
            """计算平均回复时间"""
            if not history:
                return 48.0  # 默认48小时
            
            total_hours = sum(item["reply_hours"] for item in history)
            return total_hours / len(history)
        
        def _analyze_reply_frequency(self, history: List[Dict[str, Any]]) -> str:
            """分析回复频率"""
            if len(history) < 3:
                return "unknown"
            
            # 按时间排序
            sorted_history = sorted(history, key=lambda x: x["received_time"])
            
            # 计算时间间隔
            time_diffs = []
            for i in range(1, len(sorted_history)):
                diff = (sorted_history[i]["received_time"] - sorted_history[i-1]["received_time"]).total_seconds() / 3600
                time_diffs.append(diff)
            
            if not time_diffs:
                return "unknown"
            
            avg_diff = sum(time_diffs) / len(time_diffs)
            
            if avg_diff <= 24:
                return "daily"
            elif avg_diff <= 168:  # 一周
                return "weekly"
            elif avg_diff <= 720:  # 一个月
                return "monthly"
            else:
                return "occasional"
        
        def _determine_pattern_type(self, history: List[Dict[str, Any]]) -> str:
            """确定模式类型"""
            if len(history) < 3:
                return "unknown"
            
            # 计算回复时间的标准差
            reply_times = [item["reply_hours"] for item in history]
            avg_time = sum(reply_times) / len(reply_times)
            
            variance = sum((time - avg_time) ** 2 for time in reply_times) / len(reply_times)
            std_dev = variance ** 0.5
            
            # 标准差越小，模式越一致
            if std_dev <= 6:
                return "consistent"
            elif std_dev <= 24:
                return "moderate"
            else:
                return "variable"
        
        def _get_default_assessment(self) -> Dict[str, Any]:
            """获取默认评估结果"""
            return {
                "score": 0.5,
                "avg_reply_time_hours": 48.0,
                "reply_frequency": "unknown",
                "pattern_type": "unknown",
                "reason": "历史数据不足，使用默认模式"
            }
    
    
    class ContentComplexityAssessor:
        """内容复杂度评估器"""
        
        def assess(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
            """
            评估邮件内容复杂度
            
            Args:
                email_data: 邮件数据
                
            Returns:
                {
                    "score": 0.3,
                    "complexity_level": "low",
                    "word_count": 150,
                    "paragraph_count": 3,
                    "has_questions": True,
                    "has_attachments": False,
                    "reason": "邮件长度适中，包含问题，复杂度较低"
                }
            """
            body = self._extract_body(email_data)
            
            # 1. 字数统计
            word_count = len(body.split())
            
            # 2. 段落数
            paragraphs = [p.strip() for p in body.split('\n') if p.strip()]
            paragraph_count = len(paragraphs)
            
            # 3. 是否包含问题
            has_questions = '?' in body
            
            # 4. 是否包含附件
            has_attachments = email_data.get("has_attachments", False)
            
            # 5. 是否包含特殊格式（列表、表格等）
            has_lists = any(marker in body for marker in ['•', '- ', '* ', '1.', '2.', '3.'])
            has_tables = '|' in body or 'table' in body.lower()
            
            # 计算复杂度分数
            score = 0.0
            
            # 字数因素
            if word_count > 500:
                score += 0.4
            elif word_count > 200:
                score += 0.2
            elif word_count > 50:
                score += 0.1
            
            # 段落因素
            if paragraph_count > 5:
                score += 0.2
            elif paragraph_count > 3:
                score += 0.1
            
            # 问题因素
            if has_questions:
                score += 0.1
            
            # 附件因素
            if has_attachments:
                score += 0.2
            
            # 格式因素
            if has_lists:
                score += 0.1
            if has_tables:
                score += 0.2
            
            # 限制分数范围
            score = max(0.0, min(1.0, score))
            
            # 确定复杂度级别
            if score >= 0.7:
                complexity_level = "high"
            elif score >= 0.4:
                complexity_level = "medium"
            else:
                complexity_level = "low"
            
            # 生成原因
            reason_parts = []
            if word_count > 200:
                reason_parts.append(f"邮件较长({word_count}字)")
            if paragraph_count > 3:
                reason_parts.append(f"段落较多({paragraph_count}段)")
            if has_questions:
                reason_parts.append("包含问题")
            if has_attachments:
                reason_parts.append("包含附件")
            if has_lists or has_tables:
                reason_parts.append("包含特殊格式")
            
            reason = "；".join(reason_parts) if reason_parts else "邮件内容简单"
            
            return {
                "score": round(score, 2),
                "complexity_level": complexity_level,
                "word_count": word_count,
                "paragraph_count": paragraph_count,
                "has_questions": has_questions,
                "has_attachments": has_attachments,
                "reason": reason
            }
        
        def _extract_body(self, email_data: Dict[str, Any]) -> str:
            """从邮件数据中提取正文内容"""
            body_data = email_data.get("body", {})
            if isinstance(body_data, dict):
                return body_data.get("content", "")
            else:
                return str(body_data)
    
    
    class MultiFactorDecisionModel:
        """多因素决策模型主类"""
        
        def __init__(self, db_path: str = "data/email_history.db", persona_engine=None):
            """
            初始化多因素决策模型
            
            Args:
                db_path: 数据库文件路径
                persona_engine: 人设引擎实例
            """
            self.urgency_assessor = UrgencyAssessor()
            self.sender_assessor = SenderImportanceAssessor(db_path)
            self.persona_assessor = PersonaScheduleAssessor(persona_engine)
            self.historical_assessor = HistoricalPatternAssessor(db_path)
            self.content_assessor = ContentComplexityAssessor()
            
            # 决策因素权重
            self.weights = {
                "urgency": 0.35,      # 紧急程度
                "sender": 0.25,       # 发件人重要性
                "persona": 0.20,      # 人设时间表
                "historical": 0.15,   # 历史模式
                "content": 0.05       # 内容复杂度
            }
        
        def make_decision(self, email_data: Dict[str, Any]) -> DecisionFactors:
            """
            基于多因素做出决策
            
            Args:
                email_data: 邮件数据
                
            Returns:
                DecisionFactors: 决策因素对象
            """
            logger.info("开始多因素决策分析")
            
            # 提取必要信息
            sender_email = email_data.get("sender_email", "")
            sender_name = email_data.get("sender_name", "")
            
            # 1. 评估紧急程度
            urgency_result = self.urgency_assessor.assess(email_data)
            
            # 2. 评估发件人重要性
            sender_result = self.sender_assessor.assess(sender_email, sender_name)
            
            # 3. 评估人设时间表
            persona_result = self.persona_assessor.assess()
            
            # 4. 评估历史模式
            historical_result = self.historical_assessor.assess(sender_email)
            
            # 5. 评估内容复杂度
            content_result = self.content_assessor.assess(email_data)
            
            # 计算加权总分
            total_score = (
                urgency_result["score"] * self.weights["urgency"] +
                sender_result["score"] * self.weights["sender"] +
                persona_result["score"] * self.weights["persona"] +
                historical_result["score"] * self.weights["historical"] +
                content_result["score"] * self.weights["content"]
            )
            
            # 生成决策原因
            reasons = [
                f"紧急程度: {urgency_result['reason']}",
                f"发件人重要性: {sender_result['reason']}",
                f"人设时间表: {persona_result['reason']}",
                f"历史模式: {historical_result['reason']}",
                f"内容复杂度: {content_result['reason']}"
            ]
            combined_reason = " | ".join(reasons)
            
            # 创建决策因素对象
            decision_factors = DecisionFactors(
                urgency_score=urgency_result["score"],
                sender_importance=sender_result["score"],
                persona_schedule=persona_result["score"],
                historical_pattern=historical_result["score"],
                content_complexity=content_result["score"],
                time_sensitive=urgency_result["time_sensitive"],
                keywords_found=urgency_result["keywords_found"],
                reason=combined_reason
            )
            
            logger.info(f"多因素决策完成，总分: {total_score:.2f}")
            return decision_factors
        
        def suggest_reply_time(self, email_data: Dict[str, Any]) -> Dict[str, Any]:
            """
            建议回复时间
            
            Args:
                email_data: 邮件数据
                
            Returns:
                {
                    "suggested_time": "2023-12-01 14:30:00",
                    "priority": "high",
                    "delay_hours": 6,
                    "reason": "邮件紧急，建议尽快回复"
                }
            """
            decision = self.make_decision(email_data)
            
            # 基于决策因素计算延迟时间（小时）
            base_delay = 48  # 默认48小时
            
            # 调整延迟时间
            # 紧急程度越高，延迟越短
            urgency_factor = 1.0 - decision.urgency_score  # 0-1，分数越高延迟越短
            # 发件人越重要，延迟越短
            sender_factor = 1.0 - decision.sender_importance
            # 人设可用性越高，延迟越短
            persona_factor = 1.0 - decision.persona_schedule
            
            # 计算加权延迟
            weighted_delay = base_delay * (
                urgency_factor * 0.4 +
                sender_factor * 0.3 +
                persona_factor * 0.3
            )
            
            # 确保延迟在合理范围内（1-168小时）
            delay_hours = max(1, min(168, weighted_delay))
            
            # 计算建议回复时间
            suggested_time = datetime.now() + timedelta(hours=delay_hours)
            
            # 确定优先级
            if decision.urgency_score >= 0.7 or decision.time_sensitive:
                priority = "high"
            elif decision.urgency_score >= 0.4:
                priority = "medium"
            else:
                priority = "low"
            
            # 如果是时间敏感邮件，进一步缩短延迟
            if decision.time_sensitive:
                delay_hours = min(delay_hours, 6)
                suggested_time = datetime.now() + timedelta(hours=delay_hours)
            
            return {
                "suggested_time": suggested_time.strftime("%Y-%m-%d %H:%M:%S"),
                "priority": priority,
                "delay_hours": round(delay_hours, 1),
                "reason": decision.reason
            }
    
    def _calculate_importance_score(self, history: Dict[str, Any]) -> float:
        """基于历史数据计算重要性分数"""
        count = history.get("count", 1)
        last_interaction = history.get("last_interaction")
        
        # 基础分数：基于交互次数
        base_score = min(count / 20.0, 1.0) * 0.6
        
        # 时间衰减：最近交互加分
        if last_interaction:
            try:
                last_time = datetime.fromisoformat(last_interaction.replace('Z', '+00:00'))
                days_since = (datetime.now() - last_time).days
                time_factor = max(0, 1.0 - (days_since / 90.0))  # 90天内有效
                base_score += time_factor * 0.4
            except:
                pass
        
        return min(base_score, 1.0)
    
    def _assess_new_sender(self, sender_email: str, sender_name: str) -> Dict[str, Any]:
        """评估新发件人"""
        # 基于邮箱域名和名称进行简单分类
        domain = sender_email.split('@')[-1] if '@' in sender_email else ""
        
        # 常见工作邮箱域名
        work_domains = ["company.com", "work.com", "enterprise.com", "corp.com"]
        # 常见个人邮箱域名
        personal_domains = ["gmail.com", "qq.com", "163.com", "126.com", "hotmail.com", "outlook.com"]
        
        if any(work_domain in domain for work_domain in work_domains):
            score = 0.7
            category = "work"
            reason = "工作邮箱域名"
        elif any(personal_domain in domain for personal_domain in personal_domains):
            score = 0.5
            category = "personal"
            reason = "个人邮箱域名"
        else:
            score = 0.4
            category = "unknown"
            reason = "未知邮箱域名"
        
        # 检查发件人姓名是否包含职称
        if sender_name:
            title_keywords = ["经理", "总监", "主管", "主任", "博士", "教授", "老师"]
            if any(keyword in sender_name for keyword in title_keywords):
                score = min(score + 0.2, 1.0)
                reason += "，检测到职称"
        
        return {
            "score": round(score, 2),
            "level": "medium" if score >= 0.6 else "low",
            "category": category,
            "interaction_count": 0,
            "last_interaction": None,
            "reason": f"新发件人，{reason}"
        }
    
    def _get_default_assessment(self) -> Dict[str, Any]:
        """获取默认评估结果"""
        return {
            "score": 0.5,
            "level": "medium",
            "category": "unknown",
            "interaction_count": 0,
            "last_interaction": None,
            "reason": "评估失败，使用默认值"
        }


class PersonaScheduleAssessor:
    """人设时间表评估器"""
    
    def __init__(self, persona_engine=None):
        """
        初始化人设时间表评估器
        
        Args:
            persona_engine: 人设引擎实例（可选）
        """
        self.persona_engine = persona_engine
    
    def assess(self, current_time: Optional[datetime] = None) -> Dict[str, Any]:
        """
        评估人设时间表
        
        Args:
            current_time: 当前时间，默认为现在
            
        Returns:
            {
                "score": 0.9,
                "availability": "high",
                "schedule_type": "working_hours",
                "next_busy_period": "2023-12-01 18:00:00",
                "reason": "当前为工作时间，人设可用性高"
            }
        """
        if current_time is None:
            current_time = datetime.now()
        
        # 获取人设信息
        persona_info = self._get_persona_info()
        
        # 评估当前时间段的可用性
        availability = self._evaluate_availability(current_time, persona_info)
        
        # 确定下一个忙碌时间段
        next_busy = self._get_next_busy_period(current_time, persona_info)
        
        return {
            "score": availability["score"],
            "availability": availability["level"],
            "schedule_type": availability["type"],
            "next_busy_period": next_busy,
            "reason": availability["reason"]
        }
    
    def _get_persona_info(self) -> Dict[str, Any]:
        """获取人设信息"""
        if self.persona_engine:
            try:
                return self.persona_engine.get_persona_summary()
            except:
                pass
        
        # 默认人设信息
        return {
            "name": "助手",
            "schedule": {
                "working_hours": {
                    "start": "09:00",
                    "end": "18:00",
                    "days": [0, 1, 2, 3, 4]  # 周一至周五
                },
                "busy_periods": [],
                "preferred_reply_times": ["10:00-12:00", "14:00-16:00"]
            }
        }
    
    def _evaluate_availability(self, current_time: datetime, persona_info: Dict[str, Any]) -> Dict[str, Any]:
        """评估当前时间段的可用性"""
        hour = current_time.hour
        minute = current_time.minute
        weekday = current_time.weekday()  # 0=周一, 6=周日
        
        # 获取工作时间配置
        schedule = persona_info.get("schedule", {})
        working_hours = schedule.get("working_hours", {})
        
        # 检查是否为工作时间
        if self._is_working_hours(hour, minute, weekday, working_hours):
            # 检查是否为优选回复时间
            if self._is_preferred_time(hour, minute, schedule.get("preferred_reply_times", [])):
                return {
                    "score": 0.9,
                    "level": "high",
                    "type": "preferred_time",
                    "reason": "当前为优选回复时间"
                }
            else:
                return {
                    "score": 0.7,
                    "level": "medium",
                    "type": "working_hours",
                    "reason": "当前为工作时间"
                }
        
        # 检查是否为周末
        if weekday >= 5:  # 5=周六, 6=周日
            return {
                "score": 0.3,
                "level": "low",
                "type": "weekend",
                "reason": "当前为周末"
            }
        
        # 检查是否为夜晚
        if hour < 9 or hour >= 22:
            return {
                "score": 0.2,
                "level": "low",
                "type": "night",
                "reason": "当前为夜晚休息时间"
            }
        
        # 默认情况
        return {
            "score": 0.5,
            "level": "medium",
            "type": "normal",
            "reason": "正常非工作时间"
        }
    
    def _is_working_hours(self, hour: int, minute: int, weekday: int, working_hours: Dict[str, Any]) -> bool:
        """检查是否为工作时间"""
        if not working_hours:
            return False
        
        # 检查星期几
        work_days = working_hours.get("days", [0, 1, 2, 3, 4])
        if weekday not in work_days:
            return False
        
        # 检查时间范围
        start_str = working_hours.get("start", "09:00")
        end_str = working_hours.get("end", "18:00")
        
        try:
            start_hour, start_minute = map(int, start_str.split(':'))
            end_hour, end_minute = map(int, end_str.split(':'))
            
            current_minutes = hour * 60 + minute
            start_minutes = start_hour * 60 + start_minute
            end_minutes = end_hour * 60 + end_minute
            
            return start_minutes <= current_minutes <= end_minutes
        except:
            return False
    
    def _get_next_busy_period(self, current_time: datetime, persona_info: Dict[str, Any]) -> Optional[str]:
        """获取下一个忙碌时间段"""
        schedule = persona_info.get("schedule", {})
        busy_periods = schedule.get("busy_periods", [])
        
        if not busy_periods:
            return None
        
        # 找到下一个忙碌时间段
        for period in busy_periods:
            try:
                start_str = period.get("start")
                end_str = period.get("end")
                if not start_str or not end_str:
                    continue
                
                # 解析时间
                start_time = datetime.strptime(start_str, "%Y-%m-%d %H:%M")
                end_time = datetime.strptime(end_str, "%Y-%m-%d %H:%M")
                
                # 如果忙碌时间段在当前时间之后
                if start_time > current_time:
                    return start_str
            except Exception:
                continue
        
        return None
    
    def _is_preferred_time(self, hour: int, minute: int, preferred_times: List[str]) -> bool:
        """检查是否为优选回复时间"""
        if not preferred_times:
            return False
        
        current_minutes = hour * 60 + minute
        
        for time_range in preferred_times:
            try:
                # 解析时间范围，如 "10:00-12:00"
                if '-' in time_range:
                    start_str, end_str = time_range.split('-')
                    start_hour, start_minute = map(int, start_str.split(':'))
                    end_hour, end_minute = map(int, end_str.split(':'))
                    
                    start_minutes = start_hour * 60 + start_minute
                    end_minutes = end_hour * 60 + end_minute
                    
                    if start_minutes <= current_minutes <= end_minutes:
                        return True
            except Exception:
                continue
        
        return False