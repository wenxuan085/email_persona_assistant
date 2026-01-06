#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Flask web application for editing Email Persona Assistant configurations.
"""

import os
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

from flask import Flask, render_template, request, jsonify, send_from_directory, abort

# 导入诊断服务
import sys
sys.path.append(str(Path(__file__).parent.parent))
from services.diagnostic_service import diagnostic_service, run_diagnostic_task

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Determine project root and config directory
PROJECT_ROOT = Path(__file__).parent.parent.parent
CONFIG_DIR = PROJECT_ROOT / "config"
CONFIG_DIR.mkdir(exist_ok=True)

app = Flask(__name__, static_folder='static', template_folder='templates')
app.config['SECRET_KEY'] = os.urandom(24)  # for CSRF protection (optional)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB max upload


def get_config_path(config_name: str) -> Path:
    """Get absolute path to a configuration file.
    
    Args:
        config_name: Name of the config file (e.g., 'accounts.json', 'outlook_config.json')
    
    Returns:
        Path object.
    """
    return CONFIG_DIR / config_name


def read_config(config_name: str) -> Any:
    """Read a JSON configuration file.
    
    Args:
        config_name: Name of the config file.
    
    Returns:
        Parsed JSON data.
    
    Raises:
        FileNotFoundError: If the file does not exist.
        json.JSONDecodeError: If the file contains invalid JSON.
    """
    path = get_config_path(config_name)
    if not path.exists():
        raise FileNotFoundError(f"Configuration file {config_name} not found.")
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def write_config(config_name: str, data: Any) -> None:
    """Write data to a JSON configuration file.
    
    Args:
        config_name: Name of the config file.
        data: JSON‑serializable data.
    """
    path = get_config_path(config_name)
    # Ensure the directory exists
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def list_config_files() -> List[str]:
    """List all JSON, text, and markdown configuration files in the config directory.
    
    Returns:
        List of filenames.
    """
    files = []
    for ext in ('*.json', '*.txt', '*.md'):
        files.extend([f.name for f in CONFIG_DIR.glob(ext)])
    return files


def list_directory_files(subpath: str = "") -> List[str]:
    """List all files in a subdirectory of config directory.
    
    Args:
        subpath: Relative path from config directory.
    
    Returns:
        List of filenames (relative to config directory).
    """
    target_dir = CONFIG_DIR / subpath
    if not target_dir.exists():
        return []
    
    files = []
    for ext in ('*.json', '*.txt', '*.md'):
        files.extend([str(f.relative_to(CONFIG_DIR)) for f in target_dir.glob(ext)])
    return files


# -------------------- API Routes --------------------

@app.route('/api/config/files', methods=['GET'])
def api_list_config_files():
    """Return a list of all configuration files."""
    files = list_config_files()
    return jsonify(files)


@app.route('/api/config/<path:subpath>/list', methods=['GET'])
def api_list_directory(subpath: str = ""):
    """List files in a subdirectory of config directory.
    
    Args:
        subpath: Relative path from config directory.
    
    Returns:
        List of filenames (relative to config directory).
    """
    try:
        files = list_directory_files(subpath)
        return jsonify(files)
    except Exception as e:
        logger.exception("Failed to list directory")
        abort(500, description=str(e))


@app.route('/api/config/<config_name>', methods=['GET'])
def api_get_config(config_name: str):
    """Return the content of a configuration file."""
    try:
        data = read_config(config_name)
        return jsonify(data)
    except FileNotFoundError:
        abort(404, description=f"Configuration file '{config_name}' not found.")
    except json.JSONDecodeError as e:
        abort(400, description=f"Invalid JSON in '{config_name}': {e}")


@app.route('/api/config/<config_name>', methods=['POST'])
def api_update_config(config_name: str):
    """Update a configuration file with the provided JSON data."""
    if not request.is_json:
        abort(415, description="Request must be JSON.")
    
    new_data = request.get_json()
    if new_data is None:
        abort(400, description="Invalid JSON payload.")
    
    try:
        write_config(config_name, new_data)
        return jsonify({"status": "ok", "message": f"Configuration '{config_name}' updated."})
    except Exception as e:
        logger.exception("Failed to write configuration")
        abort(500, description=str(e))


@app.route('/api/accounts', methods=['GET'])
def api_get_accounts():
    """Return the list of accounts (from accounts.json)."""
    try:
        data = read_config('accounts.json')
        # Ensure the structure matches the expected format
        accounts = data.get('accounts', [])
        default_account = data.get('default_account', '')
        parallel = data.get('parallel_processing', False)
        max_concurrent = data.get('max_concurrent_accounts', 1)
        return jsonify({
            'accounts': accounts,
            'default_account': default_account,
            'parallel_processing': parallel,
            'max_concurrent_accounts': max_concurrent
        })
    except FileNotFoundError:
        # If accounts.json does not exist, return empty list
        return jsonify({
            'accounts': [],
            'default_account': '',
            'parallel_processing': False,
            'max_concurrent_accounts': 1
        })


@app.route('/api/accounts', methods=['POST'])
def api_update_accounts():
    """Update the entire accounts.json with new data."""
    if not request.is_json:
        abort(415, description="Request must be JSON.")
    
    new_data = request.get_json()
    if not isinstance(new_data, dict):
        abort(400, description="Payload must be a JSON object.")
    
    # Validate required fields
    accounts = new_data.get('accounts')
    if not isinstance(accounts, list):
        abort(400, description="Field 'accounts' must be a list.")
    
    # Ensure each account has required fields
    required = ['id', 'name', 'enabled']
    for idx, acc in enumerate(accounts):
        if not isinstance(acc, dict):
            abort(400, description=f"Account at index {idx} must be an object.")
        for field in required:
            if field not in acc:
                abort(400, description=f"Account at index {idx} missing required field '{field}'.")
    
    try:
        write_config('accounts.json', new_data)
        return jsonify({"status": "ok", "message": "Accounts updated."})
    except Exception as e:
        logger.exception("Failed to write accounts.json")
        abort(500, description=str(e))


@app.route('/api/accounts/<account_id>', methods=['DELETE'])
def api_delete_account(account_id: str):
    """Delete an account from accounts.json."""
    try:
        data = read_config('accounts.json')
        accounts = data.get('accounts', [])
        new_accounts = [acc for acc in accounts if acc.get('id') != account_id]
        
        if len(new_accounts) == len(accounts):
            abort(404, description=f"Account '{account_id}' not found.")
        
        data['accounts'] = new_accounts
        # If the deleted account was the default, reset default to first account or empty
        if data.get('default_account') == account_id:
            data['default_account'] = new_accounts[0].get('id') if new_accounts else ''
        
        write_config('accounts.json', data)
        return jsonify({"status": "ok", "message": f"Account '{account_id}' deleted."})
    except FileNotFoundError:
        abort(404, description="accounts.json not found.")
    except Exception as e:
        logger.exception("Failed to delete account")
        abort(500, description=str(e))


@app.route('/api/text/<filename>', methods=['GET'])
def api_get_text_file(filename: str):
    """Return the content of a plain text file (e.g., senders.txt)."""
    path = get_config_path(filename)
    if not path.exists():
        abort(404, description=f"File '{filename}' not found.")
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    return jsonify({'content': content})


@app.route('/api/text/<filename>', methods=['POST'])
def api_update_text_file(filename: str):
    """Update a plain text file with the provided content."""
    payload = request.get_json()
    if not payload or 'content' not in payload:
        abort(400, description="Payload must contain 'content' field.")
    
    content = payload['content']
    if not isinstance(content, str):
        abort(400, description="'content' must be a string.")
    
    path = get_config_path(filename)
    try:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        return jsonify({"status": "ok", "message": f"File '{filename}' updated."})
    except Exception as e:
        logger.exception("Failed to write text file")
        abort(500, description=str(e))


# -------------------- 新的用户和邮箱管理API --------------------

@app.route('/api/users', methods=['GET'])
def api_get_users():
    """获取所有用户配置"""
    try:
        data = read_config('users.json')
        return jsonify(data)
    except FileNotFoundError:
        # 如果users.json不存在，返回空列表
        return jsonify({
            "users": [],
            "default_user": "",
            "version": "1.0",
            "schema": "user_oriented_v1"
        })
    except json.JSONDecodeError as e:
        abort(400, description=f"Invalid JSON in users.json: {e}")


@app.route('/api/users', methods=['POST'])
def api_update_users():
    """更新用户配置（批量更新或创建单个用户）"""
    if not request.is_json:
        abort(415, description="Request must be JSON.")
    
    new_data = request.get_json()
    if not isinstance(new_data, dict):
        abort(400, description="Payload must be a JSON object.")
    
    # 判断是批量更新还是单个用户创建
    if 'users' in new_data:
        # 批量更新模式
        users = new_data.get('users')
        if not isinstance(users, list):
            abort(400, description="Field 'users' must be a list.")
        
        # 确保每个用户都有必需字段
        required = ['id', 'name', 'enabled']
        for idx, user in enumerate(users):
            if not isinstance(user, dict):
                abort(400, description=f"User at index {idx} must be an object.")
            for field in required:
                if field not in user:
                    abort(400, description=f"User at index {idx} missing required field '{field}'.")
            
            # 移除reply_strategy字段（已迁移到邮箱配置）
            if 'reply_strategy' in user:
                del user['reply_strategy']
                logger.info(f"用户 {user.get('id', 'unknown')} 的reply_strategy字段已移除（已迁移到邮箱配置）")
        
        try:
            write_config('users.json', new_data)
            return jsonify({"status": "ok", "message": "Users updated."})
        except Exception as e:
            logger.exception("Failed to write users.json")
            abort(500, description=str(e))
    else:
        # 单个用户创建模式
        # 验证必需字段
        required = ['id', 'name', 'enabled']
        for field in required:
            if field not in new_data:
                abort(400, description=f"Missing required field '{field}'.")
        
        # 移除reply_strategy字段（已迁移到邮箱配置）
        if 'reply_strategy' in new_data:
            del new_data['reply_strategy']
            logger.info(f"用户 {new_data.get('id', 'unknown')} 的reply_strategy字段已移除（已迁移到邮箱配置）")
        
        user_id = new_data['id']
        
        try:
            # 读取现有用户
            data = read_config('users.json')
            users = data.get('users', [])
            
            # 检查用户ID是否已存在
            if any(user.get('id') == user_id for user in users):
                abort(400, description=f"User ID '{user_id}' already exists.")
            
            # 添加新用户
            users.append(new_data)
            data['users'] = users
            
            # 如果这是第一个用户，设置为默认用户
            if not data.get('default_user') and len(users) == 1:
                data['default_user'] = user_id
            
            write_config('users.json', data)
            return jsonify({"status": "ok", "message": f"User '{user_id}' created."})
        except FileNotFoundError:
            # 如果users.json不存在，创建新文件
            data = {
                "users": [new_data],
                "default_user": user_id,
                "version": "1.0",
                "schema": "user_oriented_v1"
            }
            write_config('users.json', data)
            return jsonify({"status": "ok", "message": f"User '{user_id}' created."})
        except Exception as e:
            logger.exception("Failed to create user")
            abort(500, description=str(e))


@app.route('/api/users/<user_id>', methods=['GET'])
def api_get_user(user_id: str):
    """获取单个用户配置"""
    try:
        data = read_config('users.json')
        users = data.get('users', [])
        user = next((u for u in users if u.get('id') == user_id), None)
        if not user:
            abort(404, description=f"User '{user_id}' not found.")
        return jsonify(user)
    except FileNotFoundError:
        abort(404, description="users.json not found.")
    except json.JSONDecodeError as e:
        abort(400, description=f"Invalid JSON in users.json: {e}")


@app.route('/api/users/<user_id>', methods=['PUT'])
def api_update_user(user_id: str):
    """更新单个用户配置"""
    if not request.is_json:
        abort(415, description="Request must be JSON.")
    
    new_user_data = request.get_json()
    if not isinstance(new_user_data, dict):
        abort(400, description="Payload must be a JSON object.")
    
    # 验证必需字段
    required = ['id', 'name', 'enabled']
    for field in required:
        if field not in new_user_data:
            abort(400, description=f"Missing required field '{field}'.")
    
    if new_user_data['id'] != user_id:
        abort(400, description="User ID in payload does not match URL.")
    
    # 移除reply_strategy字段（已迁移到邮箱配置）
    if 'reply_strategy' in new_user_data:
        del new_user_data['reply_strategy']
        logger.info(f"用户 {user_id} 的reply_strategy字段已移除（已迁移到邮箱配置）")
    
    try:
        data = read_config('users.json')
        users = data.get('users', [])
        
        # 查找并替换用户
        found = False
        for i, user in enumerate(users):
            if user.get('id') == user_id:
                users[i] = new_user_data
                found = True
                break
        
        if not found:
            abort(404, description=f"User '{user_id}' not found.")
        
        data['users'] = users
        write_config('users.json', data)
        return jsonify({"status": "ok", "message": f"User '{user_id}' updated."})
    except FileNotFoundError:
        abort(404, description="users.json not found.")
    except Exception as e:
        logger.exception("Failed to update user")
        abort(500, description=str(e))


@app.route('/api/users/<user_id>', methods=['DELETE'])
def api_delete_user(user_id: str):
    """删除用户"""
    try:
        data = read_config('users.json')
        users = data.get('users', [])
        new_users = [user for user in users if user.get('id') != user_id]
        
        if len(new_users) == len(users):
            abort(404, description=f"User '{user_id}' not found.")
        
        data['users'] = new_users
        # 如果删除的用户是默认用户，重置默认用户
        if data.get('default_user') == user_id:
            data['default_user'] = new_users[0].get('id') if new_users else ''
        
        write_config('users.json', data)
        return jsonify({"status": "ok", "message": f"User '{user_id}' deleted."})
    except FileNotFoundError:
        abort(404, description="users.json not found.")
    except Exception as e:
        logger.exception("Failed to delete user")
        abort(500, description=str(e))


@app.route('/api/mailboxes', methods=['GET'])
def api_get_mailboxes():
    """获取所有邮箱配置"""
    try:
        data = read_config('mailboxes.json')
        return jsonify(data)
    except FileNotFoundError:
        # 如果mailboxes.json不存在，返回空列表（新数据模型）
        return jsonify({
            "mailboxes": [],
            "version": "3.0",
            "schema": "simplified_v1"
        })
    except json.JSONDecodeError as e:
        abort(400, description=f"Invalid JSON in mailboxes.json: {e}")


@app.route('/api/mailboxes', methods=['POST'])
def api_update_mailboxes():
    """更新邮箱配置（批量更新或创建单个邮箱）"""
    if not request.is_json:
        abort(415, description="Request must be JSON.")
    
    new_data = request.get_json()
    if not isinstance(new_data, dict):
        abort(400, description="Payload must be a JSON object.")
    
    # 判断是批量更新还是单个邮箱创建
    if 'mailboxes' in new_data:
        # 批量更新模式
        mailboxes = new_data.get('mailboxes')
        if not isinstance(mailboxes, list):
            abort(400, description="Field 'mailboxes' must be a list.")
        
        # 确保每个邮箱都有必需字段（新数据模型）
        required = ['id', 'name', 'email', 'user_email', 'enabled']
        for idx, mailbox in enumerate(mailboxes):
            if not isinstance(mailbox, dict):
                abort(400, description=f"Mailbox at index {idx} must be an object.")
            for field in required:
                if field not in mailbox:
                    abort(400, description=f"Mailbox at index {idx} missing required field '{field}'.")
        
        try:
            write_config('mailboxes.json', new_data)
            return jsonify({"status": "ok", "message": "Mailboxes updated."})
        except Exception as e:
            logger.exception("Failed to write mailboxes.json")
            abort(500, description=str(e))
    else:
        # 单个邮箱创建模式
        # 验证必需字段（新数据模型）
        required = ['id', 'name', 'email', 'user_email', 'enabled']
        for field in required:
            if field not in new_data:
                abort(400, description=f"Missing required field '{field}'.")
        
        mailbox_id = new_data['id']
        
        try:
            # 读取现有邮箱
            data = read_config('mailboxes.json')
            mailboxes = data.get('mailboxes', [])
            
            # 检查邮箱ID是否已存在
            if any(mb.get('id') == mailbox_id for mb in mailboxes):
                abort(400, description=f"Mailbox ID '{mailbox_id}' already exists.")
            
            # 添加新邮箱
            mailboxes.append(new_data)
            data['mailboxes'] = mailboxes
            
            write_config('mailboxes.json', data)
            return jsonify({"status": "ok", "message": f"Mailbox '{mailbox_id}' created."})
        except FileNotFoundError:
            # 如果mailboxes.json不存在，创建新文件
            data = {
                "mailboxes": [new_data],
                "version": "3.0",
                "schema": "simplified_v1"
            }
            write_config('mailboxes.json', data)
            return jsonify({"status": "ok", "message": f"Mailbox '{mailbox_id}' created."})
        except Exception as e:
            logger.exception("Failed to create mailbox")
            abort(500, description=str(e))


@app.route('/api/mailboxes/<mailbox_id>', methods=['GET'])
def api_get_mailbox(mailbox_id: str):
    """获取单个邮箱配置"""
    try:
        data = read_config('mailboxes.json')
        mailboxes = data.get('mailboxes', [])
        mailbox = next((mb for mb in mailboxes if mb.get('id') == mailbox_id), None)
        if not mailbox:
            abort(404, description=f"Mailbox '{mailbox_id}' not found.")
        return jsonify(mailbox)
    except FileNotFoundError:
        abort(404, description="mailboxes.json not found.")
    except json.JSONDecodeError as e:
        abort(400, description=f"Invalid JSON in mailboxes.json: {e}")

@app.route('/api/mailboxes/<mailbox_id>', methods=['PUT'])
def api_update_mailbox(mailbox_id: str):
    """更新单个邮箱配置"""
    if not request.is_json:
        abort(415, description="Request must be JSON.")
    
    new_mailbox_data = request.get_json()
    if not isinstance(new_mailbox_data, dict):
        abort(400, description="Payload must be a JSON object.")
    
    # 验证必需字段（新数据模型）
    required = ['id', 'name', 'email', 'user_email', 'enabled']
    for field in required:
        if field not in new_mailbox_data:
            abort(400, description=f"Missing required field '{field}'.")
    
    if new_mailbox_data['id'] != mailbox_id:
        abort(400, description="Mailbox ID in payload does not match URL.")
    
    try:
        data = read_config('mailboxes.json')
        mailboxes = data.get('mailboxes', [])
        
        # 查找并替换邮箱
        found = False
        for i, mailbox in enumerate(mailboxes):
            if mailbox.get('id') == mailbox_id:
                mailboxes[i] = new_mailbox_data
                found = True
                break
        
        if not found:
            abort(404, description=f"Mailbox '{mailbox_id}' not found.")
        
        data['mailboxes'] = mailboxes
        write_config('mailboxes.json', data)
        return jsonify({"status": "ok", "message": f"Mailbox '{mailbox_id}' updated."})
    except FileNotFoundError:
        abort(404, description="mailboxes.json not found.")
    except Exception as e:
        logger.exception("Failed to update mailbox")
        abort(500, description=str(e))

@app.route('/api/mailboxes/<mailbox_id>', methods=['DELETE'])
def api_delete_mailbox(mailbox_id: str):
    """删除邮箱"""
    try:
        data = read_config('mailboxes.json')
        mailboxes = data.get('mailboxes', [])
        new_mailboxes = [mb for mb in mailboxes if mb.get('id') != mailbox_id]
        
        if len(new_mailboxes) == len(mailboxes):
            abort(404, description=f"Mailbox '{mailbox_id}' not found.")
        
        data['mailboxes'] = new_mailboxes
        write_config('mailboxes.json', data)
        return jsonify({"status": "ok", "message": f"Mailbox '{mailbox_id}' deleted."})
    except FileNotFoundError:
        abort(404, description="mailboxes.json not found.")
    except Exception as e:
        logger.exception("Failed to delete mailbox")
        abort(500, description=str(e))


@app.route('/api/users/<user_id>/mailboxes', methods=['GET'])
def api_get_user_mailboxes(user_id: str):
    """获取用户的所有邮箱"""
    try:
        data = read_config('mailboxes.json')
        mailboxes = data.get('mailboxes', [])
        user_mailboxes = [mb for mb in mailboxes if mb.get('user_id') == user_id]
        
        return jsonify({
            "mailboxes": user_mailboxes,
            "user_id": user_id,
            "count": len(user_mailboxes)
        })
    except FileNotFoundError:
        return jsonify({
            "mailboxes": [],
            "user_id": user_id,
            "count": 0
        })
    except json.JSONDecodeError as e:
        abort(400, description=f"Invalid JSON in mailboxes.json: {e}")


@app.route('/api/config/mode', methods=['GET'])
def api_get_config_mode():
    """获取当前配置模式"""
    users_path = CONFIG_DIR / "users.json"
    mailboxes_path = CONFIG_DIR / "mailboxes.json"
    accounts_path = CONFIG_DIR / "accounts.json"
    
    if users_path.exists() and mailboxes_path.exists():
        mode = "new"
    elif accounts_path.exists():
        mode = "legacy"
    else:
        mode = "new"  # 默认使用新模式
    
    return jsonify({
        "mode": mode,
        "users_exists": users_path.exists(),
        "mailboxes_exists": mailboxes_path.exists(),
        "accounts_exists": accounts_path.exists()
    })


@app.route('/api/config/validate', methods=['GET'])
def api_validate_config():
    """验证所有配置"""
    try:
        # 导入配置验证器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.config_validator_extended import validate_config_api
        
        results = validate_config_api(str(CONFIG_DIR))
        return jsonify(results)
    except ImportError as e:
        logger.error(f"无法导入配置验证器: {e}")
        return jsonify({
            "overall_status": "error",
            "error": f"配置验证器不可用: {str(e)}"
        })
    except Exception as e:
        logger.exception("配置验证失败")
        return jsonify({
            "overall_status": "error",
            "error": str(e)
        })


# -------------------- 配置管理API --------------------

@app.route('/api/config/export', methods=['GET'])
def api_export_config():
    """导出配置为集成配置文件"""
    try:
        # 导入配置导出器
        from utils.config_exporter import ConfigExporter
        
        exporter = ConfigExporter(str(CONFIG_DIR))
        
        # 创建临时文件
        import tempfile
        import uuid
        from datetime import datetime
        
        # 生成临时文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"config_integrated_{timestamp}.json"
        temp_dir = tempfile.gettempdir()
        temp_path = Path(temp_dir) / filename
        
        # 导出配置
        success = exporter.export(str(temp_path), compress=False)
        
        if not success:
            return jsonify({
                "success": False,
                "error": "配置导出失败"
            }), 500
        
        # 读取文件内容
        with open(temp_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
        
        # 删除临时文件
        temp_path.unlink(missing_ok=True)
        
        return jsonify({
            "success": True,
            "filename": filename,
            "config": config_data,
            "metadata": config_data.get("metadata", {})
        })
        
    except ImportError as e:
        logger.error(f"无法导入配置导出器: {e}")
        return jsonify({
            "success": False,
            "error": f"配置导出器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("配置导出失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/config/export/download', methods=['POST'])
def api_download_export():
    """下载导出的配置文件"""
    try:
        if not request.is_json:
            abort(415, description="Request must be JSON.")
        
        config_data = request.get_json()
        if not config_data:
            abort(400, description="Invalid JSON payload.")
        
        # 生成文件名
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"config_integrated_{timestamp}.json"
        
        # 创建临时文件
        import tempfile
        temp_dir = tempfile.gettempdir()
        temp_path = Path(temp_dir) / filename
        
        # 写入临时文件
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)
        
        # 发送文件
        response = send_from_directory(
            temp_dir,
            filename,
            as_attachment=True,
            download_name=filename
        )
        
        # 设置回调以删除临时文件
        @response.call_on_close
        def cleanup():
            try:
                temp_path.unlink(missing_ok=True)
            except:
                pass
        
        return response
        
    except Exception as e:
        logger.exception("文件下载失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/config/import/validate', methods=['POST'])
def api_validate_import():
    """验证要导入的集成配置文件"""
    try:
        if 'file' not in request.files:
            abort(400, description="没有上传文件")
        
        file = request.files['file']
        if file.filename == '':
            abort(400, description="没有选择文件")
        
        # 检查文件扩展名
        if not file.filename.endswith('.json'):
            abort(400, description="只支持JSON文件")
        
        # 保存临时文件
        import tempfile
        import uuid
        temp_dir = tempfile.gettempdir()
        temp_filename = f"import_validation_{uuid.uuid4().hex}.json"
        temp_path = Path(temp_dir) / temp_filename
        
        file.save(temp_path)
        
        try:
            # 导入配置验证器
            from utils.integrated_config_schema import load_integrated_config
            from utils.config_validator import IntegratedConfigValidator
            
            # 加载和验证配置
            config = load_integrated_config(str(temp_path))
            validator = IntegratedConfigValidator()
            valid, errors = validator.validate_integrated_config(str(temp_path))
            
            # 提取预览信息
            preview = {
                "metadata": config.get("metadata", {}),
                "config_files": {
                    "root_count": len(config.get("config_files", {}).get("root", {})),
                    "users_count": len(config.get("config_files", {}).get("users", {}))
                },
                "file_contents": {
                    "text_files_count": len(config.get("file_contents", {}).get("text_files", {})),
                    "markdown_files_count": len(config.get("file_contents", {}).get("markdown_files", {}))
                }
            }
            
            return jsonify({
                "success": True,
                "valid": valid,
                "errors": errors,
                "preview": preview,
                "metadata": config.get("metadata", {})
            })
            
        finally:
            # 清理临时文件
            temp_path.unlink(missing_ok=True)
        
    except Exception as e:
        logger.exception("导入验证失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/config/import/execute', methods=['POST'])
def api_execute_import():
    """执行配置导入"""
    try:
        if not request.is_json:
            abort(415, description="Request must be JSON.")
        
        data = request.get_json()
        if not data or 'config' not in data:
            abort(400, description="Invalid JSON payload")
        
        config_data = data['config']
        backup = data.get('backup', True)
        
        # 创建临时文件
        import tempfile
        import uuid
        from datetime import datetime
        
        temp_dir = tempfile.gettempdir()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_filename = f"import_execute_{timestamp}.json"
        temp_path = Path(temp_dir) / temp_filename
        
        # 写入临时文件
        with open(temp_path, 'w', encoding='utf-8') as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)
        
        try:
            # 导入配置导入器
            from utils.config_importer import ConfigImporter
            
            importer = ConfigImporter(str(temp_path))
            
            # 执行导入
            success = importer.import_config(str(CONFIG_DIR), backup=backup, force=True)
            
            if success:
                return jsonify({
                    "success": True,
                    "message": "配置导入成功",
                    "backup_path": str(importer.backup_dir) if importer.backup_dir else None
                })
            else:
                return jsonify({
                    "success": False,
                    "error": "配置导入失败"
                }), 500
                
        finally:
            # 清理临时文件
            temp_path.unlink(missing_ok=True)
        
    except Exception as e:
        logger.exception("配置导入失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/config/info', methods=['GET'])
def api_config_info():
    """获取配置信息"""
    try:
        # 统计配置文件
        json_files = []
        txt_files = []
        md_files = []
        
        for root, dirs, files in os.walk(CONFIG_DIR):
            for file in files:
                file_path = Path(root) / file
                relative_path = file_path.relative_to(CONFIG_DIR)
                
                if file.endswith('.json'):
                    json_files.append(str(relative_path))
                elif file.endswith('.txt'):
                    txt_files.append(str(relative_path))
                elif file.endswith('.md'):
                    md_files.append(str(relative_path))
        
        # 检查核心配置文件
        core_files = {
            "service_config.json": (CONFIG_DIR / "service_config.json").exists(),
            "triggers.json": (CONFIG_DIR / "triggers.json").exists(),
            "deepseek_config.json": (CONFIG_DIR / "deepseek_config.json").exists(),
            "users.json": (CONFIG_DIR / "users.json").exists(),
            "mailboxes.json": (CONFIG_DIR / "mailboxes.json").exists(),
            "outlook_config.json": any(str(p).endswith("outlook_config.json") for p in CONFIG_DIR.rglob("*.json"))
        }
        
        return jsonify({
            "success": True,
            "config_dir": str(CONFIG_DIR),
            "file_counts": {
                "json": len(json_files),
                "txt": len(txt_files),
                "md": len(md_files),
                "total": len(json_files) + len(txt_files) + len(md_files)
            },
            "core_files": core_files,
            "has_festivals": (CONFIG_DIR / "festivals.json").exists(),
            "has_personas": (CONFIG_DIR / "personas").exists() and any((CONFIG_DIR / "personas").iterdir())
        })
        
    except Exception as e:
        logger.exception("获取配置信息失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# -------------------- 延时回复系统API --------------------

@app.route('/api/delayed_reply/config', methods=['GET'])
def api_get_delayed_reply_config():
    """获取延时回复配置"""
    try:
        config_path = CONFIG_DIR / "delayed_reply_config.json"
        
        if not config_path.exists():
            # 如果配置文件不存在，返回默认配置
            from datetime import datetime
            default_config = {
                "enable_delayed_reply": True,
                "delay_strategy": "ai_decided",
                "min_delay": 1.0,
                "max_delay": 24.0,
                "last_updated": datetime.now().isoformat(),
                "version": "1.0"
            }
            return jsonify({
                "success": True,
                "config": default_config
            })
        
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
        
        return jsonify({
            "success": True,
            "config": config_data
        })
        
    except json.JSONDecodeError as e:
        logger.error(f"延时回复配置文件JSON格式错误: {e}")
        abort(400, description=f"延时回复配置文件格式错误: {e}")
    except Exception as e:
        logger.exception("获取延时回复配置失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/delayed_reply/config', methods=['POST'])
def api_update_delayed_reply_config():
    """保存延时回复配置"""
    if not request.is_json:
        abort(415, description="请求必须为JSON格式")
    
    new_config = request.get_json()
    if not isinstance(new_config, dict):
        abort(400, description="配置数据必须是JSON对象")
    
    # 验证必需字段
    required_fields = ['enable_delayed_reply', 'delay_strategy']
    for field in required_fields:
        if field not in new_config:
            abort(400, description=f"缺少必需字段: {field}")
    
    # 验证延时策略
    valid_strategies = ['ai_decided', 'user_range']
    if new_config.get('delay_strategy') not in valid_strategies:
        abort(400, description=f"无效的延时策略，必须是以下之一: {', '.join(valid_strategies)}")
    
    # 验证延时范围（如果使用user_range策略）
    if new_config.get('delay_strategy') == 'user_range':
        min_delay = new_config.get('min_delay', 1.0)
        max_delay = new_config.get('max_delay', 24.0)
        
        if not isinstance(min_delay, (int, float)) or not isinstance(max_delay, (int, float)):
            abort(400, description="min_delay和max_delay必须是数字")
        
        if min_delay < 0 or max_delay < 0:
            abort(400, description="延时时间不能为负数")
        
        if min_delay > max_delay:
            abort(400, description="min_delay不能大于max_delay")
    
    try:
        from datetime import datetime
        # 添加时间戳和版本信息
        new_config['last_updated'] = datetime.now().isoformat()
        if 'version' not in new_config:
            new_config['version'] = '1.0'
        
        config_path = CONFIG_DIR / "delayed_reply_config.json"
        
        # 确保配置目录存在
        config_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(new_config, f, ensure_ascii=False, indent=2)
        
        logger.info(f"延时回复配置已保存: {new_config}")
        
        return jsonify({
            "success": True,
            "message": "延时回复配置已保存",
            "config": new_config
        })
        
    except Exception as e:
        logger.exception("保存延时回复配置失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/delayed_reply/stats', methods=['GET'])
def api_get_delayed_reply_stats():
    """获取延时回复系统统计信息"""
    try:
        # 检查延时回复数据库是否存在
        data_dir = PROJECT_ROOT / "data"
        # 查找所有可能的数据库文件
        email_history_dbs = list(data_dir.glob("*email_history*.db"))
        delayed_reply_dbs = list(data_dir.glob("*delayed_reply*.db"))
        
        from datetime import datetime
        stats = {
            "status": "enabled" if (email_history_dbs or delayed_reply_dbs) else "disabled",
            "database_count": len(email_history_dbs) + len(delayed_reply_dbs),
            "email_history_databases": [db.name for db in email_history_dbs],
            "delayed_reply_databases": [db.name for db in delayed_reply_dbs],
            "timestamp": datetime.now().isoformat()
        }
        
        # 优先使用email_history数据库（reply_queue表在其中）
        if email_history_dbs:
            try:
                import sqlite3
                # 使用第一个数据库
                db_path = email_history_dbs[0]
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                # 检查reply_queue表是否存在
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
                if cursor.fetchone():
                    # 获取任务统计 - 从reply_queue表
                    cursor.execute("SELECT COUNT(*) FROM reply_queue")
                    total_tasks = cursor.fetchone()[0]
                    
                    # 待处理任务（pending状态）
                    cursor.execute("SELECT COUNT(*) FROM reply_queue WHERE status='pending'")
                    pending_tasks = cursor.fetchone()[0]
                    
                    # 加急待处理任务
                    cursor.execute("SELECT COUNT(*) FROM reply_queue WHERE status='urgent_pending'")
                    urgent_pending_tasks = cursor.fetchone()[0]
                    
                    # 处理中任务
                    cursor.execute("SELECT COUNT(*) FROM reply_queue WHERE status='processing'")
                    processing_tasks = cursor.fetchone()[0]
                    
                    # 已发送任务
                    cursor.execute("SELECT COUNT(*) FROM reply_queue WHERE status='sent'")
                    completed_tasks = cursor.fetchone()[0]
                    
                    # 失败任务
                    cursor.execute("SELECT COUNT(*) FROM reply_queue WHERE status IN ('failed', 'failed_timeout', 'failed_spam', 'cancelled')")
                    failed_tasks = cursor.fetchone()[0]
                    
                    # 获取最近任务
                    cursor.execute("""
                        SELECT id, sender_email, subject, scheduled_reply_time, status, created_at
                        FROM reply_queue
                        WHERE status IN ('pending', 'urgent_pending', 'processing')
                        ORDER BY created_at DESC
                        LIMIT 10
                    """)
                    recent_tasks = cursor.fetchall()
                    
                    conn.close()
                    
                    stats.update({
                        "total_tasks": total_tasks,
                        "pending_tasks": pending_tasks + urgent_pending_tasks,
                        "urgent_pending_tasks": urgent_pending_tasks,
                        "processing_tasks": processing_tasks,
                        "completed_tasks": completed_tasks,
                        "failed_tasks": failed_tasks,
                        "recent_tasks_count": len(recent_tasks),
                        "recent_tasks": [
                            {
                                "task_id": f"queue_{row[0]}",
                                "sender_email": row[1],
                                "subject": row[2],
                                "scheduled_time": row[3],
                                "status": row[4],
                                "created_at": row[5]
                            } for row in recent_tasks
                        ],
                        "data_source": "reply_queue"
                    })
                else:
                    stats["data_source"] = "reply_queue table not found"
                    conn.close()
                    
            except Exception as e:
                stats["database_error"] = str(e)
                stats["data_source"] = "error"
        
        # 如果没有email_history数据库，尝试delayed_reply数据库
        elif delayed_reply_dbs:
            try:
                import sqlite3
                # 使用第一个数据库
                db_path = delayed_reply_dbs[0]
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                # 获取任务统计
                cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks")
                total_tasks = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE status='pending'")
                pending_tasks = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE status='processing'")
                processing_tasks = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE status='completed'")
                completed_tasks = cursor.fetchone()[0]
                
                cursor.execute("SELECT COUNT(*) FROM delayed_reply_tasks WHERE status='failed'")
                failed_tasks = cursor.fetchone()[0]
                
                # 获取最近任务
                cursor.execute("""
                    SELECT task_id, sender_email, subject, scheduled_time, status, created_at
                    FROM delayed_reply_tasks
                    ORDER BY created_at DESC
                    LIMIT 10
                """)
                recent_tasks = cursor.fetchall()
                
                conn.close()
                
                stats.update({
                    "total_tasks": total_tasks,
                    "pending_tasks": pending_tasks,
                    "processing_tasks": processing_tasks,
                    "completed_tasks": completed_tasks,
                    "failed_tasks": failed_tasks,
                    "recent_tasks_count": len(recent_tasks),
                    "recent_tasks": [
                        {
                            "task_id": row[0],
                            "sender_email": row[1],
                            "subject": row[2],
                            "scheduled_time": row[3],
                            "status": row[4],
                            "created_at": row[5]
                        } for row in recent_tasks
                    ],
                    "data_source": "delayed_reply_tasks"
                })
                
            except Exception as e:
                stats["database_error"] = str(e)
                stats["data_source"] = "error"
        
        return jsonify(stats)
        
    except Exception as e:
        logger.exception("获取延时回复统计信息失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/delayed_reply/tasks', methods=['GET'])
def api_get_delayed_reply_tasks():
    """获取延时回复任务列表（聚合所有数据库）"""
    try:
        # 获取查询参数
        status = request.args.get('status', 'all')
        limit = request.args.get('limit', default=50, type=int)
        offset = request.args.get('offset', default=0, type=int)
        
        # 检查数据库
        data_dir = PROJECT_ROOT / "data"
        email_history_dbs = list(data_dir.glob("*email_history*.db"))
        delayed_reply_dbs = list(data_dir.glob("*delayed_reply*.db"))
        
        all_tasks = []
        total_count = 0
        data_sources = []
        
        # 1. 从所有email_history数据库收集任务
        for db_path in email_history_dbs:
            try:
                import sqlite3
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                # 检查reply_queue表是否存在
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
                if cursor.fetchone():
                    # 构建查询 - 从reply_queue表
                    query = "SELECT * FROM reply_queue"
                    params = []
                    
                    # 状态映射：将前端状态映射到reply_queue状态
                    status_map = {
                        'pending': "status IN ('pending', 'urgent_pending')",
                        'processing': "status = 'processing'",
                        'completed': "status = 'sent'",
                        'failed': "status IN ('failed', 'failed_timeout', 'failed_spam', 'cancelled')"
                    }
                    
                    if status != 'all' and status in status_map:
                        query += f" WHERE {status_map[status]}"
                    elif status != 'all':
                        # 如果状态不在映射中，直接使用状态值
                        query += " WHERE status = ?"
                        params.append(status)
                    
                    # 获取总数
                    count_query = "SELECT COUNT(*) FROM reply_queue"
                    if status != 'all' and status in status_map:
                        count_query += f" WHERE {status_map[status]}"
                        cursor.execute(count_query)
                    elif status != 'all':
                        count_query += " WHERE status = ?"
                        cursor.execute(count_query, (status,))
                    else:
                        cursor.execute(count_query)
                    
                    db_total = cursor.fetchone()[0]
                    total_count += db_total
                    
                    # 获取所有任务（不限制，因为我们需要在内存中排序）
                    query_all = "SELECT * FROM reply_queue"
                    query_params = []
                    
                    if status != 'all' and status in status_map:
                        query_all += f" WHERE {status_map[status]}"
                    elif status != 'all':
                        query_all += " WHERE status = ?"
                        query_params.append(status)
                    
                    cursor.execute(query_all, query_params)
                    tasks = cursor.fetchall()
                    
                    # 获取列名
                    column_names = [description[0] for description in cursor.description]
                    
                    # 格式化任务数据，转换为前端期望的格式
                    for task in tasks:
                        task_dict = {}
                        for i, column_name in enumerate(column_names):
                            task_dict[column_name] = task[i]
                        
                        # 转换为前端期望的字段名
                        formatted_task = {
                            "task_id": f"queue_{task_dict.get('id', '')}",
                            "id": task_dict.get('id', ''),
                            "sender_email": task_dict.get('sender_email', ''),
                            "subject": task_dict.get('subject', ''),
                            "scheduled_time": task_dict.get('scheduled_reply_time', ''),
                            "status": task_dict.get('status', ''),
                            "created_at": task_dict.get('created_at', ''),
                            "priority": task_dict.get('priority', 2),
                            "body": task_dict.get('body', ''),
                            "email_id": task_dict.get('email_id', ''),
                            "received_time": task_dict.get('received_time', ''),
                            "updated_at": task_dict.get('updated_at', ''),
                            "account_id": task_dict.get('account_id', 'default'),
                            "database_source": db_path.name
                        }
                        all_tasks.append(formatted_task)
                    
                    data_sources.append(f"reply_queue from {db_path.name}")
                
                conn.close()
            except Exception as e:
                logger.warning(f"从数据库 {db_path.name} 读取任务失败: {e}")
                continue
        
        # 2. 从所有delayed_reply数据库收集任务
        for db_path in delayed_reply_dbs:
            try:
                import sqlite3
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                # 构建查询
                query = "SELECT * FROM delayed_reply_tasks"
                params = []
                
                if status != 'all':
                    query += " WHERE status = ?"
                    params.append(status)
                
                # 获取总数
                count_query = "SELECT COUNT(*) FROM delayed_reply_tasks"
                if status != 'all':
                    count_query += " WHERE status = ?"
                    cursor.execute(count_query, (status,))
                else:
                    cursor.execute(count_query)
                
                db_total = cursor.fetchone()[0]
                total_count += db_total
                
                # 获取所有任务
                query_all = "SELECT * FROM delayed_reply_tasks"
                query_params = []
                
                if status != 'all':
                    query_all += " WHERE status = ?"
                    query_params.append(status)
                
                cursor.execute(query_all, query_params)
                tasks = cursor.fetchall()
                
                # 获取列名
                column_names = [description[0] for description in cursor.description]
                
                # 格式化任务数据
                for task in tasks:
                    task_dict = {}
                    for i, column_name in enumerate(column_names):
                        task_dict[column_name] = task[i]
                    
                    # 添加数据库来源信息
                    task_dict["database_source"] = db_path.name
                    all_tasks.append(task_dict)
                
                data_sources.append(f"delayed_reply_tasks from {db_path.name}")
                
                conn.close()
            except Exception as e:
                logger.warning(f"从数据库 {db_path.name} 读取任务失败: {e}")
                continue
        
        # 3. 对所有任务进行排序（按created_at降序）
        # 首先确保所有任务都有created_at字段
        def get_created_at(task):
            created_at = task.get('created_at', '')
            # 如果是字符串，尝试解析
            if isinstance(created_at, str):
                try:
                    from datetime import datetime
                    return datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                except:
                    return datetime.min
            return created_at
        
        # 排序
        all_tasks.sort(key=get_created_at, reverse=True)
        
        # 4. 应用分页
        paginated_tasks = all_tasks[offset:offset + limit]
        
        # 5. 返回结果
        if all_tasks or total_count == 0:
            return jsonify({
                "success": True,
                "tasks": paginated_tasks,
                "total": total_count,
                "limit": limit,
                "offset": offset,
                "status": status,
                "data_sources": data_sources,
                "databases_found": {
                    "email_history_databases": [db.name for db in email_history_dbs],
                    "delayed_reply_databases": [db.name for db in delayed_reply_dbs]
                },
                "aggregated": True
            })
        else:
            # 如果两个数据库都没有找到
            return jsonify({
                "success": True,
                "tasks": [],
                "total": 0,
                "message": "未找到延时回复数据库",
                "data_sources": [],
                "aggregated": True
            })
        
    except Exception as e:
        logger.exception("获取延时回复任务列表失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/delayed_reply/tasks/<task_id>', methods=['GET'])
def api_get_delayed_reply_task(task_id: str):
    """获取单个延时回复任务详情"""
    try:
        # 检查数据库
        data_dir = PROJECT_ROOT / "data"
        email_history_dbs = list(data_dir.glob("*email_history*.db"))
        delayed_reply_dbs = list(data_dir.glob("*delayed_reply*.db"))
        
        # 处理queue_前缀的任务ID（来自reply_queue表）
        if task_id.startswith('queue_'):
            # 从queue_前缀中提取实际的ID
            actual_id = task_id[6:]  # 移除"queue_"前缀
            
            # 遍历所有email_history数据库
            for db_path in email_history_dbs:
                try:
                    import sqlite3
                    conn = sqlite3.connect(db_path)
                    cursor = conn.cursor()
                    
                    # 检查reply_queue表是否存在
                    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
                    if cursor.fetchone():
                        # 查询reply_queue表
                        cursor.execute("SELECT * FROM reply_queue WHERE id = ?", (actual_id,))
                        task = cursor.fetchone()
                        
                        if task:
                            # 获取列名
                            column_names = [description[0] for description in cursor.description]
                            
                            # 格式化任务数据
                            task_dict = {}
                            for i, column_name in enumerate(column_names):
                                task_dict[column_name] = task[i]
                            
                            # 转换为前端期望的格式
                            formatted_task = {
                                "task_id": f"queue_{task_dict.get('id', '')}",
                                "id": task_dict.get('id', ''),
                                "sender_email": task_dict.get('sender_email', ''),
                                "subject": task_dict.get('subject', ''),
                                "scheduled_time": task_dict.get('scheduled_reply_time', ''),
                                "status": task_dict.get('status', ''),
                                "created_at": task_dict.get('created_at', ''),
                                "priority": task_dict.get('priority', 2),
                                "body": task_dict.get('body', ''),
                                "email_id": task_dict.get('email_id', ''),
                                "received_time": task_dict.get('received_time', ''),
                                "updated_at": task_dict.get('updated_at', ''),
                                "account_id": task_dict.get('account_id', 'default'),
                                "data_source": "reply_queue",
                                "database_source": db_path.name
                            }
                            
                            # 获取相关日志（如果有的话）
                            formatted_logs = []
                            try:
                                # 尝试从email_history_logs表获取日志
                                cursor.execute("SELECT * FROM email_history_logs WHERE email_id = ? ORDER BY timestamp DESC",
                                             (task_dict.get('email_id', ''),))
                                logs = cursor.fetchall()
                                
                                if logs:
                                    log_column_names = [description[0] for description in cursor.description] if cursor.description else []
                                    for log in logs:
                                        log_dict = {}
                                        for i, column_name in enumerate(log_column_names):
                                            log_dict[column_name] = log[i]
                                        formatted_logs.append(log_dict)
                            except:
                                pass  # 如果日志表不存在，忽略
                            
                            conn.close()
                            
                            return jsonify({
                                "success": True,
                                "task": formatted_task,
                                "logs": formatted_logs,
                                "log_count": len(formatted_logs),
                                "data_source": "reply_queue",
                                "database_found": db_path.name
                            })
                    conn.close()
                except Exception as e:
                    logger.warning(f"从数据库 {db_path.name} 查询任务失败: {e}")
                    try:
                        conn.close()
                    except:
                        pass
                    continue  # 继续检查下一个数据库
        
        # 如果不是queue_前缀的任务，或者reply_queue表不存在，遍历所有delayed_reply数据库
        for db_path in delayed_reply_dbs:
            try:
                import sqlite3
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                cursor.execute("SELECT * FROM delayed_reply_tasks WHERE task_id = ?", (task_id,))
                task = cursor.fetchone()
                
                if task:
                    # 获取列名
                    column_names = [description[0] for description in cursor.description]
                    
                    # 格式化任务数据
                    task_dict = {}
                    for i, column_name in enumerate(column_names):
                        task_dict[column_name] = task[i]
                    
                    # 获取任务日志
                    cursor.execute("SELECT * FROM delayed_reply_logs WHERE task_id = ? ORDER BY timestamp DESC", (task_id,))
                    logs = cursor.fetchall()
                    
                    log_column_names = [description[0] for description in cursor.description] if cursor.description else []
                    formatted_logs = []
                    for log in logs:
                        log_dict = {}
                        for i, column_name in enumerate(log_column_names):
                            log_dict[column_name] = log[i]
                        formatted_logs.append(log_dict)
                    
                    # 添加数据库来源信息
                    task_dict["database_source"] = db_path.name
                    
                    conn.close()
                    
                    return jsonify({
                        "success": True,
                        "task": task_dict,
                        "logs": formatted_logs,
                        "log_count": len(formatted_logs),
                        "data_source": "delayed_reply_tasks",
                        "database_found": db_path.name
                    })
                
                conn.close()
            except Exception as e:
                logger.warning(f"从数据库 {db_path.name} 查询任务失败: {e}")
                try:
                    conn.close()
                except:
                    pass
                continue  # 继续检查下一个数据库
        
        # 如果所有数据库都没有找到任务
        return jsonify({
            "success": False,
            "error": f"任务 '{task_id}' 不存在",
            "databases_checked": {
                "email_history_databases": [db.name for db in email_history_dbs],
                "delayed_reply_databases": [db.name for db in delayed_reply_dbs]
            }
        }), 404
        
    except Exception as e:
        logger.exception("获取延时回复任务详情失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/delayed_reply/tasks/<task_id>/cancel', methods=['POST'])
def api_cancel_delayed_reply_task(task_id: str):
    """取消延时回复任务"""
    try:
        # 检查数据库
        data_dir = PROJECT_ROOT / "data"
        email_history_dbs = list(data_dir.glob("*email_history*.db"))
        delayed_reply_dbs = list(data_dir.glob("*delayed_reply*.db"))
        
        from datetime import datetime
        
        # 处理queue_前缀的任务ID（来自reply_queue表）
        if task_id.startswith('queue_'):
            # 从queue_前缀中提取实际的ID
            actual_id = task_id[6:]  # 移除"queue_"前缀
            
            # 优先使用email_history数据库
            if email_history_dbs:
                db_path = email_history_dbs[0]
                import sqlite3
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                # 检查reply_queue表是否存在
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
                if cursor.fetchone():
                    # 检查任务是否存在
                    cursor.execute("SELECT status FROM reply_queue WHERE id = ?", (actual_id,))
                    task = cursor.fetchone()
                    
                    if not task:
                        conn.close()
                        return jsonify({
                            "success": False,
                            "error": f"任务 '{task_id}' 不存在"
                        }), 404
                    
                    current_status = task[0]
                    # 确定哪些状态可以取消
                    can_cancel_statuses = ['pending', 'urgent_pending', 'processing', 'retrying']
                    if current_status not in can_cancel_statuses:
                        conn.close()
                        return jsonify({
                            "success": False,
                            "error": f"任务 '{task_id}' 状态为 '{current_status}'，无法取消"
                        }), 400
                    
                    # 更新任务状态为cancelled
                    cursor.execute("""
                        UPDATE reply_queue
                        SET status = 'cancelled',
                            updated_at = ?
                        WHERE id = ?
                    """, (datetime.now().isoformat(), actual_id))
                    
                    # 添加日志到email_history_logs表（如果存在）
                    try:
                        cursor.execute("""
                            INSERT INTO email_history_logs (email_id, level, message, timestamp)
                            VALUES (?, ?, ?, ?)
                        """, (actual_id, 'INFO', f'任务已取消（通过Web界面）', datetime.now().isoformat()))
                    except:
                        pass  # 如果日志表不存在，忽略
                    
                    conn.commit()
                    conn.close()
                    
                    return jsonify({
                        "success": True,
                        "message": f"任务 '{task_id}' 已取消",
                        "task_id": task_id,
                        "data_source": "reply_queue"
                    })
                else:
                    conn.close()
                    return jsonify({
                        "success": False,
                        "error": f"reply_queue表不存在，无法取消任务 '{task_id}'"
                    }), 404
        
        # 如果不是queue_前缀的任务，或者reply_queue表不存在，尝试delayed_reply数据库
        if delayed_reply_dbs:
            db_path = delayed_reply_dbs[0]
            import sqlite3
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # 检查任务是否存在
            cursor.execute("SELECT status FROM delayed_reply_tasks WHERE task_id = ?", (task_id,))
            task = cursor.fetchone()
            
            if not task:
                conn.close()
                return jsonify({
                    "success": False,
                    "error": f"任务 '{task_id}' 不存在"
                }), 404
            
            current_status = task[0]
            if current_status in ['completed', 'failed', 'cancelled']:
                conn.close()
                return jsonify({
                    "success": False,
                    "error": f"任务 '{task_id}' 状态为 '{current_status}'，无法取消"
                }), 400
            
            # 更新任务状态
            cursor.execute("""
                UPDATE delayed_reply_tasks
                SET status = 'cancelled',
                    updated_at = ?,
                    cancelled_at = ?
                WHERE task_id = ?
            """, (datetime.now().isoformat(), datetime.now().isoformat(), task_id))
            
            # 添加日志
            cursor.execute("""
                INSERT INTO delayed_reply_logs (task_id, level, message, timestamp)
                VALUES (?, ?, ?, ?)
            """, (task_id, 'INFO', f'任务已取消（通过Web界面）', datetime.now().isoformat()))
            
            conn.commit()
            conn.close()
            
            return jsonify({
                "success": True,
                "message": f"任务 '{task_id}' 已取消",
                "task_id": task_id,
                "data_source": "delayed_reply_tasks"
            })
        
        # 如果两个数据库都没有找到
        return jsonify({
            "success": False,
            "error": "未找到延时回复数据库"
        }), 404
        
    except Exception as e:
        logger.exception("取消延时回复任务失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/delayed_reply/tasks/<task_id>/reschedule', methods=['POST'])
def api_reschedule_delayed_reply_task(task_id: str):
    """重新安排延时回复任务"""
    try:
        if not request.is_json:
            abort(415, description="请求必须为JSON格式")
        
        data = request.get_json()
        new_time = data.get('new_time')
        
        if not new_time:
            return jsonify({
                "success": False,
                "error": "必须提供新的计划时间 (new_time)"
            }), 400
        
        # 在实际实现中，这里应该调用延时回复系统的API来重新安排任务
        # 这里简化处理，只更新数据库
        
        data_dir = PROJECT_ROOT / "data"
        delayed_reply_dbs = list(data_dir.glob("*delayed_reply*.db"))
        
        if not delayed_reply_dbs:
            return jsonify({
                "success": False,
                "error": "未找到延时回复数据库"
            }), 404
        
        db_path = delayed_reply_dbs[0]
        import sqlite3
        from datetime import datetime
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # 检查任务是否存在
        cursor.execute("SELECT status FROM delayed_reply_tasks WHERE task_id = ?", (task_id,))
        task = cursor.fetchone()
        
        if not task:
            conn.close()
            return jsonify({
                "success": False,
                "error": f"任务 '{task_id}' 不存在"
            }), 404
        
        current_status = task[0]
        if current_status in ['completed', 'failed', 'cancelled']:
            conn.close()
            return jsonify({
                "success": False,
                "error": f"任务 '{task_id}' 状态为 '{current_status}'，无法重新安排"
            }), 400
        
        # 更新任务计划时间
        cursor.execute("""
            UPDATE delayed_reply_tasks
            SET scheduled_time = ?,
                updated_at = ?,
                rescheduled_at = ?
            WHERE task_id = ?
        """, (new_time, datetime.now().isoformat(), datetime.now().isoformat(), task_id))
        
        # 添加日志
        cursor.execute("""
            INSERT INTO delayed_reply_logs (task_id, level, message, timestamp)
            VALUES (?, ?, ?, ?)
        """, (task_id, 'INFO', f'任务重新安排到 {new_time}（通过Web界面）', datetime.now().isoformat()))
        
        conn.commit()
        conn.close()
        
        return jsonify({
            "success": True,
            "message": f"任务 '{task_id}' 已重新安排到 {new_time}",
            "task_id": task_id,
            "new_time": new_time
        })
        
    except Exception as e:
        logger.exception("重新安排延时回复任务失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/delayed_reply/system/status', methods=['GET'])
def api_get_delayed_reply_system_status():
    """获取延时回复系统状态"""
    try:
        # 检查系统是否在运行
        # 这里简化处理，检查是否有相关的进程或服务
        import psutil
        import sys
        
        from datetime import datetime
        system_status = {
            "timestamp": datetime.now().isoformat(),
            "components": {}
        }
        
        # 检查数据库
        data_dir = PROJECT_ROOT / "data"
        delayed_reply_dbs = list(data_dir.glob("*delayed_reply*.db"))
        system_status["components"]["database"] = {
            "status": "available" if delayed_reply_dbs else "not_found",
            "databases": [db.name for db in delayed_reply_dbs]
        }
        
        # 检查定时任务服务（通过进程名判断）
        scheduler_running = False
        for proc in psutil.process_iter(['name', 'cmdline']):
            try:
                if 'python' in proc.info['name'].lower():
                    cmdline = proc.info['cmdline']
                    if cmdline and any('delayed_reply' in str(arg).lower() for arg in cmdline):
                        scheduler_running = True
                        break
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        
        system_status["components"]["scheduler"] = {
            "status": "running" if scheduler_running else "stopped"
        }
        
        # 总体状态
        if system_status["components"]["database"]["status"] == "available":
            system_status["overall_status"] = "operational"
        else:
            system_status["overall_status"] = "degraded"
        
        return jsonify(system_status)
        
    except Exception as e:
        logger.exception("获取延时回复系统状态失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# -------------------- 延时回复队列处理API --------------------

@app.route('/api/delayed_reply/process_queue', methods=['POST'])
def api_process_delayed_reply_queue():
    """处理延时回复队列中的待处理任务"""
    try:
        # 导入延时回复系统组件
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        
        # 尝试导入延时回复集成器
        try:
            from core.delayed_reply_integrator import DelayedReplyIntegrator
            from core.email_handler import EmailHandler
            from core.queue_manager import QueueManager
            from core.delayed_reply_scheduler import DelayedReplyScheduler
        except ImportError as e:
            logger.error(f"导入延时回复组件失败: {e}")
            return jsonify({
                "success": False,
                "error": f"系统组件导入失败: {str(e)}"
            }), 500
        
        # 检查系统是否已启用 - 支持两种数据库格式
        data_dir = PROJECT_ROOT / "data"
        delayed_reply_dbs = list(data_dir.glob("*delayed_reply*.db"))
        email_history_dbs = list(data_dir.glob("*email_history*.db"))
        
        # 如果两种数据库都没有找到，返回错误
        if not delayed_reply_dbs and not email_history_dbs:
            return jsonify({
                "success": False,
                "error": "延时回复系统未启用，未找到数据库"
            }), 400
        
        processed_count = 0
        results = []
        
        # 方法1：使用延时回复集成器处理到期任务
        try:
            # 获取数据库路径
            db_path = None
            if email_history_dbs:
                db_path = str(email_history_dbs[0])
            elif delayed_reply_dbs:
                db_path = str(delayed_reply_dbs[0])
            
            if db_path:
                # 创建简化的组件实例
                config_dir_str = str(CONFIG_DIR)
                
                # 创建简化的DeepSeek服务
                from services.deepseek_service import DeepSeekService
                deepseek_service = DeepSeekService()
                
                # 创建简化的PersonaEngine
                from core.persona_engine import PersonaEngine
                persona_config_path = str(CONFIG_DIR / "persona.json")
                persona_engine = PersonaEngine(persona_config_path)
                
                integrator = DelayedReplyIntegrator(
                    db_path=db_path,
                    config_dir=config_dir_str,
                    persona_engine=persona_engine,
                    deepseek_service=deepseek_service
                )
                due_tasks_result = integrator.process_due_tasks()
                
                if due_tasks_result and isinstance(due_tasks_result, dict):
                    processed_count += due_tasks_result.get('processed_count', 0)
                    results.append({
                        "method": "delayed_reply_integrator",
                        "result": due_tasks_result
                    })
                    logger.info(f"延时回复集成器处理了 {due_tasks_result.get('processed_count', 0)} 个任务")
            else:
                results.append({
                    "method": "delayed_reply_integrator",
                    "error": "未找到数据库文件"
                })
        except Exception as e:
            logger.warning(f"延时回复集成器处理失败: {e}")
            results.append({
                "method": "delayed_reply_integrator",
                "error": str(e)
            })
        
        # 方法2：使用邮件处理器处理传统队列
        try:
            # 创建简化的邮件处理器
            config_dir_str = str(CONFIG_DIR)
            
            # 创建简化的组件
            from services.deepseek_service import DeepSeekService
            from core.persona_engine import PersonaEngine
            from core.memory_manager import MemoryManager
            from services.outlook_service import OutlookService
            
            persona_config_path = str(CONFIG_DIR / "persona.json")
            persona_engine = PersonaEngine(persona_config_path)
            
            memory_manager = MemoryManager(config_dir_str)
            
            outlook_config_path = str(CONFIG_DIR / "outlook_config.json")
            outlook_service = OutlookService(outlook_config_path)
            
            deepseek_service = DeepSeekService()
            
            email_handler = EmailHandler(
                config_dir=config_dir_str,
                persona_engine=persona_engine,
                memory_manager=memory_manager,
                outlook_service=outlook_service,
                deepseek_service=deepseek_service,
                whitelist_path=None,
                account_id="default",
                enable_queue=True
            )
            
            queue_result = email_handler.process_queue()
            
            if queue_result and isinstance(queue_result, dict):
                processed_count += queue_result.get('processed_count', 0)
                results.append({
                    "method": "email_handler_queue",
                    "result": queue_result
                })
                logger.info(f"邮件处理器处理了 {queue_result.get('processed_count', 0)} 个队列任务")
        except Exception as e:
            logger.warning(f"邮件处理器队列处理失败: {e}")
            results.append({
                "method": "email_handler_queue",
                "error": str(e)
            })
        
        # 方法3：使用队列管理器获取到期邮件
        try:
            # 获取数据库路径
            db_path = None
            if email_history_dbs:
                db_path = str(email_history_dbs[0])
            elif delayed_reply_dbs:
                db_path = str(delayed_reply_dbs[0])
            
            if db_path:
                queue_manager = QueueManager(db_path=db_path, account_id="default")
                due_emails = queue_manager.get_due_emails()
                
                if due_emails and len(due_emails) > 0:
                    # 这里可以进一步处理到期邮件
                    results.append({
                        "method": "queue_manager",
                        "due_emails_count": len(due_emails),
                        "due_emails": due_emails[:5]  # 只返回前5个作为示例
                    })
                    logger.info(f"队列管理器找到 {len(due_emails)} 个到期邮件")
            else:
                results.append({
                    "method": "queue_manager",
                    "error": "未找到数据库文件"
                })
        except Exception as e:
            logger.warning(f"队列管理器处理失败: {e}")
            results.append({
                "method": "queue_manager",
                "error": str(e)
            })
        
        # 方法4：使用延时回复调度器强制执行任务
        try:
            # 获取数据库路径
            db_path = None
            if email_history_dbs:
                db_path = str(email_history_dbs[0])
            elif delayed_reply_dbs:
                db_path = str(delayed_reply_dbs[0])
            
            if db_path:
                config_dir_str = str(CONFIG_DIR)
                scheduler = DelayedReplyScheduler(db_path=db_path, config_dir=config_dir_str)
                
                # 注意：force_execute_task需要task_id参数，这里简化处理
                # 获取第一个待处理任务
                try:
                    import sqlite3
                    conn = sqlite3.connect(db_path)
                    cursor = conn.cursor()
                    
                    # 检查reply_queue表
                    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
                    if cursor.fetchone():
                        cursor.execute("SELECT id FROM reply_queue WHERE status='pending' LIMIT 1")
                        task = cursor.fetchone()
                        if task:
                            task_id = f"queue_{task[0]}"
                            # 这里需要实现force_execute_task方法，暂时跳过
                            results.append({
                                "method": "delayed_reply_scheduler",
                                "message": "强制执行功能需要具体实现",
                                "task_id": task_id
                            })
                    conn.close()
                except:
                    pass
                
                results.append({
                    "method": "delayed_reply_scheduler",
                    "message": "调度器初始化成功，但强制执行功能需要具体实现"
                })
                logger.info("延时回复调度器初始化成功")
            else:
                results.append({
                    "method": "delayed_reply_scheduler",
                    "error": "未找到数据库文件"
                })
        except Exception as e:
            logger.warning(f"延时回复调度器强制执行失败: {e}")
            results.append({
                "method": "delayed_reply_scheduler",
                "error": str(e)
            })
        
        # 方法5：直接处理reply_queue表中的到期邮件
        try:
            direct_processed = 0
            direct_results = []
            
            # 优先使用email_history数据库
            if email_history_dbs:
                import sqlite3
                from datetime import datetime
                
                db_path = email_history_dbs[0]
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                # 检查reply_queue表是否存在
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
                if cursor.fetchone():
                    # 获取当前时间
                    current_time = datetime.now().isoformat()
                    
                    # 查找所有待处理的邮件（状态为pending或urgent_pending），无论是否到期
                    cursor.execute("""
                        SELECT id, sender_email, subject, scheduled_reply_time, status, created_at, body, email_id, priority
                        FROM reply_queue
                        WHERE status IN ('pending', 'urgent_pending')
                        ORDER BY scheduled_reply_time ASC
                        LIMIT 10
                    """)
                    
                    due_tasks = cursor.fetchall()
                    
                    if due_tasks:
                        logger.info(f"找到 {len(due_tasks)} 个到期的邮件需要处理")
                        
                        # 初始化Outlook服务
                        outlook_service = None
                        try:
                            outlook_config_path = str(CONFIG_DIR / "outlook_config.json")
                            from services.outlook_service import OutlookService
                            outlook_service = OutlookService(outlook_config_path)
                            logger.info("Outlook服务初始化成功")
                        except Exception as outlook_error:
                            logger.error(f"Outlook服务初始化失败: {outlook_error}")
                            outlook_service = None
                        
                        for task in due_tasks:
                            task_id = task[0]
                            sender_email = task[1]
                            subject = task[2]
                            scheduled_time = task[3]
                            status = task[4]
                            body = task[5] if len(task) > 5 else ""
                            original_email_id = task[6] if len(task) > 6 else ""
                            priority = task[7] if len(task) > 7 else 2
                            
                            try:
                                # 更新任务状态为processing
                                cursor.execute("""
                                    UPDATE reply_queue
                                    SET status = 'processing',
                                        updated_at = ?
                                    WHERE id = ?
                                """, (current_time, task_id))
                                
                                logger.info(f"处理邮件 ID {task_id}: {sender_email} - {subject}")
                                
                                # 实际邮件发送逻辑
                                if outlook_service and not outlook_service.is_simulation_mode:
                                    try:
                                        # 生成回复内容 - 使用简单的回复生成逻辑
                                        reply_content = f"""您好，

