import calendar
import datetime
import re
from dataclasses import dataclass
from typing import Optional

try:
    from zoneinfo import ZoneInfo
except ImportError:
    ZoneInfo = None  # pragma: no cover

MONTHS = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

WEEKDAYS = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}


@dataclass
class ParsedDateTimeResult:
    parsed_date: Optional[str] = None  # YYYY-MM-DD
    parsed_time: Optional[str] = None  # e.g. "10:00 AM", "Morning"
    is_past: bool = False
    needs_clarification: bool = False
    clarification_reason: Optional[str] = None
    raw_date_phrase: Optional[str] = None


def get_local_today(timezone_name: Optional[str] = None) -> datetime.date:
    """Returns today's date in the customer's timezone if provided, else system local timezone."""
    if timezone_name and ZoneInfo is not None:
        try:
            return datetime.datetime.now(ZoneInfo(timezone_name)).date()
        except Exception:
            pass
    return datetime.datetime.now().astimezone().date()


def extract_time_preference(text: str) -> Optional[str]:
    """Extracts deterministic time or time-of-day preference from customer utterance."""
    if not text:
        return None
    t = text.lower()

    # Specific 12-hour time: e.g., 10 AM, 10:30 AM, 2 PM, 2:00pm
    m12 = re.search(r"\b(1[0-2]|0?[1-9])(?::([0-5]\d))?\s*(am|pm)\b", t)
    if m12:
        hour = int(m12.group(1))
        minute = m12.group(2) or "00"
        ampm = m12.group(3).upper()
        return f"{hour}:{minute} {ampm}"

    # 24-hour time: e.g., 14:00, 09:30
    m24 = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", t)
    if m24:
        hour24 = int(m24.group(1))
        minute = m24.group(2)
        ampm = "AM" if hour24 < 12 else "PM"
        hour12 = hour24 % 12 or 12
        return f"{hour12}:{minute} {ampm}"

    # Named time-of-day preferences
    if re.search(r"\bmorning\b", t):
        return "Morning"
    if re.search(r"\bafternoon\b", t):
        return "Afternoon"
    if re.search(r"\bevening\b", t):
        return "Evening"

    return None


def extract_date_and_time(
    text: str,
    reference_date: Optional[datetime.date] = None,
    timezone_name: Optional[str] = None
) -> ParsedDateTimeResult:
    """
    Deterministically extracts and validates dates and times from customer text.
    Supports:
    - ISO YYYY-MM-DD
    - Month Day / Day Month (e.g. "November 30", "November 30th", "Nov 30", "30th of November")
    - "end of this month" / "end of the month"
    - "tomorrow", "today"
    - "next Monday" / weekday names
    - Time ("10 AM", "2 PM", "Morning", "Afternoon", "Evening")
    """
    today = reference_date or get_local_today(timezone_name)
    result = ParsedDateTimeResult()
    if not text:
        return result

    result.parsed_time = extract_time_preference(text)
    t = text.lower().strip()

    candidate_date: Optional[datetime.date] = None
    raw_phrase: Optional[str] = None

    # 1. Explicit ISO date YYYY-MM-DD
    m_iso = re.search(r"\b(20\d{2})-(0?[1-9]|1[0-2])-(0?[1-9]|[12]\d|3[01])\b", t)
    if m_iso:
        raw_phrase = m_iso.group(0)
        try:
            candidate_date = datetime.date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
        except ValueError:
            result.needs_clarification = True
            result.clarification_reason = "invalid_date"
            result.raw_date_phrase = raw_phrase
            return result

    # 2. "End of this month" / "end of the month" / "end of month"
    if candidate_date is None and re.search(r"\bend of (?:this |the )?month\b", t):
        raw_phrase = "end of this month"
        last_day = calendar.monthrange(today.year, today.month)[1]
        candidate_date = datetime.date(today.year, today.month, last_day)

    # 3. "Tomorrow" / "Today"
    if candidate_date is None and re.search(r"\btomorrow\b", t):
        raw_phrase = "tomorrow"
        candidate_date = today + datetime.timedelta(days=1)
    elif candidate_date is None and re.search(r"\btoday\b", t):
        raw_phrase = "today"
        candidate_date = today

    # 4. Month + Day (e.g., "November 30", "November 30th", "Nov 13", optional year)
    month_pattern = "|".join(MONTHS.keys())
    if candidate_date is None:
        m_md = re.search(
            rf"\b({month_pattern})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:\s*,?\s*(20\d{{2}}))?\b",
            t
        )
        if m_md:
            raw_phrase = m_md.group(0)
            month_num = MONTHS[m_md.group(1)]
            day_num = int(m_md.group(2))
            year_num = int(m_md.group(3)) if m_md.group(3) else today.year
            try:
                candidate_date = datetime.date(year_num, month_num, day_num)
            except ValueError:
                result.needs_clarification = True
                result.clarification_reason = "invalid_date"
                result.raw_date_phrase = raw_phrase
                return result

    # 5. Day + Month (e.g., "30 November", "30th of November")
    if candidate_date is None:
        m_dm = re.search(
            rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({month_pattern})(?:\s*,?\s*(20\d{{2}}))?\b",
            t
        )
        if m_dm:
            raw_phrase = m_dm.group(0)
            day_num = int(m_dm.group(1))
            month_num = MONTHS[m_dm.group(2)]
            year_num = int(m_dm.group(3)) if m_dm.group(3) else today.year
            try:
                candidate_date = datetime.date(year_num, month_num, day_num)
            except ValueError:
                result.needs_clarification = True
                result.clarification_reason = "invalid_date"
                result.raw_date_phrase = raw_phrase
                return result

    # 6. Weekday ("next Monday", "on Monday", "this Friday")
    wd_pattern = "|".join(WEEKDAYS.keys())
    if candidate_date is None:
        m_wd = re.search(rf"\b(?:(next|this)\s+)?({wd_pattern})\b", t)
        if m_wd:
            raw_phrase = m_wd.group(0)
            target_wd = WEEKDAYS[m_wd.group(2)]
            days_ahead = (target_wd - today.weekday() + 7) % 7
            if days_ahead == 0 or (m_wd.group(1) == "next" and days_ahead <= 0):
                days_ahead += 7
            elif m_wd.group(1) == "next" and days_ahead == 0:
                days_ahead = 7
            candidate_date = today + datetime.timedelta(days=days_ahead)

    # 7. Ambiguous date phrase without concrete day
    if candidate_date is None and re.search(r"\b(next week|next month|later this week|sometime)\b", t):
        result.needs_clarification = True
        result.clarification_reason = "ambiguous_date"
        return result

    if candidate_date is not None:
        result.parsed_date = candidate_date.isoformat()
        result.raw_date_phrase = raw_phrase
        if candidate_date < today:
            result.is_past = True
            result.needs_clarification = True
            result.clarification_reason = "past_date"

    return result
