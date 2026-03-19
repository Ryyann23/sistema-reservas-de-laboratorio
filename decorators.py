from functools import wraps
from flask import session, redirect, url_for, flash, jsonify

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'logged_in' not in session:
            flash('Por favor, faça login para acessar esta página', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def cargo_required(*cargos):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'cargo' not in session or session['cargo'] not in cargos:
                flash('Você não tem permissão para acessar esta página', 'danger')
                return redirect(url_for('main.turmas_page'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def turma_permission_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'cargo' not in session or int(session['cargo']) < 4:
            return jsonify({"error": "Acesso não autorizado"}), 403
        return f(*args, **kwargs)
    return decorated_function