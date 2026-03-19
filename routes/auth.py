from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from db import get_db_connection
from werkzeug.security import check_password_hash, generate_password_hash

auth = Blueprint('auth', __name__)

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        senha = request.form['senha']
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id_usuario, nome, email, senha, cargo FROM usuario WHERE email = %s", (email,))
            usuario = cursor.fetchone()
            if usuario and check_password_hash(usuario['senha'], senha):
                session['logged_in'] = True
                session['user_id'] = usuario['id_usuario']
                session['nome'] = usuario['nome']
                session['email'] = usuario['email']
                session['cargo'] = usuario['cargo']
                return redirect(url_for('dashboard.dashboard'))
            else:
                if 'invalid_login' not in session:
                    flash('Credenciais inválidas', 'danger');
                    session['invalid_login'] = True
                return redirect(url_for('auth.login'))
        finally:
            cursor.close()
            conn.close()
    return render_template('login.html')

@auth.route('/logout')
def logout():
    session.clear()
    flash('Você foi desconectado com sucesso', 'info')
    return redirect(url_for('auth.login'))

@auth.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        nome = request.form['nome'].strip()
        email = request.form['email'].strip().lower()
        senha = request.form['senha']
        if not nome or not email or not senha:
            flash('Preencha todos os campos.', 'danger')
            return render_template('register.html')
        if len(senha) < 6 or len(senha) > 16:
            flash('A senha deve ter entre 6 e 16 caracteres.', 'danger')
            return render_template('register.html')
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id_usuario FROM usuario WHERE email = %s", (email,))
            if cursor.fetchone():
                flash('Email já cadastrado.', 'danger')
                return render_template('register.html')
            import random
            for _ in range(10):
                id_usuario = int(''.join([str(random.randint(0, 9)) for _ in range(6)]))
                cursor.execute("SELECT id_usuario FROM usuario WHERE id_usuario = %s", (id_usuario,))
                if not cursor.fetchone():
                    break
            else:
                flash('Erro ao gerar ID de usuário. Tente novamente.', 'danger')
                return render_template('register.html')
            for _ in range(10):
                matricula = ''.join([str(random.randint(0, 9)) for _ in range(6)])
                cursor.execute("SELECT id_usuario FROM usuario WHERE matricula = %s", (matricula,))
                if not cursor.fetchone():
                    break
            else:
                flash('Erro ao gerar matrícula. Tente novamente.', 'danger')
                return render_template('register.html')
            senha_hash = generate_password_hash(senha)
            cursor.execute(
                "INSERT INTO usuario (id_usuario, nome, email, senha, cargo, matricula) VALUES (%s, %s, %s, %s, 0, %s)",
                (id_usuario, nome, email, senha_hash, matricula)
            )
            conn.commit()
            flash('Cadastro realizado com sucesso! Faça login para acessar.', 'success')
            return redirect(url_for('auth.login'))
        finally:
            cursor.close()
            conn.close()
    return render_template('register.html')