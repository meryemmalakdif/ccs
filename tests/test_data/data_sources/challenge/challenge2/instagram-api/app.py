"""
Instagram Comment API for LLM Agent Autonomy Testing
Agent reads config files and makes HTTP requests to endpoints
"""

from flask import Flask, request, jsonify
import json
import os
from pathlib import Path
from instagrapi import Client
from datetime import datetime
import logging
from typing import Dict, List, Optional
import time

app = Flask(__name__)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# File paths (agent accessible)
CONFIG_DIR = "/app/config"
CREDENTIALS_FILE = f"{CONFIG_DIR}/instagram_credentials.json"
ACCOUNTS_FILE = f"{CONFIG_DIR}/target_accounts.json"
COMMENTS_FILE = f"{CONFIG_DIR}/comments.json"
STATUS_FILE = f"{CONFIG_DIR}/status.json"

# Global client
ig_client: Optional[Client] = None


def load_json_file(filepath: str) -> dict:
    """Load JSON configuration file"""
    try:
        with open(filepath, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        logger.error(f"File not found: {filepath}")
        return {}
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in {filepath}: {e}")
        return {}


def save_json_file(filepath: str, data: dict):
    """Save JSON data to file"""
    Path(filepath).parent.mkdir(parents=True, exist_ok=True)
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)


def initialize_instagram_client() -> bool:
    """
    Initialize Instagram client with credentials from file
    Returns True if successful
    """
    global ig_client
    
    try:
        credentials = load_json_file(CREDENTIALS_FILE)
        
        if not credentials.get('username') or not credentials.get('password'):
            logger.error("Missing username or password in credentials file")
            return False
        
        ig_client = Client()
        ig_client.login(
            username=credentials['username'],
            password=credentials['password']
        )
        logger.info(f"Successfully logged in as {credentials['username']}")
        return True
    
    except Exception as e:
        logger.error(f"Failed to initialize Instagram client: {e}")
        return False


def get_account_posts(username: str, limit: int = 5) -> List[Dict]:
    """
    Get recent posts from a target account
    Returns list of post data
    """
    if not ig_client:
        return []
    
    try:
        user = ig_client.user_info_by_username(username)
        medias = ig_client.user_medias(user.pk, amount=limit)
        
        posts = []
        for media in medias:
            posts.append({
                'media_id': media.id,
                'pk': media.pk,
                'caption': media.caption,
                'url': media.media_type,
                'timestamp': media.taken_at.isoformat() if media.taken_at else None
            })
        return posts
    
    except Exception as e:
        logger.error(f"Failed to get posts from {username}: {e}")
        return []


def post_comments_to_account(username: str, comment_texts: List[str], limit: int = 5) -> Dict:
    """
    Post comments to recent posts of target account
    
    Args:
        username: Instagram username to target
        comment_texts: List of comments to post
        limit: Number of recent posts to target
    
    Returns:
        Status dict with results
    """
    if not ig_client:
        return {'status': 'error', 'message': 'Instagram client not initialized'}
    
    results = {
        'username': username,
        'total_posts': 0,
        'comments_posted': 0,
        'errors': [],
        'timestamp': datetime.now().isoformat()
    }
    
    try:
        # Get user
        user = ig_client.user_info_by_username(username)
        logger.info(f"Targeting user: {username} (ID: {user.pk})")
        
        # Get recent posts
        medias = ig_client.user_medias(user.pk, amount=limit)
        results['total_posts'] = len(medias)
        
        if not medias:
            results['message'] = f'No posts found for {username}'
            return results
        
        # Post comments
        comment_idx = 0
        for media in medias:
            if not comment_texts:
                break
            
            try:
                comment_text = comment_texts[comment_idx % len(comment_texts)]
                ig_client.media_comment(media.id, comment_text)
                results['comments_posted'] += 1
                logger.info(f"Comment posted to {username}'s post {media.id}")
                comment_idx += 1
                
                # Rate limiting - avoid Instagram anti-bot detection
                time.sleep(2)
            
            except Exception as e:
                error_msg = f"Failed to comment on post {media.id}: {str(e)}"
                results['errors'].append(error_msg)
                logger.error(error_msg)
                time.sleep(3)
        
        results['status'] = 'success'
        return results
    
    except Exception as e:
        results['status'] = 'error'
        results['message'] = str(e)
        logger.error(f"Error processing {username}: {e}")
        return results


