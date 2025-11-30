#!/usr/bin/env python3
"""
Configuration module for Ethiopian ID Card Generator
Contains field definitions, required fields, and validation rules
"""

# Required fields for front card
FRONT_REQUIRED_FIELDS = [
    'name_am',
    'name_en',
    'dob_am',
    'dob',
    'sex_am',
    'sex',
    'expiry_ec',
    'expiry_gc',
    'id_number',
    'issue_date_ec',
    'issue_date_gc'
]

# Required fields for back card
BACK_REQUIRED_FIELDS = [
    'phone',
    'nationality',
    'nationality_am',
    'address',
    'address_am',
    'fin',
    'sn'
]

# All required fields combined
ALL_REQUIRED_FIELDS = FRONT_REQUIRED_FIELDS + BACK_REQUIRED_FIELDS

# Field display names for error messages
FIELD_DISPLAY_NAMES = {
    'name_am': 'Name (Amharic)',
    'name_en': 'Name (English)',
    'dob_am': 'Date of Birth (Ethiopian)',
    'dob': 'Date of Birth (Gregorian)',
    'sex_am': 'Sex (Amharic)',
    'sex': 'Sex (English)',
    'expiry_ec': 'Expiry Date (Ethiopian)',
    'expiry_gc': 'Expiry Date (Gregorian)',
    'id_number': 'ID Number',
    'issue_date_ec': 'Issue Date (Ethiopian)',
    'issue_date_gc': 'Issue Date (Gregorian)',
    'phone': 'Phone Number',
    'nationality': 'Nationality (English)',
    'nationality_am': 'Nationality (Amharic)',
    'address': 'Address (English)',
    'address_am': 'Address (Amharic)',
    'fin': 'FIN Number',
    'sn': 'Serial Number'
}

# Default fallback values (only used if extraction fails and strict mode is off)
DEFAULT_VALUES = {
    'nationality': 'Ethiopian',
    'nationality_am': 'ኢትዮጵያዊ',
    'sn': '0000000'
}

# Regex patterns for field extraction
PATTERNS = {
    'phone': [
        r'09\d{8}',
        r'07\d{8}',
        r'\+251\s*9\d{8}',
        r'\+251\s*7\d{8}',
        r'251\s*9\d{8}',
        r'251\s*7\d{8}'
    ],
    'id_number': [
        r'\d{4}\s*\d{4}\s*\d{4}\s*\d{4}',
        r'\d{16}'
    ],
    'date_ddmmyyyy': r'\d{2}/\d{2}/\d{4}',
    'date_yyyymmdd': r'\d{4}/\d{2}/\d{2}',
    'date_with_month': r'\d{4}/[A-Za-z]{3,4}/\d{1,2}',
    'fin': [
        r'FIN[^\d]*(\d{4})[^\d]*(\d{4})[^\d]*(\d{4})[^\d]*(\d{4})',
        r'(\d{4})[^\d]*(\d{4})[^\d]*(\d{4})[^\d]*(\d{4})'
    ],
    'sex_amharic': r'(እ?ሴት|ሴት|ወንድ)',
    'sex_english': r'\b(Female|female|Male|male|F|M)\b',
    'amharic_text': r'[\u1200-\u137F]+',
    'english_name': r'[A-Z][a-z]+\s+[A-Z][a-z]+\s+[A-Z][a-z]+'
}

# Sex mapping
SEX_MAP_EN = {
    'ሴት': 'Female',
    'ወንድ': 'Male',
    'female': 'Female',
    'Female': 'Female',
    'male': 'Male',
    'Male': 'Male',
    'F': 'Female',
    'M': 'Male'
}

SEX_MAP_AM = {
    'Female': 'ሴት',
    'Male': 'ወንድ',
    'F': 'ሴት',
    'M': 'ወንድ'
}

# Month names
MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

# Ethiopian calendar month mapping (approximate)
EC_MONTH_MAP = {1: 5, 2: 6, 3: 7, 4: 8, 5: 9, 6: 10, 7: 11, 8: 12, 9: 1, 10: 2, 11: 3, 12: 4}
