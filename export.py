#!/usr/bin/env python3
"""
Netlify Function for ALPR Export
Optimized for deployment with zero external dependencies while maintaining functionality
"""

import json
import sqlite3
import csv
import io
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
    """Export handler"""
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
        
        # Get query parameters
        query_params = event.get('queryStringParameters', {}) or {}
        export_format = query_params.get('format', 'csv')
        
        if export_format not in ['csv', 'json']:
            return {
                'statusCode': 400,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': 'Invalid format. Supported formats: csv, json'})
            }
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get all detection data
        cursor.execute('''
            SELECT id, detected_plate, confidence, method, processing_time, 
                   detection_status, created_at, user_id
            FROM detections 
            ORDER BY created_at DESC
        ''')
        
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
                'created_at': detection[6],
                'user_id': detection[7] or 'anonymous'
            })
        
        if export_format == 'csv':
            # Create CSV export
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write header
            writer.writerow(['ID', 'License Plate', 'Confidence', 'Method', 'Status', 'Processing Time', 'Created At', 'User ID'])
            
            # Write data
            for detection in export_data:
                writer.writerow([
                    detection['id'],
                    detection['detected_plate'],
                    detection['confidence'],
                    detection['method'],
                    detection['detection_status'],
                    detection['processing_time'],
                    detection['created_at'],
                    detection['user_id']
                ])
            
            # Create response
            csv_content = output.getvalue()
            filename = f'detection_history_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
            
            return {
                'statusCode': 200,
                'headers': {
                    'Content-Type': 'text/csv',
                    'Access-Control-Allow-Origin': '*',
                    'Content-Disposition': f'attachment; filename={filename}'
                },
                'body': csv_content
            }
        
        else:  # JSON format
            return {
                'statusCode': 200,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*',
                    'Content-Disposition': f'attachment; filename=detection_history_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
                },
                'body': json.dumps(export_data, indent=2)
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
