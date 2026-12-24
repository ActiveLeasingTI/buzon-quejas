from models import db

from datetime import datetime


class Invitacion(db.Model):

    __tablename__ = "invitaciones"

    # =====================================
    # IDENTIFICADOR
    # =====================================

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # =====================================
    # USUARIO DESTINATARIO
    # =====================================

    usuario_id = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False
    )

    # =====================================
    # TOKEN
    # =====================================

    token_hash = db.Column(
        db.String(64),
        unique=True,
        nullable=False
    )

    # =====================================
    # FECHAS
    # =====================================

    fecha_creacion = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    fecha_expiracion = db.Column(
        db.DateTime,
        nullable=False
    )

    fecha_utilizacion = db.Column(
        db.DateTime,
        nullable=True
    )

    # =====================================
    # CONTROL
    # =====================================

    creado_por = db.Column(
        db.Integer,
        db.ForeignKey("usuarios.id"),
        nullable=False
    )

    revocado = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )