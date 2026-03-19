from flask import Blueprint, redirect, url_for, render_template, session, flash, request
from decorators import login_required
from db import get_db_connection

CARGOS = {
    5: 'Reitoria',
    4: 'Coordenador de Laboratório',
    3: 'Coordenador de Curso',
    2: 'Técnico',
    1: 'Professor',
    0: 'Auditor'
}

main = Blueprint('main', __name__)

@main.route('/')
def index():
    return redirect(url_for('auth.login'))

@main.route('/turmas')
@login_required
def turmas_page():
    cargo = int(session.get('cargo', 0))
    pode_adicionar = cargo >= 4
    pode_editar = cargo >= 4
    pode_excluir = cargo >= 4
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id_curso, nome, sigla FROM Curso ORDER BY nome")
    cursos = cursor.fetchall()
    cursor.close()
    conn.close()
    cargo_nome = CARGOS.get(cargo, 'Desconhecido')
    return render_template(
        'turmas.html',
        nome_usuario=session.get('nome'),
        cargo=cargo,
        cargo_nome=cargo_nome,
        pode_adicionar=pode_adicionar,
        pode_editar=pode_editar,
        pode_excluir=pode_excluir,
        cursos=cursos
    )

@main.route('/usuarios')
@login_required
def usuarios_page():
    cargo = int(session.get('cargo', 0))
    cargo_nome = CARGOS.get(cargo, 'Desconhecido')
    return render_template(
        'usuarios.html',
        nome_usuario=session.get('nome'),
        cargo=cargo,
        cargo_nome=cargo_nome
    )

@main.route('/perfil')
@login_required
def perfil():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id_usuario, nome, email, cargo FROM usuario WHERE id_usuario = %s", (session['user_id'],))
    usuario = cursor.fetchone()
    cursor.close()
    conn.close()
    if usuario:
        usuario['cargo_nome'] = CARGOS.get(usuario['cargo'], 'Desconhecido')
        return render_template('perfil.html', usuario=usuario)
    else:
        flash('Usuário não encontrado', 'danger')
        return redirect(url_for('main.turmas_page'))

@main.route('/professores')
@login_required
def professores_page():
    cargo = int(session.get('cargo', 0))
    cargo_nome = CARGOS.get(cargo, 'Desconhecido')
    return render_template(
        'professores.html',
        nome_usuario=session.get('nome'),
        cargo=cargo,
        cargo_nome=cargo_nome
    )

@main.route('/laboratorios')
@login_required
def laboratorios_page():
    cargo = int(session.get('cargo', 0))
    cargo_nome = CARGOS.get(cargo, 'Desconhecido')
    pode_adicionar = cargo >= 4
    pode_editar = cargo >= 4 or cargo == 2
    pode_excluir = cargo >= 4

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id_usuario, nome FROM usuario WHERE cargo = 4 ORDER BY nome")
    coordenadores = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template(
        'laboratorios.html',
        nome_usuario=session.get('nome'),
        cargo=session.get('cargo'),
        cargo_nome=cargo_nome,
        id_usuario=session.get('user_id'),
        matricula=session.get('matricula')
    )

@main.route('/reservas')
@login_required
def reservas_page():
    cargo = int(session.get('cargo', 0))
    cargo_nome = CARGOS.get(cargo, 'Desconhecido')
    return render_template(
        'reservas.html',
        nome_usuario=session.get('nome'),
        cargo=cargo,
        cargo_nome=cargo_nome
    )

@main.route('/backups')
@login_required
def backups_page():
    cargo = int(session.get('cargo', 0))
    if cargo < 5:
        return render_template('404.html'), 404
    cargo_nome = CARGOS.get(cargo, 'Desconhecido')
    return render_template(
        'backups.html',
        nome_usuario=session.get('nome'),
        cargo=cargo,
        cargo_nome=cargo_nome
    )
