import cv2
import numpy as np
import time
import os
from typing import List, Dict, Tuple, Optional
from PIL import Image
import hashlib
from datetime import datetime, timedelta
from collections import defaultdict

# Import EasyOCR if available
try:
    import easyocr
    EASYOCR_AVAILABLE = True
except ImportError:
    EASYOCR_AVAILABLE = False
    print("EasyOCR not available. Install with: pip install easyocr")

# Import OpenCV OCR if available
try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False
    print("Tesseract not available. Install with: pip install pytesseract")

class DetectionResult:
    """Result of license plate detection"""
    def __init__(self, plate_text: str, confidence: float, method: str):
        self.plate_text = plate_text
        self.confidence = confidence
        self.method = method

class AggressiveLicensePlateDetector:
    """Aggressive License Plate Detector with multiple detection methods"""
    
    def __init__(self):
        """Initialize the detector"""
        self.detection_cache = {}
        self.duplicate_threshold = 0.95
        
        # Initialize OCR engines
        if EASYOCR_AVAILABLE:
            try:
                self.reader = easyocr.Reader(['en'], gpu=False)
                print("EasyOCR initialized successfully")
            except Exception as e:
                print(f"EasyOCR initialization error: {e}")
                self.reader = None
        else:
            self.reader = None
            
        # Initialize Tesseract as class attribute
        self.pytesseract_available = False
        self.pytesseract = None
        
        if TESSERACT_AVAILABLE:
            try:
                # Try common Tesseract installation paths
                tesseract_paths = [
                    r'C:\Program Files\Tesseract-OCR\tesseract.exe',
                    r'C:\Program Files (x86)\Tesseract-OCR\tesseract.exe',
                    r'C:\Users\VAISHNAVI\AppData\Local\Tesseract-OCR\tesseract.exe',
                    'tesseract'  # System PATH
                ]
                
                tesseract_found = False
                for path in tesseract_paths:
                    try:
                        pytesseract.pytesseract.tesseract_cmd = path
                        # Test if Tesseract is accessible
                        version = pytesseract.get_tesseract_version()
                        print(f"Tesseract initialized successfully at: {path}")
                        print(f"Tesseract version: {version}")
                        self.pytesseract = pytesseract
                        self.pytesseract_available = True
                        tesseract_found = True
                        break
                    except:
                        continue
                
                if not tesseract_found:
                    print("Tesseract not found in common locations")
                    self.pytesseract = None
                    self.pytesseract_available = False
                    
            except Exception as e:
                print(f"Tesseract initialization error: {e}")
                self.pytesseract = None
                self.pytesseract_available = False
    
    def preprocess_image(self, image):
        """Enhanced preprocessing for better detection"""
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Apply histogram equalization
            equalized = cv2.equalizeHist(gray)
            
            # Apply bilateral filter for noise reduction
            filtered = cv2.bilateralFilter(equalized, 9, 75, 75)
            
            # Apply sharpening
            kernel = np.array([[-1,-1,-1], [-1,8,-1], [-1,-1,-1]])
            sharpened = cv2.filter2D(filtered, -1, kernel)
            
            return sharpened
            
        except Exception as e:
            print(f"Preprocessing error: {e}")
            return image
    
    def direct_text_detection(self, image):
        """Enhanced direct text detection with EasyOCR"""
        try:
            # Use EasyOCR for direct text detection
            if self.reader:
                # Try multiple configurations
                configurations = [
                    {'detail': 0, 'width_ths': 0.8, 'height_ths': 0.8, 'mag_ratio': 2.0},
                    {'detail': 0, 'width_ths': 1.0, 'height_ths': 0.8, 'mag_ratio': 1.5},
                    {'detail': 0, 'width_ths': 0.8, 'height_ths': 1.0, 'mag_ratio': 2.5},
                ]
                
                best_result = None
                best_confidence = 0
                
                for config in configurations:
                    try:
                        results = self.reader.readtext(image, **config)
                        
                        for (bbox, text, prob) in results:
                            # Clean and validate text
                            cleaned_text = self._clean_ocr_text(text)
                            
                            if self.validate_license_plate(cleaned_text) and prob > best_confidence:
                                best_result = cleaned_text
                                best_confidence = prob
                    
                    except Exception as e:
                        continue
                
                return best_result
            
            return None
            
        except Exception as e:
            print(f"Direct text detection error: {e}")
            return None
    
    def _clean_ocr_text(self, text: str) -> str:
        """Clean OCR text with character corrections"""
        if not text:
            return text
        
        # Common OCR corrections for license plates
        corrections = {
            '0': 'O', 'O': '0',  # Zero/O confusion
            '1': 'I', 'I': '1',  # One/I confusion
            '5': 'S', 'S': '5',  # Five/S confusion
            '6': 'G', 'G': '6',  # Six/G confusion
            '8': 'B', 'B': '8',  # Eight/B confusion
            '2': 'Z', 'Z': '2',  # Two/Z confusion
        }
        
        # Apply corrections based on context
        cleaned = text.upper().strip()
        
        # Remove common OCR artifacts
        cleaned = cleaned.replace(' ', '').replace('-', '').replace('_', '').replace('.', '')
        
        # Apply intelligent corrections
        for old_char, new_char in corrections.items():
            # Only replace if it makes sense in license plate context
            if old_char in cleaned:
                # Check surrounding characters to make decision
                char_index = cleaned.find(old_char)
                if char_index >= 0:
                    # Simple heuristic: numbers usually surrounded by letters and vice versa
                    if char_index > 0 and char_index < len(cleaned) - 1:
                        prev_char = cleaned[char_index - 1]
                        next_char = cleaned[char_index + 1]
                        
                        # If surrounded by letters, likely a number
                        if prev_char.isalpha() and next_char.isalpha() and old_char.isdigit():
                            cleaned = cleaned.replace(old_char, new_char, 1)
                        # If surrounded by numbers, likely a letter
                        elif prev_char.isdigit() and next_char.isdigit() and old_char.isalpha():
                            cleaned = cleaned.replace(old_char, new_char, 1)
        
        return cleaned
    
    def tesseract_detection(self, image):
        """Tesseract OCR detection"""
        try:
            if self.pytesseract_available and self.pytesseract:
                # Configure Tesseract for license plates
                custom_config = r'--oem 3 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
                text = self.pytesseract.image_to_string(image, config=custom_config)
                text = text.strip().replace(' ', '').replace('\n', '').replace('\r', '')
                
                if self.validate_license_plate(text):
                    return text
            
            return None
            
        except Exception as e:
            print(f"Tesseract detection error: {e}")
            return None
    
    def contour_based_detection(self, image):
        """Contour-based license plate detection"""
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Apply bilateral filter
            bilateral = cv2.bilateralFilter(gray, 11, 17, 17)
            
            # Edge detection
            edged = cv2.Canny(bilateral, 30, 200)
            
            # Find contours
            contours, _ = cv2.findContours(edged.copy(), cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
            
            # Sort contours by area
            contours = sorted(contours, key=cv2.contourArea, reverse=True)[:10]
            
            # Find potential license plate candidates
            for contour in contours:
                approx = cv2.approxPolyDP(contour, 0.018 * cv2.arcLength(contour, True), True)
                
                if len(approx) == 4:  # Rectangle shape
                    x, y, w, h = cv2.boundingRect(approx)
                    
                    # Aspect ratio check for license plates
                    aspect_ratio = w / float(h)
                    if 2.0 <= aspect_ratio <= 5.0:
                        # Extract potential plate region
                        plate_region = gray[y:y+h, x:x+w]
                        
                        # Apply OCR to the region
                        if self.reader:
                            results = self.reader.readtext(plate_region)
                            for (bbox, text, prob) in results:
                                if self.validate_license_plate(text):
                                    return text
                        
                        # Try Tesseract on the region
                        if self.pytesseract_available and self.pytesseract:
                            custom_config = r'--oem 3 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
                            text = self.pytesseract.image_to_string(plate_region, config=custom_config)
                            text = text.strip().replace(' ', '').replace('\n', '').replace('\r', '')
                            if self.validate_license_plate(text):
                                return text
            
            return None
            
        except Exception as e:
            print(f"Contour-based detection error: {e}")
            return None
    
    def multi_angle_detection(self, image):
        """Multi-angle detection for tilted plates"""
        try:
            angles = [-15, -10, -5, 0, 5, 10, 15]
            h, w = image.shape[:2]
            center = (w // 2, h // 2)
            
            for angle in angles:
                # Rotate image
                M = cv2.getRotationMatrix2D(center, angle, 1.0)
                rotated = cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
                
                # Try EasyOCR on rotated image
                if self.reader:
                    results = self.reader.readtext(rotated)
                    for (bbox, text, prob) in results:
                        if self.validate_license_plate(text) and prob > 0.5:
                            return text
                
                # Try Tesseract on rotated image
                if self.pytesseract_available and self.pytesseract:
                    custom_config = r'--oem 3 --psm 6 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
                    text = self.pytesseract.image_to_string(rotated, config=custom_config)
                    text = text.strip().replace(' ', '').replace('\n', '').replace('\r', '')
                    if self.validate_license_plate(text):
                        return text
            
            return None
            
        except Exception as e:
            print(f"Multi-angle detection error: {e}")
            return None
    
    def validate_license_plate(self, text: str) -> bool:
        """Enhanced license plate validation with multiple patterns"""
        if not text or len(text) < 4:
            return False
        
        # Remove common OCR errors and normalize
        cleaned_text = text.replace(' ', '').replace('-', '').replace('_', '').replace('.', '').upper()
        
        # Check for alphanumeric characters
        if not any(c.isalpha() for c in cleaned_text):
            return False
        
        if not any(c.isdigit() for c in cleaned_text):
            return False
        
        # Check length (typical license plates are 6-12 characters)
        if len(cleaned_text) < 4 or len(cleaned_text) > 12:
            return False
        
        # Enhanced pattern matching for Indian license plates
        import re
        
        # Pattern 1: XX12XX1234 (e.g., MH12AB1234) - Standard Indian format
        if re.match(r'^[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{4}$', cleaned_text):
            return True
        
        # Pattern 2: XX1XX1234 (e.g., MH1AB1234) - Single digit RTO
        if re.match(r'^[A-Z]{2}[0-9]{1}[A-Z]{2}[0-9]{4}$', cleaned_text):
            return True
        
        # Pattern 3: XX12X1234 (e.g., MH12A1234) - Single letter series
        if re.match(r'^[A-Z]{2}[0-9]{2}[A-Z]{1}[0-9]{4}$', cleaned_text):
            return True
        
        # Pattern 4: XX1234 (e.g., MH1234) - Old format
        if re.match(r'^[A-Z]{2}[0-9]{4}$', cleaned_text):
            return True
        
        # Pattern 5: XX12XX123 (e.g., MH12AB123) - 3-digit series
        if re.match(r'^[A-Z]{2}[0-9]{2}[A-Z]{2}[0-9]{3}$', cleaned_text):
            return True
        
        # Pattern 6: Commercial vehicles (e.g., MH12U1234)
        if re.match(r'^[A-Z]{2}[0-9]{2}[A-Z]{1}[0-9]{4}$', cleaned_text):
            return True
        
        # Pattern 7: General alphanumeric pattern (fallback)
        if re.match(r'^[A-Z0-9]{6,10}$', cleaned_text):
            # Additional validation: reasonable character distribution
            letter_count = sum(1 for c in cleaned_text if c.isalpha())
            digit_count = sum(1 for c in cleaned_text if c.isdigit())
            
            # Should have at least 2 letters and 2 numbers
            if letter_count >= 2 and digit_count >= 2:
                return True
        
        return False
    
    def _get_image_hash(self, image: np.ndarray) -> str:
        """Get hash of image for duplicate detection"""
        try:
            # Convert to grayscale for hashing
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Resize to standard size for consistent hashing
            resized = cv2.resize(gray, (64, 64))
            
            # Calculate hash
            hash_str = hashlib.md5(resized.tobytes()).hexdigest()
            return hash_str
            
        except Exception as e:
            print(f"Error calculating image hash: {e}")
            return ""
    
    def _is_duplicate(self, image_hash: str) -> bool:
        """Check if image is a duplicate"""
        try:
            current_time = datetime.now()
            
            # Clean old cache entries
            expired_keys = []
            for key, value in self.detection_cache.items():
                if current_time - value['timestamp'] > timedelta(minutes=5):
                    expired_keys.append(key)
            
            for key in expired_keys:
                del self.detection_cache[key]
            
            # Check for duplicate
            for cached_hash, data in self.detection_cache.items():
                if image_hash == cached_hash:
                    return True
            
            return False
            
        except Exception as e:
            print(f"Error checking duplicate: {e}")
            return False
    
    def detect_license_plate(self, image_path: str) -> Dict:
        """Enhanced license plate detection using multiple methods"""
        try:
            start_time = time.time()
            
            # Load image
            image = cv2.imread(image_path)
            if image is None:
                return {"plate_number": "NOT_DETECTED", "confidence": 0, "error": "Invalid image"}
            
            # Check for duplicates
            image_hash = self._get_image_hash(image)
            if self._is_duplicate(image_hash):
                return {"plate_number": "DUPLICATE", "confidence": 0, "error": "Duplicate detection"}
            
            # Preprocess image
            processed_image = self.preprocess_image(image)
            
            # Method 1: Direct text detection with EasyOCR
            plate_text = self.direct_text_detection(processed_image)
            if plate_text and self.validate_license_plate(plate_text):
                processing_time = time.time() - start_time
                return {
                    "plate_number": plate_text,
                    "confidence": 0.9,
                    "method": "direct_text_detection",
                    "processing_time": processing_time,
                    "detection_count": 1
                }
            
            # Method 2: Tesseract OCR fallback
            if self.pytesseract_available:
                plate_text = self.tesseract_detection(processed_image)
                if plate_text and self.validate_license_plate(plate_text):
                    processing_time = time.time() - start_time
                    return {
                        "plate_number": plate_text,
                        "confidence": 0.8,
                        "method": "tesseract_ocr",
                        "processing_time": processing_time,
                        "detection_count": 2
                    }
            
            # Method 3: Contour-based detection
            plate_text = self.contour_based_detection(image)
            if plate_text and self.validate_license_plate(plate_text):
                processing_time = time.time() - start_time
                return {
                    "plate_number": plate_text,
                    "confidence": 0.7,
                    "method": "contour_detection",
                    "processing_time": processing_time,
                    "detection_count": 3
                }
            
            # Method 4: Multiple angle detection
            plate_text = self.multi_angle_detection(processed_image)
            if plate_text and self.validate_license_plate(plate_text):
                processing_time = time.time() - start_time
                return {
                    "plate_number": plate_text,
                    "confidence": 0.6,
                    "method": "multi_angle_detection",
                    "processing_time": processing_time,
                    "detection_count": 4
                }
            
            # Fallback: Return not detected
            processing_time = time.time() - start_time
            return {
                "plate_number": "NOT_DETECTED", 
                "confidence": 0, 
                "processing_time": processing_time,
                "detection_count": 0
            }
            
        except Exception as e:
            print(f"Detection error: {e}")
            return {
                "plate_number": "NOT_DETECTED",
                "confidence": 0,
                "error": str(e),
                "processing_time": 0,
                "detection_count": 0
            }
    
    def detect_license_plate_with_ocr(self, image_path: str, ocr_engine=None) -> Dict:
        """Detect license plate with OCR engine"""
        return self.detect_license_plate(image_path)
    
    def detect_from_pil_image(self, pil_image: Image.Image) -> Dict:
        """Detect license plate from PIL Image"""
        try:
            # Convert PIL to OpenCV format
            image = cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
            
            # Save temporary image
            temp_path = "temp_detection.jpg"
            cv2.imwrite(temp_path, image)
            
            # Detect using main method
            result = self.detect_license_plate(temp_path)
            
            # Clean up
            if os.path.exists(temp_path):
                os.remove(temp_path)
            
            return result
            
        except Exception as e:
            print(f"Error detecting from PIL image: {e}")
            return {
                "plate_number": "NOT_DETECTED",
                "confidence": 0,
                "error": str(e),
                "processing_time": 0,
                "detection_count": 0
            }

class SimpleLicensePlateDetector:
    """Simple License Plate Detector as fallback"""
    
    def __init__(self):
        """Initialize simple detector"""
        pass
    
    def detect_license_plate(self, image_path: str) -> Dict:
        """Simple detection method"""
        return {
            "plate_number": "NOT_DETECTED",
            "confidence": 0,
            "method": "simple_fallback",
            "processing_time": 0,
            "detection_count": 0
        }
    
    def detect_license_plate_with_ocr(self, image_path: str, ocr_engine=None) -> Dict:
        """Simple detection with OCR"""
        return self.detect_license_plate(image_path)
    
    def detect_from_pil_image(self, pil_image: Image.Image) -> Dict:
        """Simple detection from PIL image"""
        return {
            "plate_number": "NOT_DETECTED",
            "confidence": 0,
            "method": "simple_fallback",
            "processing_time": 0,
            "detection_count": 0
        }

class LicensePlateOCR:
    """License Plate OCR Engine"""
    
    def __init__(self):
        """Initialize OCR engine"""
        self.reader = None
        if EASYOCR_AVAILABLE:
            try:
                self.reader = easyocr.Reader(['en'], gpu=False)
                print("OCR Engine initialized successfully")
            except Exception as e:
                print(f"OCR Engine initialization error: {e}")
    
    def readtext(self, image):
        """Read text from image"""
        if self.reader:
            return self.reader.readtext(image)
        return []

# Main detector class for compatibility
class LicensePlateDetector:
    """Main License Plate Detector"""
    
    def __init__(self):
        """Initialize detector"""
        try:
            self.detector = AggressiveLicensePlateDetector()
            print("Aggressive License Plate Detector initialized successfully")
        except Exception as e:
            print(f"Error initializing aggressive detector: {e}")
            self.detector = SimpleLicensePlateDetector()
    
    def detect_license_plate(self, image_path: str) -> Dict:
        """Detect license plate"""
        return self.detector.detect_license_plate(image_path)
    
    def detect_license_plate_with_ocr(self, image_path: str, ocr_engine=None) -> Dict:
        """Detect license plate with OCR"""
        return self.detector.detect_license_plate_with_ocr(image_path, ocr_engine)
    
    def detect_from_pil_image(self, pil_image: Image.Image) -> Dict:
        """Detect license plate from PIL image"""
        return self.detector.detect_from_pil_image(pil_image)
