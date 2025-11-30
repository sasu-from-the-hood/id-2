#!/usr/bin/env python3
"""
Date utilities for Ethiopian ID Card Generator
Handles Ethiopian and Gregorian calendar conversions
"""

from datetime import datetime, timedelta

# Month names for Gregorian calendar
MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

# Ethiopian calendar constants
ETHIOPIAN_EPOCH = 1723856  # Julian day number for Ethiopian epoch (Aug 29, 8 CE Gregorian)


def gregorian_to_jdn(year, month, day):
    """Convert Gregorian date to Julian Day Number"""
    a = (14 - month) // 12
    y = year + 4800 - a
    m = month + 12 * a - 3
    jdn = day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    return jdn


def jdn_to_ethiopian(jdn):
    """Convert Julian Day Number to Ethiopian calendar"""
    r = (jdn - ETHIOPIAN_EPOCH) % 1461
    n = (r % 365) + 365 * (r // 1460)
    
    year = 4 * ((jdn - ETHIOPIAN_EPOCH) // 1461) + (r // 365) - (r // 1460)
    month = (n // 30) + 1
    day = (n % 30) + 1
    
    return int(year), int(month), int(day)


def ethiopian_to_jdn(year, month, day):
    """Convert Ethiopian calendar to Julian Day Number"""
    jdn = (ETHIOPIAN_EPOCH - 1) + 365 * (year - 1) + (year // 4) + 30 * (month - 1) + day
    return jdn


def jdn_to_gregorian(jdn):
    """Convert Julian Day Number to Gregorian date"""
    a = jdn + 32044
    b = (4 * a + 3) // 146097
    c = a - (146097 * b) // 4
    d = (4 * c + 3) // 1461
    e = c - (1461 * d) // 4
    m = (5 * e + 2) // 153
    
    day = e - (153 * m + 2) // 5 + 1
    month = m + 3 - 12 * (m // 10)
    year = 100 * b + d - 4800 + m // 10
    
    return int(year), int(month), int(day)


def ethiopian_to_gregorian(ec_year, ec_month, ec_day):
    """
    Convert Ethiopian calendar date to Gregorian calendar date
    
    Args:
        ec_year: Ethiopian year
        ec_month: Ethiopian month (1-13)
        ec_day: Ethiopian day
    
    Returns:
        tuple: (gregorian_year, gregorian_month, gregorian_day)
    """
    jdn = ethiopian_to_jdn(ec_year, ec_month, ec_day)
    return jdn_to_gregorian(jdn)


def gregorian_to_ethiopian(g_year, g_month, g_day):
    """
    Convert Gregorian calendar date to Ethiopian calendar date
    
    Args:
        g_year: Gregorian year
        g_month: Gregorian month (1-12)
        g_day: Gregorian day
    
    Returns:
        tuple: (ethiopian_year, ethiopian_month, ethiopian_day)
    """
    jdn = gregorian_to_jdn(g_year, g_month, g_day)
    return jdn_to_ethiopian(jdn)


def format_gregorian_date(year, month, day, use_month_name=True):
    """
    Format Gregorian date
    
    Args:
        year: Year
        month: Month (1-12)
        day: Day
        use_month_name: If True, use month name (e.g., 'Jan'), else use number
    
    Returns:
        str: Formatted date (e.g., '2024/Jan/15' or '2024/01/15')
    """
    if use_month_name:
        month_name = MONTH_NAMES[month - 1]
        return f"{year}/{month_name}/{day:02d}"
    else:
        return f"{year:04d}/{month:02d}/{day:02d}"


def format_ethiopian_date(year, month, day):
    """
    Format Ethiopian date
    
    Args:
        year: Ethiopian year
        month: Ethiopian month
        day: Ethiopian day
    
    Returns:
        str: Formatted date (e.g., '2017/05/07')
    """
    return f"{year:04d}/{month:02d}/{day:02d}"


def get_current_dates():
    """
    Get current date in both Ethiopian and Gregorian calendars
    
    Returns:
        dict: Dictionary with formatted dates
    """
    current_date = datetime.now()
    
    # Gregorian date
    g_year = current_date.year
    g_month = current_date.month
    g_day = current_date.day
    
    # Convert to Ethiopian
    ec_year, ec_month, ec_day = gregorian_to_ethiopian(g_year, g_month, g_day)
    
    return {
        'gregorian': format_gregorian_date(g_year, g_month, g_day, use_month_name=True),
        'gregorian_numeric': format_gregorian_date(g_year, g_month, g_day, use_month_name=False),
        'ethiopian': format_ethiopian_date(ec_year, ec_month, ec_day),
        'g_year': g_year,
        'g_month': g_month,
        'g_day': g_day,
        'ec_year': ec_year,
        'ec_month': ec_month,
        'ec_day': ec_day
    }
