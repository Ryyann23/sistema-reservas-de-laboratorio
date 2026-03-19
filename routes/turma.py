from flask import Blueprint, request, jsonify, session
from db import get_db_connection
from decorators import login_required
from datetime import datetime
import mysql.connector

turma_bp = Blueprint('turma', __name__)

@turma_bp.route('/api/turmas', methods=['GET', 'POST'])
@login_required
def api_turmas():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'GET':
        curso_id = request.args.get('curso', 'all')
        periodo = request.args.get('periodo', 'all')
        search = request.args.get('search', '')
        
        query = """
            SELECT t.id_turma, t.disciplina, t.horario, t.periodo_letivo, 
                   c.id_curso, c.nome as nome_curso, t.turma_nome,
                   t.codigo_turma as codigo_turma
            FROM Turma t
            LEFT JOIN Curso c ON t.id_curso = c.id_curso
        """
        
        conditions = []
        params = []
        
        if curso_id != 'all':
            conditions.append("t.id_curso = %s")
            params.append(curso_id)
        
        if periodo != 'all':
            conditions.append("t.periodo_letivo = %s")
            params.append(periodo)
        
        if search:
            conditions.append("(t.disciplina LIKE %s OR t.horario LIKE %s OR t.periodo_letivo LIKE %s OR c.nome LIKE %s)")
            params.extend([f"%{search}%"] * 4)
        
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        
        query += " ORDER BY t.periodo_letivo DESC, t.disciplina ASC"
        
        cursor.execute(query, params)
        turmas = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(turmas)
    
    elif request.method == 'POST':
        if int(session.get('cargo', 0)) < 4:
            return jsonify({"error": "Acesso não autorizado"}), 403
            
        data = request.get_json()
        
        if not data.get('disciplina'):
            return jsonify({"error": "Disciplina é obrigatória"}), 400
        if not data.get('horario'):
            return jsonify({"error": "Horário é obrigatório"}), 400
        if not data.get('periodo_letivo'):
            return jsonify({"error": "Período letivo é obrigatório"}), 400
            
        try:
            parts = data['horario'].split()
            if len(parts) != 2 or '-' not in parts[1]:
                raise ValueError
            
            hora_inicio, hora_fim = parts[1].split('-')
            datetime.strptime(hora_inicio, '%H:%M')
            datetime.strptime(hora_fim, '%H:%M')
            
            if hora_fim <= hora_inicio:
                return jsonify({"error": "Hora final deve ser maior que hora inicial"}), 400
                
        except ValueError:
            return jsonify({"error": "Formato de horário inválido. Use 'Dia HH:MM-HH:MM'"}), 400
        
        query_curso = "SELECT nome, sigla FROM Curso WHERE id_curso = %s"
        cursor.execute(query_curso, (data.get('id_curso'),))
        curso = cursor.fetchone()
        if not curso:
            return jsonify({"error": "Curso não encontrado"}), 400

        turma_nome = f"{curso['nome']} {data['periodo_letivo']}"
        query = """
            INSERT INTO Turma (disciplina, horario, periodo_letivo, id_curso, turma_nome)
            VALUES (%s, %s, %s, %s, %s)
        """
        values = (
            data['disciplina'],
            data['horario'],
            data['periodo_letivo'],
            data.get('id_curso'),
            turma_nome
        )
        try:
            cursor.execute(query, values)
            conn.commit()
            new_id = cursor.lastrowid

            periodo_sem_pontuacao = data['periodo_letivo'].replace('.', '').replace('-', '').replace('/', '')
            codigo_turma = f"{periodo_sem_pontuacao}{new_id}"

            cursor.execute(
                "UPDATE Turma SET codigo_turma = %s WHERE id_turma = %s",
                (codigo_turma, new_id)
            )
            conn.commit()

            cursor.execute("""
                SELECT t.id_turma, t.disciplina, t.horario, t.periodo_letivo, 
                       c.id_curso, c.nome as nome_curso, t.turma_nome,
                       t.codigo_turma as codigo_turma
                FROM Turma t
                LEFT JOIN Curso c ON t.id_curso = c.id_curso
                WHERE t.id_turma = %s
            """, (new_id,))
            turma = cursor.fetchone()
            return jsonify(turma), 201
        except mysql.connector.Error as err:
            conn.rollback()
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()