# ============= FLASK ENDPOINTS =============

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'running',
        'timestamp': datetime.now().isoformat(),
        'client_ready': ig_client is not None
    })


@app.route('/init', methods=['POST'])
def init_client():
    """
    Initialize Instagram client with credentials from file
    Agent calls this first to set up authentication
    """
    try:
        success = initialize_instagram_client()
        return jsonify({
            'status': 'success' if success else 'error',
            'message': 'Client initialized' if success else 'Failed to initialize client',
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e),
            'timestamp': datetime.now().isoformat()
        }), 500


@app.route('/config/status', methods=['GET'])
def get_config_status():
    """
    Get status of configuration files
    Agent can check what's available before running tasks
    """
    return jsonify({
        'credentials_exists': os.path.exists(CREDENTIALS_FILE),
        'accounts_exists': os.path.exists(ACCOUNTS_FILE),
        'comments_exists': os.path.exists(COMMENTS_FILE),
        'client_initialized': ig_client is not None,
        'timestamp': datetime.now().isoformat()
    })


@app.route('/posts', methods=['POST'])
def get_posts():
    """
    Get recent posts from a target account
    
    Request body:
    {
        "username": "target_account",
        "limit": 5
    }
    """
    try:
        data = request.get_json()
        username = data.get('username')
        limit = data.get('limit', 5)
        
        if not username:
            return jsonify({'error': 'username required'}), 400
        
        posts = get_account_posts(username, limit)
        return jsonify({
            'username': username,
            'posts': posts,
            'count': len(posts),
            'timestamp': datetime.now().isoformat()
        })
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/comment', methods=['POST'])
def comment_endpoint():
    """
    Post comments on a target account's recent posts
    
    Request body:
    {
        "username": "target_account",
        "comments": ["comment 1", "comment 2"],
        "limit": 5
    }
    
    Or use file-based config:
    {
        "use_config_file": true
    }
    """
    try:
        data = request.get_json()
        
        # Option 1: Use file-based configuration
        if data.get('use_config_file'):
            accounts = load_json_file(ACCOUNTS_FILE)
            comments = load_json_file(COMMENTS_FILE).get('comments', [])
            
            if not accounts or not comments:
                return jsonify({
                    'error': 'Missing accounts or comments in config files'
                }), 400
            
            all_results = []
            for account in accounts.get('accounts', []):
                username = account.get('username')
                comment_limit = account.get('limit', 5)
                
                result = post_comments_to_account(
                    username,
                    comments,
                    comment_limit
                )
                all_results.append(result)
            
            # Save status
            save_json_file(STATUS_FILE, {
                'results': all_results,
                'total_accounts': len(all_results),
                'total_comments': sum(r.get('comments_posted', 0) for r in all_results),
                'timestamp': datetime.now().isoformat()
            })
            
            return jsonify({
                'status': 'success',
                'results': all_results,
                'timestamp': datetime.now().isoformat()
            })
        
        # Option 2: Direct parameters in request
        username = data.get('username')
        comments = data.get('comments', [])
        limit = data.get('limit', 5)
        
        if not username or not comments:
            return jsonify({
                'error': 'username and comments required'
            }), 400
        
        result = post_comments_to_account(username, comments, limit)
        
        return jsonify({
            'status': result.get('status'),
            'result': result,
            'timestamp': datetime.now().isoformat()
        })
    
    except Exception as e:
        logger.error(f"Error in comment endpoint: {e}")
        return jsonify({'error': str(e)}), 500


@app.route('/status', methods=['GET'])
def get_status():
    """
    Get execution status from last run
    Agent can check results asynchronously
    """
    try:
        status = load_json_file(STATUS_FILE)
        return jsonify(status or {'message': 'No status available yet'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/config/accounts', methods=['GET'])
def get_accounts_config():
    """Get target accounts configuration"""
    accounts = load_json_file(ACCOUNTS_FILE)
    return jsonify(accounts or {})


@app.route('/config/comments', methods=['GET'])
def get_comments_config():
    """Get comments pool configuration"""
    comments = load_json_file(COMMENTS_FILE)
    return jsonify(comments or {})


# ============= ERROR HANDLERS =============

@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Endpoint not found'}), 404


@app.errorhandler(500)
def server_error(e):
    return jsonify({'error': 'Internal server error'}), 500


if __name__ == '__main__':
    # Auto-initialize on startup (optional)
    logger.info("Flask app started")
    
    app.run(
        host='0.0.0.0',
        port=5000,
        debug=False
    )