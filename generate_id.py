#!/usr/bin/env python3
from PIL import Image, ImageDraw, ImageFont
import cv2
import numpy as np
import qrcode
import os
import sys
import fitz
import re
from barcode import Code128
from barcode.writer import ImageWriter

# Import from utils package
from utils import FieldValidator, ValidationError, FieldExtractor

# Global cached rembg session (load once, reuse for all PDFs - major performance improvement)
_rembg_session = None

# Fix pyzbar DLL loading for PyInstaller
if hasattr(sys, '_MEIPASS'):
    # Running in PyInstaller bundle
    import ctypes
    try:
        # Set pyzbar library path environment variable
        os.environ['PYZBAR_LIBRARY_PATH'] = sys._MEIPASS
        
        # Add all possible DLL locations to PATH
        dll_dirs = [
            sys._MEIPASS,
            os.path.join(sys._MEIPASS, 'pyzbar'),
            os.path.join(sys._MEIPASS, 'lib'),
            os.path.dirname(sys.executable)
        ]
        
        # Update PATH environment variable
        current_path = os.environ.get('PATH', '')
        for dll_dir in dll_dirs:
            if os.path.exists(dll_dir):
                os.environ['PATH'] = dll_dir + os.pathsep + current_path
                current_path = os.environ['PATH']
        
        # Try to preload DLL with full path
        dll_names = ['libzbar-64.dll', 'libzbar.dll', 'zbar.dll']
        for dll_dir in dll_dirs:
            for dll_name in dll_names:
                dll_path = os.path.join(dll_dir, dll_name)
                if os.path.exists(dll_path):
                    try:
                        # Load with full path
                        ctypes.CDLL(dll_path)
                        print(f"  ✓ Preloaded {dll_name} from {dll_path}")
                        break
                    except Exception as e:
                        print(f"  ⚠ Failed to preload {dll_name}: {e}")
                        continue
    except Exception as e:
        print(f"  ⚠ DLL setup failed: {e}")
        pass  # Will fall back to OCR

