"""
Core logic for WFH planning and validation
"""
from datetime import date, timedelta
from typing import List, Tuple
from models import AttendanceDay, Week, AttendancePlan, Holiday, WFHPolicy

class WFHPlanner:
    """Main planning engine for WFH recommendations"""

    def __init__(self, policy: WFHPolicy = None):
        self.policy = policy or WFHPolicy()

    def create_attendance_plan(self,
                              attendance_data: List[AttendanceDay],
                              holidays: List[Holiday]) -> AttendancePlan:
        """
        Create an attendance plan from raw attendance data.
        Organizes days into weeks (Monday-Sunday).
        """
        # Sort attendance data by date
        attendance_data = sorted(attendance_data, key=lambda x: x.date)

        # Mark holidays in attendance data
        holiday_dates = {h.date for h in holidays}
        for day in attendance_data:
            if day.date in holiday_dates:
                day.is_holiday = True

        # Group into weeks
        weeks = self._organize_into_weeks(attendance_data)

        return AttendancePlan(
            weeks=weeks,
            holidays=holidays,
            policy=self.policy
        )

    def _organize_into_weeks(self, days: List[AttendanceDay]) -> List[Week]:
        """Organize days into weeks (Monday-Sunday)"""
        if not days:
            return []

        weeks = []
        current_week = []
        current_week_start = None

        for day in days:
            # Find Monday of this week
            week_start = day.date - timedelta(days=day.date.weekday())

            if current_week_start is None:
                current_week_start = week_start

            # If we've moved to a new week, save the old one
            if week_start != current_week_start:
                if current_week:
                    weeks.append(Week(start_date=current_week_start, days=current_week))
                current_week = []
                current_week_start = week_start

            current_week.append(day)

        # Don't forget the last week
        if current_week:
            weeks.append(Week(start_date=current_week_start, days=current_week))

        return weeks

    def suggest_wfh_days(self, plan: AttendancePlan,
                        num_days: int) -> List[date]:
        """
        Suggest which future days can be taken as WFH while maintaining compliance.

        Algorithm:
        1. Consider all marked days as-is (office, WFH, holiday)
        2. Unmarked days are candidates for WFH suggestion
        3. Before suggesting day X, assume ALL unmarked days from today to X-1 are office days
        4. Check if suggesting day X would maintain compliance (best 8 of 12 >= min_days)
        5. Only suggest days that keep us compliant
        """
        from datetime import date as dt_date
        today = dt_date.today()

        # Find Monday of current week
        current_week_monday = today - timedelta(days=today.weekday())

        # Get holiday dates
        holiday_dates = {h.date for h in plan.holidays}

        # Build complete picture of all weeks from the plan
        # For each week, calculate: explicitly marked office days + explicitly marked WFH days
        week_data = {}  # week_monday -> {'marked_office': int, 'marked_wfh': int, 'unmarked': [dates]}

        for week in plan.weeks:
            week_monday = week.start_date
            week_data[week_monday] = {
                'marked_office': 0,
                'marked_wfh': 0,
                'unmarked_dates': [],
                'is_historical': week_monday < current_week_monday
            }

            for day in week.days:
                if day.is_holiday or day.date in holiday_dates:
                    continue  # Holidays don't count

                if day.date < today:
                    # Past day - use actual data
                    if day.is_office:
                        week_data[week_monday]['marked_office'] += 1
                    # Past unmarked days (reason='WFH') are not counted as office
                else:
                    # Future day
                    if day.reason == 'Unmarked':
                        week_data[week_monday]['unmarked_dates'].append(day.date)
                    elif day.is_office:
                        week_data[week_monday]['marked_office'] += 1
                    else:
                        week_data[week_monday]['marked_wfh'] += 1

        # Collect all candidate dates (unmarked future weekdays), sorted by date
        candidates = []
        for week_monday, data in week_data.items():
            for d in data['unmarked_dates']:
                if d.weekday() < 5:  # Weekday only
                    candidates.append({'date': d, 'week_monday': week_monday})

        candidates = sorted(candidates, key=lambda x: x['date'])

        if not candidates:
            return []

        # Now simulate suggestions one by one
        suggested = []
        suggested_by_week = {}  # week_monday -> count of suggested WFH days

        for candidate in candidates:
            if len(suggested) >= num_days:
                break

            candidate_date = candidate['date']
            candidate_week_monday = candidate['week_monday']

            # For this simulation:
            # - All unmarked days BEFORE candidate_date are treated as office
            # - candidate_date is treated as WFH
            # - All previously suggested days are WFH

            # Build week office counts for this simulation
            simulated_week_counts = {}

            for week_monday, data in week_data.items():
                # Start with marked office days
                office_count = data['marked_office']

                # Add unmarked days that would be office (before candidate_date and not suggested)
                for unmarked_date in data['unmarked_dates']:
                    if unmarked_date < candidate_date:
                        # This unmarked day is before candidate, treat as office
                        # Unless it was already suggested as WFH
                        if unmarked_date not in suggested:
                            office_count += 1
                    elif unmarked_date == candidate_date:
                        # This is the candidate - we're testing it as WFH, don't add
                        pass
                    else:
                        # Unmarked day after candidate - treat as office (conservative)
                        office_count += 1

                simulated_week_counts[week_monday] = office_count

            # Check compliance for all rolling windows that include candidate's week
            would_break_compliance = False

            for window_end_offset in range(12):
                window_end_monday = candidate_week_monday + timedelta(weeks=window_end_offset)
                window_start = window_end_monday - timedelta(weeks=11)

                # Collect office days for each week in the window
                window_counts = []
                for week_offset in range(12):
                    week_monday = window_start + timedelta(weeks=week_offset)

                    if week_monday in simulated_week_counts:
                        window_counts.append(simulated_week_counts[week_monday])
                    else:
                        # Week not in our data - assume 5 office days
                        window_counts.append(5)

                if len(window_counts) < 12:
                    continue

                # Calculate best 8 of 12 average
                sorted_counts = sorted(window_counts, reverse=True)
                best_8 = sorted_counts[:8]
                avg = sum(best_8) / 8

                if avg < plan.policy.min_days_per_week:
                    would_break_compliance = True
                    break

            if not would_break_compliance:
                # Safe to take WFH on this day
                suggested.append(candidate_date)

        return sorted(suggested)

    def validate_wfh_plan(self, plan: AttendancePlan) -> Tuple[bool, str, dict]:
        """
        Validate if current plan is compliant.
        Returns (is_compliant, message, details)

        Only considers COMPLETED weeks (weeks where Sunday has passed).
        """
        from datetime import date as dt_date
        today = dt_date.today()

        # Find Monday of current week
        current_week_monday = today - timedelta(days=today.weekday())

        # Find all completed weeks (weeks that ended before current week started)
        completed_weeks = []
        for i, week in enumerate(plan.weeks):
            # A week is complete if its Monday is before the current week's Monday
            if week.start_date < current_week_monday:
                completed_weeks.append((i, week))

        if len(completed_weeks) < 12:
            return True, f"Not enough historical data (have {len(completed_weeks)} completed weeks, need 12)", {}

        # Use the last completed week as the end point
        last_completed_week_index = completed_weeks[-1][0]

        details = plan.calculate_best_8_weeks_details(last_completed_week_index)

        if not details.get('valid', False):
            return True, "Not enough historical data (need 12 completed weeks)", {}

        avg = details['average']

        if avg >= plan.policy.min_days_per_week:
            message = f"Policy compliant! Average: {avg:.2f} days/week"
            return True, message, details
        else:
            deficit = plan.policy.min_days_per_week - avg
            needed_days = int(deficit * plan.policy.best_weeks_to_count)
            message = (f"Not compliant. Average: {avg:.2f} days/week. "
                      f"Need ~{needed_days} more office days in next 8 weeks.")
            return False, message, details

    def get_compliance_forecast(self, plan: AttendancePlan) -> dict:
        """
        Get compliance status for rolling windows starting from current week.
        Shows current week plus at least 4 future weeks.
        """
        from datetime import date as dt_date
        today = dt_date.today()

        # Find Monday of current week
        current_week_monday = today - timedelta(days=today.weekday())

        forecast = []
        future_weeks_shown = 0
        min_future_weeks_to_show = 4

        for i in range(11, len(plan.weeks)):  # Start from week 12 (need 12 weeks for rolling window)
            week = plan.weeks[i]
            week_start = week.start_date

            # Only include current week and future weeks
            if week_start < current_week_monday:
                # Past week - skip it from forecast
                continue

            # Track if this is a future week (after current week)
            is_future_week = week_start > current_week_monday

            # For future weeks beyond minimum display, skip if they have no real data
            if is_future_week:
                future_weeks_shown += 1
                if future_weeks_shown > min_future_weeks_to_show:
                    if week.has_unmarked_days() and week.explicit_office_days() == 0:
                        # No real data for this week and we've shown enough, skip it
                        continue

            # Calculate average using explicit office days for future weeks
            # For past weeks in the window, use regular office_days()
            window = plan.get_rolling_window(i)
            if len(window) < 12:
                continue

            # Get office days - use explicit for future/current weeks with unmarked days
            week_attendance = []
            for w in window:
                if w.start_date >= current_week_monday and w.has_unmarked_days():
                    # Current/future week with unmarked days - use explicit count
                    week_attendance.append(w.explicit_office_days())
                else:
                    # Past week or fully marked week - use regular count
                    week_attendance.append(w.office_days())

            # Sort and take best 8 weeks
            sorted_attendance = sorted(week_attendance, reverse=True)
            best_8 = sorted_attendance[:8]
            avg = sum(best_8) / len(best_8) if best_8 else 0.0

            compliant = avg >= plan.policy.min_days_per_week

            forecast.append({
                'week_index': i,
                'week_start': week_start.isoformat(),
                'average_days': round(avg, 2),
                'compliant': compliant
            })

        return forecast
