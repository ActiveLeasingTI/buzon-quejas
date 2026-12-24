from models import db

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from flask_login import UserMixin

from datetime import datetime


class Usuario(UserMixin, db.Model):

    __tablename__ = "usuarios"

    # =====================================
    # IDENTIFICADOR
    # =====================================

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # =====================================
    # INFORMACIÓN PERSONAL
    # =====================================

    nombre = db.Column(
        db.String(200),
        nullable=False
    )

    correo = db.Column(
        db.String(255),
        unique=True,
        nullable=False
    )

    # =====================================
    # SEGURIDAD
    # =====================================

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    activo = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    # =====================================
    # RELACION CON ROL
    # =====================================

    rol_id = db.Column(
        db.Integer,
        db.ForeignKey("roles.id"),
        nullable=False
    )

    rol = db.relationship(
        "Rol",
        back_populates="usuarios"
    )

    # =====================================
    # FECHAS
    # =====================================

    fecha_creacion = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    ultimo_acceso = db.Column(
        db.DateTime,
        nullable=True
    )

    # =====================================
    # FECHAS
    # =====================================

    fecha_creacion = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    ultimo_acceso = db.Column(
        db.DateTime,
        nullable=True
    )

    # =====================================
    # ESTADO DE LA CUENTA
    # =====================================

    @property
    def is_active(self):
        return bool(self.activo)

    # =====================================
    # CONTRASEÑAS
    # =====================================

    def set_password(self, password):

        self.password_hash = generate_password_hash(
            password
        )

    def check_password(self, password):

        return check_password_hash(
            self.password_hash,
            password
        )