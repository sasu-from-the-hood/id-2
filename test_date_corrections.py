#!/usr/bin/env python3
"""
Test script for OCR date error corrections
"""

import sys
sys.path.insert(0, '/home/biruk-amanuel/Desktop/Ethiopian-ID-Card-Generator')

from utils.field_extractor import FieldExtractor

def test_date_corrections():
    """Test the fix_date_ocr_errors function"""
    extractor = FieldExtractor()
    
    test_cases = [
        # (input, expected_output)
        ("2083/Now/29", "2033/Nov/29"),
        ("2084/Now/15", "2034/Nov/15"),
        ("2085/0ct/20", "2035/Oct/20"),
        ("2086/O0ct/10", "2036/Oct/10"),
        ("2033/Nov/25", "2033/Nov/25"),  # Already correct
        ("2025/Jen/01", "2025/Jan/01"),
        ("2026/Feh/14", "2026/Feb/14"),
        ("2027/Mer/20", "2027/Mar/20"),
        ("2028/Mey/05", "2028/May/05"),
        ("2029/Juu/30", "2029/Jun/30"),
        ("2030/Ju1/04", "2030/Jul/04"),
        ("2031/Aup/15", "2031/Aug/15"),
        ("2032/Sop/22", "2032/Sep/22"),
        ("2087/Det/31", "2037/Dec/31"),
    ]
    
    print("Testing OCR Date Error Corrections")
    print("=" * 50)
    
    all_passed = True
    for input_date, expected in test_cases:
        result = extractor.fix_date_ocr_errors(input_date)
        passed = result == expected
        all_passed = all_passed and passed
        
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"{status}: '{input_date}' → '{result}' (expected: '{expected}')")
    
    print("=" * 50)
    if all_passed:
        print("✓ All tests passed!")
        return 0
    else:
        print("✗ Some tests failed!")
        return 1

if __name__ == "__main__":
    exit(test_date_corrections())
