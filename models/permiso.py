from models import db
from models.asociaciones import rol_permisos


# ==========================================================
# MODELO PERMISO
# ==========================================================

class Permiso(db.Model):

    __tablename__ = "permisos"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    codigo = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    nombre = db.Column(
        db.String(150),
        nullable=False
    )

    modulo = db.Column(
        db.String(100),
        nullable=False
    )

    descripcion = db.Column(
        db.String(255)
    )

    roles = db.relationship(
        "Rol",
        secondary=rol_permisos,
        back_populates="permisos"
    )

    def __repr__(self):
        return f"<Permiso {self.codigo}>"