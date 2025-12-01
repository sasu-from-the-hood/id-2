#!/usr/bin/env python3
"""
Field Extractor module for Ethiopian ID Card Generator
Contains comprehensive extraction strategies for all required fields
"""

import re
import cv2
import numpy as np
from .config import (
    PATTERNS,
    SEX_MAP_EN,
    SEX_MAP_AM
)
from .date_utils import (
    ethiopian_to_gregorian,
    gregorian_to_ethiopian,
    format_gregorian_date,
    format_ethiopian_date,
    get_current_dates,
    MONTH_NAMES
)


class FieldExtractor:
    """Comprehensive field extraction using multiple strategies"""
    
    def __init__(self):
        self.extraction_log = []
    
    def log(self, message):
        """Log extraction attempts"""
        print(f"  {message}")
        self.extraction_log.append(message)
    
    def extract_phone(self, text, images=None):
        """Extract phone number using multiple patterns"""
        self.log("--- Extracting phone number ---")
        
        # Try all phone patterns in PDF text first
        for pattern in PATTERNS['phone']:
            match = re.search(pattern, text)
            if match:
                phone = match.group().replace('+251', '0').replace('251', '0').replace(' ', '').replace('-', '').replace('_', '')
                # Accept both 09 and 07 prefixes (Ethiopian phone numbers)
                if (phone.startswith('09') or phone.startswith('07')) and len(phone) == 10:
                    self.log(f"✓ Found phone: {phone}")
                    return phone
        
        # Also try finding 10-digit numbers starting with 09 or 07 (without pattern matching)
        all_numbers = re.findall(r'\d+', text)
        for num in all_numbers:
            # Remove any non-digit characters
            clean_num = re.sub(r'\D', '', num)
            if len(clean_num) == 10 and (clean_num.startswith('09') or clean_num.startswith('07')):
                self.log(f"✓ Found phone in text: {clean_num}")
                return clean_num
        
        # Try OCR on all images if not found in PDF
        if images:
            self.log("Attempting OCR extraction for phone number...")
            for idx, img_path in enumerate(images):
                try:
                    import pytesseract
                    img = cv2.imread(img_path)
                    
                    # Try multiple preprocessing methods
                    preprocessing_methods = []
                    
                    # Method 1: Grayscale + Binary threshold
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods.append(('Binary Threshold', thresh))
                    
                    # Method 2: Adaptive threshold
                    adaptive = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
                    preprocessing_methods.append(('Adaptive Threshold', adaptive))
                    
                    # Method 3: Inverted (for white text on dark background)
                    inverted = cv2.bitwise_not(thresh)
                    preprocessing_methods.append(('Inverted', inverted))
                    
                    for method_name, processed_img in preprocessing_methods:
                        # Use digits-only OCR config for better number recognition
                        text_ocr = pytesseract.image_to_string(processed_img, config='--psm 6 digits')
                        
                        # Try pattern matching first
                        for pattern in PATTERNS['phone']:
                            match = re.search(pattern, text_ocr)
                            if match:
                                phone = match.group().replace('+251', '0').replace('251', '0').replace(' ', '').replace('-', '').replace('_', '')
                                # Accept both 09 and 07 prefixes
                                if (phone.startswith('09') or phone.startswith('07')) and len(phone) == 10:
                                    self.log(f"✓ Found phone in image {idx} using {method_name}: {phone}")
                                    return phone
                        
                        # Also try finding any 10-digit number starting with 09 or 07
                        all_nums_ocr = re.findall(r'\d+', text_ocr)
                        for num in all_nums_ocr:
                            clean_num = re.sub(r'\D', '', num)
                            if len(clean_num) == 10 and (clean_num.startswith('09') or clean_num.startswith('07')):
                                self.log(f"✓ Found phone in image {idx} using {method_name}: {clean_num}")
                                return clean_num
                        
                        # Also try with regular OCR (not just digits)
                        text_ocr = pytesseract.image_to_string(processed_img, config='--psm 6')
                        for pattern in PATTERNS['phone']:
                            match = re.search(pattern, text_ocr)
                            if match:
                                phone = match.group().replace('+251', '0').replace('251', '0').replace(' ', '').replace('-', '').replace('_', '')
                                # Accept both 09 and 07 prefixes
                                if (phone.startswith('09') or phone.startswith('07')) and len(phone) == 10:
                                    self.log(f"✓ Found phone in image {idx} using {method_name}: {phone}")
                                    return phone
                        
                except Exception as e:
                    self.log(f"⚠ OCR failed on image {idx}: {e}")
        
        self.log("✗ Phone number not found")
        return ''
    
    def extract_id_number(self, text, images=None):
        """Extract ID number using multiple patterns"""
        self.log("--- Extracting ID number ---")
        
        # Try all ID patterns
        for pattern in PATTERNS['id_number']:
            match = re.search(pattern, text)
            if match:
                id_num = match.group()
                self.log(f"✓ Found ID: {id_num}")
                return id_num
        
        # Try OCR on images
        if images:
            for idx, img_path in enumerate(images):
                try:
                    import pytesseract
                    img = cv2.imread(img_path)
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
                    text_ocr = pytesseract.image_to_string(gray, config='--psm 6')
                    
                    for pattern in PATTERNS['id_number']:
                        match = re.search(pattern, text_ocr)
                        if match:
                            id_num = match.group()
                            self.log(f"✓ Found ID in image {idx}: {id_num}")
                            return id_num
                except Exception as e:
                    self.log(f"⚠ OCR failed on image {idx}: {e}")
        
        self.log("✗ ID number not found")
        return ''
    
    def extract_names(self, text, images=None):
        """Extract both Amharic and English names"""
        self.log("--- Extracting names ---")
        
        name_am = ''
        name_en = ''
        lines = text.split('\n')
        
        # Find English name near FCN/ID number
        fcn_line = -1
        for i, line in enumerate(lines):
            if re.search(PATTERNS['id_number'][0], line):
                fcn_line = i
                break
        
        if fcn_line > 0:
            for i in range(fcn_line + 1, min(fcn_line + 3, len(lines))):
                line_clean = lines[i].strip()
                if re.search(r'[A-Za-z]{3,}', line_clean):
                    line_clean = re.sub(r'\s+([a-z])\s+', r'\1', line_clean)
                    line_clean = re.sub(r'ū', 'ij', line_clean)
                    
                    # Check if name has corrupted characters ()
                    if '' in line_clean or '\ufffd' in line_clean:
                        self.log(f"⚠ Corrupted English name detected in PDF: {line_clean}")
                        name_en = ''  # Force OCR extraction
                    else:
                        name_en = line_clean
                        self.log(f"✓ Found English name: {name_en}")
                    break
        
        # Find Amharic name (search more broadly in PDF text)
        if name_en:
            # First try: look IMMEDIATELY before the English name (within 2 lines)
            for i, line in enumerate(lines):
                print(line)
                if name_en in line:
                    # Look at the 2 lines immediately before the English name
                    for j in range(max(0, i-2), i):
                        amharic_parts = re.findall(PATTERNS['amharic_text'], lines[j])
                        # Require exactly 3 words for a full name
                        if len(amharic_parts) == 3:
                            name_am = ' '.join(amharic_parts)
                            self.log(f"✓ Found Amharic name near English name: {name_am}")
                            break
                    if name_am:
                        break
            
            # Second try: expand search to 5 lines before, but still require 3 words
            if not name_am:
                for i, line in enumerate(lines):
                    if name_en in line:
                        for j in range(max(0, i-5), i):
                            amharic_parts = re.findall(PATTERNS['amharic_text'], lines[j])
                            if len(amharic_parts) == 3:
                                name_am = ' '.join(amharic_parts)
                                self.log(f"✓ Found Amharic name: {name_am}")
                                break
                        if name_am:
                            break
        
        # Third try: search PDF text for Amharic name near the English name
        if not name_am and name_en:
            all_amharic = re.findall(PATTERNS['amharic_text'], text)
            
            # Find the English name position in the text
            en_name_pos = text.find(name_en)
            if en_name_pos != -1:
                # Look for Amharic text within 200 characters before the English name
                search_start = max(0, en_name_pos - 200)
                search_text = text[search_start:en_name_pos]
                
                # Find all Amharic words in this section
                nearby_amharic = re.findall(PATTERNS['amharic_text'], search_text)
                
                # Look for the last 3 consecutive Amharic words before the English name
                # (the name usually appears right before the English name)
                if len(nearby_amharic) >= 3:
                    # Take the last 3 words
                    name_am = ' '.join(nearby_amharic[-3:])
                    self.log(f"✓ Found Amharic name near English name in PDF: {name_am}")
        
        # Try OCR if names not found or corrupted
        if (not name_am or not name_en) and images:
            self.log("Attempting OCR extraction for names...")
            for idx, img_path in enumerate(images):
                # Focus on image 2 (front card) for names
                if idx != 2:
                    continue
                    
                try:
                    import pytesseract
                    img = cv2.imread(img_path)
                    
                    # Try multiple preprocessing methods
                    preprocessing_methods = []
                    
                    # Method 1: Grayscale + Binary threshold
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods.append(('Binary Threshold', thresh))
                    
                    # Method 2: Adaptive threshold
                    adaptive = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
                    preprocessing_methods.append(('Adaptive Threshold', adaptive))
                    
                    # Method 3: Denoised
                    denoised = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)
                    _, thresh_denoised = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods.append(('Denoised', thresh_denoised))
                    
                    for method_name, processed_img in preprocessing_methods:
                        # Use standard OCR config - fast and effective
                        text_ocr = pytesseract.image_to_string(processed_img, lang='eng', config='--psm 6')
                        
                        if not name_en:
                            # Look for person name pattern (3 capitalized words, not common header words)
                            lines_ocr = text_ocr.split('\n')
                            for line in lines_ocr:
                                # Skip lines with common header words
                                if any(word in line for word in ['Ethiopian', 'Digital', 'Card', 'FAYDA', 'COPY', 'Full Name', 'Date', 'Birth', 'Sex', 'Expiry']):
                                    continue
                                # Look for 3-word name pattern
                                match = re.search(r'\b([A-Z][a-z]+)\s+([A-Z][a-z]+)\s+([A-Z][a-z]+)\b', line)
                                if match:
                                    name_en = match.group().strip()
                                    self.log(f"✓ Found English name in image {idx} using {method_name}: {name_en}")
                                    break
                            
                            if name_en:
                                break
                        
                        if not name_am:
                            # Try to extract Amharic text
                            am_parts = re.findall(PATTERNS['amharic_text'], text_ocr)
                            am_parts = [part for part in am_parts if len(part) >= 2]
                            if len(am_parts) >= 3:
                                name_am = ' '.join(am_parts[:3])
                                self.log(f"✓ Found Amharic name in image {idx} using {method_name}: {name_am}")
                        
                        if name_am and name_en:
                            break
                    
                    if name_am and name_en:
                        break
                        
                except Exception as e:
                    self.log(f"⚠ OCR failed on image {idx}: {e}")
        
        
        # Try proximity search again if we now have English name from OCR but no Amharic name
        if not name_am and name_en:
            all_amharic = re.findall(PATTERNS['amharic_text'], text)
            
            # Find the English name position in the text
            # Try exact match first, then try searching for the last name (most likely to be uncorrupted)
            en_name_pos = text.find(name_en)
            
            if en_name_pos == -1:
                # Exact match failed (likely due to corruption), try finding by last name
                name_parts = name_en.split()
                if len(name_parts) >= 2:
                    # Try to find the last name
                    last_name = name_parts[-1]
                    en_name_pos = text.find(last_name)
                    self.log(f"  Searching for Amharic name near '{last_name}' (last name)")
            
            if en_name_pos != -1:
                # Look for Amharic text within 200 characters before the English name
                search_start = max(0, en_name_pos - 200)
                search_text = text[search_start:en_name_pos]
                
                # Find all Amharic words in this section
                nearby_amharic = re.findall(PATTERNS['amharic_text'], search_text)
                
                # Look for the last 3 consecutive Amharic words before the English name
                if len(nearby_amharic) >= 3:
                    # Take the last 3 words
                    name_am = ' '.join(nearby_amharic[-3:])
                    self.log(f"✓ Found Amharic name near English name in PDF (after OCR): {name_am}")
        
        if not name_am:
            self.log("✗ Amharic name not found")
        if not name_en:
            self.log("✗ English name not found")
        
        return name_am, name_en
    
    def extract_dates(self, text, images=None):
        """Extract all date fields (DOB, expiry, issue)"""
        self.log("--- Extracting dates ---")
        
        dates = {
            'dob_am': '',
            'dob': '',
            'expiry_ec': '',
            'expiry_gc': '',
            'issue_date_ec': '',
            'issue_date_gc': ''
        }
        
        # Extract dates from text
        dates_ddmmyyyy = re.findall(PATTERNS['date_ddmmyyyy'], text)
        dates_yyyymmdd = re.findall(PATTERNS['date_yyyymmdd'], text)
        dates_with_month = re.findall(PATTERNS['date_with_month'], text)
        
        self.log(f"Found dd/mm/yyyy dates: {dates_ddmmyyyy}")
        self.log(f"Found yyyy/mm/dd dates: {dates_yyyymmdd}")
        self.log(f"Found dates with month names: {dates_with_month}")
        
        # Assign DOB (first dates found)
        if dates_ddmmyyyy:
            dates['dob_am'] = dates_ddmmyyyy[0]
            self.log(f"✓ DOB (EC): {dates['dob_am']}")
        
        if dates_yyyymmdd:
            parts = dates_yyyymmdd[0].split('/')
            if len(parts) == 3:
                month_name = MONTH_NAMES[int(parts[1]) - 1]
                dates['dob'] = f"{parts[0]}/{month_name}/{parts[2]}"
                self.log(f"✓ DOB (GC): {dates['dob']}")
        
        # Try to find expiry dates (look for future dates or "expiry" keyword)
        for date_str in dates_yyyymmdd:
            year = int(date_str.split('/')[0])
            if year >= 2025:  # Expiry dates are 2025 or later
                dates['expiry_ec'] = date_str
                self.log(f"✓ Expiry (EC): {dates['expiry_ec']}")
                break
        
        for date_str in dates_with_month:
            year = int(date_str.split('/')[0])
            if year >= 2025:
                dates['expiry_gc'] = date_str.replace('O0ct', 'Oct').replace('0ct', 'Oct').replace('2o', '20')
                self.log(f"✓ Expiry (GC): {dates['expiry_gc']}")
                break
        
        # Try OCR if expiry dates still missing - improved extraction
        if (not dates['expiry_ec'] or not dates['expiry_gc']) and images:
            self.log("Attempting OCR extraction for expiry dates...")
            for idx, img_path in enumerate(images):
                try:
                    import pytesseract
                    img = cv2.imread(img_path)
                    
                    # Try multiple preprocessing techniques
                    preprocessing_methods = [
                        ('Original', img),
                        ('Grayscale + Threshold', None),
                        ('Grayscale + Adaptive Threshold', None)
                    ]
                    
                    # Grayscale + Binary threshold
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods[1] = ('Grayscale + Threshold', thresh)
                    
                    # Adaptive threshold
                    adaptive = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
                    preprocessing_methods[2] = ('Grayscale + Adaptive Threshold', adaptive)
                    
                    for method_name, processed_img in preprocessing_methods:
                        if processed_img is None:
                            continue
                            
                        text_ocr = pytesseract.image_to_string(processed_img, config='--psm 6')
                        
                        # Look for expiry pattern with both dates
                        expiry_patterns = [
                            r'(?:Expiry|expiry|EXPIRY|Date of Expiry)[^\d]*(\d{4}/\d{2}/\d{2})\s*[|\s]*(\d{4}/[A-Za-z0O]{3,4}/\d{1,2})',
                            r'(\d{4}/\d{2}/\d{2})\s*[|\s]*(\d{4}/[A-Za-z0O]{3,4}/\d{1,2})',
                            r'(\d{4}/\d{2}/\d{2}).*?(\d{4}/[A-Za-z]{3}/\d{2})'
                        ]
                        
                        for pattern in expiry_patterns:
                            expiry_match = re.search(pattern, text_ocr, re.IGNORECASE)
                            if expiry_match:
                                date1 = expiry_match.group(1)
                                date2 = expiry_match.group(2)
                                
                                # Check if these are likely expiry dates (future dates from 2025+)
                                try:
                                    year1 = int(date1.split('/')[0])
                                    if year1 >= 2025:  # Expiry dates should be 2025 or later
                                        if not dates['expiry_ec']:
                                            dates['expiry_ec'] = date1
                                            self.log(f"✓ Found Expiry (EC) in image {idx} using {method_name}: {dates['expiry_ec']}")
                                        if not dates['expiry_gc']:
                                            dates['expiry_gc'] = date2
                                            self.log(f"✓ Found Expiry (GC) in image {idx} using {method_name}: {dates['expiry_gc']}")
                                        break
                                except (ValueError, IndexError):
                                    continue
                        
                        if dates['expiry_ec'] and dates['expiry_gc']:
                            break
                    
                    if dates['expiry_ec'] and dates['expiry_ec']:
                        break
                except Exception as e:
                    self.log(f"Error extracting expiry dates from image {idx}: {e}")
        
        if not dates['expiry_ec']:
            self.log("✗ Expiry Date (EC) not found")
        if not dates['expiry_gc']:
            self.log("✗ Expiry Date (GC) not found")
        
        # NOW extract issue dates AFTER expiry dates are set
        # Try to extract issue dates from images first (especially image 2)
        issue_date_ec = ''
        issue_date_gc = ''
        
        if images and len(images) >= 3:
            self.log("--- Attempting to extract issue dates from images ---")
            try:
                import pytesseract
                # Try image 2 specifically for issue dates
                img = cv2.imread(images[2])
                
                # Try multiple preprocessing and rotation methods
                preprocessing_methods = []
                
                # Original image
                gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                preprocessing_methods.append(('Original', thresh))
                
                # Rotate 90 degrees clockwise (for vertical text on right side)
                rotated_90 = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
                gray_90 = cv2.cvtColor(rotated_90, cv2.COLOR_BGR2GRAY)
                _, thresh_90 = cv2.threshold(gray_90, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                preprocessing_methods.append(('Rotated 90° CW', thresh_90))
                
                # Rotate 90 degrees counter-clockwise
                rotated_270 = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
                gray_270 = cv2.cvtColor(rotated_270, cv2.COLOR_BGR2GRAY)
                _, thresh_270 = cv2.threshold(gray_270, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                preprocessing_methods.append(('Rotated 90° CCW', thresh_270))
                
                for method_name, processed_img in preprocessing_methods:
                    text_ocr = pytesseract.image_to_string(processed_img, config='--psm 6')
                    
                    # Look for issue date patterns
                    issue_patterns = [
                        r'(?:Issue|issue|ISSUE|Date Issued|Date issued|ከሰጥነት ቀን)[^\d]*(\d{4}/\d{2}/\d{2})\s*[|\s]*(\d{4}/[A-Za-z]{3}/\d{2})',
                        r'(\d{4}/\d{2}/\d{2})\s*[|\s]*(\d{4}/[A-Za-z]{3}/\d{2})',
                        # Pattern for dates that might be on separate lines
                        r'(\d{4}/\d{2}/\d{2}).*?(\d{4}/[A-Za-z]{3}/\d{2})'
                    ]

                    print(text_ocr)
                    
                    for pattern in issue_patterns:
                        issue_match = re.search(pattern, text_ocr, re.IGNORECASE | re.DOTALL)
                        if issue_match:
                            date1 = issue_match.group(1)
                            date2 = issue_match.group(2)
                            
                            # VALIDATE: Issue date should NOT be same as DOB or Expiry
                            is_valid = True
                            
                            # Check if it's the same as DOB
                            if dates.get('dob_am') and date1 == dates['dob_am']:
                                is_valid = False
                                self.log(f"  ⚠ Skipping {date1} - matches DOB (EC)")
                            if dates.get('dob') and date2 == dates['dob']:
                                is_valid = False
                                self.log(f"  ⚠ Skipping {date2} - matches DOB (GC)")
                            
                            # Check if it's the same as Expiry
                            if dates.get('expiry_ec') and date1 == dates['expiry_ec']:
                                is_valid = False
                                self.log(f"  ⚠ Skipping {date1} - matches Expiry (EC)")
                            if dates.get('expiry_gc') and date2 == dates['expiry_gc']:
                                is_valid = False
                                self.log(f"  ⚠ Skipping {date2} - matches Expiry (GC)")
                            
                            # Verify these are not future dates (should be past or current dates)
                            if is_valid:
                                try:
                                    year1 = int(date1.split('/')[0])
                                    if year1 <= 2025:  # Issue dates should be current or past
                                        issue_date_ec = date1
                                        issue_date_gc = date2
                                        self.log(f"✓ Found Issue Date (EC) in image 2 using {method_name}: {issue_date_ec}")
                                        self.log(f"✓ Found Issue Date (GC) in image 2 using {method_name}: {issue_date_gc}")
                                        break
                                except (ValueError, IndexError):
                                    continue
                    
                    # If found, stop trying other methods
                    if issue_date_ec and issue_date_gc:
                        break
                        
            except Exception as e:
                self.log(f"⚠ Could not extract issue dates from images: {e}")
        
        # If issue dates not found, use today's date as fallback
        if not issue_date_ec or not issue_date_gc:
            self.log("--- Using today's date for issue dates (not found in images) ---")
            current_dates = get_current_dates()
            issue_date_ec = current_dates['ethiopian']
            issue_date_gc = current_dates['gregorian']
            self.log(f"✓ Issue Date (EC): {issue_date_ec}")
            self.log(f"✓ Issue Date (GC): {issue_date_gc}")
        
        dates['issue_date_ec'] = issue_date_ec
        dates['issue_date_gc'] = issue_date_gc

        
        # Try OCR if dates missing - improved extraction
        if (not dates['expiry_ec'] or not dates['expiry_gc']) and images:
            self.log("Attempting OCR extraction for expiry dates...")
            for idx, img_path in enumerate(images):
                try:
                    import pytesseract
                    img = cv2.imread(img_path)
                    
                    # Try multiple preprocessing techniques
                    preprocessing_methods = [
                        ('Original', img),
                        ('Grayscale + Threshold', None),
                        ('Grayscale + Adaptive Threshold', None)
                    ]
                    
                    # Grayscale + Binary threshold
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods[1] = ('Grayscale + Threshold', thresh)
                    
                    # Adaptive threshold
                    adaptive = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)
                    preprocessing_methods[2] = ('Grayscale + Adaptive Threshold', adaptive)
                    
                    for method_name, processed_img in preprocessing_methods:
                        if processed_img is None:
                            continue
                            
                        text_ocr = pytesseract.image_to_string(processed_img, config='--psm 6')
                        
                        # Look for expiry pattern with both dates
                        expiry_patterns = [
                            r'(?:Expiry|expiry|EXPIRY|Date of Expiry)[^\d]*(\d{4}/\d{2}/\d{2})\s*[|\s]*(\d{4}/[A-Za-z0O]{3,4}/\d{1,2})',
                            r'(\d{4}/\d{2}/\d{2})\s*[|\s]*(\d{4}/[A-Za-z0O]{3,4}/\d{1,2})',
                            r'(\d{4}/\d{2}/\d{2}).*?(\d{4}/[A-Za-z]{3}/\d{2})'
                        ]
                        
                        for pattern in expiry_patterns:
                            expiry_match = re.search(pattern, text_ocr, re.IGNORECASE)
                            if expiry_match:
                                date1 = expiry_match.group(1)
                                date2 = expiry_match.group(2)
                                
                                # Check if these are likely expiry dates (future dates from 2025+)
                                try:
                                    year1 = int(date1.split('/')[0])
                                    if year1 >= 2025:  # Expiry dates should be 2025 or later
                                        if not dates['expiry_ec']:
                                            dates['expiry_ec'] = date1
                                            self.log(f"✓ Found Expiry (EC) in image {idx} using {method_name}: {dates['expiry_ec']}")
                                        if not dates['expiry_gc']:
                                            dates['expiry_gc'] = date2
                                            self.log(f"✓ Found Expiry (GC) in image {idx} using {method_name}: {dates['expiry_gc']}")
                                        break
                                except (ValueError, IndexError):
                                    continue
                        
                        if dates['expiry_ec'] and dates['expiry_gc']:
                            break
                    
                    if dates['expiry_ec'] and dates['expiry_gc']:
                        break
                except Exception as e:
                    self.log(f"Error extracting expiry dates from image {idx}: {e}")
        
        
        if not dates['expiry_ec']:
            self.log("✗ Expiry Date (EC) not found")
        if not dates['expiry_gc']:
            self.log("✗ Expiry Date (GC) not found")
        
        return dates
    
    def extract_sex(self, text, images=None):
        """Extract sex in both languages"""
        self.log("--- Extracting sex ---")
        
        sex_am = ''
        sex_en = ''
        
        # Try Amharic first
        am_match = re.search(PATTERNS['sex_amharic'], text)
        if am_match:
            tok = am_match.group().strip()
            sex_am = tok
            sex_en = SEX_MAP_EN.get(tok, 'Unknown')
            self.log(f"✓ Found Amharic: {sex_am} -> {sex_en}")
        else:
            # Try English
            en_match = re.search(PATTERNS['sex_english'], text)
            if en_match:
                tok = en_match.group().strip()
                sex_en = SEX_MAP_EN.get(tok, tok)
                sex_am = SEX_MAP_AM.get(sex_en, '')
                self.log(f"✓ Found English: {tok} -> {sex_en} ({sex_am})")
        
        # Try OCR if not found
        if (not sex_am or not sex_en) and images:
            for idx, img_path in enumerate(images):
                try:
                    import pytesseract
                    img = cv2.imread(img_path)
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    text_ocr = pytesseract.image_to_string(gray, lang='eng+amh', config='--psm 6')
                    
                    if not sex_am:
                        am_match = re.search(PATTERNS['sex_amharic'], text_ocr)
                        if am_match:
                            tok = am_match.group().strip()
                            sex_am = tok
                            sex_en = SEX_MAP_EN.get(tok, sex_en or 'Unknown')
                            self.log(f"✓ Found sex in image {idx}: {sex_am} -> {sex_en}")
                            break
                except Exception as e:
                    self.log(f"⚠ OCR failed on image {idx}: {e}")
        
        if not sex_am:
            self.log("✗ Sex (Amharic) not found")
        if not sex_en:
            self.log("✗ Sex (English) not found")
        
        return sex_am, sex_en
    
    def extract_address(self, text, images=None):
        """Extract address in both languages"""
        self.log("--- Extracting address ---")
        
        addr_am = []
        addr_en = []
        lines = text.split('\n')
        
        # Look for address components in lines 50-56
        address_pairs = []
        i = 50
        while i < min(57, len(lines)):
            line = lines[i].strip()
            am_parts = re.findall(PATTERNS['amharic_text'], line)
            
            if not am_parts or len(line) < 2 or '/' in line or re.search(r'\d{4}', line):
                i += 1
                continue
            
            if i + 1 < len(lines):
                next_line = lines[i + 1].strip()
                if re.search(r'^[A-Z][a-z]+', next_line) and not re.search(r'\d', next_line):
                    address_pairs.append((line, next_line))
                    self.log(f"✓ Found address pair - AM: {line}, EN: {next_line}")
                    i += 2
                    continue
            i += 1
        
        for am_text, en_text in address_pairs:
            # Remove everything after dash
            if '-' in en_text:
                en_text = en_text.split('-')[0].strip()
            if '-' in am_text:
                am_text = am_text.split('-')[0].strip()
            addr_am.append(am_text)
            addr_en.append(en_text)
        
        address_am = '\n'.join(addr_am) if addr_am else ''
        address_en = '\n'.join(addr_en) if addr_en else ''
        
        if not address_am:
            self.log("✗ Address (Amharic) not found")
        if not address_en:
            self.log("✗ Address (English) not found")
        
        return address_am, address_en
    
    def extract_fin(self, text, images=None, phone='', id_number=''):
        """Extract FIN number - 12 digits, avoid phone/ID contamination"""
        self.log("--- Extracting FIN number ---")
        
        # Clean phone and ID for comparison
        clean_phone = ''.join(filter(str.isdigit, phone)) if phone else ''
        clean_id = ''.join(filter(str.isdigit, id_number)) if id_number else ''
        
        def is_valid_fin(num):
            """Check if a number is a valid FIN (not phone/ID/date)"""
            if not num or len(num) != 12:
                return False
            if clean_phone and num == clean_phone:
                return False
            if clean_id and num in clean_id:
                return False
            # Skip if it looks like a date (starts with 19xx, 20xx)
            if num.startswith(('19', '20')):
                return False
            return True
        
        # Find all 12-digit numbers in text, skip dates
        all_12_digit = re.findall(r'\d{12}', text)
        for num in all_12_digit:
            if is_valid_fin(num):
                self.log(f"✓ Found FIN in PDF text: {num}")
                return num
        
        # Try OCR on images - use only reliable extraction methods
        if images:
            for idx, img_path in enumerate(images):
                try:
                    import pytesseract
                    img = cv2.imread(img_path)
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    
                    # Try digits-only OCR for best FIN extraction
                    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 1))
                    processed = cv2.dilate(thresh, kernel, iterations=1)
                    text_ocr = pytesseract.image_to_string(processed, config='--psm 6 digits')
                    ocr_numbers = re.findall(r'\d+', text_ocr)
                    
                    # Strategy 1: Exact 12-digit match - most reliable
                    for num in ocr_numbers:
                        if is_valid_fin(num):
                            self.log(f"✓ Found FIN: {num}")
                            return num
                    
                    # Strategy 2: Three consecutive 4-digit numbers - also very reliable
                    four_digit_nums = [n for n in ocr_numbers if len(n) == 4]
                    if len(four_digit_nums) >= 3:
                        for i in range(len(four_digit_nums) - 2):
                            combined = four_digit_nums[i] + four_digit_nums[i+1] + four_digit_nums[i+2]
                            if is_valid_fin(combined):
                                self.log(f"✓ Found FIN (4+4+4): {combined}")
                                return combined
                
                except Exception as e:
                    self.log(f"⚠ OCR failed on image {idx}: {e}")
        
        self.log("✗ FIN number not found")
        return ''
    
    def extract_nationality(self, text):
        """Extract nationality in both languages"""
        self.log("--- Extracting nationality ---")
        
        nationality_am = ''
        nationality_en = 'Ethiopian'
        
        lines = text.split('\n')
        for line in lines:
            if 'ኢትዮጵያዊ' in line:
                nationality_am = 'ኢትዮጵያዊ'
                self.log(f"✓ Found Amharic nationality: {nationality_am}")
                break
        
        if not nationality_am:
            self.log("⚠ Using default nationality (Amharic): ኢትዮጵያዊ")
            nationality_am = 'ኢትዮጵያዊ'
        
        self.log(f"✓ Nationality: {nationality_en} / {nationality_am}")
        return nationality_am, nationality_en
    
    def generate_sn_from_fin(self, fin):
        """Generate SN from FIN (last 7 digits)"""
        if fin:
            if len(fin) >= 7:
                sn = fin[-7:]
                self.log(f"✓ Generated SN from FIN: {sn}")
                return sn
            else:
                sn = fin.zfill(7)
                self.log(f"✓ Generated SN (padded): {sn}")
                return sn
        
        self.log("⚠ Using default SN: 0000000")
        return '0000000'