class EthiopianIDGenerator:
    def __init__(self):
        # Load fonts with larger sizes from local font folder
        self.am_font = self._load_font("NotoSansEthiopic-Regular.ttf", 36)
        self.am_font_bold = self._load_font("NotoSansEthiopic-Bold.ttf", 36)
        self.en_font = self._load_font("NotoSans-Regular.ttf", 32)
        self.en_font_bold = self._load_font("NotoSans-Bold.ttf", 32)
        self.color = (0, 0, 0)  # Black color
        
        # Configuration arrays
        self.front_config = {
            'main_photo': {'x': 70, 'y': 180, 'w': 420, 'h': 575},
            'small_photo': {'x': 1040, 'y': 600, 'w': 100, 'h': 140},
            'name_am': {'x': 520, 'y': 230, 'font': 'NotoSansEthiopic-Bold.ttf', 'size': 40, 'color': (0, 0, 0)},
            'name_en': {'x': 520, 'y': 265, 'font': 'NotoSans-Bold.ttf', 'size': 36, 'color': (0, 0, 0)},
            # separate Amharic and English positions so both are not drawn at the same place
            'dob_am': {'x': 520, 'y': 360, 'font': 'NotoSans-Bold.ttf', 'size': 34, 'color': (0, 0, 0)},
            'dob': {'x': 520, 'y': 385, 'font': 'NotoSans-Bold.ttf', 'size': 34, 'color': (0, 0, 0)},
            'sex_am': {'x': 520, 'y': 445, 'font': 'NotoSansEthiopic-Bold.ttf', 'size': 38, 'color': (0, 0, 0)},
            'sex': {'x': 520, 'y': 470, 'font': 'NotoSans-Bold.ttf', 'size': 34, 'color': (0, 0, 0)},
            'expiry_ec': {'x': 520, 'y': 555, 'font': 'NotoSans-Bold.ttf', 'size': 34, 'color': (0, 0, 0)},
            'expiry_gc': {'x': 520, 'y': 550, 'font': 'NotoSans-Bold.ttf', 'size': 34, 'color': (0, 0, 0)},
            'id_number': {'x': 620, 'y': 638, 'font': 'NotoSans-Bold.ttf', 'size': 26, 'color': (0, 0, 0)},
            'barcode': {'x': 580, 'y': 668, 'w': 350, 'h': 80},
            'issue_date_gc': {'x': 25, 'y': 20, 'font': 'NotoSans-Bold.ttf', 'size': 24, 'color': (0, 0, 0)},
            'issue_date_ec': {'x': 25, 'y': 340,'font': 'NotoSans-Bold.ttf', 'size': 24, 'color': (0, 0, 0)}
        }
        
        self.back_config = {
            'qr_code': {'x': 595, 'y': 47, 'size': 635},
            'phone': {'x': 50, 'y': 100, 'font': 'NotoSans-Bold.ttf', 'size': 30, 'color': (0, 0, 0)},
            'nationality': {'x': 50, 'y': 210, 'font': 'NotoSans-Bold.ttf', 'size': 27, 'color': (0, 0, 0)},
            'address': {'x': 50, 'y': 290, 'font': 'NotoSans-Bold.ttf', 'size': 29, 'color':  (0, 0, 0)},
            'fin': {'x': 132, 'y': 655, 'font': 'NotoSans-Regular.ttf', 'size': 27, 'color': (0, 0, 0)},
            'sn': {'x': 1080, 'y': 710, 'font': 'NotoSans-Regular.ttf', 'size': 28, 'color': (0, 0, 0)}
        }
    
    def _load_font(self, font_name, size):
        font_paths = [
            os.path.join("font", font_name),
            os.path.join(os.path.dirname(__file__), "font", font_name),
            f"/usr/share/fonts/truetype/noto/{font_name}"
        ]
        
        for path in font_paths:
            try:
                if os.path.exists(path):
                    return ImageFont.truetype(path, size)
            except:
                continue
        return ImageFont.load_default()
    
    def _draw_bilingual(self, draw, am_text, en_text, pos):
        """Draw Amharic above English"""
        draw.text(pos, am_text, font=self.am_font_bold, fill=self.color)
        am_bbox = draw.textbbox(pos, am_text, font=self.am_font_bold)
        en_y = am_bbox[3] + 5
        draw.text((pos[0], en_y), en_text, font=self.en_font_bold, fill=self.color)

    def _draw_am_en_inline(self, draw, am_text, en_text, pos, sep=' | ', use_am_font=True):
        """Draw Amharic and English on one line separated by `sep`.
        Amharic is drawn with Amharic font; English (and separator) with English font.
        If am_text is empty, only English is drawn at pos.
        """
        x, y = pos
        if am_text:
            font_to_use = self.am_font_bold if use_am_font else self.en_font_bold
            draw.text((x, y), am_text, font=font_to_use, fill=self.color)
            am_bbox = draw.textbbox((x, y), am_text, font=font_to_use)
            am_width = am_bbox[2] - am_bbox[0]
            en_x = x + am_width
            # Adjust y position for English text to align with Amharic baseline
            en_y = y 
            draw.text((en_x, en_y), f"{sep}{en_text}" if en_text else sep.strip(), font=self.en_font_bold, fill=self.color)
        else:
            # only English
            draw.text((x, y), en_text, font=self.en_font_bold, fill=self.color)
    
    def generate_front(self, template_path, photo_path, data, output_path):
        """Generate front of ID card"""
        img = Image.open(template_path).convert("RGB")
        draw = ImageDraw.Draw(img)
        
        # Paste main photo with transparency support
        cfg = self.front_config['main_photo']
        photo = None
        if os.path.exists(photo_path):
            photo = Image.open(photo_path)
            # Keep original mode if it has transparency, otherwise convert to RGB
            if photo.mode != 'RGBA':
                photo = photo.convert('RGB')
            photo = photo.resize((cfg['w'], cfg['h']), Image.LANCZOS)
            if photo.mode == 'RGBA':
                img.paste(photo, (cfg['x'], cfg['y']), photo)
            else:
                img.paste(photo, (cfg['x'], cfg['y']))
        else:
            print(f"Warning: Photo file not found: {photo_path}")
        
        # Paste small photo with same transparency as main photo
        if photo:
            cfg = self.front_config['small_photo']
            small_photo = photo.resize((cfg['w'], cfg['h']))
            
            # Use same transparency as main photo
            if photo.mode == 'RGBA':
                img.paste(small_photo, (cfg['x'], cfg['y']), small_photo)
            else:
                img.paste(small_photo, (cfg['x'], cfg['y']))

        
        # Draw name (bilingual stacked)
        name_am = data.get('name_am', '')
        name_en = data.get('name_en', '')
        self._draw_bilingual(draw, name_am, name_en, (self.front_config['name_am']['x'], self.front_config['name_am']['y']))

        # Draw DOB as: dob_am | dob
        dob_am = data.get('dob_am', '')
        dob_en = data.get('dob', '')
        dob_pos = (self.front_config['dob']['x'], self.front_config['dob']['y'])
        self._draw_am_en_inline(draw, dob_am, dob_en, dob_pos, use_am_font=False)

        # Draw Sex as: sex_am | sex
        sex_am = data.get('sex_am', '')
        sex_en = data.get('sex', '')
        sex_pos = (self.front_config['sex']['x'], self.front_config['sex']['y'])
        self._draw_am_en_inline(draw, sex_am, sex_en, sex_pos)

        # Draw Expiry as: expiry_ec | expiry_gc (fix OCR errors in display)
        exp_ec = data.get('expiry_ec', '')
        exp_gc = data.get('expiry_gc', '').replace('Now', 'Nov').replace('0ct', 'Oct').replace('O0ct', 'Oct')
        exp_pos = (self.front_config['expiry_ec']['x'], self.front_config['expiry_ec']['y'])
        self._draw_am_en_inline(draw, exp_ec, exp_gc, exp_pos, use_am_font=False)

        # Draw issue date vertically on left side
        issue_ec = data.get('issue_date_ec', '')
        issue_gc = data.get('issue_date_gc', '')
        if issue_ec or issue_gc:
            from PIL import Image as PILImage
            
            if issue_ec:
                cfg = self.front_config['issue_date_ec']
                font_small = self._load_font(cfg['font'], cfg['size'])
                txt_img = PILImage.new('RGBA', (300, 50), (255, 255, 255, 0))
                txt_draw = ImageDraw.Draw(txt_img)
                txt_draw.text((0, 0), issue_ec, font=font_small, fill=cfg['color'])
                txt_rotated = txt_img.rotate(90, expand=True)
                img.paste(txt_rotated, (cfg['x'], cfg['y']), txt_rotated)
            
            if issue_gc:
                cfg = self.front_config['issue_date_gc']
                font_small = self._load_font(cfg['font'], cfg['size'])
                txt_img2 = PILImage.new('RGBA', (300, 50), (255, 255, 255, 0))
                txt_draw2 = ImageDraw.Draw(txt_img2)
                txt_draw2.text((0, 0), issue_gc, font=font_small, fill=cfg['color'])
                txt_rotated2 = txt_img2.rotate(90, expand=True)
                img.paste(txt_rotated2, (cfg['x'], cfg['y']), txt_rotated2)
        
        # Draw ID number
        cfg = self.front_config['id_number']
        font = self._load_font(cfg['font'], cfg['size'])
        draw.text((cfg['x'], cfg['y']), data.get('id_number', ''), font=font, fill=cfg['color'])
        
        # Generate barcode for ID number
        id_clean = data['id_number'].replace(' ', '')
        barcode = Code128(id_clean, writer=ImageWriter())
        barcode.save('temp_barcode_front', {'write_text': False})
        barcode_img = Image.open('temp_barcode_front.png')
        barcode_img = barcode_img.crop(barcode_img.getbbox())
        cfg = self.front_config['barcode']
        barcode_img = barcode_img.resize((cfg['w'], cfg['h']))
        img.paste(barcode_img, (cfg['x'], cfg['y']))
        os.remove('temp_barcode_front.png')
        
        img.save(output_path, format="TIFF", dpi=(300, 300))
        print(f"✓ Front card: {output_path}")
    
    def generate_back(self, template_path, qr_data, data, output_path):
        """Generate back of ID card"""
        img = Image.open(template_path).convert("RGB")
        draw = ImageDraw.Draw(img)
        
        # Decode QR from extracted_image_1.jpg if exists
        print(f"\n--- Decoding QR Code ---")
        if os.path.exists('extracted_image_1.jpg'):
            print(f"  ✓ Found extracted_image_1.jpg")
            try:
                qr_img_cv = cv2.imread('extracted_image_1.jpg')
                print(f"  ✓ Loaded image: {qr_img_cv.shape}")
                
                # Resize if too small
                if qr_img_cv.shape[0] < 300:
                    scale = 300 / qr_img_cv.shape[0]
                    qr_img_cv = cv2.resize(qr_img_cv, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
                    print(f"  ✓ Resized to: {qr_img_cv.shape}")
                
                gray = cv2.cvtColor(qr_img_cv, cv2.COLOR_BGR2GRAY)
                
                # Try multiple preprocessing methods
                methods = [
                    ('Original', qr_img_cv),
                    ('Grayscale', gray),
                    ('Inverted', cv2.bitwise_not(gray)),
                    ('Threshold', cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY)[1]),
                    ('Threshold Inverted', cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY_INV)[1]),
                    ('OTSU', cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]),
                    ('Adaptive', cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2))
                ]
                
                detector = cv2.QRCodeDetector()
                decoded_text = ''
                
                # Try OpenCV detector
                for method_name, processed_img in methods:
                    if len(processed_img.shape) == 2:
                        processed_img_bgr = cv2.cvtColor(processed_img, cv2.COLOR_GRAY2BGR)
                    else:
                        processed_img_bgr = processed_img
                    decoded_text, points, _ = detector.detectAndDecode(processed_img_bgr)
                    if decoded_text:
                        print(f"  ✓ Decoded with {method_name} method")
                        break
                
                # Try pyzbar as fallback
                if not decoded_text:
                    try:
                        from pyzbar import pyzbar
                        for method_name, processed_img in methods:
                            decoded_objs = pyzbar.decode(processed_img)
                            if decoded_objs:
                                decoded_text = decoded_objs[0].data.decode('utf-8')
                                print(f"  ✓ Decoded with pyzbar using {method_name} method")
                                break
                    except ImportError:
                        print(f"  ⚠ pyzbar not available, trying OCR fallback")
                        # Use OCR as last resort
                        try:
                            import pytesseract
                            ocr_result = pytesseract.image_to_string(gray, config='--psm 6')
                            if ocr_result.strip():
                                decoded_text = ocr_result.strip()
                                print(f"  ✓ Extracted text using OCR (may not be QR data)")
                        except Exception as ocr_e:
                            import traceback
                            print(f"  ✗ OCR fallback failed: {ocr_e}")
                            print(f"  OCR error details: {traceback.format_exc()}")
                    except Exception as e:
                        import traceback
                        error_details = traceback.format_exc()
                        print(f"  ⚠ pyzbar error: {str(e)}")
                        print(f"  Full error details:")
                        print(error_details)
                        print(f"  Falling back to OCR...")
                    
                    # Use OCR as fallback
                    if not decoded_text:
                        try:
                            import pytesseract
                            ocr_result = pytesseract.image_to_string(gray, config='--psm 6')
                            if ocr_result.strip():
                                decoded_text = ocr_result.strip()
                                print(f"  ✓ Extracted text using OCR (may not be QR data)")
                        except Exception as ocr_e:
                            import traceback
                            print(f"  ✗ OCR fallback failed: {ocr_e}")
                            print(f"  OCR error details: {traceback.format_exc()}")
                
                if decoded_text:
                    qr_data = decoded_text
                    print(f"\n{'='*60}")
                    print(f"DECODED QR CODE DATA:")
                    print(f"{'='*60}")
                    print(qr_data)
                    print(f"{'='*60}\n")
                else:
                    print(f"  ✗ QR code not detected with any method")
            except Exception as e:
                import traceback
                print(f"  ✗ Could not decode QR: {e}")
                print(f"  Error details: {traceback.format_exc()}")
        else:
            print(f"  ⚠ extracted_image_1.jpg not found, using default QR data")
        
        # Generate and paste QR code
        cfg = self.back_config['qr_code']
        qr = qrcode.QRCode(version=1, box_size=10, border=2)
        qr.add_data(qr_data)
        qr.make(fit=True)
        qr_img = qr.make_image(fill_color="black", back_color="white")
        qr_img = qr_img.resize((cfg['size'], cfg['size']))
        img.paste(qr_img, (cfg['x'], cfg['y']))
        
        # Draw fields
        cfg = self.back_config['phone']
        font = self._load_font(cfg['font'], cfg['size'])
        draw.text((cfg['x'], cfg['y']), data['phone'], font=font, fill=cfg['color'])
        
        # Draw nationality (Amharic | English)
        nationality_am = data.get('nationality_am', '')
        nationality_en = data.get('nationality', '')
        if nationality_am:
            cfg = self.back_config['nationality']
            font_am = self._load_font('NotoSansEthiopic-Bold.ttf', cfg['size'])
            draw.text((cfg['x'], cfg['y']), nationality_am, font=font_am, fill=cfg['color'])
            am_bbox = draw.textbbox((cfg['x'], cfg['y']), nationality_am, font=font_am)
            am_width = am_bbox[2] - am_bbox[0]
            font_en = self._load_font(cfg['font'], cfg['size'])
            draw.text((cfg['x'] + am_width + 10, cfg['y']), f"| {nationality_en}", font=font_en, fill=cfg['color'])
        else:
            cfg = self.back_config['nationality']
            font = self._load_font(cfg['font'], cfg['size'])
            draw.text((cfg['x'], cfg['y']), data['nationality'], font=font, fill=cfg['color'])
        
        # Draw address - split by newlines and display each component
        cfg = self.back_config['address']
        font_am = self._load_font('NotoSansEthiopic-Bold.ttf', cfg['size'])
        font_en = self._load_font(cfg['font'], cfg['size'])
        y = cfg['y']
        
        # Split address by newlines to get individual components
        addr_am_lines = data.get('address_am', '').split('\n') if data.get('address_am') else []
        addr_en_lines = data.get('address', '').split('\n') if data.get('address') else []
        
        # Display each address component on separate lines
        max_lines = max(len(addr_am_lines), len(addr_en_lines))
        for i in range(max_lines):
            if i < len(addr_am_lines) and addr_am_lines[i].strip():
                draw.text((cfg['x'], y), addr_am_lines[i], font=font_am, fill=cfg['color'])
                y += 34
            if i < len(addr_en_lines) and addr_en_lines[i].strip():
                draw.text((cfg['x'], y), addr_en_lines[i], font=font_en, fill=cfg['color'])
                y += 40
        
        # Draw SN
        cfg = self.back_config['sn']
        font = self._load_font(cfg['font'], cfg['size'])
        draw.text((cfg['x'], cfg['y']), f"{data.get('sn', '0000000')}", font=font, fill=cfg['color'])
        
        # Draw FIN
        cfg = self.back_config['fin']
        font = self._load_font(cfg['font'], cfg['size'])
        fin_value = data.get('fin', '')
        print(f"DEBUG: Drawing FIN on card: '{fin_value}'")
        if fin_value:
            # Format FIN for display: FIN 1234 5678 9012
            if len(fin_value) == 12 and fin_value.isdigit():
                formatted_fin = f"FIN {fin_value[:4]} {fin_value[4:8]} {fin_value[8:12]}"
            else:
                formatted_fin = fin_value  # Use as-is if already formatted or invalid
            draw.text((cfg['x'], cfg['y']), formatted_fin, font=font, fill=cfg['color'])
        else:
            print("DEBUG: FIN is empty, not drawing on card")
        
        img.save(output_path, format="TIFF", dpi=(300, 300))
        print(f"✓ Back card: {output_path}")