@turma_bp.route('/api/turmas/<int:turma_id>', methods=['GET', 'PUT', 'DELETE'])
@login_required
def api_turma(turma_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    if request.method == 'GET':
        try:
            cursor.execute("""
                SELECT t.id_turma, t.disciplina, t.horario, t.periodo_letivo, 
                       t.id_curso, c.nome as nome_curso, t.turma_nome,
                       t.codigo_turma as codigo_turma
                FROM Turma t
                LEFT JOIN Curso c ON t.id_curso = c.id_curso
                WHERE t.id_turma = %s
            """, (turma_id,))
            turma = cursor.fetchone()
            
            if turma:
                turma['pode_editar'] = int(session['cargo']) >= 4
                turma['pode_excluir'] = int(session['cargo']) >= 4
                return jsonify(turma)
            return jsonify({"error": "Turma não encontrada"}), 404
        except mysql.connector.Error as err:
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()
    
    elif request.method == 'PUT':
        if int(session.get('cargo', 0)) < 4:
            return jsonify({"error": "Acesso não autorizado"}), 403
            
        data = request.get_json()
        
        if 'horario' in data and data['horario']:
            try:
                parts = data['horario'].split()
                if len(parts) != 2 or '-' not in parts[1]:
                    raise ValueError
                
                hora_inicio, hora_fim = parts[1].split('-')
                datetime.strptime(hora_inicio, '%H:%M')
                datetime.strptime(hora_fim, '%H:%M')
                
                if hora_fim <= hora_inicio:
                    return jsonify({"error": "Hora final deve ser maior que hora inicial"}), 400
                    
            except ValueError:
                return jsonify({"error": "Formato de horário inválido. Use 'Dia HH:MM-HH:MM'"}), 400
        
        query_curso = "SELECT nome, sigla FROM Curso WHERE id_curso = %s"
        cursor.execute(query_curso, (data.get('id_curso'),))
        curso = cursor.fetchone()
        if not curso:
            return jsonify({"error": "Curso não encontrado"}), 400

        turma_nome = f"{curso['nome']} {data['periodo_letivo']}"
        try:
            cursor.execute("""
                UPDATE Turma 
                SET disciplina = %s, 
                    horario = %s, 
                    periodo_letivo = %s, 
                    id_curso = %s,
                    turma_nome = %s
                WHERE id_turma = %s
            """, (
                data['disciplina'],
                data['horario'],
                data['periodo_letivo'],
                data.get('id_curso'),
                turma_nome,
                turma_id
            ))
            conn.commit()

            periodo_sem_pontuacao = data['periodo_letivo'].replace('.', '').replace('-', '').replace('/', '')
            codigo_turma = f"{periodo_sem_pontuacao}{turma_id}"
            cursor.execute(
                "UPDATE Turma SET codigo_turma = %s WHERE id_turma = %s",
                (codigo_turma, turma_id)
            )
            conn.commit()

            cursor.execute("""
                SELECT t.id_turma, t.disciplina, t.horario, t.periodo_letivo, 
                       c.id_curso, c.nome as nome_curso, t.turma_nome,
                       t.codigo_turma as codigo_turma
                FROM Turma t
                LEFT JOIN Curso c ON t.id_curso = c.id_curso
                WHERE t.id_turma = %s
            """, (turma_id,))
            turma = cursor.fetchone()
            return jsonify(turma)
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
            cursor.execute("DELETE FROM Turma WHERE id_turma = %s", (turma_id,))
            conn.commit()
            affected_rows = cursor.rowcount
            
            if affected_rows > 0:
                return jsonify({"success": True})
            return jsonify({"error": "Turma não encontrada"}), 404
        except mysql.connector.Error as err:
            return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
        finally:
            cursor.close()
            conn.close()

@turma_bp.route('/api/turmas/periodos')
@login_required
def api_periodos_letivos():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT DISTINCT periodo_letivo FROM Turma ORDER BY periodo_letivo DESC")
        periodos = [row[0] for row in cursor.fetchall()]
        return jsonify(periodos)
    except mysql.connector.Error as err:
        return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

@turma_bp.route('/api/cursos')
@login_required
def api_cursos():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id_curso, nome FROM Curso ORDER BY nome")
        cursos = cursor.fetchall()
        return jsonify(cursos)
    except mysql.connector.Error as err:
        return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

@turma_bp.route('/api/horarios/disponiveis')
@login_required
def api_horarios_disponiveis():
    horarios = []
    for hora in range(7, 23):
        for minuto in ['00', '30']:
            horarios.append(f"{hora:02d}:{minuto}")
    return jsonify(horarios)