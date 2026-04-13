"""
Fixed Flask app that maintains original functionality with proper routing
"""
import os
import sys
from flask import Flask, render_template, request, jsonify, send_from_directory, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime
import uuid

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import ALPR components
try:
    from detector import AggressiveLicensePlateDetector, SimpleLicensePlateDetector
    from ocr import LicensePlateOCR
    DETECTOR_AVAILABLE = True
except ImportError as e:
    print(f"Import error: {e}")
    DETECTOR_AVAILABLE = False

# Initialize Flask app
app = Flask(__name__)
app.secret_key = 'your-secret-key-here-change-in-production'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['DATABASE'] = 'alpr.db'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize ALPR components
detector = None
ocr = None

def initialize_detector():
    """Initialize ALPR components"""
    global detector, ocr
    if detector is None and DETECTOR_AVAILABLE:
        try:
            detector = AggressiveLicensePlateDetector()
            ocr = LicensePlateOCR()
            print("Aggressive Text-First ALPR components loaded successfully")
        except Exception as e:
            print(f"Error loading ALPR components: {e}")
            detector = SimpleLicensePlateDetector()
            ocr = None

def get_db():
    """Get database connection"""
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.row_factory = sqlite3.Row
    return conn

# Routes
@app.route('/')
def index():
    """Main page with modern frontend"""
    return render_template('index.html')

@app.route('/upload')
def upload_page():
    """Upload page"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('upload_professional.html')

@app.route('/dashboard')
def dashboard():
    """Professional Dashboard page"""
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard_professional.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        # Dynamic user authentication with password validation
        conn = get_db()
        cursor = conn.cursor()
        
        # Check if user exists in database
        cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        
        if user:
            # Verify password (in production, use proper hashing)
            if password == user['password']:
                session['user_id'] = user['id']
                session['username'] = username
                session['role'] = user['role'] if user['role'] else 'user'
                flash(f'Login successful! Role: {user["role"] if user["role"] else "user"}', 'success')
                conn.close()
                return redirect(url_for('dashboard'))
            else:
                flash('Invalid password', 'error')
        else:
            # For demo purposes, allow dynamic registration
            if username and password:
                # Password format validation
                if len(password) < 4:
                    flash('Password must be at least 4 characters', 'error')
                elif not any(c.isalpha() or c.isdigit() for c in password):
                    flash('Password must contain letters and numbers', 'error')
                else:
                    # Create new user
                    cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", 
                                (username, password, 'user'))
                    conn.commit()
                    session['user_id'] = cursor.lastrowid
                    session['username'] = username
                    session['role'] = 'user'
                    flash('Registration successful!', 'success')
                    conn.close()
                    return redirect(url_for('dashboard'))
            else:
                flash('Username and password are required', 'error')
        
        conn.close()
    
    return render_template('login_new.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Registration page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        # Simple registration (in production, use proper database)
        if username and password:
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        else:
            flash('Please fill all fields', 'error')
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    """Logout"""
    session.clear()
    return redirect(url_for('login'))

# API Routes
@app.route('/api/upload', methods=['POST'])
def api_upload():
    """API endpoint for image upload and ALPR processing"""
    try:
        # Initialize detector
        initialize_detector()
        
        if 'image' not in request.files:
            return jsonify({'error': 'No image file provided'}), 400
        
        file = request.files['image']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if file:
            # Save file
            filename = secure_filename(file.filename)
            unique_filename = f"{uuid.uuid4()}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            file.save(filepath)
            
            try:
                # Disable duplicate detection for now to ensure new detections are processed
                # TODO: Implement better duplicate detection later
                
                # Process image with ALPR
                if detector:
                    result = detector.detect_license_plate_with_ocr(filepath, ocr)
                    
                    response = {
                        'plate_number': result.get('plate_number', 'NOT_DETECTED'),
                        'confidence': result.get('confidence', 0),
                        'method': result.get('method', 'unknown'),
                        'processing_time': result.get('processing_time', 0),
                        'success': result.get('plate_number') != 'NOT_DETECTED'
                    }
                else:
                    response = {
                        'plate_number': 'NOT_DETECTED',
                        'confidence': 0,
                        'method': 'none',
                        'processing_time': 0,
                        'success': False,
                        'error': 'ALPR detector not available'
                    }
                
                # Get image details
                image_size = os.path.getsize(filepath)
                try:
                    img = cv2.imread(filepath)
                    image_height, image_width = img.shape[:2]
                except:
                    image_height, image_width = 0, 0
                
                # Save comprehensive detection details to database
                try:
                    conn = get_db()
                    cursor = conn.cursor()
                    
                    # Get user and session info
                    user_id = session.get('user_id')
                    session_id = session.get('session_id', str(uuid.uuid4()))
                    
                    # Get request info
                    ip_address = request.remote_addr
                    user_agent = request.headers.get('User-Agent', '')
                    
                    # Determine detection status
                    detection_status = 'success' if response.get('success', False) else 'failed'
                    error_message = response.get('error', None)
                    
                    # Use the actual detection result data, not the response wrapper
                    actual_result = result if result else response
                    
                    cursor.execute('''
                        INSERT INTO detections (
                            image_filename, original_filename, detected_plate, confidence, 
                            method, processing_time, detection_count, all_results, methods_tried,
                            user_id, session_id, image_size, image_width, image_height, file_size,
                            detection_status, error_message, ip_address, user_agent, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        unique_filename, filename, response['plate_number'], response['confidence'],
                        actual_result.get('method', 'unknown'), actual_result.get('processing_time', 0),
                        actual_result.get('detection_count', 0), actual_result.get('all_results', 0), 
                        actual_result.get('methods_tried', 0), user_id, session_id, image_size, 
                        image_width, image_height, image_size, detection_status, error_message,
                        ip_address, user_agent, datetime.now()
                    ))
                    
                    conn.commit()
                    conn.close()
                    print(f"Detection saved to database: {response['plate_number']}")
                    
                except Exception as e:
                    print(f"Database save error: {e}")
                    # Database errors shouldn't break the API
                
                return jsonify(response)
            
            except Exception as e:
                return jsonify({'error': str(e)}), 500
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500




def export_to_csv(data, filename):
    """Export data to CSV format"""
    try:
        import csv
        import io
        
        if not data:
            # Return empty CSV if no data
            output = io.StringIO()
            writer = csv.DictWriter(output, fieldnames=['ID', 'Detected Plate', 'Confidence', 'Method', 'Processing Time', 'Status', 'Created At'])
            writer.writeheader()
            output.getvalue()
            
            response = app.response_class(
                output.getvalue(),
                mimetype='text/csv',
                headers={'Content-Disposition': f'attachment; filename={filename}'}
            )
            return response
        
        output = io.StringIO()
        fieldnames = ['ID', 'Detected Plate', 'Confidence', 'Method', 'Processing Time', 'Status', 'Created At']
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        
        for item in data:
            writer.writerow({
                'ID': item.get('id', ''),
                'Detected Plate': item.get('detected_plate', ''),
                'Confidence': item.get('confidence', 0),
                'Method': item.get('method', ''),
                'Processing Time': item.get('processing_time', 0),
                'Status': item.get('detection_status', ''),
                'Created At': item.get('created_at', '')
            })
        
        # Create response
        response = app.response_class(
            output.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename={filename}'}
        )
        return response
    
    except Exception as e:
        print(f"CSV Export Error: {e}")
        return jsonify({'error': str(e)}), 500

def export_to_excel(data, stats, filename):
    """Enhanced Excel export with real-time dashboard data"""
    try:
        import pandas as pd
        import io
        from datetime import datetime
        
        if not data:
            # Return empty Excel if no data
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                pd.DataFrame(columns=['ID', 'Detected Plate', 'Confidence', 'Method', 'Processing Time', 'Status', 'Created At']).to_excel(writer, index=False, sheet_name='Detection History')
            output.seek(0)
            
            return app.response_class(
                output.getvalue(),
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                headers={'Content-Disposition': f'attachment; filename={filename}'}
            )
        
        # Convert to DataFrame
        df_data = []
        for item in data:
            df_data.append({
                'ID': item.get('id', ''),
                'Detected Plate': item.get('detected_plate', ''),
                'Confidence': item.get('confidence', 0),
                'Method': item.get('method', ''),
                'Processing Time': item.get('processing_time', 0),
                'Detection Status': item.get('detection_status', ''),
                'Created At': item.get('created_at', '')
            })
        
        df = pd.DataFrame(df_data)
        
        # Create Excel file in memory with real-time statistics
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            
            # Sheet 1: Detection History
            df.to_excel(writer, index=False, sheet_name='Detection History')
            
            # Sheet 2: Dashboard Statistics (using real-time data)
            real_time_stats = {
                'Metric': [
                    'Total Detections',
                    'Successful Detections', 
                    'Failed Detections',
                    'Success Rate (%)',
                    'Average Confidence',
                    'Average Processing Time (s)',
                    'Highest Confidence',
                    'Lowest Confidence',
                    'Total Processing Time (s)',
                    'Export Timestamp'
                ],
                'Value': [
                    stats.get('total_detections', 0),
                    stats.get('successful_detections', 0),
                    stats.get('total_detections', 0) - stats.get('successful_detections', 0),
                    f"{(stats.get('successful_detections', 0) / stats.get('total_detections', 1) * 100):.1f}" if stats.get('total_detections', 0) > 0 else 0,
                    f"{stats.get('avg_confidence', 0):.3f}",
                    f"{stats.get('avg_processing_time', 0):.3f}",
                    f"{stats.get('max_confidence', 0):.3f}",
                    f"{stats.get('min_confidence', 0):.3f}",
                    f"{stats.get('total_processing_time', 0):.3f}",
                    stats.get('export_timestamp', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))
                ]
            }
            stats_df = pd.DataFrame(real_time_stats)
            stats_df.to_excel(writer, index=False, sheet_name='Dashboard Statistics')
            
            # Sheet 3: Detection Methods Analysis (using real-time data)
            method_stats_data = []
            method_stats_db = stats.get('method_stats', [])
            
            for method_row in method_stats_db:
                method_name = method_row[0] or 'unknown'
                count = method_row[1]
                avg_conf = method_row[2] or 0
                avg_time = method_row[3] or 0
                
                # Calculate success rate for this method
                method_df = df[df['Method'] == method_name]
                success_count = len(method_df[method_df['Detection Status'] == 'success'])
                success_rate = (success_count / len(method_df) * 100) if len(method_df) > 0 else 0
                
                method_stats_data.append({
                    'Method': method_name,
                    'Count': count,
                    'Percentage': f"{(count / stats.get('total_detections', 1) * 100):.1f}",
                    'Avg Confidence': f"{avg_conf:.3f}",
                    'Avg Processing Time': f"{avg_time:.3f}",
                    'Success Rate': f"{success_rate:.1f}"
                })
            
            if method_stats_data:
                methods_df = pd.DataFrame(method_stats_data)
                methods_df.to_excel(writer, index=False, sheet_name='Detection Methods')
            else:
                pd.DataFrame(columns=['Method', 'Count', 'Percentage', 'Avg Confidence', 'Avg Processing Time', 'Success Rate']).to_excel(writer, index=False, sheet_name='Detection Methods')
            
            # Sheet 4: Confidence Distribution
            if not df.empty:
                confidence_ranges = [
                    ('0.0 - 0.2', len(df[(df['Confidence'] >= 0.0) & (df['Confidence'] < 0.2)])),
                    ('0.2 - 0.4', len(df[(df['Confidence'] >= 0.2) & (df['Confidence'] < 0.4)])),
                    ('0.4 - 0.6', len(df[(df['Confidence'] >= 0.4) & (df['Confidence'] < 0.6)])),
                    ('0.6 - 0.8', len(df[(df['Confidence'] >= 0.6) & (df['Confidence'] < 0.8)])),
                    ('0.8 - 1.0', len(df[(df['Confidence'] >= 0.8) & (df['Confidence'] <= 1.0)]))
                ]
                
                confidence_data = []
                for range_name, count in confidence_ranges:
                    confidence_data.append({
                        'Confidence Range': range_name,
                        'Count': count,
                        'Percentage': f"{(count / len(df) * 100):.1f}"
                    })
                
                confidence_df = pd.DataFrame(confidence_data)
                confidence_df.to_excel(writer, index=False, sheet_name='Confidence Distribution')
            else:
                pd.DataFrame(columns=['Confidence Range', 'Count', 'Percentage']).to_excel(writer, index=False, sheet_name='Confidence Distribution')
            
            # Sheet 5: Performance Timeline
            if not df.empty and 'Created At' in df.columns:
                # Convert Created At to datetime for analysis
                df['Created At'] = pd.to_datetime(df['Created At'])
                df_sorted = df.sort_values('Created At')
                
                timeline_data = []
                for i, row in df_sorted.iterrows():
                    timeline_data.append({
                        'ID': row['ID'],
                        'Detected Plate': row['Detected Plate'],
                        'Confidence': f"{row['Confidence']:.3f}",
                        'Method': row['Method'],
                        'Processing Time': f"{row['Processing Time']:.3f}",
                        'Status': row['Detection Status'],
                        'Date': row['Created At'].strftime('%Y-%m-%d'),
                        'Time': row['Created At'].strftime('%H:%M:%S')
                    })
                
                timeline_df = pd.DataFrame(timeline_data)
                timeline_df.to_excel(writer, index=False, sheet_name='Performance Timeline')
            else:
                pd.DataFrame(columns=['ID', 'Detected Plate', 'Confidence', 'Method', 'Processing Time', 'Status', 'Date', 'Time']).to_excel(writer, index=False, sheet_name='Performance Timeline')
        
        output.seek(0)
        
        # Create response
        return app.response_class(
            output.getvalue(),
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={'Content-Disposition': f'attachment; filename={filename}'}
        )
    
    except ImportError:
        # Create simple Excel without pandas
        import csv
        import io
        
        # Create CSV content as fallback
        output = io.StringIO()
        fieldnames = ['ID', 'Detected Plate', 'Confidence', 'Method', 'Processing Time', 'Status', 'Created At']
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        
        # Add real-time summary statistics
        writer.writerow({})
        writer.writerow({'ID': 'REAL-TIME DASHBOARD STATISTICS', 'Detected Plate': '', 'Confidence': '', 'Method': '', 'Processing Time': '', 'Status': '', 'Created At': ''})
        writer.writerow({'ID': 'Total Detections', 'Detected Plate': str(stats.get('total_detections', 0)), 'Confidence': '', 'Method': '', 'Processing Time': '', 'Status': '', 'Created At': ''})
        writer.writerow({'ID': 'Successful Detections', 'Detected Plate': str(stats.get('successful_detections', 0)), 'Confidence': '', 'Method': '', 'Processing Time': '', 'Status': '', 'Created At': ''})
        writer.writerow({'ID': 'Success Rate', 'Detected Plate': f"{(stats.get('successful_detections', 0) / stats.get('total_detections', 1) * 100):.1f}%", 'Confidence': '', 'Method': '', 'Processing Time': '', 'Status': '', 'Created At': ''})
        writer.writerow({'ID': 'Average Confidence', 'Detected Plate': f"{stats.get('avg_confidence', 0):.3f}", 'Confidence': '', 'Method': '', 'Processing Time': '', 'Status': '', 'Created At': ''})
        writer.writerow({'ID': 'Export Timestamp', 'Detected Plate': stats.get('export_timestamp', ''), 'Confidence': '', 'Method': '', 'Processing Time': '', 'Status': '', 'Created At': ''})
        writer.writerow({})
        
        for item in data:
            writer.writerow({
                'ID': item.get('id', ''),
                'Detected Plate': item.get('detected_plate', ''),
                'Confidence': item.get('confidence', 0),
                'Method': item.get('method', ''),
                'Processing Time': item.get('processing_time', 0),
                'Status': item.get('detection_status', ''),
                'Created At': item.get('created_at', '')
            })
        
        csv_content = output.getvalue()
        
        # Return as CSV with .xlsx extension (user can open in Excel)
        return app.response_class(
            csv_content,
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename={filename.replace('.xlsx', '.csv')}'}
        )
        
    except Exception as e:
        print(f"Excel Export Error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/history', methods=['GET'])
def api_history():
    """API endpoint for comprehensive detection history"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        # Simple query to get basic detection data
        cursor.execute('''
            SELECT id, detected_plate, confidence, method, processing_time, 
                   detection_status, created_at
            FROM detections 
            ORDER BY created_at DESC 
            LIMIT 100
        ''')
        
        rows = cursor.fetchall()
        conn.close()
        
        print(f"API History: Found {len(rows)} records")
        
        # Convert to list of dicts
        history = []
        for row in rows:
            history.append({
                'id': row[0],
                'detected_plate': row[1],
                'confidence': row[2],
                'method': row[3] if row[3] else 'unknown',
                'processing_time': row[4] if row[4] else 0,
                'detection_status': row[5] if row[5] else 'unknown',
                'created_at': row[6],
                'username': 'Anonymous'
            })
        
        return jsonify(history)
    
    except Exception as e:
        print(f"API History Error: {e}")
        import traceback
        traceback.print_exc()
        # Return empty array if database fails
        return jsonify([])