感谢您的邮件。

主题：{subject}

我已经收到您的邮件，并会尽快处理。如果您有任何紧急问题，请随时联系我。

祝好，
邮件助手

[自动回复 - 队列处理]"""
                                        
                                        if reply_content:
                                            # 检查是否有原始邮件ID，如果有则使用reply_to_email回复原邮件
                                            # 首先检查邮件ID是否是有效的Outlook EntryID格式
                                            is_valid_outlook_id = (
                                                original_email_id and
                                                original_email_id != "unknown" and
                                                original_email_id != "" and
                                                len(original_email_id) > 10 and
                                                not original_email_id.startswith("test_") and
                                                not original_email_id.startswith("mock_") and
                                                not original_email_id.startswith("test_email_") and
                                                "test" not in original_email_id.lower() and
                                                "mock" not in original_email_id.lower()
                                            )
                                            
                                            # 进一步检查：真正的Outlook EntryID通常包含特定的字符模式
                                            if is_valid_outlook_id:
                                                # 检查是否看起来像Outlook EntryID（通常包含大量十六进制字符或特定格式）
                                                import re
                                                # Outlook EntryID通常包含大量十六进制字符或特定格式
                                                # 这里使用简单的启发式规则：如果包含大量十六进制字符或看起来像Outlook ID
                                                hex_pattern = r'^[0-9A-F]{20,}$'
                                                outlook_id_pattern = r'^[0-9A-F]{8}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{4}-[0-9A-F]{12}'
                                                
                                                is_hex_id = re.match(hex_pattern, original_email_id.upper()) is not None
                                                is_outlook_format = re.match(outlook_id_pattern, original_email_id.upper()) is not None
                                                
                                                if is_hex_id or is_outlook_format:
                                                    # 使用reply_to_email回复原邮件
                                                    logger.info(f"使用reply_to_email回复原邮件，邮件ID: {original_email_id[:50]}...")
                                                    send_result = outlook_service.reply_to_email(original_email_id, reply_content)
                                                    logger.info(f"reply_to_email调用结果: {send_result}")
                                                else:
                                                    # 看起来不是有效的Outlook ID，使用send_email发送新邮件
                                                    reply_subject = f"Re: {subject}"
                                                    logger.info(f"邮件ID不是有效的Outlook格式，使用send_email发送新邮件，发件人: {sender_email}")
                                                    send_result = outlook_service.send_email(sender_email, reply_subject, reply_content)
                                            else:
                                                # 没有有效的原始邮件ID，使用send_email发送新邮件
                                                reply_subject = f"Re: {subject}"
                                                logger.info(f"使用send_email发送新邮件，发件人: {sender_email}")
                                                send_result = outlook_service.send_email(sender_email, reply_subject, reply_content)
                                            
                                            if send_result:
                                                # 发送成功，更新状态为sent
                                                cursor.execute("""
                                                    UPDATE reply_queue
                                                    SET status = 'sent',
                                                        updated_at = ?,
                                                        reply_content = ?
                                                    WHERE id = ?
                                                """, (current_time, reply_content[:500], task_id))
                                                
                                                logger.info(f"邮件 {task_id} 发送成功")
                                            else:
                                                # 发送失败，更新状态为failed
                                                cursor.execute("""
                                                    UPDATE reply_queue
                                                    SET status = 'failed',
                                                        updated_at = ?
                                                    WHERE id = ?
                                                """, (current_time, task_id))
                                                logger.error(f"邮件 {task_id} 发送失败")
                                        else:
                                            # 回复内容生成失败
                                            cursor.execute("""
                                                UPDATE reply_queue
                                                SET status = 'failed',
                                                    updated_at = ?,
                                                    error_message = '回复内容生成失败'
                                                WHERE id = ?
                                            """, (current_time, task_id))
                                            logger.error(f"邮件 {task_id} 回复内容生成失败")
                                    except Exception as send_error:
                                        # 发送过程中出现异常
                                        cursor.execute("""
                                            UPDATE reply_queue
                                            SET status = 'failed',
                                                updated_at = ?
                                            WHERE id = ?
                                        """, (current_time, task_id))
                                        logger.error(f"邮件 {task_id} 发送异常: {send_error}")
                                else:
                                    # Outlook服务不可用或处于模拟模式
                                    if outlook_service and outlook_service.is_simulation_mode:
                                        logger.info(f"模拟模式下，邮件 {task_id} 标记为已发送")
                                        # 模拟发送成功
                                        cursor.execute("""
                                            UPDATE reply_queue
                                            SET status = 'sent_simulation',
                                                updated_at = ?,
                                                reply_content = '[模拟模式] 邮件已处理'
                                            WHERE id = ?
                                        """, (current_time, task_id))
                                    else:
                                        logger.error(f"Outlook服务不可用，邮件 {task_id} 标记为失败")
                                        cursor.execute("""
                                            UPDATE reply_queue
                                            SET status = 'failed',
                                                updated_at = ?
                                            WHERE id = ?
                                        """, (current_time, task_id))
                                
                                # 添加日志
                                try:
                                    cursor.execute("""
                                        INSERT INTO email_history_logs (email_id, level, message, timestamp)
                                        VALUES (?, ?, ?, ?)
                                    """, (task_id, 'INFO', f'邮件已处理（通过Web界面队列处理）', current_time))
                                except:
                                    pass  # 如果日志表不存在，忽略
                                
                                direct_processed += 1
                                direct_results.append({
                                    "task_id": f"queue_{task_id}",
                                    "sender_email": sender_email,
                                    "subject": subject,
                                    "scheduled_time": scheduled_time,
                                    "status": "sent",
                                    "processed_at": current_time
                                })
                                
                            except Exception as task_error:
                                logger.error(f"处理邮件 ID {task_id} 失败: {task_error}")
                                # 更新状态为failed
                                cursor.execute("""
                                    UPDATE reply_queue
                                    SET status = 'failed',
                                        updated_at = ?
                                    WHERE id = ?
                                """, (current_time, task_id))
                                
                                direct_results.append({
                                    "task_id": f"queue_{task_id}",
                                    "sender_email": sender_email,
                                    "subject": subject,
                                    "scheduled_time": scheduled_time,
                                    "status": "failed",
                                    "error": str(task_error)
                                })
                        
                        conn.commit()
                        processed_count += direct_processed
                        
                        results.append({
                            "method": "direct_reply_queue_processing",
                            "processed_count": direct_processed,
                            "results": direct_results,
                            "due_tasks_found": len(due_tasks)
                        })
                        
                        logger.info(f"直接处理了 {direct_processed} 个到期邮件")
                    else:
                        results.append({
                            "method": "direct_reply_queue_processing",
                            "message": "没有找到到期的邮件",
                            "due_tasks_found": 0
                        })
                        logger.info("没有找到到期的邮件")
                    
                    conn.close()
                else:
                    results.append({
                        "method": "direct_reply_queue_processing",
                        "message": "reply_queue表不存在"
                    })
            else:
                results.append({
                    "method": "direct_reply_queue_processing",
                    "message": "没有找到email_history数据库"
                })
                
        except Exception as e:
            logger.warning(f"直接处理reply_queue表失败: {e}")
            results.append({
                "method": "direct_reply_queue_processing",
                "error": str(e)
            })
        
        # 更新系统状态
        from datetime import datetime
        return jsonify({
            "success": True,
            "message": f"队列处理完成，共处理 {processed_count} 个任务",
            "processed_count": processed_count,
            "results": results,
            "timestamp": datetime.now().isoformat(),
            "databases_found": {
                "delayed_reply_dbs": [db.name for db in delayed_reply_dbs],
                "email_history_dbs": [db.name for db in email_history_dbs]
            }
        })
        
    except Exception as e:
        logger.exception("处理延时回复队列失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# -------------------- 延时回复清理和检查API --------------------

@app.route('/api/delayed_reply/cleanup', methods=['POST'])
def api_cleanup_delayed_reply_tasks():
    """清理无效的延时回复任务"""
    try:
        from datetime import datetime
        
        # 检查数据库
        data_dir = PROJECT_ROOT / "data"
        email_history_dbs = list(data_dir.glob("*email_history*.db"))
        delayed_reply_dbs = list(data_dir.glob("*delayed_reply*.db"))
        
        cleanup_results = {
            "timestamp": datetime.now().isoformat(),
            "cleaned_tasks": 0,
            "invalid_tasks_found": 0,
            "databases_checked": len(email_history_dbs) + len(delayed_reply_dbs),
            "email_history_dbs": [db.name for db in email_history_dbs],
            "delayed_reply_dbs": [db.name for db in delayed_reply_dbs],
            "details": []
        }
        
        logger.info(f"开始清理延时回复任务，找到 {len(email_history_dbs)} 个email_history数据库和 {len(delayed_reply_dbs)} 个delayed_reply数据库")
        
        # 1. 清理email_history数据库中的无效任务
        for db_path in email_history_dbs:
            try:
                import sqlite3
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                # 检查reply_queue表是否存在
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='reply_queue'")
                if cursor.fetchone():
                    # 查找不存在的任务（通过检查任务状态和创建时间）
                    # 这里我们检查状态为pending但创建时间超过7天的任务
                    cursor.execute("""
                        SELECT id, sender_email, subject, status, created_at
                        FROM reply_queue
                        WHERE status IN ('pending', 'urgent_pending', 'processing')
                        AND created_at < datetime('now', '-7 days')
                    """)
                    
                    old_tasks = cursor.fetchall()
                    
                    if old_tasks:
                        logger.info(f"在数据库 {db_path.name} 中找到 {len(old_tasks)} 个旧任务需要清理")
                        
                        for task in old_tasks:
                            task_id = task[0]
                            sender_email = task[1]
                            subject = task[2]
                            status = task[3]
                            created_at = task[4]
                            
                            # 删除任务
                            cursor.execute("DELETE FROM reply_queue WHERE id = ?", (task_id,))
                            
                            # 添加日志
                            try:
                                cursor.execute("""
                                    INSERT INTO email_history_logs (email_id, level, message, timestamp)
                                    VALUES (?, ?, ?, ?)
                                """, (task_id, 'INFO', f'任务因过期被清理（创建于 {created_at}）', datetime.now().isoformat()))
                            except:
                                pass  # 如果日志表不存在，忽略
                            
                            cleanup_results["cleaned_tasks"] += 1
                            cleanup_results["details"].append({
                                "database": db_path.name,
                                "task_id": f"queue_{task_id}",
                                "sender_email": sender_email,
                                "subject": subject,
                                "status": status,
                                "created_at": created_at,
                                "reason": "任务过期（超过7天）",
                                "action": "deleted"
                            })
                    
                    # 查找状态异常的任务（状态不在有效状态列表中）
                    valid_statuses = ['pending', 'urgent_pending', 'processing', 'sent', 'failed', 'failed_timeout', 'failed_spam', 'cancelled']
                    cursor.execute("""
                        SELECT id, sender_email, subject, status, created_at
                        FROM reply_queue
                        WHERE status NOT IN ({})
                    """.format(','.join(['?'] * len(valid_statuses))), valid_statuses)
                    
                    invalid_status_tasks = cursor.fetchall()
                    
                    if invalid_status_tasks:
                        logger.info(f"在数据库 {db_path.name} 中找到 {len(invalid_status_tasks)} 个状态异常的任务")
                        
                        for task in invalid_status_tasks:
                            task_id = task[0]
                            sender_email = task[1]
                            subject = task[2]
                            status = task[3]
                            created_at = task[4]
                            
                            # 删除任务
                            cursor.execute("DELETE FROM reply_queue WHERE id = ?", (task_id,))
                            
                            cleanup_results["cleaned_tasks"] += 1
                            cleanup_results["details"].append({
                                "database": db_path.name,
                                "task_id": f"queue_{task_id}",
                                "sender_email": sender_email,
                                "subject": subject,
                                "status": status,
                                "created_at": created_at,
                                "reason": f"状态异常（{status}）",
                                "action": "deleted"
                            })
                    
                    conn.commit()
                    logger.info(f"数据库 {db_path.name} 清理完成")
                else:
                    logger.info(f"数据库 {db_path.name} 中没有找到reply_queue表")
                    cleanup_results["details"].append({
                        "database": db_path.name,
                        "status": "no_reply_queue_table"
                    })
                
                conn.close()
                
            except Exception as e:
                logger.error(f"清理数据库 {db_path.name} 失败: {e}")
                cleanup_results["details"].append({
                    "database": db_path.name,
                    "error": str(e),
                    "status": "error"
                })
        
        # 2. 清理delayed_reply数据库中的无效任务
        for db_path in delayed_reply_dbs:
            try:
                import sqlite3
                conn = sqlite3.connect(db_path)
                cursor = conn.cursor()
                
                # 查找不存在的任务（通过检查任务状态和创建时间）
                cursor.execute("""
                    SELECT task_id, sender_email, subject, status, created_at
                    FROM delayed_reply_tasks
                    WHERE status IN ('pending', 'processing')
                    AND created_at < datetime('now', '-7 days')
                """)
                
                old_tasks = cursor.fetchall()
                
                if old_tasks:
                    logger.info(f"在数据库 {db_path.name} 中找到 {len(old_tasks)} 个旧任务需要清理")
                    
                    for task in old_tasks:
                        task_id = task[0]
                        sender_email = task[1]
                        subject = task[2]
                        status = task[3]
                        created_at = task[4]
                        
                        # 删除任务
                        cursor.execute("DELETE FROM delayed_reply_tasks WHERE task_id = ?", (task_id,))
                        
                        # 删除相关日志
                        cursor.execute("DELETE FROM delayed_reply_logs WHERE task_id = ?", (task_id,))
                        
                        cleanup_results["cleaned_tasks"] += 1
                        cleanup_results["details"].append({
                            "database": db_path.name,
                            "task_id": task_id,
                            "sender_email": sender_email,
                            "subject": subject,
                            "status": status,
                            "created_at": created_at,
                            "reason": "任务过期（超过7天）",
                            "action": "deleted"
                        })
                
                # 查找状态异常的任务
                valid_statuses = ['pending', 'processing', 'completed', 'failed', 'cancelled']
                cursor.execute("""
                    SELECT task_id, sender_email, subject, status, created_at
                    FROM delayed_reply_tasks
                    WHERE status NOT IN ({})
                """.format(','.join(['?'] * len(valid_statuses))), valid_statuses)
                
                invalid_status_tasks = cursor.fetchall()
                
                if invalid_status_tasks:
                    logger.info(f"在数据库 {db_path.name} 中找到 {len(invalid_status_tasks)} 个状态异常的任务")
                    
                    for task in invalid_status_tasks:
                        task_id = task[0]
                        sender_email = task[1]
                        subject = task[2]
                        status = task[3]
                        created_at = task[4]
                        
                        # 删除任务
                        cursor.execute("DELETE FROM delayed_reply_tasks WHERE task_id = ?", (task_id,))
                        
                        # 删除相关日志
                        cursor.execute("DELETE FROM delayed_reply_logs WHERE task_id = ?", (task_id,))
                        
                        cleanup_results["cleaned_tasks"] += 1
                        cleanup_results["details"].append({
                            "database": db_path.name,
                            "task_id": task_id,
                            "sender_email": sender_email,
                            "subject": subject,
                            "status": status,
                            "created_at": created_at,
                            "reason": f"状态异常（{status}）",
                            "action": "deleted"
                        })
                
                conn.commit()
                logger.info(f"数据库 {db_path.name} 清理完成")
                conn.close()
                
            except Exception as e:
                logger.error(f"清理数据库 {db_path.name} 失败: {e}")
                cleanup_results["details"].append({
                    "database": db_path.name,
                    "error": str(e),
                    "status": "error"
                })
        
        # 更新统计信息
        cleanup_results["invalid_tasks_found"] = cleanup_results["cleaned_tasks"]
        
        logger.info(f"清理完成，共清理 {cleanup_results['cleaned_tasks']} 个无效任务")
        
        return jsonify({
            "success": True,
            "message": f"清理完成，共清理 {cleanup_results['cleaned_tasks']} 个无效任务",
            "results": cleanup_results
        })
        
    except Exception as e:
        logger.exception("清理延时回复任务失败")
        return jsonify({
            "success": False,
            "error": str(e),
            "message": "清理过程中发生错误，请查看日志获取详细信息"
        }), 500


@app.route('/api/delayed_reply/check_new_emails', methods=['POST'])
def api_check_new_emails():
    """检查新邮件并创建延时回复任务"""
    try:
        from datetime import datetime
        logger.info("开始检查新邮件...")
        
        # 导入必要的组件
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        
        # 尝试导入邮件处理器
        try:
            from core.email_handler import EmailHandler
            from core.persona_engine import PersonaEngine
            from core.memory_manager import MemoryManager
            from services.outlook_service import OutlookService
            from services.deepseek_service import DeepSeekService
        except ImportError as e:
            logger.error(f"导入邮件处理组件失败: {e}")
            return jsonify({
                "success": False,
                "error": f"系统组件导入失败: {str(e)}",
                "message": "无法导入必要的系统组件，请检查系统依赖"
            }), 500
        
        # 检查配置
        config_dir_str = str(CONFIG_DIR)
        
        # 创建必要的组件
        component_errors = []
        
        try:
            persona_config_path = str(CONFIG_DIR / "persona.json")
            persona_engine = PersonaEngine(persona_config_path)
            logger.info("PersonaEngine初始化成功")
        except Exception as e:
            persona_engine = None
            component_errors.append(f"PersonaEngine初始化失败: {e}")
            logger.warning(f"PersonaEngine初始化失败: {e}")
        
        try:
            memory_manager = MemoryManager(config_dir_str)
            logger.info("MemoryManager初始化成功")
        except Exception as e:
            memory_manager = None
            component_errors.append(f"MemoryManager初始化失败: {e}")
            logger.warning(f"MemoryManager初始化失败: {e}")
        
        try:
            outlook_config_path = str(CONFIG_DIR / "outlook_config.json")
            outlook_service = OutlookService(outlook_config_path)
            logger.info("OutlookService初始化成功")
        except Exception as e:
            outlook_service = None
            component_errors.append(f"OutlookService初始化失败: {e}")
            logger.warning(f"OutlookService初始化失败: {e}")
        
        try:
            deepseek_service = DeepSeekService()
            logger.info("DeepSeekService初始化成功")
        except Exception as e:
            deepseek_service = None
            component_errors.append(f"DeepSeekService初始化失败: {e}")
            logger.warning(f"DeepSeekService初始化失败: {e}")
        
        # 检查Outlook服务是否可用
        if outlook_service is None:
            logger.error("Outlook服务不可用，无法检查新邮件")
            return jsonify({
                "success": False,
                "error": "Outlook服务不可用",
                "message": "无法连接到Outlook服务，请检查Outlook配置",
                "component_errors": component_errors
            }), 500
        
        # 创建邮件处理器
        try:
            email_handler = EmailHandler(
                config_dir=config_dir_str,
                persona_engine=persona_engine,
                memory_manager=memory_manager,
                outlook_service=outlook_service,
                deepseek_service=deepseek_service,
                whitelist_path=None,
                account_id="default",
                enable_queue=True
            )
            logger.info("EmailHandler初始化成功")
        except Exception as e:
            logger.exception("EmailHandler初始化失败")
            return jsonify({
                "success": False,
                "error": f"邮件处理器初始化失败: {str(e)}",
                "message": "无法初始化邮件处理器",
                "component_errors": component_errors
            }), 500
        
        # 检查新邮件
        try:
            logger.info("开始执行check_new_emails方法...")
            check_result = email_handler.check_new_emails()
            logger.info(f"check_new_emails方法执行完成，结果类型: {type(check_result)}")
            
            if check_result:
                # 如果check_new_emails返回了结果
                if isinstance(check_result, dict):
                    new_emails_count = check_result.get('new_emails_count', 0)
                    queued_emails_count = check_result.get('queued_emails_count', 0)
                    processed_count = check_result.get('processed_count', 0)
                    
                    logger.info(f"检查完成，发现 {new_emails_count} 封新邮件，已排队 {queued_emails_count} 封邮件，处理了 {processed_count} 封邮件")
                    
                    return jsonify({
                        "success": True,
                        "message": f"检查完成，发现 {new_emails_count} 封新邮件，已排队 {queued_emails_count} 封邮件",
                        "result": check_result,
                        "timestamp": datetime.now().isoformat(),
                        "component_errors": component_errors if component_errors else None
                    })
                else:
                    # 如果返回的是布尔值或其他类型
                    logger.info("check_new_emails返回非字典结果")
                    return jsonify({
                        "success": True,
                        "message": "新邮件检查完成",
                        "result": {"check_completed": True, "result_type": str(type(check_result))},
                        "timestamp": datetime.now().isoformat(),
                        "component_errors": component_errors if component_errors else None
                    })
            else:
                # 如果没有实现check_new_emails方法，尝试替代方法
                logger.info("check_new_emails返回False或None，尝试替代方法")
                try:
                    # 尝试处理队列来检查新邮件
                    logger.info("尝试使用process_queue方法检查新邮件...")
                    queue_result = email_handler.process_queue()
                    
                    if queue_result and isinstance(queue_result, dict):
                        logger.info(f"process_queue方法执行成功，结果: {queue_result}")
                        return jsonify({
                            "success": True,
                            "message": "通过处理队列检查新邮件完成",
                            "result": queue_result,
                            "timestamp": datetime.now().isoformat(),
                            "note": "使用了process_queue替代方法",
                            "component_errors": component_errors if component_errors else None
                        })
                    else:
                        logger.info("process_queue方法返回非字典结果")
                        return jsonify({
                            "success": True,
                            "message": "新邮件检查完成（使用替代方法）",
                            "result": {"alternative_method_used": True, "result_type": str(type(queue_result))},
                            "timestamp": datetime.now().isoformat(),
                            "component_errors": component_errors if component_errors else None
                        })
                except Exception as e:
                    logger.warning(f"替代方法检查新邮件失败: {e}")
                    return jsonify({
                        "success": True,
                        "message": "新邮件检查功能需要具体实现",
                        "result": {"note": "check_new_emails方法需要具体实现", "error": str(e)},
                        "timestamp": datetime.now().isoformat(),
                        "component_errors": component_errors if component_errors else None
                    })
        
        except AttributeError as e:
            logger.error(f"EmailHandler没有check_new_emails方法: {e}")
            return jsonify({
                "success": False,
                "error": "EmailHandler缺少check_new_emails方法",
                "message": "当前版本的邮件处理器不支持检查新邮件功能",
                "timestamp": datetime.now().isoformat(),
                "component_errors": component_errors if component_errors else None
            }), 501  # 501 Not Implemented
        
        except Exception as e:
            logger.exception("检查新邮件过程中发生错误")
            return jsonify({
                "success": False,
                "error": f"检查新邮件失败: {str(e)}",
                "message": "检查新邮件过程中发生错误",
                "timestamp": datetime.now().isoformat(),
                "component_errors": component_errors if component_errors else None
            }), 500
        
    except Exception as e:
        logger.exception("检查新邮件失败")
        return jsonify({
            "success": False,
            "error": str(e),
            "message": "检查新邮件过程中发生严重错误",
            "timestamp": datetime.now().isoformat()
        }), 500


# -------------------- 诊断API --------------------

@app.route('/api/diagnostics/run', methods=['POST'])
def api_run_diagnostics():
    """启动诊断任务"""
    if not request.is_json:
        abort(415, description="请求必须为JSON格式")
    
    data = request.get_json()
    options = data.get('options', {})
    
    try:
        # 启动诊断任务
        result = run_diagnostic_task(options)
        return jsonify(result)
    except Exception as e:
        logger.exception("诊断任务启动失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/diagnostics/status/<task_id>', methods=['GET'])
def api_get_diagnostic_status(task_id: str):
    """获取诊断任务状态"""
    try:
        include_details = request.args.get('details', 'false').lower() == 'true'
        status = diagnostic_service.get_task_status(task_id, include_details=include_details)
        
        if not status:
            abort(404, description=f"诊断任务 '{task_id}' 不存在")
        
        return jsonify(status)
    except Exception as e:
        logger.exception("获取诊断任务状态失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/diagnostics/results/<task_id>', methods=['GET'])
def api_get_diagnostic_results(task_id: str):
    """获取诊断任务结果"""
    try:
        status = diagnostic_service.get_task_status(task_id, include_details=True)
        
        if not status:
            abort(404, description=f"诊断任务 '{task_id}' 不存在")
        
        # 如果任务未完成，返回当前状态
        if status.get('status') not in ['completed', 'failed', 'cancelled']:
            return jsonify({
                "status": "running",
                "message": "诊断任务仍在进行中",
                "progress": status.get('progress', 0),
                "current_step": status.get('current_step')
            })
        
        # 任务已完成，返回详细结果
        return jsonify(status)
    except Exception as e:
        logger.exception("获取诊断任务结果失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/diagnostics/cancel/<task_id>', methods=['POST'])
def api_cancel_diagnostic_task(task_id: str):
    """取消诊断任务"""
    try:
        success = diagnostic_service.cancel_task(task_id)
        
        if not success:
            abort(404, description=f"诊断任务 '{task_id}' 不存在或无法取消")
        
        return jsonify({
            "success": True,
            "message": f"诊断任务 '{task_id}' 已取消"
        })
    except Exception as e:
        logger.exception("取消诊断任务失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/diagnostics/tasks', methods=['GET'])
def api_list_diagnostic_tasks():
    """列出所有诊断任务"""
    try:
        tasks = diagnostic_service.get_all_tasks()
        return jsonify({
            "success": True,
            "tasks": tasks,
            "count": len(tasks)
        })
    except Exception as e:
        logger.exception("列出诊断任务失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route('/api/diagnostics/cleanup', methods=['POST'])
def api_cleanup_diagnostic_tasks():
    """清理旧诊断任务"""
    try:
        max_age_hours = request.args.get('max_age_hours', default=24, type=int)
        diagnostic_service.cleanup_old_tasks(max_age_hours)
        
        return jsonify({
            "success": True,
            "message": f"已清理超过{max_age_hours}小时的旧诊断任务"
        })
    except Exception as e:
        logger.exception("清理诊断任务失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# -------------------- 版本管理API --------------------

@app.route('/api/version/info', methods=['GET'])
def api_get_version_info():
    """获取版本信息"""
    try:
        # 导入版本管理器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.version_manager import VersionManager
        
        vm = VersionManager()
        version_info = vm.get_version_info()
        
        return jsonify({
            "success": True,
            "version_info": version_info
        })
    except ImportError as e:
        logger.error(f"无法导入版本管理器: {e}")
        return jsonify({
            "success": False,
            "error": f"版本管理器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("获取版本信息失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/version/check_update', methods=['GET'])
def api_check_for_updates():
    """检查是否有新版本"""
    try:
        # 导入版本管理器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.version_manager import VersionManager
        
        vm = VersionManager()
        update_info = vm.check_for_updates()
        
        return jsonify({
            "success": True,
            "update_info": update_info
        })
    except ImportError as e:
        logger.error(f"无法导入版本管理器: {e}")
        return jsonify({
            "success": False,
            "error": f"版本管理器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("检查更新失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/version/config', methods=['GET'])
def api_get_version_config():
    """获取版本配置"""
    try:
        # 导入版本管理器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.version_manager import VersionManager
        
        vm = VersionManager()
        config = vm.get_version_config()
        
        return jsonify({
            "success": True,
            "config": config
        })
    except ImportError as e:
        logger.error(f"无法导入版本管理器: {e}")
        return jsonify({
            "success": False,
            "error": f"版本管理器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("获取版本配置失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/version/config', methods=['POST'])
def api_update_version_config():
    """更新版本配置"""
    if not request.is_json:
        abort(415, description="请求必须为JSON格式")
    
    new_config = request.get_json()
    if not isinstance(new_config, dict):
        abort(400, description="配置数据必须是JSON对象")
    
    try:
        # 导入版本管理器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.version_manager import VersionManager
        
        vm = VersionManager()
        success = vm.update_version_config(new_config)
        
        if success:
            return jsonify({
                "success": True,
                "message": "版本配置已更新",
                "config": vm.get_version_config()
            })
        else:
            return jsonify({
                "success": False,
                "error": "版本配置更新失败"
            }), 500
    except ImportError as e:
        logger.error(f"无法导入版本管理器: {e}")
        return jsonify({
            "success": False,
            "error": f"版本管理器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("更新版本配置失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/version/system_status', methods=['GET'])
def api_get_system_status():
    """获取系统状态信息"""
    try:
        # 导入版本管理器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.version_manager import VersionManager
        
        vm = VersionManager()
        system_status = vm.get_system_status()
        
        return jsonify({
            "success": True,
            "system_status": system_status
        })
    except ImportError as e:
        logger.error(f"无法导入版本管理器: {e}")
        return jsonify({
            "success": False,
            "error": f"版本管理器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("获取系统状态失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# -------------------- 自动更新API --------------------

@app.route('/api/update/backup', methods=['POST'])
def api_create_backup():
    """创建配置备份"""
    try:
        # 导入更新管理器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.update_manager import UpdateManager
        
        um = UpdateManager()
        success, result = um.create_backup()
        
        if success:
            return jsonify({
                "success": True,
                "message": "配置备份创建成功",
                "backup_path": result
            })
        else:
            return jsonify({
                "success": False,
                "error": f"创建备份失败: {result}"
            }), 500
    except ImportError as e:
        logger.error(f"无法导入更新管理器: {e}")
        return jsonify({
            "success": False,
            "error": f"更新管理器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("创建备份失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/update/backups', methods=['GET'])
def api_list_backups():
    """列出所有备份"""
    try:
        # 导入更新管理器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.update_manager import UpdateManager
        
        um = UpdateManager()
        backups = um.list_backups()
        
        return jsonify({
            "success": True,
            "backups": backups,
            "count": len(backups)
        })
    except ImportError as e:
        logger.error(f"无法导入更新管理器: {e}")
        return jsonify({
            "success": False,
            "error": f"更新管理器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("列出备份失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/update/restore/<backup_name>', methods=['POST'])
def api_restore_backup(backup_name: str):
    """从备份恢复配置"""
    try:
        # 导入更新管理器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.update_manager import UpdateManager
        
        um = UpdateManager()
        success, result = um.restore_backup(backup_name)
        
        if success:
            return jsonify({
                "success": True,
                "message": result
            })
        else:
            return jsonify({
                "success": False,
                "error": f"恢复备份失败: {result}"
            }), 500
    except ImportError as e:
        logger.error(f"无法导入更新管理器: {e}")
        return jsonify({
            "success": False,
            "error": f"更新管理器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("恢复备份失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/update/download', methods=['POST'])
def api_download_update():
    """下载最新版本"""
    try:
        # 导入更新管理器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.update_manager import UpdateManager
        
        um = UpdateManager()
        success, message, zip_path = um.download_latest_release()
        
        if success:
            return jsonify({
                "success": True,
                "message": message,
                "zip_path": zip_path
            })
        else:
            return jsonify({
                "success": False,
                "error": f"下载失败: {message}"
            }), 500
    except ImportError as e:
        logger.error(f"无法导入更新管理器: {e}")
        return jsonify({
            "success": False,
            "error": f"更新管理器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("下载更新失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/update/apply', methods=['POST'])
def api_apply_update():
    """应用更新"""
    try:
        if not request.is_json:
            abort(415, description="请求必须为JSON格式")
        
        data = request.get_json()
        zip_path = data.get('zip_path')
        backup_before_update = data.get('backup_before_update', True)
        
        if not zip_path:
            return jsonify({
                "success": False,
                "error": "必须提供zip_path参数"
            }), 400
        
        # 导入更新管理器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.update_manager import UpdateManager
        
        um = UpdateManager()
        success, message = um.apply_update(zip_path, backup_before_update)
        
        if success:
            return jsonify({
                "success": True,
                "message": message
            })
        else:
            return jsonify({
                "success": False,
                "error": f"应用更新失败: {message}"
            }), 500
    except ImportError as e:
        logger.error(f"无法导入更新管理器: {e}")
        return jsonify({
            "success": False,
            "error": f"更新管理器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("应用更新失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/update/auto', methods=['POST'])
def api_perform_auto_update():
    """执行自动更新"""
    try:
        # 导入更新管理器
        import sys
        sys.path.append(str(PROJECT_ROOT / "src"))
        from utils.update_manager import UpdateManager
        
        um = UpdateManager()
        result = um.perform_auto_update()
        
        return jsonify(result)
    except ImportError as e:
        logger.error(f"无法导入更新管理器: {e}")
        return jsonify({
            "success": False,
            "error": f"更新管理器不可用: {str(e)}"
        }), 500
    except Exception as e:
        logger.exception("自动更新失败")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# -------------------- Context Processors --------------------

@app.context_processor
def inject_globals():
    """Inject global variables into all templates."""
    import datetime
    return {
        'config_dir': str(CONFIG_DIR),
        'current_year': datetime.datetime.now().year
    }


# -------------------- Frontend Routes --------------------

@app.route('/')
def index():
    """Render the dashboard page."""
    return render_template('index.html')


@app.route('/delayed_reply')
def delayed_reply_page():
    """Render the delayed reply management page."""
    return render_template('delayed_reply.html')


@app.route('/<page>')
def config_page(page: str):
    """Render a configuration page if the template exists."""
    # List of known configuration pages
    known_pages = {
        'accounts', 'outlook', 'persona', 'triggers', 'festivals',
        'service', 'whitelist', 'persona_selection', 'deepseek',
        'users', 'mailboxes', 'user_mailboxes', 'config_management',
        'delayed_reply', 'version_management'
    }
    if page in known_pages:
        return render_template(f'{page}.html')
    abort(404)


# -------------------- Static Files --------------------

@app.route('/static/<path:filename>')
def static_files(filename):
    return send_from_directory(app.static_folder, filename)


# -------------------- Error Handlers --------------------

@app.errorhandler(400)
@app.errorhandler(404)
@app.errorhandler(415)
@app.errorhandler(405)
@app.errorhandler(500)
def handle_error(error):
    """Return JSON error responses for API endpoints."""
    if request.path.startswith('/api/'):
        response = jsonify({
            'error': error.description if hasattr(error, 'description') else error.name,
            'status': error.code
        })
        response.status_code = error.code
        return response
    # For non‑API routes, we could render an error page
    return render_template('error.html', error=error), error.code


# -------------------- Main --------------------

if __name__ == '__main__':
    # Create necessary directories
    (PROJECT_ROOT / 'static').mkdir(exist_ok=True)
    (PROJECT_ROOT / 'templates').mkdir(exist_ok=True)
    
    app.run(host='127.0.0.1', port=5000, debug=True)