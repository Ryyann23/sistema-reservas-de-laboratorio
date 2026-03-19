from flask import Blueprint, request, jsonify, session
from db import get_db_connection
from decorators import login_required
import mysql.connector
from datetime import datetime, timedelta, timezone

reserva_bp = Blueprint('reserva', __name__)

CARGOS = {
    0: "Auditor",
    1: "Professor",
    2: "Técnico",
    3: "Coordenador de Curso",
    4: "Coordenador de Laboratório",
    5: "Reitoria"
}

BRASILIA_TZ = timezone(timedelta(hours=-3))

def formatar_data(data_str):
    """
    Recebe uma string de data e retorna no formato 'YYYY-MM-DD'.
    Aceita formatos como 'Wed, 18 Jun 2025 00:00:00 GMT' ou '2025-06-18'.
    """
    try:
        data = datetime.strptime(data_str, "%a, %d %b %Y %H:%M:%S %Z")
    except ValueError:
        try:
            data = datetime.strptime(data_str, "%Y-%m-%d")
        except ValueError:
            return data_str
    return data.strftime("%Y-%m-%d")

def get_nome_laboratorio(id_lab):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT nome_lab FROM laboratorio WHERE id_lab = %s", (id_lab,))
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    return row[0] if row else "Desconhecido"

@reserva_bp.route('/api/reservas', methods=['POST'])
@login_required
def criar_reserva():
    data = request.get_json()
    id_lab = data.get('id_lab')
    id_turma = data.get('id_turma')
    data_reserva = data.get('data')
    inicio = data.get('inicio')
    fim = data.get('fim')
    id_professor = session.get('user_id')
    cargo = int(session.get('cargo', 0))
    if not id_lab or not id_turma or not data_reserva or not inicio or not fim:
        return jsonify({"error": "Preencha todos os campos"}), 400
    if inicio >= fim:
        return jsonify({"error": "Horário final deve ser maior que o inicial"}), 400
    horario = f"{inicio}-{fim}"
    data_reserva_formatada = formatar_data(data_reserva)
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        if cargo in [3, 4, 5]:
            etapa = 3
            aprovada = 1
        else:
            etapa = 0
            aprovada = 0
        cursor.execute("""
            INSERT INTO reserva (id_lab, id_turma, id_professor, data, horario, aprovada, etapa)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
        """, (id_lab, id_turma, id_professor, data_reserva_formatada, horario, aprovada, etapa))
        conn.commit()
        id_reserva = cursor.lastrowid
        registrar_historico(
            id_reserva,
            'adicionar',
            id_professor,
            f"Reserva criada para o laboratório {id_lab}, turma {id_turma}, data {data_reserva_formatada}, horário {horario} (etapa {etapa})"
        )
        return jsonify({"success": True}), 201
    except mysql.connector.Error as err:
        conn.rollback()
        return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

@reserva_bp.route('/api/reservas/minhas')
@login_required
def minhas_reservas():
    user_id = session.get('user_id')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT r.*, l.nome_lab, t.turma_nome, u.nome as nome_professor
        FROM reserva r
        LEFT JOIN laboratorio l ON r.id_lab = l.id_lab
        LEFT JOIN Turma t ON r.id_turma = t.id_turma
        LEFT JOIN usuario u ON r.id_professor = u.id_usuario
        WHERE r.id_professor = %s
        ORDER BY r.data DESC
    """, (user_id,))
    reservas = cursor.fetchall()
    for reserva in reservas:
        if 'data' in reserva and reserva['data']:
            reserva['data'] = reserva['data'].strftime("%Y-%m-%d")
    cursor.close()
    conn.close()
    return jsonify(reservas)

@reserva_bp.route('/api/reservas/pendentes')
@login_required
def reservas_pendentes():
    cargo = int(session.get('cargo', 0))
    etapa = None
    if cargo == 4:
        etapa = 0
    elif cargo == 3:
        etapa = 1
    elif cargo == 5:
        etapa = 2
    else:
        return jsonify([])  

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT r.*, l.nome_lab, t.turma_nome, u.nome as nome_professor
        FROM reserva r
        LEFT JOIN laboratorio l ON r.id_lab = l.id_lab
        LEFT JOIN Turma t ON r.id_turma = t.id_turma
        LEFT JOIN usuario u ON r.id_professor = u.id_usuario
        WHERE r.etapa = %s
        ORDER BY r.data DESC
    """, (etapa,))
    reservas = cursor.fetchall()
    for reserva in reservas:
        if 'data' in reserva and reserva['data']:
            reserva['data'] = reserva['data'].strftime("%Y-%m-%d")
    cursor.close()
    conn.close()
    return jsonify(reservas)

