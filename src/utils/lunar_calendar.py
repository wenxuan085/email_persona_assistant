#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
农历计算工具
支持公历转农历、节日计算、节气计算等
"""

import logging
import json
import os
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta

# 简化版农历计算，实际项目中可以使用第三方库如lunardate
try:
    import lunardate
    HAS_LUNARDATE = True
except ImportError:
    HAS_LUNARDATE = False
    logging.warning("lunardate库未安装，将使用简化农历计算")

logger = logging.getLogger(__name__)


class LunarCalendar:
    def __init__(self, festivals_config_path: str = None):
        """
        初始化农历日历
        
        Args:
            festivals_config_path: 节日配置文件路径
        """
        self.festivals_config = self._load_festivals_config(festivals_config_path)
        
        # 二十四节气数据（简化）
        self.solar_terms = [
            "立春", "雨水", "惊蛰", "春分", "清明", "谷雨",
            "立夏", "小满", "芒种", "夏至", "小暑", "大暑",
            "立秋", "处暑", "白露", "秋分", "寒露", "霜降",
            "立冬", "小雪", "大雪", "冬至", "小寒", "大寒"
        ]

    def _load_festivals_config(self, config_path: Optional[str]) -> Dict[str, Any]:
        """加载节日配置"""
        if config_path and os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, FileNotFoundError) as e:
                logger.warning(f"节日配置文件加载失败: {e}")
        
        # 默认配置
        return {
            "lunar_festivals": [],
            "solar_festivals": [],
            "solar_terms_enabled": False
        }

    def solar_to_lunar(self, solar_date: datetime) -> Tuple[int, int, int]:
        """
        公历转农历
        
        Args:
            solar_date: 公历日期
            
        Returns:
            (农历年, 农历月, 农历日)
        """
        # 尝试使用 zhdate（更准确的中国农历库）
        try:
            import zhdate
            lunar_date = zhdate.ZhDate.from_datetime(solar_date)
            return lunar_date.lunar_year, lunar_date.lunar_month, lunar_date.lunar_day
        except ImportError:
            pass
        
        # 回退到 lunardate
        if HAS_LUNARDATE:
            try:
                lunar = lunardate.LunarDate.fromSolarDate(
                    solar_date.year, solar_date.month, solar_date.day
                )
                return lunar.year, lunar.month, lunar.day
            except Exception as e:
                logger.error(f"农历转换失败: {e}")
        
        # 简化实现（仅用于演示）
        logger.warning("使用简化农历转换，结果可能不准确")
        return solar_date.year, solar_date.month, solar_date.day

    def lunar_to_solar(self, lunar_year: int, lunar_month: int, lunar_day: int) -> datetime:
        """
        农历转公历
        
        Args:
            lunar_year: 农历年
            lunar_month: 农历月
            lunar_day: 农历日
            
        Returns:
             公历日期
        """
        # 尝试使用 zhdate
        try:
            import zhdate
            lunar_date = zhdate.ZhDate(lunar_year, lunar_month, lunar_day)
            solar_date = lunar_date.to_datetime()
            return datetime(solar_date.year, solar_date.month, solar_date.day)
        except ImportError:
            pass
        
        # 回退到 lunardate
        if HAS_LUNARDATE:
            try:
                lunar = lunardate.LunarDate(lunar_year, lunar_month, lunar_day)
                solar = lunar.toSolarDate()
                return datetime(solar.year, solar.month, solar.day)
            except Exception as e:
                logger.error(f"公历转换失败: {e}")
        
        # 简化实现
        logger.warning("使用简化公历转换，结果可能不准确")
        return datetime(lunar_year, lunar_month, lunar_day)

    def is_lunar_festival_today(self, date: datetime = None) -> List[Dict[str, Any]]:
        """
        检查今天是否为农历节日
        
        Args:
            date: 检查日期，如为None则使用当前日期
            
        Returns:
            节日列表
        """
        if date is None:
            date = datetime.now()
        
        lunar_year, lunar_month, lunar_day = self.solar_to_lunar(date)
        
        festivals_today = []
        for festival in self.festivals_config.get("lunar_festivals", []):
            if (festival.get("lunar_month") == lunar_month and 
                festival.get("lunar_day") == lunar_day):
                festivals_today.append(festival)
        
        return festivals_today

    def is_solar_festival_today(self, date: datetime = None) -> List[Dict[str, Any]]:
        """
        检查今天是否为公历节日
        
        Args:
            date: 检查日期
            
        Returns:
            节日列表
        """
        if date is None:
            date = datetime.now()
        
        festivals_today = []
        for festival in self.festivals_config.get("solar_festivals", []):
            if (festival.get("month") == date.month and 
                festival.get("day") == date.day):
                festivals_today.append(festival)
        
        return festivals_today

    def get_today_festivals(self, date: datetime = None) -> Dict[str, List[Dict[str, Any]]]:
        """
        获取今天的所有节日
        
        Args:
            date: 检查日期
            
        Returns:
            包含农历节日和公历节日的字典
        """
        if date is None:
            date = datetime.now()
        
        return {
            "lunar_festivals": self.is_lunar_festival_today(date),
            "solar_festivals": self.is_solar_festival_today(date),
            "solar_term": self.get_solar_term(date)
        }

    def get_solar_term(self, date: datetime = None) -> Optional[str]:
        """
        获取节气
        
        Args:
            date: 检查日期
            
        Returns:
            节气名称，如无则为None
        """
        if not self.festivals_config.get("solar_terms_enabled", False):
            return None
        
        # 简化实现，实际需要精确计算
        # 这里返回一个示例
        month = date.month if date else datetime.now().month
        if 1 <= month <= 12:
            return self.solar_terms[(month-1)*2]  # 每月两个节气
        
        return None

    def get_upcoming_festivals(self, days_ahead: int = 30) -> List[Dict[str, Any]]:
        """
        获取未来几天内的节日
        
        Args:
            days_ahead: 向前看的天数
            
        Returns:
            节日列表，包含日期和节日信息
        """
        upcoming = []
        today = datetime.now()
        
        for i in range(days_ahead + 1):
            check_date = today + timedelta(days=i)
            festivals = self.get_today_festivals(check_date)
            
            lunar_fests = festivals.get("lunar_festivals", [])
            solar_fests = festivals.get("solar_festivals", [])
            solar_term = festivals.get("solar_term")
            
            for fest in lunar_fests:
                upcoming.append({
                    "date": check_date.strftime("%Y-%m-%d"),
                    "name": fest.get("name"),
                    "type": "lunar_festival",
                    "priority": fest.get("priority", "medium")
                })
            
            for fest in solar_fests:
                upcoming.append({
                    "date": check_date.strftime("%Y-%m-%d"),
                    "name": fest.get("name"),
                    "type": "solar_festival",
                    "priority": fest.get("priority", "medium")
                })
            
            if solar_term:
                upcoming.append({
                    "date": check_date.strftime("%Y-%m-%d"),
                    "name": solar_term,
                    "type": "solar_term",
                    "priority": "low"
                })
        
        return upcoming

    def get_festival_greeting(self, festival_name: str) -> str:
        """
        获取节日问候语
        
        Args:
            festival_name: 节日名称
            
        Returns:
            问候语模板
        """
        # 检查农历节日
        for festival in self.festivals_config.get("lunar_festivals", []):
            if festival.get("name") == festival_name:
                return festival.get("greeting_template", f"{festival_name}快乐！")
        
        # 检查公历节日
        for festival in self.festivals_config.get("solar_festivals", []):
            if festival.get("name") == festival_name:
                return festival.get("greeting_template", f"{festival_name}快乐！")
        
        # 默认问候语
        return f"{festival_name}快乐！"

    def calculate_next_festival(self) -> Optional[Dict[str, Any]]:
        """
        计算下一个即将到来的节日
        
        Returns:
            节日信息，如无节日则返回None
        """
        upcoming = self.get_upcoming_festivals(365)  # 一年内
        
        if not upcoming:
            return None
        
        # 按优先级排序（高>中>低）
        priority_order = {"high": 0, "medium": 1, "low": 2}
        upcoming.sort(key=lambda x: (priority_order.get(x.get("priority", "low"), 2), 
                                    x.get("date")))
        
        return upcoming[0] if upcoming else None


if __name__ == "__main__":
    # 测试代码
    lc = LunarCalendar()
    print(f"今天节日: {lc.get_today_festivals()}")
    print(f"未来30天节日: {len(lc.get_upcoming_festivals(30))}个")