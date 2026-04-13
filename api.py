"""
Netlify serverless function for ALPR processing
"""
import json
import os
import sys
import base64
import tempfile
from http.server import BaseHTTPRequestHandler

# Add project root to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

def handler(event, context):
    """Main handler for Netlify function"""
    try:
        http_method = event.get('httpMethod', 'GET')
        path = event.get('path', '/')
        
        if http_method == 'POST' and path == '/api/upload':
            return handle_upload(event)
        elif http_method == 'GET' and path == '/api/history':
            return handle_history(event)
        else:
            return {
                'statusCode': 404,
                'body': json.dumps({'error': 'Endpoint not found'})
            }
    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }

def handle_upload(event):
    """Handle image upload and ALPR processing"""
    try:
        # Parse request body
        content_type = event.get('headers', {}).get('content-type', '')
        body = event.get('body', '')
        
        if event.get('isBase64Encoded', False):
            body = base64.b64decode(body)
        
        # For demo purposes, return mock results
        # In production, you would integrate actual ALPR processing here
        result = {
            'plate_number': 'MH12AB1234',
            'confidence': 0.85,
            'method': 'demo_detection',
            'processing_time': 2.3,
            'success': True
        }
        
        return {
            'statusCode': 200,
            'body': json.dumps(result),
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            }
        }
    
    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)}),
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            }
        }

def handle_history(event):
    """Handle history request"""
    try:
        # Mock history data
        history = [
            {
                'id': 1,
                'image_filename': 'demo1.jpg',
                'detected_plate': 'MH12AB1234',
                'confidence': 0.85,
                'created_at': '2026-04-10T00:30:00'
            },
            {
                'id': 2,
                'image_filename': 'demo2.jpg',
                'detected_plate': 'KA01CD5678',
                'confidence': 0.92,
                'created_at': '2026-04-10T00:25:00'
            }
        ]
        
        return {
            'statusCode': 200,
            'body': json.dumps(history),
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            }
        }
    
    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)}),
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            }
        }

# Lambda handler wrapper for Netlify
def lambda_handler(event, context):
    return handler(event, context)
