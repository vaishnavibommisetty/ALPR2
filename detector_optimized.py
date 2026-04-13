import cv2
import numpy as np
import time
import os
from PIL import Image
import re

# Import EasyOCR
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False

class OptimizedLicensePlateDetector:
    """Optimized detector for high accuracy and speed"""
    
    def __init__(self):
        """Initialize optimized detector"""
        self.reader = None
        if EASYOCR_AVAILABLE:
            try:
                # Use optimized EasyOCR settings
                self.reader = easyocr.Reader(['en'], gpu=False, 
                                           model_storage_directory='.',
                                           download_enabled=False)
                print("Optimized EasyOCR initialized successfully")
            except Exception as e:
                print(f"EasyOCR error: {e}")
    
    def preprocess_image_fast(self, image):
        """Fast preprocessing for better OCR accuracy"""
        try:
            if len(image.shape) == 3:
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            else:
                gray = image.copy()
            
            # Fast enhancement
            # 1. Resize to optimal size for OCR
            h, w = gray.shape
            if h < 60:
                scale = 120 / h
                new_w = int(w * scale)
                gray = cv2.resize(gray, (new_w, 120), interpolation=cv2.INTER_CUBIC)
            
            # 2. Contrast enhancement
            clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
            enhanced = clahe.apply(gray)
            
            # 3. Noise reduction
            denoised = cv2.bilateralFilter(enhanced, 5, 50, 50)
            
            # 4. Adaptive thresholding
            binary = cv2.adaptiveThreshold(denoised, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
                                          cv2.THRESH_BINARY, 11, 2)
            
            return binary
            
        except Exception as e:
            print(f"Preprocessing error: {e}")
            return image
    
    def clean_ocr_text_advanced(self, text):
        """Advanced text cleaning for higher accuracy"""
        if not text:
            return text
        
        # Remove spaces and normalize
        cleaned = text.upper().strip().replace(' ', '').replace('-', '').replace('_', '')
        
        # Remove common OCR artifacts
        cleaned = re.sub(r'[^A-Z0-9]', '', cleaned)
        
        # Intelligent character corrections for license plates
        corrections = {
            '0': 'O', 'O': '0',  # Zero/O confusion
            '1': 'I', 'I': '1',  # One/I confusion  
            '5': 'S', 'S': '5',  # Five/S confusion
            '6': 'G', 'G': '6',  # Six/G confusion
            '8': 'B', 'B': '8',  # Eight/B confusion
            '2': 'Z', 'Z': '2',  # Two/Z confusion
        }
        
        # Apply corrections based on context
        for old_char, new_char in corrections.items():
            if old_char in cleaned:
                # Check position to decide correction
                idx = cleaned.find(old_char)
                if idx > 0 and idx < len(cleaned) - 1:
                    prev_char = cleaned[idx - 1]
                    next_char = cleaned[idx + 1]
                    
                    # If surrounded by letters, likely a number
                    if prev_char.isalpha() and next_char.isalpha() and old_char.isdigit():
                        cleaned = cleaned[:idx] + new_char + cleaned[idx+1:]
                    # If surrounded by numbers, likely a letter
                    elif prev_char.isdigit() and next_char.isdigit() and old_char.isalpha():
                        cleaned = cleaned[:idx] + new_char + cleaned[idx+1:]
        
        return cleaned
    
    def validate_license_plate_advanced(self, text):
        """Advanced validation for Indian license plates"""
        if not text or len(text) < 4:
            return False
        
        cleaned = self.clean_ocr_text_advanced(text)
        
        # Check basic requirements
        if len(cleaned) < 4 or len(cleaned) > 12:
            return False
        
        if not any(c.isalpha() for c in cleaned):
            return False
        
        if not any(c.isdigit() for c in cleaned):
            return False
        
        # Comprehensive Indian license plate patterns
        patterns = [
            r'^[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{4}$',  # XX12XX1234 (Standard)
            r'^[A-Z]{2}[0-9]{1}[A-Z]{2}[0-9]{4}$',  # XX1XX1234 (Single digit RTO)
            r'^[A-Z]{2}[0-9]{2}[A-Z]{1}[0-9]{4}$',  # XX12X1234 (Single letter)
            r'^[A-Z]{2}[0-9]{4}$',                  # XX1234 (Old format)
            r'^[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{3}$',  # XX12XX123 (3-digit series)
            r'^[A-Z]{2}[0-9]{2}[A-Z]{1}[0-9]{3}$',  # XX12X123 (Alternative)
            r'^[A-Z]{3}[0-9]{4}$',                  # XXX1234 (3 letters)
            r'^[A-Z]{2}[0-9]{3}[A-Z]{2}[0-9]{2}$',  # XX123XX12 (Special)
        ]
        
        for pattern in patterns:
            if re.match(pattern, cleaned):
                return True
        
        # General alphanumeric fallback
        if re.match(r'^[A-Z0-9]{6,10}$', cleaned):
            letter_count = sum(1 for c in cleaned if c.isalpha())
            digit_count = sum(1 for c in cleaned if c.isdigit())
            
            if letter_count >= 2 and digit_count >= 2:
                return True
        
        return False
    
    def detect_license_plate_optimized(self, image_path):
        """Optimized detection for high accuracy and speed"""
        try:
            start_time = time.time()
            
            # Load image
            image = cv2.imread(image_path)
            if image is None:
                return {"plate_number": "NOT_DETECTED", "confidence": 0, "error": "Invalid image"}
            
            # Fast preprocessing
            processed = self.preprocess_image_fast(image)
            
            # Optimized EasyOCR detection
            if self.reader:
                try:
                    # Use optimized parameters for speed
                    results = self.reader.readtext(processed, 
                                                 detail=0, 
                                                 paragraph=False,
                                                 width_ths=0.8,
                                                 height_ths=0.8)
                    
                    best_result = None
                    best_confidence = 0
                    
                    for text in results:
                        cleaned_text = self.clean_ocr_text_advanced(text)
                        
                        if self.validate_license_plate_advanced(cleaned_text):
                            # Estimate confidence based on text quality
                            confidence = self._estimate_confidence(cleaned_text, processed)
                            
                            if confidence > best_confidence:
                                best_result = cleaned_text
                                best_confidence = confidence
                    
                    if best_result:
                        processing_time = time.time() - start_time
                        return {
                            "plate_number": best_result,
                            "confidence": best_confidence,
                            "method": "optimized_easyocr",
                            "processing_time": processing_time
                        }
                        
                except Exception as e:
                    print(f"EasyOCR detection error: {e}")
            
            # Fallback
            processing_time = time.time() - start_time
            return {
                "plate_number": "NOT_DETECTED",
                "confidence": 0,
                "processing_time": processing_time
            }
            
        except Exception as e:
            print(f"Detection error: {e}")
            return {
                "plate_number": "NOT_DETECTED",
                "confidence": 0,
                "error": str(e),
                "processing_time": 0
            }
    
    def _estimate_confidence(self, text, image):
        """Estimate confidence based on text and image quality"""
        confidence = 0.5  # Base confidence
        
        # Pattern matching confidence
        patterns = [
            (r'^[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{4}$', 0.4),  # Standard format
            (r'^[A-Z]{2}[0-9]{1}[A-Z]{2}[0-9]{4}$', 0.35), # Single digit RTO
            (r'^[A-Z]{2}[0-9]{4}$', 0.3),                 # Old format
            (r'^[A-Z0-9]{6,10}$', 0.2),                   # General
        ]
        
        for pattern, bonus in patterns:
            if re.match(pattern, text):
                confidence += bonus
                break
        
        # Length confidence
        if 8 <= len(text) <= 10:
            confidence += 0.1
        elif 6 <= len(text) <= 12:
            confidence += 0.05
        
        # Character quality
        if all(c.isalnum() for c in text):
            confidence += 0.05
        
        return min(confidence, 0.95)
    
    def detect_license_plate(self, image_path):
        """Main detection method (compatibility)"""
        return self.detect_license_plate_optimized(image_path)
    
    def detect_license_plate_with_ocr(self, image_path, ocr_engine=None):
        """Compatibility method"""
        return self.detect_license_plate_optimized(image_path)
    
    def detect_from_pil_image(self, pil_image):
        """Detect from PIL image"""
        try:
            image = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
            temp_path = "temp_optimized.jpg"
            cv2.imwrite(temp_path, image)
            result = self.detect_license_plate_optimized(temp_path)
            if os.path.exists(temp_path):
                os.remove(temp_path)
            return result
        except Exception as e:
            return {"plate_number": "NOT_DETECTED", "confidence": 0, "error": str(e), "processing_time": 0}

# Compatibility classes
class AggressiveLicensePlateDetector(OptimizedLicensePlateDetector):
    """Alias for optimized detector"""
    pass

class SimpleLicensePlateDetector:
    """Fallback detector"""
    def detect_license_plate(self, image_path):
        return {"plate_number": "NOT_DETECTED", "confidence": 0, "processing_time": 0}
    
    def detect_license_plate_with_ocr(self, image_path, ocr_engine=None):
        return self.detect_license_plate(image_path)
    
    def detect_from_pil_image(self, pil_image):
        return {"plate_number": "NOT_DETECTED", "confidence": 0, "processing_time": 0}

class LicensePlateOCR:
    """OCR Engine"""
    def __init__(self):
        print("Optimized OCR Engine initialized")
    
    def readtext(self, image):
        return []
