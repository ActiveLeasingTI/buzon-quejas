from models import db
from datetime import datetime
from zoneinfo import ZoneInfo

def obtener_fecha_mexico():
    return datetime.now(
        ZoneInfo("America/Mexico_City")
    ).replace(tzinfo=None)

class Seguimiento(db.Model):

    __tablename__ = "seguimiento"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    reporte_id = db.Column(
        db.Integer,
        db.ForeignKey("reportes.id"),
        nullable=False
    )

    # Usuario que realizó el movimiento
    usuario_id = db.Column(
        db.Integer,
        nullable=True
    )

    # Nombre del responsable
    responsable = db.Column(
        db.String(200)
    )

    # Tipo de movimiento
    tipo_movimiento = db.Column(
        db.String(30),
        nullable=True
    )

    # Valores anteriores y nuevos
    valor_anterior = db.Column(
        db.String(100),
        nullable=True
    )

    valor_nuevo = db.Column(
        db.String(100),
        nullable=True
    )

    # Comentario interno
    comentario = db.Column(
        db.Text
    )

    # Estatus registrado
    estatus = db.Column(
        db.String(50)
    )

    # Fecha del movimiento
    fecha_movimiento = db.Column(
        db.DateTime,
        default=obtener_fecha_mexico,
        nullable=False
    )