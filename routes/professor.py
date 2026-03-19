from flask import Blueprint, request, jsonify, session
from db import get_db_connection
from decorators import login_required
import mysql.connector
import random

professor_bp = Blueprint('professor', __name__)

def generate_random_id():
    return int(''.join([str(random.randint(0, 9)) for _ in range(6)]))

@professor_bp.route('/api/professores', methods=['GET', 'POST'])
@login_required
def api_professores():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    if request.method == 'GET':
        search = request.args.get('search')
        id_curso = request.args.get('curso')
        query = "SELECT id_usuario, matricula, nome, email, id_curso FROM usuario WHERE cargo = 1"
        params = []
        if id_curso and id_curso != 'all':
            query += " AND id_curso = %s"
            params.append(id_curso)
        if search:
            query += " AND (nome LIKE %s OR email LIKE %s OR matricula LIKE %s)"
            params.extend([f"%{search}%"] * 3)
        query += " ORDER BY nome ASC"
        cursor.execute(query, params)
        professores = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(professores)
    elif request.method == 'POST':
        if int(session.get('cargo', 0)) < 4:
            return jsonify({"error": "Acesso não autorizado"}), 403
        data = request.get_json()
        nome = data.get('nome')
        email = data.get('email')
        senha = data.get('senha')
        id_curso = data.get('id_curso') or None
        matricula = data.get('matricula')
        if not nome or not email or not senha or not matricula:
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

            cursor.execute("""
                INSERT INTO usuario (id_usuario, matricula, nome, email, senha, cargo, id_curso)
                VALUES (%s, %s, %s, %s, %s, 1, %s)
            """, (id_usuario, matricula, nome, email, senha, id_curso))
            conn.commit()
            return jsonify({"success": True, "id_usuario": id_usuario}), 201
        except mysql.connector.Error as err:
            conn.rollback()
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()

@professor_bp.route('/api/professores/<int:prof_id>', methods=['GET', 'PUT', 'DELETE'])
@login_required
def api_professor(prof_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    if request.method == 'GET':
        try:
            cursor.execute("SELECT id_usuario, matricula, nome, email, id_curso FROM usuario WHERE id_usuario = %s AND cargo = 1", (prof_id,))
            professor = cursor.fetchone()
            if professor:
                return jsonify(professor)
            return jsonify({"error": "Professor não encontrado"}), 404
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
        id_curso = data.get('id_curso') or None
        if not nome or not email:
            return jsonify({"error": "Campos obrigatórios não preenchidos"}), 400
        try:
            cursor.execute("SELECT id_usuario FROM usuario WHERE email = %s AND id_usuario != %s AND cargo = 1", (email, prof_id))
            if cursor.fetchone():
                return jsonify({"error": "Email já cadastrado"}), 400
            if senha:
                if len(senha) < 6 or len(senha) > 16:
                    return jsonify({"error": "A senha deve ter entre 6 e 16 caracteres"}), 400
                cursor.execute("""
                    UPDATE usuario SET nome=%s, email=%s, senha=%s, id_curso=%s
                    WHERE id_usuario=%s AND cargo=1
                """, (nome, email, senha, id_curso, prof_id))
            else:
                cursor.execute("""
                    UPDATE usuario SET nome=%s, email=%s, id_curso=%s
                    WHERE id_usuario=%s AND cargo=1
                """, (nome, email, id_curso, prof_id))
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
            cursor.execute("DELETE FROM usuario WHERE id_usuario = %s AND cargo = 1", (prof_id,))
            conn.commit()
            if cursor.rowcount > 0:
                return jsonify({"success": True})
            return jsonify({"error": "Professor não encontrado"}), 404
        except mysql.connector.Error as err:
            conn.rollback()
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()