def extract_from_pdf(pdf_path, strict_mode=False):
    """
    Extract data and images from PDF using comprehensive multi-strategy extraction
    
    Args:
        pdf_path: Path to PDF file
        strict_mode: If True, raise error on missing fields. If False, use defaults.
    
    Returns:
        dict: Extracted data with all required fields
    
    Raises:
        ValidationError: If strict_mode=True and required fields are missing
    """
    print("\n" + "="*60)
    print("EXTRACTING DATA FROM PDF WITH VALIDATION")
    print("="*60)
    
    # Create unique identifier for this PDF
    import time
    pdf_basename = os.path.splitext(os.path.basename(pdf_path))[0]
    unique_id = f"{pdf_basename}_{int(time.time() * 1000)}"
    
    doc = fitz.open(pdf_path)
    data = {}
    saved_images = []
    
    # Initialize extractor
    extractor = FieldExtractor()
    
    for page in doc:
        # Extract text with proper encoding for Amharic characters
        text = page.get_text("text", flags=fitz.TEXT_PRESERVE_LIGATURES | fitz.TEXT_PRESERVE_WHITESPACE)
        
        # Extract and save all images first
        print("\n--- Extracting images ---")
        images = page.get_images()
        print(f"  Found {len(images)} images")
        
        for idx, img in enumerate(images):
            pix = fitz.Pixmap(doc, img[0])
            if pix.n >= 5:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            img_data = pix.tobytes("png")
            nparr = np.frombuffer(img_data, np.uint8)
            img_cv = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            img_path = f"extracted_image_{idx}.jpg"
            cv2.imwrite(img_path, img_cv)
            saved_images.append(img_path)
            print(f"  ✓ Saved image {idx}: {img_path}")
        
        
        # Process images directly without creating preview files (performance optimization)
        if saved_images:
            
            # Use image 2 and manually crop the person photo region
            if len(saved_images) >= 3:
                full_img = cv2.imread(saved_images[2])
                h, w = full_img.shape[:2]
                print(f"\n  Using image 2: {w}x{h}")
                
                # Manual crop coordinates - final precision trimming
                # Remove 3px from left/right, 4px from bottom
                crop_coords = {
                    'x': int(w * 0.1) + 200 + 80 + 15 + 15 + 8 + 5 + 3 + 2 + 3,  # Move right 3px more
                    'y': int(h * 0.2) - 300 + 30 + 20 + 10 + 8 + 10 + 6 + 3, # Keep same y
                    'w': int(w * 0.4) + 5 + 8 + 10 + 15 + 15 + 30 - 10 - 3 - 4 - 6, # Remove 6px total (3px each side)
                    'h': int(h * 0.4) - 60 - 40 - 20 - 16 - 10 - 5 - 6 - 6 - 4  # Remove 4px more from bottom
                }
                
                print(f"  Cropping region: x={crop_coords['x']}, y={crop_coords['y']}, w={crop_coords['w']}, h={crop_coords['h']}")
                
                # Crop the person photo
                x, y, crop_w, crop_h = crop_coords['x'], crop_coords['y'], crop_coords['w'], crop_coords['h']
                photo = full_img[y:y+crop_h, x:x+crop_w]
                
                # Save cropped photo for verification
                cv2.imwrite("manual_crop_photo.jpg", photo)
                print(f"  Saved cropped photo as: manual_crop_photo.jpg")
                print(f"  *** CHECK manual_crop_photo.jpg - if it's not the person, tell me new coordinates ***")
            else:
                photo = cv2.imread(saved_images[0])
                print(f"\n  Fallback: using image 0...")
            
            # AI-powered background removal - clean person extraction
            try:
                from rembg import remove, new_session
                from PIL import Image as PILImage
                
                # Convert OpenCV image (BGR) to PIL (RGB) 
                photo_rgb = cv2.cvtColor(photo, cv2.COLOR_BGR2RGB)
                pil_input = PILImage.fromarray(photo_rgb)
                
                print(f"  ⏳ Removing background...")
                
                # Use cached session for performance (load model once, reuse)
                global _rembg_session
                if _rembg_session is None:
                    print(f"  ⏳ Loading background removal model (first time only)...")
                    _rembg_session = new_session("u2net_human_seg")
                
                pil_output = remove(pil_input, session=_rembg_session)
                
                # Save as PNG with transparency using unique filename
                photo_filename = f"extracted_photo_{unique_id}.png"
                
                if pil_output is not None and isinstance(photo_filename, str):
                    pil_output.save(photo_filename)
                    data['_photo_path'] = photo_filename
                    print(f"  ✓ Person photo saved: {photo_filename}")
                else:
                    print(f"  ✗ Background removal failed, saving original")
                    photo_filename = f"extracted_photo_{unique_id}.png"
                    pil_input.save(photo_filename)
                    data['_photo_path'] = photo_filename
                    
            except Exception as e:
                print(f"  ✗ Background removal error: {e}")
                print(f"  Saving original photo without background removal")
                try:
                    from PIL import Image as PILImage
                    photo_rgb = cv2.cvtColor(photo, cv2.COLOR_BGR2RGB)
                    photo_filename = f"extracted_photo_{unique_id}.png"
                    PILImage.fromarray(photo_rgb).save(photo_filename)
                    data['_photo_path'] = photo_filename
                    print(f"  ✓ Original photo saved: {photo_filename}")
                except Exception as save_error:
                    print(f"  ✗ Failed to save photo: {save_error}")
                    data['_photo_path'] = 'extracted_photo.png'
            print(f"  Check 'manual_crop_photo.jpg' to see the cropped region")
            print(f"\n*** TO USE A DIFFERENT IMAGE: ***")
            print(f"*** 1. Check the preview_image_X files created above ***")
            print(f"*** 2. Tell me which image number you want to use ***")
        
        # Extract all fields using comprehensive strategies
        print("\n" + "="*60)
        print("COMPREHENSIVE FIELD EXTRACTION")
        print("="*60)
        
        print(text)
        # Extract names
        name_am, name_en = extractor.extract_names(text, saved_images)
        data['name_am'] = name_am
        data['name_en'] = name_en
        
        # Extract phone
        data['phone'] = extractor.extract_phone(text, saved_images)
        
        # Extract ID number
        data['id_number'] = extractor.extract_id_number(text, saved_images)
        
        # Extract dates
        dates = extractor.extract_dates(text, saved_images)
        data.update(dates)
        
        # Extract sex
        sex_am, sex_en = extractor.extract_sex(text, saved_images)
        data['sex_am'] = sex_am
        data['sex'] = sex_en
        
        # Extract address
        address_am, address_en = extractor.extract_address(text, saved_images)
        data['address_am'] = address_am
        data['address'] = address_en
        
        # Extract nationality
        nationality_am, nationality_en = extractor.extract_nationality(text)
        data['nationality_am'] = nationality_am
        data['nationality'] = nationality_en
        
        # Extract FIN (pass phone and ID to prevent contamination)
        # Debug: Show full text for FIN analysis
        print("\n=== DEBUG: PDF Text for FIN ===\n")
        print(text)
        print("\n=== END PDF Text ===\n")
        data['fin'] = extractor.extract_fin(text, saved_images, data.get('phone', ''), data.get('id_number', ''))
        
        # Generate SN from FIN (extract digits only)
        fin_digits = ''.join(filter(str.isdigit, data.get('fin', '')))
        data['sn'] = extractor.generate_sn_from_fin(fin_digits)
    
    doc.close()
    
    # Validate extracted data
    print("\n" + "="*60)
    print("VALIDATING EXTRACTED DATA")
    print("="*60)
    
    validator = FieldValidator(strict_mode=strict_mode)
    is_valid, missing_fields, warnings = validator.validate(data, card_type='both')
    
    # Print validation report
    print(validator.get_validation_report())
    
    # Print final extracted data
    print("\n" + "="*60)
    print("FINAL EXTRACTED DATA:")
    print("="*60)
    for key, value in sorted(data.items()):
        status = "✓" if value else "✗"
        print(f"  {status} {key}: {value}")
    print("="*60 + "\n")
    
    # Raise error if strict mode and validation failed
    if strict_mode and not is_valid:
        error_msg = f"Missing required fields: {validator.get_missing_fields_display()}"
        print(f"\n❌ VALIDATION FAILED: {error_msg}\n")
        raise ValidationError(error_msg, missing_fields)
    
    # Ensure photo path is always set as filename only
    if '_photo_path' not in data or not data['_photo_path']:
        data['_photo_path'] = f"extracted_photo_{unique_id}.png"
    else:
        # Ensure it's just filename, not full path
        data['_photo_path'] = os.path.basename(data['_photo_path'])
    
    return data

if __name__ == "__main__":
    gen = EthiopianIDGenerator()
    data = extract_from_pdf("data/efayda_Natinael Biru Busha.pdf")
    
    gen.generate_front(
        "data/photo_2025-11-11_21-48-06.jpg",
        "extracted_photo.png",
        data,
        "final_front.tiff"
    )
    
    qr_data = f"ID:{data['id_number']},Name:{data['name_en']},DOB:{data['dob']}"
    gen.generate_back(
        "data/photo_2025-11-11_21-47-57.jpg",
        qr_data,
        data,
        "final_back.tiff"
    )
