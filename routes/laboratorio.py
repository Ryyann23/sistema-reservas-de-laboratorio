from flask import Blueprint, request, jsonify, session
from db import get_db_connection
from decorators import login_required
import mysql.connector

laboratorio_bp = Blueprint('laboratorio', __name__)

@laboratorio_bp.route('/api/laboratorios', methods=['GET', 'POST'])
@login_required
def api_laboratorios():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    if request.method == 'GET':
        cursor.execute("""
            SELECT l.*, 
                   u1.nome AS nome_coordenador, 
                   u2.nome AS nome_tecnico,
                   l.id_coordenador AS id_usuario
            FROM laboratorio l
            LEFT JOIN usuario u1 ON l.id_coordenador = u1.matricula
            LEFT JOIN usuario u2 ON l.id_tecnico = u2.matricula
            ORDER BY l.nome_lab
        """)
        labs = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(labs)
    elif request.method == 'POST':
        data = request.get_json()
        nome_lab = data.get('nome_lab')
        capacidade = data.get('capacidade')
        localizacao = data.get('localizacao')
        area = data.get('area')
        id_coordenador = data.get('id_coordenador')
        id_tecnico = data.get('id_tecnico')
        manutencao = data.get('manutencao', 0)

        cursor.execute("SELECT 1 FROM usuario WHERE matricula = %s", (id_coordenador,))
        if not cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify({"error": "Coordenador não encontrado na tabela usuario"}), 400

        if id_tecnico:
            cursor.execute("SELECT 1 FROM usuario WHERE matricula = %s", (id_tecnico,))
            if not cursor.fetchone():
                cursor.close()
                conn.close()
                return jsonify({"error": "Técnico não encontrado na tabela usuario"}), 400

        try:
            cursor.execute("""
                INSERT INTO laboratorio (nome_lab, capacidade, localizacao, area, id_coordenador, id_tecnico, manutencao)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (nome_lab, capacidade, localizacao, area, id_coordenador, id_tecnico, manutencao))
            conn.commit()
            new_id = cursor.lastrowid
            cursor.execute("""
                SELECT l.*, 
                       u1.nome AS nome_coordenador, 
                       u2.nome AS nome_tecnico,
                       l.id_coordenador AS id_usuario
                FROM laboratorio l
                LEFT JOIN usuario u1 ON l.id_coordenador = u1.matricula
                LEFT JOIN usuario u2 ON l.id_tecnico = u2.matricula
                WHERE l.id_lab = %s
            """, (new_id,))
            lab = cursor.fetchone()
            return jsonify(lab), 201
        except mysql.connector.Error as err:
            conn.rollback()
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()

@laboratorio_bp.route('/api/laboratorios/<int:lab_id>', methods=['GET', 'PUT', 'DELETE'])
@login_required
def api_laboratorio(lab_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    if request.method == 'GET':
        cursor.execute("""
            SELECT l.*, 
                   u1.nome AS nome_coordenador, 
                   u2.nome AS nome_tecnico,
                   l.id_coordenador AS id_usuario
            FROM laboratorio l
            LEFT JOIN usuario u1 ON l.id_coordenador = u1.matricula
            LEFT JOIN usuario u2 ON l.id_tecnico = u2.matricula
            WHERE l.id_lab = %s
        """, (lab_id,))
        lab = cursor.fetchone()
        cursor.close()
        conn.close()
        if lab:
            return jsonify(lab)
        return jsonify({"error": "Laboratório não encontrado"}), 404
    elif request.method == 'PUT':
        data = request.get_json()
        nome_lab = data.get('nome_lab')
        capacidade = data.get('capacidade')
        localizacao = data.get('localizacao')
        area = data.get('area')
        id_coordenador = data.get('id_coordenador')
        id_tecnico = data.get('id_tecnico')
        manutencao = data.get('manutencao', 0)

        cursor.execute("SELECT 1 FROM usuario WHERE matricula = %s", (id_coordenador,))
        if not cursor.fetchone():
            cursor.close()
            conn.close()
            return jsonify({"error": "Coordenador não encontrado na tabela usuario"}), 400

        if id_tecnico:
            cursor.execute("SELECT 1 FROM usuario WHERE matricula = %s", (id_tecnico,))
            if not cursor.fetchone():
                cursor.close()
                conn.close()
                return jsonify({"error": "Técnico não encontrado na tabela usuario"}), 400

        try:
            cursor.execute("""
                UPDATE laboratorio
                SET nome_lab=%s, capacidade=%s, localizacao=%s, area=%s, id_coordenador=%s, id_tecnico=%s, manutencao=%s
                WHERE id_lab=%s
            """, (nome_lab, capacidade, localizacao, area, id_coordenador, id_tecnico, manutencao, lab_id))
            conn.commit()
            cursor.execute("""
                SELECT l.*, 
                       u1.nome AS nome_coordenador, 
                       u2.nome AS nome_tecnico,
                       l.id_coordenador AS id_usuario
                FROM laboratorio l
                LEFT JOIN usuario u1 ON l.id_coordenador = u1.matricula
                LEFT JOIN usuario u2 ON l.id_tecnico = u2.matricula
                WHERE l.id_lab = %s
            """, (lab_id,))
            lab = cursor.fetchone()
            return jsonify(lab)
        except mysql.connector.Error as err:
            conn.rollback()
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()
    elif request.method == 'DELETE':
        try:
            cursor.execute("DELETE FROM laboratorio WHERE id_lab = %s", (lab_id,))
            conn.commit()
            if cursor.rowcount > 0:
                return jsonify({"success": True})
            return jsonify({"error": "Laboratório não encontrado"}), 404
        except mysql.connector.Error as err:
            conn.rollback()
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()

@laboratorio_bp.route('/api/laboratorios/<int:lab_id>/manutencao', methods=['PUT'])
@login_required
def api_lab_manutencao(lab_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    data = request.get_json()
    manutencao = data.get('manutencao', 0)
    try:
        cursor.execute("UPDATE laboratorio SET manutencao=%s WHERE id_lab=%s", (manutencao, lab_id))
        conn.commit()
        return jsonify({"success": True})
    except mysql.connector.Error as err:
        conn.rollback()
        return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

@laboratorio_bp.route('/api/laboratorios/areas')
@login_required
def api_laboratorio_areas():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT DISTINCT area FROM laboratorio WHERE area IS NOT NULL ORDER BY area")
        areas = [row[0] for row in cursor.fetchall()]
        return jsonify(areas)
    except mysql.connector.Error as err:
        return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
    finally:
        cursor.close()
        conn.close()