from flask import Flask, render_template
from config import SECRET_KEY
from routes.auth import auth
from routes.main import main
from routes.dashboard import dashboard_bp
from routes.turma import turma_bp
from routes.usuario import usuario_bp
from routes.professor import professor_bp
from routes.laboratorio import laboratorio_bp
from routes.reserva import reserva_bp
from routes.backup import backup_bp

app = Flask(__name__)
app.secret_key = SECRET_KEY

app.register_blueprint(auth)
app.register_blueprint(main)
app.register_blueprint(dashboard_bp)
app.register_blueprint(turma_bp)
app.register_blueprint(usuario_bp)
app.register_blueprint(professor_bp)
app.register_blueprint(laboratorio_bp)
app.register_blueprint(reserva_bp)
app.register_blueprint(backup_bp)

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
    