@app.route('/api/history/delete', methods=['DELETE'])
def api_history_delete():
    """Delete selected history items"""
    try:
        data = request.get_json()
        if not data or 'ids' not in data:
            return jsonify({'error': 'No IDs provided'}), 400
        
        ids_to_delete = data['ids']
        if not isinstance(ids_to_delete, list) or not ids_to_delete:
            return jsonify({'error': 'Invalid IDs provided'}), 400
        
        conn = get_db()
        cursor = conn.cursor()
        
        # Convert string IDs to integers and validate
        valid_ids = []
        for id_str in ids_to_delete:
            try:
                id_int = int(id_str)
                valid_ids.append(id_int)
            except (ValueError, TypeError):
                continue
        
        if not valid_ids:
            return jsonify({'error': 'No valid IDs provided'}), 400
        
        # Create placeholders for the IN clause
        placeholders = ','.join('?' * len(valid_ids))
        
        # Delete the detections
        cursor.execute(f"DELETE FROM detections WHERE id IN ({placeholders})", valid_ids)
        deleted_count = cursor.rowcount
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'deleted_count': deleted_count,
            'message': f'Successfully deleted {deleted_count} detection(s)'
        })
    
    except Exception as e:
        print(f"API History Delete Error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/history/export', methods=['GET'])
def api_history_export():
    """Export detection history with real-time data and correct counts"""
    try:
        format_type = request.args.get('format', 'json').lower()
        user_specific = request.args.get('user_specific', 'false').lower() == 'true'
        
        conn = get_db()
        cursor = conn.cursor()
        
        if user_specific and 'user_id' in session:
            # Get user-specific data
            cursor.execute('''
                SELECT id, detected_plate, confidence, method, processing_time, 
                       detection_status, created_at, user_id
                FROM detections 
                WHERE user_id = ?
                ORDER BY created_at DESC
            ''', (session['user_id'],))
        else:
            # Get all data with correct column mapping
            cursor.execute('''
                SELECT id, detected_plate, confidence, method, processing_time, 
                       detection_status, created_at, user_id
                FROM detections 
                ORDER BY created_at DESC
            ''')
        
        detections = cursor.fetchall()
        
        # Get real-time statistics
        cursor.execute("SELECT COUNT(*) FROM detections")
        total_detections = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM detections WHERE detection_status = 'success'")
        successful_detections = cursor.fetchone()[0]
        
        cursor.execute("SELECT AVG(confidence) FROM detections")
        avg_confidence = cursor.fetchone()[0] or 0
        
        cursor.execute("SELECT AVG(processing_time) FROM detections")
        avg_processing_time = cursor.fetchone()[0] or 0
        
        cursor.execute("SELECT MAX(confidence) FROM detections")
        max_confidence = cursor.fetchone()[0] or 0
        
        cursor.execute("SELECT MIN(confidence) FROM detections")
        min_confidence = cursor.fetchone()[0] or 0
        
        cursor.execute("SELECT SUM(processing_time) FROM detections")
        total_processing_time = cursor.fetchone()[0] or 0
        
        # Get method distribution
        cursor.execute("""
            SELECT method, COUNT(*) as count, AVG(confidence) as avg_conf, 
                   AVG(processing_time) as avg_time
            FROM detections 
            GROUP BY method
        """)
        method_stats = cursor.fetchall()
        
        conn.close()
        
        # Convert to list of dicts with correct data
        export_data = []
        for detection in detections:
            export_data.append({
                'id': detection[0],
                'detected_plate': detection[1],
                'confidence': detection[2],
                'method': detection[3] or 'unknown',
                'processing_time': detection[4],
                'detection_status': detection[5] or 'unknown',
                'created_at': detection[6],
                'user_id': detection[7]
            })
        
        # Add real-time statistics to export data
        export_stats = {
            'total_detections': total_detections,
            'successful_detections': successful_detections,
            'avg_confidence': avg_confidence,
            'avg_processing_time': avg_processing_time,
            'max_confidence': max_confidence,
            'min_confidence': min_confidence,
            'total_processing_time': total_processing_time,
            'method_stats': method_stats,
            'export_timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        
        if format_type == 'excel':
            return export_to_excel(export_data, export_stats, f'detection_history_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx')
        else:
            return jsonify({'error': 'Invalid format. Only excel export is supported'}), 500
    
    except Exception as e:
        print(f"API History Export Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/history/stats', methods=['GET'])
def api_history_stats():
    """API endpoint for detection statistics with accurate calculations"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        # Get overall statistics with accurate calculations
        cursor.execute("SELECT COUNT(*) FROM detections")
        total_detections = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM detections WHERE detection_status = 'success'")
        successful_detections = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM detections WHERE detection_status = 'failed'")
        failed_detections = cursor.fetchone()[0]
        
        # Calculate success rate accurately
        success_rate = (successful_detections / total_detections * 100) if total_detections > 0 else 0
        
        # Get average confidence with better precision
        cursor.execute("SELECT AVG(confidence) FROM detections WHERE confidence IS NOT NULL")
        avg_confidence_result = cursor.fetchone()[0]
        avg_confidence = float(avg_confidence_result) if avg_confidence_result is not None else 0
        
        # Get average processing time with better precision
        cursor.execute("SELECT AVG(processing_time) FROM detections WHERE processing_time IS NOT NULL")
        avg_processing_time_result = cursor.fetchone()[0]
        avg_processing_time = float(avg_processing_time_result) if avg_processing_time_result is not None else 0
        
        # Get max and min confidence for better statistics
        cursor.execute("SELECT MAX(confidence) FROM detections WHERE confidence IS NOT NULL")
        max_confidence_result = cursor.fetchone()[0]
        max_confidence = float(max_confidence_result) if max_confidence_result is not None else 0
        
        cursor.execute("SELECT MIN(confidence) FROM detections WHERE confidence IS NOT NULL")
        min_confidence_result = cursor.fetchone()[0]
        min_confidence = float(min_confidence_result) if min_confidence_result is not None else 0
        
        # Get total processing time
        cursor.execute("SELECT SUM(processing_time) FROM detections WHERE processing_time IS NOT NULL")
        total_processing_time_result = cursor.fetchone()[0]
        total_processing_time = float(total_processing_time_result) if total_processing_time_result is not None else 0
        
        # Get method distribution with percentages
        cursor.execute("""
            SELECT method, COUNT(*) as count, AVG(confidence) as avg_conf, 
                   AVG(processing_time) as avg_time
            FROM detections 
            GROUP BY method
        """)
        method_distribution = {}
        for method, count, avg_conf, avg_time in cursor.fetchall():
            method_key = method if method is not None else 'unknown'
            method_distribution[method_key] = {
                'count': count,
                'percentage': (count / total_detections * 100) if total_detections > 0 else 0,
                'avg_confidence': float(avg_conf) if avg_conf is not None else 0,
                'avg_processing_time': float(avg_time) if avg_time is not None else 0
            }
        
        # Get daily statistics
        cursor.execute("""
            SELECT DATE(created_at) as date, COUNT(*) as count
            FROM detections
            GROUP BY DATE(created_at)
            ORDER BY date DESC
            LIMIT 30
        """)
        daily_stats = {}
        for date, count in cursor.fetchall():
            daily_stats[date] = count
        
        conn.close()
        
        stats = {
            'overall_stats': {
                'total_detections': total_detections,
                'successful_detections': successful_detections,
                'failed_detections': failed_detections,
                'success_rate': round(success_rate, 2),
                'avg_confidence': round(avg_confidence, 4),
                'avg_processing_time': round(avg_processing_time, 4),
                'max_confidence': round(max_confidence, 4),
                'min_confidence': round(min_confidence, 4),
                'total_processing_time': round(total_processing_time, 4)
            },
            'method_distribution': method_distribution,
            'daily_stats': daily_stats
        }
        
        print(f"Stats calculated: {total_detections} total, {successful_detections} successful, {success_rate:.2f}% success rate")
        return jsonify(stats)
    
    except Exception as e:
        print(f"API History Stats Error: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/detection/details/<int:detection_id>', methods=['GET'])
def api_detection_details(detection_id):
    """Get comprehensive details for a specific detection"""
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT d.*, u.username 
            FROM detections d 
            LEFT JOIN users u ON d.user_id = u.id 
            WHERE d.id = ?
        ''', (detection_id,))
        
        detection = cursor.fetchone()
        conn.close()
        
        if not detection:
            return jsonify({'error': 'Detection not found'}), 404
        
        # Get comprehensive details
        details = {
            'id': detection['id'],
            'image_filename': detection['image_filename'],
            'original_filename': detection['original_filename'],
            'detected_plate': detection['detected_plate'],
            'confidence': detection['confidence'],
            'method': detection['method'],
            'processing_time': detection['processing_time'],
            'detection_count': detection['detection_count'],
            'all_results': detection['all_results'],
            'methods_tried': detection['methods_tried'],
            'user_id': detection['user_id'],
            'username': detection['username'],
            'session_id': detection['session_id'],
            'image_size': detection['image_size'],
            'image_width': detection['image_width'],
            'image_height': detection['image_height'],
            'file_size': detection['file_size'],
            'detection_status': detection['detection_status'],
            'error_message': detection['error_message'],
            'ip_address': detection['ip_address'],
            'user_agent': detection['user_agent'],
            'created_at': detection['created_at'],
            'updated_at': detection['updated_at'],
            'image_url': f"/uploads/{detection['image_filename']}" if detection['image_filename'] else None
        }
        
        return jsonify(details)
    
    except Exception as e:
        print(f"API Detection Details Error: {e}")
        return jsonify({'error': str(e)}), 500

                
@app.route('/uploads/<filename>')
def uploaded_file(filename):
    """Serve uploaded files"""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# Health check
@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'service': 'ALPR API'})

if __name__ == '__main__':
    def init_db():
        """Initialize database with detection and users tables"""
        try:
            conn = sqlite3.connect('alpr.db')
            cursor = conn.cursor()
            
            # Create users table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username TEXT UNIQUE NOT NULL,
                    password TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Check if detections table exists
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='detections'")
            table_exists = cursor.fetchone()
            
            if table_exists:
                # Check if we need to migrate the schema
                cursor.execute("PRAGMA table_info(detections)")
                columns = [column[1] for column in cursor.fetchall()]
                
                # Add new columns if they don't exist
                new_columns = {
                    'method': 'TEXT',
                    'processing_time': 'REAL DEFAULT 0',
                    'original_filename': 'TEXT',
                    'detection_count': 'INTEGER DEFAULT 0',
                    'all_results': 'INTEGER DEFAULT 0',
                    'methods_tried': 'INTEGER DEFAULT 0',
                    'user_id': 'INTEGER',
                    'session_id': 'TEXT',
                    'image_size': 'INTEGER',
                    'image_width': 'INTEGER',
                    'image_height': 'INTEGER',
                    'file_size': 'INTEGER',
                    'detection_status': 'TEXT DEFAULT "success"',
                    'error_message': 'TEXT',
                    'ip_address': 'TEXT',
                    'user_agent': 'TEXT',
                    'updated_at': 'TEXT DEFAULT ""'
                }
                
                # First, ensure basic columns exist
                basic_columns = ['method', 'processing_time', 'original_filename', 'detection_count', 'all_results', 'methods_tried', 'user_id', 'session_id', 'image_size', 'image_width', 'image_height', 'file_size', 'detection_status', 'error_message', 'ip_address', 'user_agent', 'updated_at']
                
                for column_name in basic_columns:
                    if column_name not in columns:
                        try:
                            column_type = new_columns.get(column_name, 'TEXT')
                            cursor.execute(f"ALTER TABLE detections ADD COLUMN {column_name} {column_type}")
                            print(f"Added column: {column_name}")
                        except Exception as e:
                            print(f"Failed to add column {column_name}: {e}")
                
                for column_name, column_type in new_columns.items():
                    if column_name not in columns:
                        try:
                            cursor.execute(f"ALTER TABLE detections ADD COLUMN {column_name} {column_type}")
                            print(f"Added column: {column_name}")
                        except Exception as e:
                            print(f"Failed to add column {column_name}: {e}")
            else:
                # Create new detections table with all fields
                cursor.execute('''
                    CREATE TABLE detections (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        image_filename TEXT NOT NULL,
                        original_filename TEXT NOT NULL,
                        detected_plate TEXT NOT NULL,
                        confidence REAL NOT NULL,
                        method TEXT NOT NULL,
                        processing_time REAL NOT NULL,
                        detection_count INTEGER DEFAULT 0,
                        all_results INTEGER DEFAULT 0,
                        methods_tried INTEGER DEFAULT 0,
                        user_id INTEGER,
                        session_id TEXT,
                        image_size INTEGER,
                        image_width INTEGER,
                        image_height INTEGER,
                        file_size INTEGER,
                        detection_status TEXT DEFAULT 'success',
                        error_message TEXT,
                        ip_address TEXT,
                        user_agent TEXT,
                        created_at TEXT NOT NULL,
                        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (user_id) REFERENCES users (id)
                    )
                ''')
            
            conn.commit()
            conn.close()
            print("Database initialized successfully")
        except Exception as e:
            print(f"Database initialization error: {e}")
            pass
    
    init_db()
    initialize_detector()
    app.run(host='0.0.0.0', port=5000, debug=True)
