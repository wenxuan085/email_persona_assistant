#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
特殊日期检测器
负责检测人设规则日期和用户记忆中的特殊日期
"""

import logging
import json
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class SpecialDateChecker:
    def __init__(self, persona_engine, memory_manager):
        """
        初始化特殊日期检测器
        
        Args:
            persona_engine: 人设引擎实例
            memory_manager: 记忆管理器实例
        """
        self.persona = persona_engine
        self.memory = memory_manager
        logger.info("特殊日期检测器初始化完成")

    def get_all_special_dates(self) -> List[Dict[str, Any]]:
        """
        获取所有特殊日期（人设规则 + 用户记忆）
        
        Returns:
            特殊日期列表
        """
        all_dates = []
        
        # 1. 从人设配置中获取规则日期
        persona_dates = self._get_persona_special_dates()
        all_dates.extend(persona_dates)
        
        # 2. 从记忆管理器中获取用户重要日期
        user_dates = self._get_user_important_dates()
        all_dates.extend(user_dates)
        
        logger.debug(f"共获取 {len(all_dates)} 个特殊日期")
        return all_dates

    def _get_persona_special_dates(self) -> List[Dict[str, Any]]:
        """从人设配置中获取特殊日期规则"""
        try:
            # 假设人设引擎中有获取特殊日期的方法
            # 暂时直接访问 persona 对象的 special_dates 字段
            persona_data = self.persona.persona if hasattr(self.persona, 'persona') else {}
            special_dates = persona_data.get("special_dates", [])
            
            # 添加类型标记
            for date_item in special_dates:
                date_item["source"] = "persona"
                date_item["id"] = date_item.get("id", f"persona_{hash(str(date_item))}")
            
            return special_dates
        except Exception as e:
            logger.error(f"获取人设特殊日期失败: {e}")
            return []

    def _get_user_important_dates(self) -> List[Dict[str, Any]]:
        """从记忆管理器中获取用户重要日期"""
        try:
            # 这里需要获取所有用户的日期，暂时只处理当前人设关联的用户？
            # 简化实现：返回空列表，实际使用时需要通过记忆管理器查询
            # 后期可以扩展为查询所有白名单用户的日期
            return []
        except Exception as e:
            logger.error(f"获取用户重要日期失败: {e}")
            return []

    def check_date(self, date: datetime = None) -> List[Dict[str, Any]]:
        """
        检查指定日期是否匹配任何特殊日期
        
        Args:
            date: 检查日期，如为None则使用当前日期
            
        Returns:
            匹配的特殊日期列表
        """
        if date is None:
            date = datetime.now()
        
        all_dates = self.get_all_special_dates()
        matched_dates = []
        
        for date_item in all_dates:
            if self._is_date_match(date, date_item):
                matched_dates.append(date_item)
        
        logger.debug(f"日期 {date.strftime('%Y-%m-%d')} 匹配到 {len(matched_dates)} 个特殊日期")
        return matched_dates

    def _is_date_match(self, date: datetime, date_item: Dict[str, Any]) -> bool:
        """
        判断日期是否匹配特殊日期规则
        
        Args:
            date: 待检查日期
            date_item: 特殊日期规则
            
        Returns:
            是否匹配
        """
        try:
            date_rule = date_item.get("date_rule", {})
            rule_type = date_rule.get("rule_type", "fixed_date")
            
            if rule_type == "fixed_date":
                return self._match_fixed_date(date, date_rule)
            elif rule_type == "date_range":
                return self._match_date_range(date, date_rule)
            elif rule_type == "relative_date":
                return self._match_relative_date(date, date_rule)
            elif rule_type == "lunar_date":
                return self._match_lunar_date(date, date_rule)
            else:
                logger.warning(f"未知的规则类型: {rule_type}")
                return False
                
        except Exception as e:
            logger.error(f"日期匹配检查失败: {e}")
            return False

    def _match_fixed_date(self, date: datetime, rule: Dict[str, Any]) -> bool:
        """匹配固定日期"""
        year = rule.get("year")
        month = rule.get("month")
        day = rule.get("day")
        
        if year is not None and year != date.year:
            return False
        if month is not None and month != date.month:
            return False
        if day is not None and day != date.day:
            return False
            
        return True

    def _match_date_range(self, date: datetime, rule: Dict[str, Any]) -> bool:
        """匹配日期范围"""
        start_month = rule.get("start_month")
        start_day = rule.get("start_day")
        end_month = rule.get("end_month")
        end_day = rule.get("end_day")
        
        if start_month is None or start_day is None:
            return False
            
        # 构建当前年份的日期范围
        start_date = datetime(date.year, start_month, start_day)
        
        if end_month is not None and end_day is not None:
            end_date = datetime(date.year, end_month, end_day)
            # 处理跨年情况（如12月到1月）
            if end_date < start_date:
                end_date = end_date.replace(year=date.year + 1)
        else:
            end_date = start_date
        
        return start_date <= date <= end_date

    def _match_relative_date(self, date: datetime, rule: Dict[str, Any]) -> bool:
        """匹配相对日期（如每月第几个星期几）"""
        # 简化实现：暂时返回False
        # 实际需要实现复杂逻辑
        return False

    def _match_lunar_date(self, date: datetime, rule: Dict[str, Any]) -> bool:
        """匹配农历日期"""
        # 需要农历转换库，暂时返回False
        return False

    def check_date_for_user(self, email: str, date: datetime = None) -> List[Dict[str, Any]]:
        """
        检查指定用户在该日期的特殊日期
        
        Args:
            email: 用户邮箱
            date: 检查日期
            
        Returns:
            匹配的特殊日期列表
        """
        if date is None:
            date = datetime.now()
        
        # 获取该用户的所有重要日期
        user_dates = self._get_user_important_dates_by_email(email)
        
        matched_dates = []
        for date_item in user_dates:
            if self._is_date_match(date, date_item):
                matched_dates.append(date_item)
        
        logger.debug(f"用户 {email} 在日期 {date.strftime('%Y-%m-%d')} 匹配到 {len(matched_dates)} 个特殊日期")
        return matched_dates

    def _get_user_important_dates_by_email(self, email: str) -> List[Dict[str, Any]]:
        """获取指定用户的重要日期"""
        try:
            # 从记忆管理器中获取用户偏好
            preferences = self.memory.get_user_preferences(email)
            important_dates = preferences.get("important_dates", [])
            
            # 添加类型标记
            for date_item in important_dates:
                date_item["source"] = "user_memory"
                date_item["email"] = email
            
            return important_dates
        except Exception as e:
            logger.error(f"获取用户重要日期失败: {email}, {e}")
            return []

    def get_upcoming_dates(self, days_ahead: int = 30) -> List[Dict[str, Any]]:
        """
        获取未来一段时间内的所有特殊日期
        
        Args:
            days_ahead: 向前看的天数
            
        Returns:
            特殊日期列表，包含日期和详情
        """
        upcoming = []
        today = datetime.now()
        
        for i in range(days_ahead + 1):
            check_date = today + timedelta(days=i)
            matched = self.check_date(check_date)
            
            for date_item in matched:
                upcoming.append({
                    "date": check_date.strftime("%Y-%m-%d"),
                    "date_item": date_item,
                    "days_until": i
                })
        
        # 按日期排序
        upcoming.sort(key=lambda x: x["days_until"])
        
        logger.debug(f"未来 {days_ahead} 天内有 {len(upcoming)} 个特殊日期")
        return upcoming


if __name__ == "__main__":
    # 测试代码
    print("SpecialDateChecker 模块测试")
    # 需要模拟 persona_engine 和 memory_manager 进行测试