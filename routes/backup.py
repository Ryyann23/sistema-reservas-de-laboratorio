from flask import Blueprint, request, jsonify, send_from_directory, session, render_template
from decorators import login_required
import os
import subprocess
import gzip
import shutil
from datetime import datetime

backup_bp = Blueprint('backup', __name__)

BACKUP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'backups', 'mysql', 'arquivos'))
os.makedirs(BACKUP_DIR, exist_ok=True)  

DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '123456789',
    'database': 'tde_nayron'
}

def list_backups():
    arquivos = []
    for nome in os.listdir(BACKUP_DIR):
        if nome.endswith('.gz') or nome.endswith('.sql'):
            caminho = os.path.join(BACKUP_DIR, nome)
            stat = os.stat(caminho)
            arquivos.append({
                'nome': nome,
                'data': datetime.fromtimestamp(stat.st_mtime).strftime('%d/%m/%Y %H:%M'),
                'tamanho': f"{stat.st_size // 1024} KB"
            })
    arquivos.sort(key=lambda x: x['data'], reverse=True)
    return arquivos

@backup_bp.route('/api/backups/list')
@login_required
def api_list_backups():
    return jsonify(list_backups())

@backup_bp.route('/api/backups/download/<nome>')
@login_required
def api_download_backup(nome):
    return send_from_directory(BACKUP_DIR, nome, as_attachment=True)

@backup_bp.route('/api/backups/run', methods=['POST'])
@login_required
def api_run_backup():
    try:
        script_path = os.path.join(os.path.dirname(__file__), '../backups/backup_unificado.py')
        result = subprocess.run(['python', script_path], capture_output=True, text=True, timeout=600)
        if result.returncode == 0:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': result.stderr or result.stdout})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@backup_bp.route('/api/backups/restore', methods=['POST'])
@login_required
def api_restore_backup():
    file = request.files.get('restoreFile')
    if not file:
        return jsonify({'success': False, 'error': 'Arquivo não enviado'})
    filename = file.filename
    if not (filename.endswith('.gz') or filename.endswith('.sql')):
        return jsonify({'success': False, 'error': 'Formato de arquivo inválido'})
    temp_path = os.path.join(BACKUP_DIR, 'temp_restore.gz')
    file.save(temp_path)
    try:
        if filename.endswith('.gz'):
            sql_path = temp_path.replace('.gz', '.sql')
            with gzip.open(temp_path, 'rb') as f_in, open(sql_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
        else:
            sql_path = temp_path
        cmd = [
            'mysql',
            '-h', DB_CONFIG['host'],
            '-u', DB_CONFIG['user'],
            f"-p{DB_CONFIG['password']}",
            DB_CONFIG['database']
        ]
        with open(sql_path, 'rb') as sql_file:
            proc = subprocess.run(cmd, stdin=sql_file, capture_output=True, text=True)
        os.remove(temp_path)
        if sql_path != temp_path and os.path.exists(sql_path):
            os.remove(sql_path)
        if proc.returncode == 0:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': proc.stderr})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@backup_bp.route('/api/backups/restore_file', methods=['POST'])
@login_required
def api_restore_backup_file():
    data = request.get_json()
    nome = data.get('nome')
    if not nome:
        return jsonify({'success': False, 'error': 'Arquivo não informado'})
    file_path = os.path.join(BACKUP_DIR, nome)
    if not os.path.exists(file_path):
        return jsonify({'success': False, 'error': 'Arquivo não encontrado'})
    try:
        if nome.endswith('.gz'):
            sql_path = file_path.replace('.gz', '.sql')
            with gzip.open(file_path, 'rb') as f_in, open(sql_path, 'wb') as f_out:
                shutil.copyfileobj(f_in, f_out)
        else:
            sql_path = file_path
        cmd = [
            'mysql',
            '-h', DB_CONFIG['host'],
            '-u', DB_CONFIG['user'],
            f"-p{DB_CONFIG['password']}",
            DB_CONFIG['database']
        ]
        with open(sql_path, 'rb') as sql_file:
            proc = subprocess.run(cmd, stdin=sql_file, capture_output=True, text=True)
        if sql_path != file_path and os.path.exists(sql_path):
            os.remove(sql_path)
        if proc.returncode == 0:
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': proc.stderr})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})