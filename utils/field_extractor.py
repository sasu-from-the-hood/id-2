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
    
    def fix_date_ocr_errors(self, date_str):
        """Fix common OCR errors in dates"""
        if not date_str:
            return date_str
        
        # Fix month name OCR errors - order matters! Longer patterns first
        month_fixes = [
            ('O0ct', 'Oct'),  # Must come before '0ct'
            ('0ct', 'Oct'),
            ('Oet', 'Oct'),
            ('Now', 'Nov'),
            ('now', 'Nov'),
            ('NOw', 'Nov'),
            ('N0w', 'Nov'),
            ('Det', 'Dec'),
            ('Dee', 'Dec'),
            ('Oec', 'Dec'),
            ('Jen', 'Jan'),
            ('Jau', 'Jan'),
            ('Feh', 'Feb'),
            ('Mer', 'Mar'),
            ('Nar', 'Mar'),
            ('Mey', 'May'),
            ('Juu', 'Jun'),
            ('Ju1', 'Jul'),
            ('Jui', 'Jul'),
            ('Aug', 'Aug'),
            ('Aup', 'Aug'),
            ('Sop', 'Sep'),
            ('Scp', 'Sep'),
            ('Sap', 'Sep'),
        ]
        
        for wrong, correct in month_fixes:
            date_str = date_str.replace(wrong, correct)
        
        # Fix year OCR errors - specifically 2083/208X → 2033/203X
        # Match patterns like 2083, 2084, 2085, etc. and convert to 203X
        date_str = re.sub(r'\b208([0-9])\b', r'203\1', date_str)
        
        # Also fix 20B3 → 2033 (B can be misread as 8)
        date_str = re.sub(r'\b20B([0-9])\b', r'203\1', date_str)
        
        return date_str
    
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
        
        # Try OCR on all images if not found in PDF (optimized: single fast method)
        if images:
            self.log("Attempting OCR extraction for phone number...")
            for idx, img_path in enumerate(images):
                try:
                    import pytesseract
                    img = cv2.imread(img_path)
                    
                    # Resize large images first for faster OCR
                    h, w = img.shape[:2]
                    if w > 1200:
                        scale = 1200 / w
                        img = cv2.resize(img, None, fx=scale, fy=scale)
                    
                    # Fast single-pass preprocessing (OTSU is fast and effective)
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    
                    # Single OCR call with digits config
                    text_ocr = pytesseract.image_to_string(thresh, config='--psm 6 -c tessedit_char_whitelist=0123456789+-')
                    
                    # Try pattern matching
                    for pattern in PATTERNS['phone']:
                        match = re.search(pattern, text_ocr)
                        if match:
                            phone = match.group().replace('+251', '0').replace('251', '0').replace(' ', '').replace('-', '').replace('_', '')
                            if (phone.startswith('09') or phone.startswith('07')) and len(phone) == 10:
                                self.log(f"✓ Found phone in image {idx}: {phone}")
                                return phone
                    
                    # Also try finding 10-digit numbers
                    all_nums_ocr = re.findall(r'\d+', text_ocr)
                    for num in all_nums_ocr:
                        clean_num = re.sub(r'\D', '', num)
                        if len(clean_num) == 10 and (clean_num.startswith('09') or clean_num.startswith('07')):
                            self.log(f"✓ Found phone in image {idx}: {clean_num}")
                            return clean_num
                        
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
    
    def validate_amharic_name(self, name):
        """Check if Amharic name is valid and not header text"""
        if not name:
            return False
        
        # Terms that indicate this is header/footer text, NOT a name
        forbidden_terms = [
            "ዲጂታል", "መታወቂያ", "ካርድ", "ብሔራዊ", "ፕሮግራም",  # Digital, ID, Card, National, Program
            "ኢትዮጵያ", "ፌዴራላዊ", "ሪፐብሊክ", "ዳታ", "መረጃ",      # Ethiopia, Federal, Republic, Data, Info
            "ክፍለ", "ከተማ", "ዞን", "ወረዳ", "ክልል", "ስልክ",     # Subcity, City, Zone, Woreda, Region, Phone
            "ዜግነት", "ፆታ", "ትውልድ", "ቀን", "አዲስ", "አበባ",     # Nationality, Sex, Birth, Date, Addis, Ababa
            "ዜግነት", "ፆታ", "ትውልድ", "ቀን", "አዲስ", "አበባ",     # Nationality, Sex, Birth, Date, Addis, Ababa
            "የማንነት", "መገለጫዎች", "ናቸው", "ምስክር", "ወረቀት",    # Identity, Credentials, Are, Certificate, Paper
            "ሙሉ", "ስም", "ነዋሪዎች", "አገልግሎቶች", "አቅራቢዎች"     # Full, Name, Residents, Services, Providers
        ]
        
        for term in forbidden_terms:
            if term in name:
                self.log(f"  ⚠ Rejected header text as name: {name}")
                return False
        
        return True

    def extract_names(self, text, images=None):
        """Extract both Amharic and English names using enhanced OCR"""
        self.log("--- Extracting names ---")
        
        name_am = ''
        name_en = ''
        fallback_name_am = ''
        fallback_name_en = ''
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
                    
                    # Check for corruption and build partial name with ?
                    cleaned_chars = []
                    has_q_mark = False
                    for char in line_clean:
                        # Check for null byte, replacement char, or control characters (except space)
                        if char == '\x00' or char == '\ufffd' or (ord(char) < 32 and char not in ' \t'):
                            cleaned_chars.append('?')
                            has_q_mark = True
                        else:
                            cleaned_chars.append(char)
                    
                    potential_name = "".join(cleaned_chars)
                    
                    if has_q_mark:
                        self.log(f"⚠ Corrupted English name detected: {potential_name}")
                        fallback_name_en = potential_name
                        name_en = ''  # Keep empty to encourage OCR to try for a better result
                    else:
                        name_en = potential_name
                        self.log(f"✓ Found English name: {name_en}")

                    # IMMEDIATE AMHARIC SEARCH (uses line index, works even if English name is corrupted)
                    # Look at the 2 lines immediately ABOVE the English name line (i)
                    for j in range(max(0, i-2), i):
                        amharic_parts = re.findall(PATTERNS['amharic_text'], lines[j])
                        if len(amharic_parts) >= 3:
                            candidate = ' '.join(amharic_parts)
                            if self.validate_amharic_name(candidate):
                                name_am = candidate
                                self.log(f"✓ Found Amharic name (Alignment): {name_am}")
                                break
                        elif len(amharic_parts) >= 2 and not fallback_name_am:
                            candidate = ' '.join(amharic_parts)
                            if self.validate_amharic_name(candidate):
                                fallback_name_am = candidate
                    
                    break
        

        



        
        # INDEPENDENT AMHARIC NAME SEARCH (Moved AFTER proximity search)
        # If no name found yet, search globally for valid 3-word Amharic names
        if not name_am:
             for i in range(min(50, len(lines))):
                am_parts = re.findall(PATTERNS['amharic_text'], lines[i])
                
                # Check for 3-word name
                if len(am_parts) == 3:
                     candidate = ' '.join(am_parts)
                     if self.validate_amharic_name(candidate):
                        name_am = candidate
                        self.log(f"✓ Found Amharic name (Global Search): {name_am}")
                        break
                
                # Check for 2-word fallback
                elif len(am_parts) >= 2 and not fallback_name_am:
                     candidate = ' '.join(am_parts)
                     if self.validate_amharic_name(candidate):
                        fallback_name_am = candidate
        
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
                if len(nearby_amharic) >= 3:
                    candidate = ' '.join(nearby_amharic[-3:])
                    if self.validate_amharic_name(candidate):
                        name_am = candidate
                        self.log(f"✓ Found Amharic name near English name in PDF: {name_am}")
                elif len(nearby_amharic) >= 2 and not fallback_name_am:
                    candidate = ' '.join(nearby_amharic)
                    if self.validate_amharic_name(candidate):
                         fallback_name_am = candidate
        
        # ENHANCED OCR if names not found or corrupted
        if (not name_am or not name_en) and images:
            self.log("Attempting ENHANCED OCR extraction for names...")
            for idx, img_path in enumerate(images):
                # Focus on image 2 (front card) for names
                if idx != 2:
                    continue
                    
                try:
                    import pytesseract
                    img = cv2.imread(img_path)
                    h, w = img.shape[:2]
                    
                    # ===== STEP 1: CROP NAME REGION (ROI) =====
                    # The name appears in the upper-middle portion of the ID card
                    # Approximately: x=25%-85%, y=10%-30% of the card
                    roi_x1 = int(w * 0.25)
                    roi_x2 = int(w * 0.85)
                    roi_y1 = int(h * 0.10)
                    roi_y2 = int(h * 0.35)
                    name_roi = img[roi_y1:roi_y2, roi_x1:roi_x2]
                    
                    self.log(f"  Name ROI cropped: {name_roi.shape[1]}x{name_roi.shape[0]}")
                    
                    # ===== OPTIMIZED: Single fast preprocessing + single OCR call =====
                    gray = cv2.cvtColor(name_roi, cv2.COLOR_BGR2GRAY)
                    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
                    enhanced = clahe.apply(gray)
                    _, thresh = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    
                    # Single OCR call with optimal config
                    text_ocr = pytesseract.image_to_string(thresh, lang='eng', config='--psm 6 --oem 3')
                    
                    if not name_en:
                        for line in text_ocr.split('\n'):
                            line = line.strip()
                            if not line or len(line) < 5:
                                continue
                            if any(word in line for word in ['Ethiopian', 'Digital', 'Card', 'FAYDA', 'COPY', 'Full Name', 'Date', 'Birth', 'Sex', 'Expiry', 'National', 'መታወቂያ']):
                                continue
                            
                            # Match 3-word name pattern
                            match3 = re.search(r'\b([A-Z][a-z]+)\s+([A-Z][a-z]+)\s+([A-Z][a-z]+)\b', line)
                            if match3:
                                name_en = match3.group().strip()
                                self.log(f"✓ Found English name: {name_en}")
                                break
                            
                            # Match 2-word name pattern
                            match2 = re.search(r'\b([A-Z][a-z]{2,})\s+([A-Z][a-z]{2,})\b', line)
                            if match2:
                                name_en = match2.group().strip()
                                self.log(f"✓ Found 2-word English name: {name_en}")
                                break
                    
                    # Extract Amharic name (single OCR call)
                    if not name_am:
                        text_ocr_am = pytesseract.image_to_string(thresh, lang='amh+eng', config='--psm 6')
                        am_parts = re.findall(PATTERNS['amharic_text'], text_ocr_am)
                        am_parts = [part for part in am_parts if len(part) >= 2]
                        if len(am_parts) >= 3:
                            candidate = ' '.join(am_parts[:3])
                            if self.validate_amharic_name(candidate):
                                name_am = candidate
                                self.log(f"✓ Found Amharic name: {name_am}")
                    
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
                    candidate = ' '.join(nearby_amharic[-3:])
                    if self.validate_amharic_name(candidate):
                        name_am = candidate
                        self.log(f"✓ Found Amharic name near English name in PDF (after OCR): {name_am}")
                elif len(nearby_amharic) >= 2 and not fallback_name_am:
                    candidate = ' '.join(nearby_amharic)
                    if self.validate_amharic_name(candidate):
                        fallback_name_am = candidate

        if not name_am and fallback_name_am:
            name_am = fallback_name_am + ' ?'
            self.log(f"⚠ Using partial Amharic name: {name_am}")
        
        if not name_am:
            self.log("✗ Amharic name not found")
        # Use fallback if OCR failed and we have a partial name
        if not name_en and fallback_name_en:
            name_en = fallback_name_en
            self.log(f"⚠ Using partial English name (with ? placeholders): {name_en}")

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
        
        # Extract dates from text and fix OCR errors
        dates_ddmmyyyy = re.findall(PATTERNS['date_ddmmyyyy'], text)
        dates_yyyymmdd = re.findall(PATTERNS['date_yyyymmdd'], text)
        dates_with_month_raw = re.findall(PATTERNS['date_with_month'], text)
        
        # Fix OCR errors in all dates with month names
        dates_with_month = [self.fix_date_ocr_errors(date) for date in dates_with_month_raw]
        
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
                dates['expiry_gc'] = date_str
                self.log(f"✓ Expiry (GC): {dates['expiry_gc']}")
                break
        
        # Try OCR if expiry dates still missing - improved extraction
        if (not dates['expiry_ec'] or not dates['expiry_gc']) and images:
            self.log("Attempting OCR extraction for expiry dates...")
            for idx, img_path in enumerate(images):
                try:
                    import pytesseract
                    img = cv2.imread(img_path)
                    
                    # Resize image if too large (speeds up OCR significantly)
                    height, width = img.shape[:2]
                    if width > 1500:
                        scale = 1500 / width
                        img = cv2.resize(img, None, fx=scale, fy=scale)
                    
                    # Advanced preprocessing techniques for better digit recognition
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    
                    preprocessing_methods = []
                    
                    # Method 0: Fast Pass - Original + OTSU (Try this first for speed)
                    _, thresh_fast = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods.append(('Fast Pass (Original)', thresh_fast))
                    
                    # Method 1: Sharpened + OTSU threshold (Best for edges)
                    kernel_sharpen = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
                    sharpened = cv2.filter2D(gray, -1, kernel_sharpen)
                    _, thresh1 = cv2.threshold(sharpened, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods.append(('Sharpened + OTSU', thresh1))
                    
                    # Method 2: Contrast enhancement + OTSU (Best for faint text)
                    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
                    enhanced = clahe.apply(gray)
                    _, thresh3 = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods.append(('CLAHE + OTSU', thresh3))
                    
                    # Method 3: Bilateral filter + OTSU (Best for noise reduction while keeping edges)
                    bilateral = cv2.bilateralFilter(gray, 9, 75, 75)
                    _, thresh5 = cv2.threshold(bilateral, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods.append(('Bilateral + OTSU', thresh5))
                    
                    for method_name, processed_img in preprocessing_methods:
                        # Use just the standard config for speed
                        configs = ['--psm 6 --oem 3']
                        
                        for config in configs:
                            text_ocr = pytesseract.image_to_string(processed_img, config=config)
                            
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
                                    date2 = self.fix_date_ocr_errors(expiry_match.group(2))
                                    
                                    # Check if these are likely expiry dates (future dates from 2025+)
                                    try:
                                        year1 = int(date1.split('/')[0])
                                        if year1 >= 2025:  # Expiry dates should be 2025 or later
                                            if not dates['expiry_ec']:
                                                dates['expiry_ec'] = date1
                                                self.log(f"✓ Found Expiry (EC) in image {idx} using {method_name} + {config}: {dates['expiry_ec']}")
                                            if not dates['expiry_gc']:
                                                dates['expiry_gc'] = date2
                                                self.log(f"✓ Found Expiry (GC) in image {idx} using {method_name} + {config}: {dates['expiry_gc']}")
                                            break
                                    except (ValueError, IndexError):
                                        continue
                            
                            if dates['expiry_ec'] and dates['expiry_gc']:
                                break
                        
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
                                        # Fix common OCR errors in month names
                                        issue_date_gc = self.fix_date_ocr_errors(date2)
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
                    
                    # Resize image if too large (speeds up OCR significantly)
                    height, width = img.shape[:2]
                    if width > 1500:
                        scale = 1500 / width
                        img = cv2.resize(img, None, fx=scale, fy=scale)
                    
                    # Advanced preprocessing techniques for better digit recognition
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    
                    preprocessing_methods = []
                    
                    # Method 0: Fast Pass - Original + OTSU (Try this first for speed)
                    _, thresh_fast = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods.append(('Fast Pass (Original)', thresh_fast))
                    
                    # Method 1: Sharpened + OTSU threshold (Best for edges)
                    kernel_sharpen = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
                    sharpened = cv2.filter2D(gray, -1, kernel_sharpen)
                    _, thresh1 = cv2.threshold(sharpened, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods.append(('Sharpened + OTSU', thresh1))
                    
                    # Method 2: Contrast enhancement + OTSU (Best for faint text)
                    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
                    enhanced = clahe.apply(gray)
                    _, thresh3 = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods.append(('CLAHE + OTSU', thresh3))
                    
                    # Method 3: Bilateral filter + OTSU (Best for noise reduction while keeping edges)
                    bilateral = cv2.bilateralFilter(gray, 9, 75, 75)
                    _, thresh5 = cv2.threshold(bilateral, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    preprocessing_methods.append(('Bilateral + OTSU', thresh5))
                    
                    for method_name, processed_img in preprocessing_methods:
                        # Use just the standard config for speed
                        configs = ['--psm 6 --oem 3']
                        
                        for config in configs:
                            text_ocr = pytesseract.image_to_string(processed_img, config=config)
                        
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
                                    date2 = self.fix_date_ocr_errors(expiry_match.group(2))
                                    
                                    # Check if these are likely expiry dates (future dates from 2025+)
                                    try:
                                        year1 = int(date1.split('/')[0])
                                        if year1 >= 2025:  # Expiry dates should be 2025 or later
                                            if not dates['expiry_ec']:
                                                dates['expiry_ec'] = date1
                                                self.log(f"✓ Found Expiry (EC) in image {idx} using {method_name} + {config}: {dates['expiry_ec']}")
                                            if not dates['expiry_gc']:
                                                dates['expiry_gc'] = date2
                                                self.log(f"✓ Found Expiry (GC) in image {idx} using {method_name} + {config}: {dates['expiry_gc']}")
                                            break
                                    except (ValueError, IndexError):
                                        continue
                            
                            if dates['expiry_ec'] and dates['expiry_gc']:
                                break
                        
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
        """Extract FIN - take any 12-digit number that's not phone/ID"""
        self.log("--- Extracting FIN number ---")
        
        clean_phone = ''.join(filter(str.isdigit, phone)) if phone else ''
        clean_id = ''.join(filter(str.isdigit, id_number)) if id_number else ''
        
        # Find all 12-digit numbers in text (same approach as phone/ID)
        all_12_digit = re.findall(r'\d{12}', text)
        for num in all_12_digit:
            if clean_phone and num == clean_phone:
                continue
            if clean_id and num in clean_id:
                continue
            self.log(f"✓ Found FIN: {num}")
            return num
        
        # Also try finding FIN patterns in text like phone extraction
        all_numbers = re.findall(r'\d+', text)
        for i, num in enumerate(all_numbers):
            if len(num) == 10 and (num.startswith('09') or num.startswith('07')):
                # Found phone, look for 12-digit FIN nearby
                nearby_nums = all_numbers[max(0, i-5):i+5]
                for nearby in nearby_nums:
                    if len(nearby) == 12 and nearby != num:
                        if clean_phone and nearby == clean_phone:
                            continue
                        if clean_id and nearby in clean_id:
                            continue
                        self.log(f"✓ Found FIN near phone in text: {nearby}")
                        return nearby
        
        # Try OCR on images
        if images:
            for idx, img_path in enumerate(images):
                try:
                    import pytesseract
                    img = cv2.imread(img_path)
                    
                    # Fast preprocessing focused on fixing 7 vs 3 issue
                    # Resize image if too large (speeds up OCR significantly)
                    height, width = img.shape[:2]
                    if width > 1500:
                        scale = 1500 / width
                        img = cv2.resize(img, None, fx=scale, fy=scale)
                        
                    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
                    
                    methods = []
                    
                    # Method 1: Standard threshold (Fastest)
                    _, thresh1 = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    methods.append(('standard', thresh1))
                    
                    # Method 2: Higher threshold to make digits thicker (fixes thin 7s read as 3s)
                    # This is CRITICAL for the specific issue user reported
                    _, thresh2 = cv2.threshold(gray, 120, 255, cv2.THRESH_BINARY)
                    methods.append(('high_thresh', thresh2))
                    
                    # Method 3: Slight dilation to thicken digits
                    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))
                    thresh3 = cv2.dilate(thresh1, kernel, iterations=1)
                    methods.append(('dilated', thresh3))
                    
                    all_results = []
                    for method_name, processed in methods:
                        # Use standard config first - it's fastest and usually works
                        text_ocr = pytesseract.image_to_string(processed, config='--psm 6 -c tessedit_char_whitelist=0123456789')
                        ocr_numbers = re.findall(r'\d+', text_ocr)
                        all_results.append((method_name, ocr_numbers))
                    
                    # Try to find FIN in any of the methods
                    fin_candidates = []
                    
                    for method_name, ocr_numbers in all_results:
                        # Look for 12-digit numbers first
                        for num in ocr_numbers:
                            if len(num) == 12:
                                if clean_phone and num == clean_phone:
                                    continue
                                if clean_id and num in clean_id:
                                    continue
                                
                                # VALIDATION: Check if it looks like a date (e.g. 030319641971)
                                # If it starts with 01-31 and month 01-12 and year 19xx/20xx
                                try:
                                    # Check first 8 digits as potential date DDMMYYYY
                                    d = int(num[0:2])
                                    m = int(num[2:4])
                                    y = int(num[4:8])
                                    if 1 <= d <= 31 and 1 <= m <= 12 and (1900 <= y <= 2100):
                                        self.log(f"  ⚠ Skipping date-like string: {num}")
                                        continue
                                except ValueError:
                                    pass
                                    
                                fin_candidates.append((method_name, num, 'direct_12_digit'))
                        
                        # Look for phone + FIN pattern
                        for i, num in enumerate(ocr_numbers):
                            if len(num) == 10 and (num.startswith('09') or num.startswith('07')):
                                # Check before phone (exact 3 consecutive 4-digit numbers)
                                if i >= 3:
                                    prev_3 = ocr_numbers[i-3:i]
                                    if len(prev_3) == 3 and all(len(n) == 4 for n in prev_3):
                                        combined = prev_3[0] + prev_3[1] + prev_3[2]
                                        fin_candidates.append((method_name, combined, 'before_phone_exact'))
                                
                                # Check after phone
                                after = ocr_numbers[i+1:]
                                four_digit_after = [n for n in after if len(n) == 4]
                                if len(four_digit_after) >= 3:
                                    combined = four_digit_after[0] + four_digit_after[1] + four_digit_after[2]
                                    fin_candidates.append((method_name, combined, 'after_phone'))
                    
                    # Check all candidates for 7 vs 3 correction
                    corrected_candidates = []
                    for method_name, fin_number, pattern_type in fin_candidates:
                        # If standard method shows 3 at start, check if other methods show 7
                        if method_name == 'standard' and fin_number.startswith('3'):
                            # Look for same FIN in other methods but starting with 7
                            expected_with_7 = '7' + fin_number[1:]
                            for other_method, other_numbers in all_results:
                                if other_method != 'standard':
                                    for num in other_numbers:
                                        if len(num) == 12 and num == expected_with_7:
                                            self.log(f"  ⚠ Correcting FIN: {fin_number} -> {expected_with_7} (using {other_method})")
                                            corrected_candidates.append((other_method, expected_with_7, pattern_type))
                                            break
                            if not corrected_candidates:
                                corrected_candidates.append((method_name, fin_number, pattern_type))
                        else:
                            corrected_candidates.append((method_name, fin_number, pattern_type))
                    
                    # Prioritize candidates: direct 12-digit > before_phone_exact > after_phone
                    priority_order = ['direct_12_digit', 'before_phone_exact', 'after_phone']
                    
                    for priority in priority_order:
                        for method_name, fin_number, pattern_type in corrected_candidates:
                            if pattern_type == priority:
                                self.log(f"  Image {idx} (best: {method_name}): found FIN {fin_number}")
                                self.log(f"✓ Found FIN in image {idx}: {fin_number}")
                                return fin_number
                    
                    # Use standard method for logging if no FIN found
                    method_name, ocr_numbers = all_results[0]
                    
                    self.log(f"  Image {idx} (best: {method_name}): {ocr_numbers}")
                    for m_name, m_results in all_results:
                        if m_name != method_name:
                            self.log(f"    {m_name}: {m_results}")
                    
                    # Look for 12-digit numbers
                    for num in ocr_numbers:
                        if len(num) == 12:
                            if clean_phone and num == clean_phone:
                                continue
                            if clean_id and num in clean_id:
                                continue
                            self.log(f"✓ Found FIN in image {idx}: {num}")
                            return num
                    
                    # Look for FIN pattern: 3 four-digit numbers before OR after a 10-digit phone number
                    for i, num in enumerate(ocr_numbers):
                        if len(num) == 10 and (num.startswith('09') or num.startswith('07')):
                            # Found phone, look for exactly 3 consecutive 4-digit numbers right before it
                            if i >= 3:
                                # Check if the 3 numbers immediately before phone are all 4-digit
                                prev_3 = ocr_numbers[i-3:i]
                                if len(prev_3) == 3 and all(len(n) == 4 for n in prev_3):
                                    combined = prev_3[0] + prev_3[1] + prev_3[2]
                                    self.log(f"✓ Found FIN before phone in image {idx}: {combined}")
                                    return combined
                            
                            # Fallback: look for any 3 four-digit numbers before phone
                            before = ocr_numbers[:i]
                            four_digit_before = [n for n in before if len(n) == 4]
                            if len(four_digit_before) >= 3:
                                combined = four_digit_before[-3] + four_digit_before[-2] + four_digit_before[-1]
                                self.log(f"✓ Found FIN before phone (fallback) in image {idx}: {combined}")
                                return combined
                            
                            # If not found before, look AFTER the phone
                            after = ocr_numbers[i+1:]
                            four_digit_after = [n for n in after if len(n) == 4]
                            if len(four_digit_after) >= 3:
                                combined = four_digit_after[0] + four_digit_after[1] + four_digit_after[2]
                                self.log(f"✓ Found FIN after phone in image {idx}: {combined}")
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