@reserva_bp.route('/api/reservas/<int:reserva_id>/aprovar', methods=['POST'])
@login_required
def aprovar_reserva(reserva_id):
    cargo = int(session.get('cargo', 0))
    user_id = session.get('user_id')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT etapa, id_lab FROM reserva WHERE id_reserva = %s", (reserva_id,))
        reserva = cursor.fetchone()
        if not reserva:
            return jsonify({"error": "Reserva não encontrada"}), 404
        etapa = reserva['etapa']
        id_lab = reserva['id_lab']
        nome_lab = get_nome_laboratorio(id_lab)
        nome_cargo = CARGOS.get(cargo, "Cargo desconhecido")

        if cargo == 4 and etapa == 0:
            cursor.execute("UPDATE reserva SET etapa = 1 WHERE id_reserva = %s", (reserva_id,))
            registrar_historico(
                reserva_id, 'aprovar', user_id,
                f"Reserva de ID {reserva_id} no laboratório de {nome_lab} aprovada pelo(a) {nome_cargo} (etapa 0 → 1)"
            )
        elif cargo == 3 and etapa == 1:
            cursor.execute("UPDATE reserva SET etapa = 2 WHERE id_reserva = %s", (reserva_id,))
            registrar_historico(
                reserva_id, 'aprovar', user_id,
                f"Reserva de ID {reserva_id} no laboratório de {nome_lab} aprovada pelo(a) {nome_cargo} (etapa 1 → 2)"
            )
        elif cargo == 5 and etapa == 2:
            cursor.execute("UPDATE reserva SET etapa = 3, aprovada = 1 WHERE id_reserva = %s", (reserva_id,))
            registrar_historico(
                reserva_id, 'aprovar', user_id,
                f"Reserva de ID {reserva_id} no laboratório de {nome_lab} aprovada pelo(a) {nome_cargo} (etapa 2 → 3)"
            )
        else:
            return jsonify({"error": "Ação não permitida para seu cargo ou etapa"}), 403

        conn.commit()
        return jsonify({"success": True})
    except mysql.connector.Error as err:
        conn.rollback()
        return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

@reserva_bp.route('/api/reservas/<int:reserva_id>/rejeitar', methods=['POST'])
@login_required
def rejeitar_reserva(reserva_id):
    cargo = int(session.get('cargo', 0))
    user_id = session.get('user_id')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT etapa, id_lab FROM reserva WHERE id_reserva = %s", (reserva_id,))
        reserva = cursor.fetchone()
        if not reserva:
            return jsonify({"error": "Reserva não encontrada"}), 404
        etapa = reserva['etapa']
        id_lab = reserva['id_lab']
        nome_lab = get_nome_laboratorio(id_lab)
        nome_cargo = CARGOS.get(cargo, "Cargo desconhecido")

        if (cargo == 4 and etapa == 0) or (cargo == 3 and etapa == 1) or (cargo == 5 and etapa == 2):
            registrar_historico(
                reserva_id, 'rejeitar', user_id,
                f"Reserva de ID {reserva_id} no laboratório de {nome_lab} rejeitada pelo(a) {nome_cargo} (etapa {etapa} → rejeitada)"
            )
            cursor.execute("DELETE FROM reserva WHERE id_reserva = %s", (reserva_id,))
            conn.commit()
            return jsonify({"success": True})
        else:
            return jsonify({"error": "Ação não permitida para seu cargo ou etapa"}), 403
    except mysql.connector.Error as err:
        conn.rollback()
        return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

@reserva_bp.route('/api/reservas/todas')
@login_required
def todas_reservas():
    cargo = int(session.get('cargo', 0))
    if cargo not in [0, 1, 2, 3, 4, 5]:
        return jsonify({"error": "Acesso não autorizado"}), 403
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT r.*, l.nome_lab, t.turma_nome, u.nome as nome_professor
        FROM reserva r
        LEFT JOIN laboratorio l ON r.id_lab = l.id_lab
        LEFT JOIN Turma t ON r.id_turma = t.id_turma
        LEFT JOIN usuario u ON r.id_professor = u.id_usuario
        ORDER BY r.data DESC
    """)
    reservas = cursor.fetchall()
    for reserva in reservas:
        if 'data' in reserva and reserva['data']:
            reserva['data'] = reserva['data'].strftime("%Y-%m-%d")
    cursor.close()
    conn.close()
    return jsonify(reservas)

@reserva_bp.route('/api/reservas/<int:reserva_id>', methods=['DELETE'])
@login_required
def deletar_reserva(reserva_id):
    user_id = session.get('user_id')
    cargo = int(session.get('cargo', 0))
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id_professor FROM reserva WHERE id_reserva = %s", (reserva_id,))
        reserva = cursor.fetchone()
        if not reserva:
            return jsonify({"error": "Reserva não encontrada"}), 404

        if cargo == 1 and reserva['id_professor'] != user_id:
            return jsonify({"error": "Acesso não autorizado"}), 403

        registrar_historico(reserva_id, 'excluir', user_id, "Reserva excluída pelo usuário")
        cursor.execute("DELETE FROM reserva WHERE id_reserva = %s", (reserva_id,))
        conn.commit()
        return jsonify({"success": True})
    except mysql.connector.Error as err:
        conn.rollback()
        return jsonify({"error": f"Erro no banco de dados: {err}"}), 500
    finally:
        cursor.close()
        conn.close()

@reserva_bp.route('/api/reservas/<int:reserva_id>/historico')
@login_required
def historico_reserva(reserva_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT h.*, u.nome as nome_usuario
        FROM reserva_historico h
        LEFT JOIN usuario u ON h.usuario = u.id_usuario
        WHERE h.id_reserva = %s
        ORDER BY h.data_hora DESC
    """, (reserva_id,))
    historico = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(historico)

@reserva_bp.route('/api/reservas/historico_completo')
@login_required
def historico_completo():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT h.*, u.nome as nome_usuario
        FROM reserva_historico h
        LEFT JOIN usuario u ON h.usuario = u.id_usuario
        ORDER BY h.data_hora DESC
    """)
    historico = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(historico)

def registrar_historico(id_reserva, acao, usuario, detalhes=''):
    conn = get_db_connection()
    cursor = conn.cursor()
    agora_brasilia = datetime.now(BRASILIA_TZ)
    cursor.execute(
        "INSERT INTO reserva_historico (id_reserva, acao, usuario, data_hora, detalhes) VALUES (%s, %s, %s, %s, %s)",
        (id_reserva, acao, usuario, agora_brasilia.strftime('%Y-%m-%d %H:%M:%S'), detalhes)
    )
    conn.commit()
    cursor.close()
    conn.close()