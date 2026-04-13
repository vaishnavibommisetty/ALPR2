#!/usr/bin/env python3
"""
Netlify Function for ALPR Health Check
Optimized for deployment with zero external dependencies
"""

import json
import datetime

def handler(event, context):
    """Health check handler"""
    try:
        response = {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'status': 'healthy',
                'timestamp': datetime.datetime.now().isoformat(),
                'version': '1.0.0',
                'service': 'ALPR Production'
            })
        }
        return response
    except Exception as e:
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': str(e),
                'status': 'unhealthy'
            })
        }
