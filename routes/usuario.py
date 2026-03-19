from flask import Blueprint, request, jsonify, session
from db import get_db_connection
from decorators import login_required
import mysql.connector
import random
from werkzeug.security import generate_password_hash

usuario_bp = Blueprint('usuario', __name__)

def generate_random_id():
    return int(''.join([str(random.randint(0, 9)) for _ in range(6)]))

@usuario_bp.route('/api/usuarios', methods=['GET', 'POST'])
@login_required
def api_usuarios():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    if request.method == 'GET':
        cargo = request.args.get('cargo')
        curso = request.args.get('curso')
        search = request.args.get('search')
        matricula = request.args.get('matricula')
        query = "SELECT id_usuario, matricula, nome, email, cargo, id_curso FROM usuario"
        conditions = []
        params = []
        if cargo and cargo != 'all':
            conditions.append("cargo = %s")
            params.append(cargo)
        if curso and curso != 'all':
            conditions.append("id_curso = %s")
            params.append(curso)
        if search:
            conditions.append("(nome LIKE %s OR email LIKE %s OR matricula LIKE %s)")
            params.extend([f"%{search}%"] * 3)
        if matricula:
            conditions.append("matricula = %s")
            params.append(matricula)
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY nome ASC"
        cursor.execute(query, params)
        usuarios = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(usuarios)
    elif request.method == 'POST':
        if int(session.get('cargo', 0)) < 4:
            return jsonify({"error": "Acesso não autorizado"}), 403
        data = request.get_json()
        nome = data.get('nome')
        email = data.get('email')
        senha = data.get('senha')
        cargo_usuario = data.get('cargo')
        id_curso = data.get('id_curso') or None
        matricula = data.get('matricula')
        if not nome or not email or not senha or not cargo_usuario or not matricula:
            return jsonify({"error": "Campos obrigatórios não preenchidos"}), 400
        if len(senha) < 6 or len(senha) > 16:
            return jsonify({"error": "A senha deve ter entre 6 e 16 caracteres"}), 400
        try:
            cursor.execute("SELECT id_usuario FROM usuario WHERE email = %s", (email,))
            if cursor.fetchone():
                return jsonify({"error": "Email já cadastrado"}), 400
            cursor.execute("SELECT id_usuario FROM usuario WHERE matricula = %s", (matricula,))
            if cursor.fetchone():
                return jsonify({"error": "Matrícula já cadastrada"}), 400

            for _ in range(10):
                id_usuario = generate_random_id()
                cursor.execute("SELECT id_usuario FROM usuario WHERE id_usuario = %s", (id_usuario,))
                if not cursor.fetchone():
                    break
            else:
                return jsonify({"error": "Não foi possível gerar um ID único"}), 500

            senha_hash = generate_password_hash(senha)  

            cursor.execute("""
                INSERT INTO usuario (id_usuario, matricula, nome, email, senha, cargo, id_curso)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (id_usuario, matricula, nome, email, senha_hash, cargo_usuario, id_curso))
            conn.commit()
            return jsonify({"success": True, "id_usuario": id_usuario}), 201
        except mysql.connector.Error as err:
            conn.rollback()
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()

@usuario_bp.route('/api/usuarios/<int:user_id>', methods=['GET', 'PUT', 'DELETE'])
@login_required
def api_usuario(user_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    if request.method == 'GET':
        try:
            cursor.execute("SELECT id_usuario, matricula, nome, email, cargo, id_curso FROM usuario WHERE id_usuario = %s", (user_id,))
            usuario = cursor.fetchone()
            if usuario:
                return jsonify(usuario)
            return jsonify({"error": "Usuário não encontrado"}), 404
        except mysql.connector.Error as err:
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()
    elif request.method == 'PUT':
        if int(session.get('cargo', 0)) < 4:
            return jsonify({"error": "Acesso não autorizado"}), 403
        data = request.get_json()
        nome = data.get('nome')
        email = data.get('email')
        senha = data.get('senha')
        cargo_usuario = data.get('cargo')
        id_curso = data.get('id_curso') or None
        if not nome or not email or not cargo_usuario:
            return jsonify({"error": "Campos obrigatórios não preenchidos"}), 400
        try:
            cursor.execute("SELECT id_usuario FROM usuario WHERE email = %s AND id_usuario != %s", (email, user_id))
            if cursor.fetchone():
                return jsonify({"error": "Email já cadastrado"}), 400
            if senha:
                if len(senha) < 6 or len(senha) > 16:
                    return jsonify({"error": "A senha deve ter entre 6 e 16 caracteres"}), 400
                senha_hash = generate_password_hash(senha)  
                cursor.execute("""
                    UPDATE usuario SET nome=%s, email=%s, senha=%s, cargo=%s, id_curso=%s
                    WHERE id_usuario=%s
                """, (nome, email, senha_hash, cargo_usuario, id_curso, user_id))
            else:
                cursor.execute("""
                    UPDATE usuario SET nome=%s, email=%s, cargo=%s, id_curso=%s
                    WHERE id_usuario=%s
                """, (nome, email, cargo_usuario, id_curso, user_id))
            conn.commit()
            return jsonify({"success": True})
        except mysql.connector.Error as err:
            conn.rollback()
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()
    elif request.method == 'DELETE':
        if int(session.get('cargo', 0)) < 4:
            return jsonify({"error": "Acesso não autorizado"}), 403
        try:
            cursor.execute("DELETE FROM usuario WHERE id_usuario = %s", (user_id,))
            conn.commit()
            if cursor.rowcount > 0:
                return jsonify({"success": True})
            return jsonify({"error": "Usuário não encontrado"}), 404
        except mysql.connector.Error as err:
            conn.rollback()
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()

@usuario_bp.route('/api/professores')
@login_required
def api_professores():
    cargo = request.args.get('cargo')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        query = "SELECT id_usuario, nome FROM usuario WHERE cargo IN (1, 4)"
        params = []
        if cargo == 'coordenador':
            query += " AND cargo = 4"
        query += " ORDER BY nome ASC"
        cursor.execute(query, params)
        professores = cursor.fetchall()
        return jsonify(professores)
    except mysql.connector.Error as err:
        return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

@usuario_bp.route('/api/tecnicos')
@login_required
def api_tecnicos():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id_usuario, nome FROM usuario WHERE cargo = 2 ORDER BY nome ASC")
        tecnicos = cursor.fetchall()
        return jsonify(tecnicos)
    except mysql.connector.Error as err:
        return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
    finally:
        cursor.close()
        conn.close()