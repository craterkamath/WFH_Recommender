"""
Data models for WFH planning system
"""
from dataclasses import dataclass
from datetime import date
from typing import List

@dataclass
class Holiday:
    """Represents a company holiday"""
    date: date
    name: str

@dataclass
class AttendanceDay:
    """Represents a single day's attendance status"""
    date: date
    is_office: bool  # True if attended office, False if WFH/leave/etc
    is_holiday: bool = False
    reason: str = ""  # e.g., "WFH", "Leave", "Holiday"

@dataclass
class Week:
    """Represents a week (Mon-Sun)"""
    start_date: date
    days: List[AttendanceDay]

    def office_days(self) -> int:
        """Count office days excluding holidays"""
        return sum(1 for day in self.days
                   if day.is_office and not day.is_holiday)

    def explicit_office_days(self) -> int:
        """Count only explicitly marked office days (not 'Unmarked' assumed days)"""
        return sum(1 for day in self.days
                   if day.is_office and not day.is_holiday and day.reason != 'Unmarked')

    def has_unmarked_days(self) -> bool:
        """Check if this week has any unmarked days"""
        return any(day.reason == 'Unmarked' for day in self.days)

    def working_days(self) -> int:
        """Count total working days (excluding holidays)"""
        return sum(1 for day in self.days
                   if not day.is_holiday)

@dataclass
class WFHPolicy:
    """Office WFH policy rules"""
    min_days_per_week: int = 4
    rolling_window_weeks: int = 12
    best_weeks_to_count: int = 8

    @property
    def worst_weeks_to_drop(self) -> int:
        return self.rolling_window_weeks - self.best_weeks_to_count

@dataclass
class AttendancePlan:
    """A WFH plan with associated attendance"""
    weeks: List[Week]
    holidays: List[Holiday]
    policy: WFHPolicy

    def get_rolling_window(self, end_week_index: int) -> List[Week]:
        """Get 12 weeks rolling window ending at specified week"""
        start = max(0, end_week_index - 11)
        return self.weeks[start:end_week_index + 1]

    def calculate_best_8_weeks_average(self, end_week_index: int) -> float:
        """Calculate average office days for best 8 weeks out of 12"""
        window = self.get_rolling_window(end_week_index)

        if len(window) < 12:
            return 0.0

        # Get office days for each week
        week_attendance = [week.office_days() for week in window]

        # Sort and take best 8 weeks
        sorted_attendance = sorted(week_attendance, reverse=True)
        best_8 = sorted_attendance[:8]

        # Calculate average
        return sum(best_8) / len(best_8) if best_8 else 0.0

    def calculate_best_8_weeks_details(self, end_week_index: int) -> dict:
        """Get detailed breakdown of best 8 weeks calculation"""
        window = self.get_rolling_window(end_week_index)

        if len(window) < 12:
            return {'valid': False, 'reason': 'Not enough weeks'}

        # Get office days with week info
        week_data = []
        for i, week in enumerate(window):
            week_data.append({
                'week_index': end_week_index - 11 + i,
                'week_start': week.start_date.isoformat(),
                'office_days': week.office_days()
            })

        # Sort by office days and identify best 8
        sorted_weeks = sorted(week_data, key=lambda x: x['office_days'], reverse=True)
        best_8 = sorted_weeks[:8]
        worst_4 = sorted_weeks[8:]

        total_office_days = sum(w['office_days'] for w in best_8)
        average = total_office_days / 8

        return {
            'valid': True,
            'best_8_weeks': best_8,
            'worst_4_weeks': worst_4,
            'total_office_days': total_office_days,
            'average': round(average, 2)
        }

    def is_policy_compliant(self) -> bool:
        """Check if plan meets policy requirements"""
        if len(self.weeks) < 12:
            return True  # Can't validate with less than 12 weeks

        # Check last rolling window
        avg = self.calculate_best_8_weeks_average(len(self.weeks) - 1)
        return avg >= self.policy.min_days_per_week
