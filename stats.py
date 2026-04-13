#!/usr/bin/env python3
"""
Netlify Function for ALPR Statistics
Optimized for deployment with zero external dependencies while maintaining functionality
"""

import json
import sqlite3
import datetime

# Database setup
def get_db_connection():
    """Get database connection"""
    db_path = '/tmp/alpr.db'  # Use /tmp for serverless environment
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initialize database if not exists"""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS detections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            detected_plate TEXT NOT NULL,
            confidence REAL NOT NULL,
            method TEXT,
            processing_time REAL,
            detection_status TEXT DEFAULT 'unknown',
            created_at TEXT,
            user_id TEXT,
            image_path TEXT
        )
    ''')
    conn.commit()
    conn.close()

def handler(event, context):
    """Statistics handler"""
    try:
        # Initialize database
        init_db()
        
        # Parse request method
        method = event['httpMethod']
        
        if method != 'GET':
            return {
                'statusCode': 405,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': 'Method not allowed'})
            }
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get overall statistics
        cursor.execute("SELECT COUNT(*) FROM detections")
        total_detections = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM detections WHERE detection_status = 'success'")
        successful_detections = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM detections WHERE detection_status = 'failed'")
        failed_detections = cursor.fetchone()[0]
        
        # Calculate success rate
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
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps(stats)
        }
    
    except Exception as e:
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': f'Internal server error: {str(e)}'
            })
        }
