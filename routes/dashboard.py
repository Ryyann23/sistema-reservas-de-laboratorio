from flask import Blueprint, render_template, session
from decorators import login_required
from db import get_db_connection
from datetime import date, datetime

CARGOS = {
    5: 'Reitoria',
    4: 'Coordenador de Laboratório',
    3: 'Coordenador de Curso',
    2: 'Técnico',
    1: 'Professor',
    0: 'Auditor'
}

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/dashboard')
@login_required
def dashboard():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) as total FROM reserva")
    total_reservas = cursor.fetchone()['total']
    cursor.execute("SELECT COUNT(*) as total FROM laboratorio")
    total_labs = cursor.fetchone()['total']
    cursor.execute("SELECT COUNT(*) as total FROM Turma")
    total_turmas = cursor.fetchone()['total']
    cursor.execute("SELECT COUNT(*) as total FROM usuario WHERE cargo = 1")
    total_professores = cursor.fetchone()['total']
    cursor.execute("SELECT COUNT(*) as total FROM usuario")
    total_usuarios = cursor.fetchone()['total']

    cursor.execute("""
        SELECT r.id_reserva, l.nome_lab, t.turma_nome, u.nome as nome_professor, r.data, r.horario, r.aprovada, r.etapa
        FROM reserva r
        LEFT JOIN laboratorio l ON r.id_lab = l.id_lab
        LEFT JOIN Turma t ON r.id_turma = t.id_turma
        LEFT JOIN usuario u ON r.id_professor = u.id_usuario
        ORDER BY r.data DESC, r.id_reserva DESC
        LIMIT 5
    """)
    reservas_recentes = cursor.fetchall()

    cursor.execute("""
        SELECT id_lab, nome_lab, capacidade, localizacao, area
        FROM laboratorio
        WHERE manutencao = 1
        ORDER BY nome_lab
    """)
    labs_manutencao = cursor.fetchall()

    cursor.execute("""
        SELECT h.data_hora, h.acao, u.nome as nome_usuario, h.usuario, h.detalhes
        FROM reserva_historico h
        LEFT JOIN usuario u ON h.usuario = u.id_usuario
        ORDER BY h.data_hora DESC
        LIMIT 5
    """)
    historico_recente = cursor.fetchall()

    cursor.execute("""
        SELECT r.id_reserva, l.nome_lab, t.turma_nome, u.nome as nome_professor, r.data, r.horario, r.aprovada, r.etapa
        FROM reserva r
        LEFT JOIN laboratorio l ON r.id_lab = l.id_lab
        LEFT JOIN Turma t ON r.id_turma = t.id_turma
        LEFT JOIN usuario u ON r.id_professor = u.id_usuario
        ORDER BY r.data DESC, r.id_reserva DESC
    """)
    todas_reservas = cursor.fetchall()

    now = datetime.now()
    cursor.execute("""
        SELECT r.data, l.nome_lab, t.turma_nome, u.nome as nome_professor, r.horario
        FROM reserva r
        LEFT JOIN laboratorio l ON r.id_lab = l.id_lab
        LEFT JOIN Turma t ON r.id_turma = t.id_turma
        LEFT JOIN usuario u ON r.id_professor = u.id_usuario
        WHERE MONTH(r.data) = %s AND YEAR(r.data) = %s
    """, (now.month, now.year))
    reservas_mes = cursor.fetchall()

    cursor.close()
    conn.close()

    cargo = int(session.get('cargo', 0))
    cargo_nome = CARGOS.get(cargo, 'Desconhecido')

    return render_template(
        'dashboard.html',
        nome_usuario=session.get('nome'),
        cargo=cargo,
        cargo_nome=cargo_nome,
        total_reservas=total_reservas,
        total_labs=total_labs,
        total_turmas=total_turmas,
        total_professores=total_professores,
        total_usuarios=total_usuarios,
        reservas_recentes=reservas_recentes,
        labs_manutencao=labs_manutencao,
        historico_recente=historico_recente,
        todas_reservas=todas_reservas,
        reservas_mes=reservas_mes
    )