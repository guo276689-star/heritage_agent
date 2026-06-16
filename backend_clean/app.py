import os

os.environ.setdefault('HF_ENDPOINT', 'https://modelscope.cn')

from flask import Flask
from flask_cors import CORS

from core.config import Config
from core.exts import db
from core.models import (
    User, ChatSession, ChatHistory, Feedback, Checkin,
    CheckinComment, QuizScore, StudyReport, UserArtwork,
)
from api.routes import api_bp
from features.community.routes import community_bp
from features.quiz.routes import quiz_bp
from features.report.routes import report_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    CORS(
        app,
        supports_credentials=True,
        origins=['http://localhost:5173', 'http://127.0.0.1:5173'],
        allow_headers=['Content-Type', 'X-Client-Public-IP'],
    )

    db.init_app(app)

    app.register_blueprint(api_bp)
    app.register_blueprint(community_bp)
    app.register_blueprint(quiz_bp)
    app.register_blueprint(report_bp)

    with app.app_context():
        db.create_all()
        from features.revive.artwork import ensure_user_artworks_schema
        from features.report.service import ensure_study_reports_schema

        ensure_user_artworks_schema()
        ensure_study_reports_schema()

        from werkzeug.security import generate_password_hash
        admin = User.query.filter_by(username='admin').first()
        correct_hash = generate_password_hash('admin123', method='pbkdf2:sha256')

        if not admin:
            admin = User(username='admin', password_hash=correct_hash, role=1)
            db.session.add(admin)
            db.session.commit()
            print('[INFO] 管理员账号已创建，请登录后修改密码')
        elif admin.password_hash == 'pbkdf2:sha256:260000$placeholder_change_me' \
             or not admin.password_hash.startswith('pbkdf2:sha256:260000$') or len(admin.password_hash) < 50:
            admin.password_hash = correct_hash
            db.session.commit()
            print('[INFO] 管理员密码哈希已自动修复')

    return app


app = create_app()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
