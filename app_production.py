#!/usr/bin/env python3
"""
Production-ready ALPR Application
Optimized for deployment with reduced dependencies and disk space efficiency
"""

import os
import sys
from flask import Flask, request, jsonify, session, render_template, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import sqlite3
import json
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask App
app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')

# Database Configuration
DATABASE_PATH = os.environ.get('DATABASE_PATH', 'alpr.db')
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{DATABASE_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize Database
db = SQLAlchemy(app)

# Database Models
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Detection(db.Model):
    __tablename__ = 'detections'
    id = db.Column(db.Integer, primary_key=True)
    detected_plate = db.Column(db.String(20), nullable=False)
    confidence = db.Column(db.Float, nullable=False)
    method = db.Column(db.String(50), nullable=True)
    processing_time = db.Column(db.Float, nullable=True)
    detection_status = db.Column(db.String(20), default='unknown')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    image_path = db.Column(db.String(255), nullable=True)

def get_db():
    """Get database connection"""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize database"""
    with app.app_context():
        db.create_all()
    logger.info("Database initialized successfully")

# Routes
@app.route('/')
def index():
    """Home page"""
    return render_template('login_new.html')

@app.route('/dashboard')
def dashboard():
    """Main dashboard"""
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('dashboard_professional.html')

@app.route('/upload')
def upload():
    """Upload page"""
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('upload.html')

@app.route('/register')
def register():
    """Registration page"""
    return render_template('register.html')

@app.route('/api/upload', methods=['POST'])
def api_upload():
    """Upload API endpoint"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        if 'image' not in request.files:
            return jsonify({'error': 'No image file provided'}), 400
        
        file = request.files['image']
        if file.filename == '':
            return jsonify({'error': 'No image file selected'}), 400
        
        # Save file
        filename = f"upload_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
        filepath = os.path.join('uploads', filename)
        
        # Ensure uploads directory exists
        os.makedirs('uploads', exist_ok=True)
        file.save(filepath)
        
        # Simulate detection (replace with actual ALPR logic)
        detection_result = {
            'detected_plate': 'DEMO123',
            'confidence': 0.85,
            'method': 'text_first',
            'processing_time': 0.5,
            'detection_status': 'success',
            'image_path': filepath
        }
        
        # Save to database
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO detections 
            (detected_plate, confidence, method, processing_time, detection_status, user_id, image_path, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            detection_result['detected_plate'],
            detection_result['confidence'],
            detection_result['method'],
            detection_result['processing_time'],
            detection_result['detection_status'],
            session['user_id'],
            detection_result['image_path'],
            datetime.now()
        ))
        conn.commit()
        conn.close()
        
        logger.info(f"Detection saved: {detection_result['detected_plate']}")
        
        return jsonify({
            'success': True,
            'detection': detection_result
        })
        
    except Exception as e:
        logger.error(f"Upload error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/history', methods=['GET'])
def api_history():
    """History API endpoint"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT id, detected_plate, confidence, method, processing_time, 
                   detection_status, created_at
            FROM detections 
            WHERE user_id = ?
            ORDER BY created_at DESC 
            LIMIT 100
        ''', (session['user_id'],))
        
        rows = cursor.fetchall()
        conn.close()
        
        history = []
        for row in rows:
            history.append({
                'id': row[0],
                'detected_plate': row[1],
                'confidence': row[2],
                'method': row[3] or 'unknown',
                'processing_time': row[4] or 0,
                'detection_status': row[5] or 'unknown',
                'created_at': row[6]
            })
        
        return jsonify(history)
    
    except Exception as e:
        logger.error(f"History API error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/history/stats', methods=['GET'])
def api_history_stats():
    """Statistics API endpoint"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        # Get user-specific statistics
        cursor.execute('''
            SELECT COUNT(*) FROM detections WHERE user_id = ?
        ''', (session['user_id'],))
        total_detections = cursor.fetchone()[0]
        
        cursor.execute('''
            SELECT COUNT(*) FROM detections 
            WHERE user_id = ? AND detection_status = 'success'
        ''', (session['user_id'],))
        successful_detections = cursor.fetchone()[0]
        
        cursor.execute('''
            SELECT AVG(confidence) FROM detections 
            WHERE user_id = ? AND confidence IS NOT NULL
        ''', (session['user_id'],))
        avg_confidence_result = cursor.fetchone()[0]
        avg_confidence = float(avg_confidence_result) if avg_confidence_result is not None else 0
        
        cursor.execute('''
            SELECT AVG(processing_time) FROM detections 
            WHERE user_id = ? AND processing_time IS NOT NULL
        ''', (session['user_id'],))
        avg_processing_time_result = cursor.fetchone()[0]
        avg_processing_time = float(avg_processing_time_result) if avg_processing_time_result is not None else 0
        
        # Calculate success rate
        success_rate = (successful_detections / total_detections * 100) if total_detections > 0 else 0
        
        conn.close()
        
        stats = {
            'overall_stats': {
                'total_detections': total_detections,
                'successful_detections': successful_detections,
                'success_rate': round(success_rate, 2),
                'avg_confidence': round(avg_confidence, 4),
                'avg_processing_time': round(avg_processing_time, 4)
            }
        }
        
        logger.info(f"Stats calculated: {total_detections} total, {successful_detections} successful, {success_rate:.2f}% success rate")
        return jsonify(stats)
    
    except Exception as e:
        logger.error(f"Stats API error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/history/delete', methods=['DELETE'])
def api_history_delete():
    """Delete history API endpoint"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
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
        
        # Delete the detections (user-specific)
        cursor.execute(f'''
            DELETE FROM detections 
            WHERE id IN ({placeholders}) AND user_id = ?
        ''', valid_ids + [session['user_id']])
        deleted_count = cursor.rowcount
        conn.commit()
        conn.close()
        
        return jsonify({
            'success': True,
            'deleted_count': deleted_count,
            'message': f'Successfully deleted {deleted_count} detection(s)'
        })
    
    except Exception as e:
        logger.error(f"Delete API error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/history/export', methods=['GET'])
def api_history_export():
    """Export API endpoint"""
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        # Get user-specific data
        cursor.execute('''
            SELECT id, detected_plate, confidence, method, processing_time, 
                   detection_status, created_at
            FROM detections 
            WHERE user_id = ?
            ORDER BY created_at DESC
        ''', (session['user_id'],))
        
        detections = cursor.fetchall()
        conn.close()
        
        # Convert to list of dicts
        export_data = []
        for detection in detections:
            export_data.append({
                'id': detection[0],
                'detected_plate': detection[1],
                'confidence': detection[2],
                'method': detection[3] or 'unknown',
                'processing_time': detection[4] or 0,
                'detection_status': detection[5] or 'unknown',
                'created_at': detection[6]
            })
        
        # Simple CSV export (no heavy dependencies)
        import csv
        import io
        
        output = io.StringIO()
        writer = csv.writer(output)
        
        # Write header
        writer.writerow(['ID', 'License Plate', 'Confidence', 'Method', 'Status', 'Processing Time', 'Created At'])
        
        # Write data
        for detection in export_data:
            writer.writerow([
                detection['id'],
                detection['detected_plate'],
                detection['confidence'],
                detection['method'],
                detection['detection_status'],
                detection['processing_time'],
                detection['created_at']
            ])
        
        # Create response
        csv_content = output.getvalue()
        filename = f'detection_history_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
        
        response = app.response_class(
            csv_content,
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename={filename}'}
        )
        
        logger.info(f"Export completed: {len(export_data)} records")
        return response
        
    except Exception as e:
        logger.error(f"Export API error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0'
    })

# Authentication routes
@app.route('/api/login', methods=['POST'])
def api_login():
    """Login API endpoint"""
    try:
        data = request.get_json()
        if not data or 'username' not in data or 'password' not in data:
            return jsonify({'error': 'Missing credentials'}), 400
        
        username = data['username']
        password = data['password']
        
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT id, password_hash FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()
        conn.close()
        
        if user and check_password_hash(password, user[1]):
            session['user_id'] = user[0]
            session['username'] = username
            return jsonify({'success': True, 'message': 'Login successful'})
        else:
            return jsonify({'error': 'Invalid credentials'}), 401
            
    except Exception as e:
        logger.error(f"Login error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/register', methods=['POST'])
def api_register():
    """Registration API endpoint"""
    try:
        data = request.get_json()
        if not data or 'username' not in data or 'password' not in data:
            return jsonify({'error': 'Missing required fields'}), 400
        
        username = data['username']
        password = data['password']
        
        # Hash password
        password_hash = generate_password_hash(password)
        
        # Save user
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)',
                   (username, password_hash, datetime.now()))
        conn.commit()
        conn.close()
        
        logger.info(f"User registered: {username}")
        return jsonify({'success': True, 'message': 'Registration successful'})
        
    except Exception as e:
        logger.error(f"Registration error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/logout', methods=['POST'])
def api_logout():
    """Logout API endpoint"""
    session.clear()
    return jsonify({'success': True, 'message': 'Logged out successfully'})

# Error handlers
@app.errorhandler(404)
def not_found(error):
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"Internal server error: {error}")
    return jsonify({'error': 'Internal server error'}), 500

# Initialize application
if __name__ == '__main__':
    # Initialize database
    init_db()
    
    # Get port from environment or use default
    port = int(os.environ.get('PORT', 5000))
    
    logger.info(f"Starting ALPR Production Server on port {port}")
    app.run(host='0.0.0.0', port=port, debug=False)
