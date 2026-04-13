#!/usr/bin/env python3
"""
Netlify Function for ALPR History Management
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
    """History handler"""
    try:
        # Initialize database
        init_db()
        
        # Parse request method
        method = event['httpMethod']
        
        if method == 'GET':
            # Get history
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, detected_plate, confidence, method, processing_time, 
                       detection_status, created_at
                FROM detections 
                ORDER BY created_at DESC 
                LIMIT 100
            ''')
            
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
            
            return {
                'statusCode': 200,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps(history)
            }
        
        elif method == 'DELETE':
            # Delete history items
            body = json.loads(event.get('body', '{}'))
            
            if 'ids' not in body:
                return {
                    'statusCode': 400,
                    'headers': {
                        'Content-Type': 'application/json',
                        'Access-Control-Allow-Origin': '*'
                    },
                    'body': json.dumps({'error': 'No IDs provided'})
                }
            
            ids_to_delete = body['ids']
            if not isinstance(ids_to_delete, list) or not ids_to_delete:
                return {
                    'statusCode': 400,
                    'headers': {
                        'Content-Type': 'application/json',
                        'Access-Control-Allow-Origin': '*'
                    },
                    'body': json.dumps({'error': 'Invalid IDs provided'})
                }
            
            conn = get_db_connection()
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
                return {
                    'statusCode': 400,
                    'headers': {
                        'Content-Type': 'application/json',
                        'Access-Control-Allow-Origin': '*'
                    },
                    'body': json.dumps({'error': 'No valid IDs provided'})
                }
            
            # Create placeholders for the IN clause
            placeholders = ','.join('?' * len(valid_ids))
            
            # Delete the detections
            cursor.execute(f'DELETE FROM detections WHERE id IN ({placeholders})', valid_ids)
            deleted_count = cursor.rowcount
            conn.commit()
            conn.close()
            
            return {
                'statusCode': 200,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({
                    'success': True,
                    'deleted_count': deleted_count,
                    'message': f'Successfully deleted {deleted_count} detection(s)'
                })
            }
        
        else:
            return {
                'statusCode': 405,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': 'Method not allowed'})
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
