from models import db
from models.asociaciones import rol_ambitos


# ==========================================================
# MODELO AMBITO
# ==========================================================

class Ambito(db.Model):

    __tablename__ = "ambitos"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    codigo = db.Column(
        db.String(50),
        unique=True,
        nullable=False
    )

    nombre = db.Column(
        db.String(100),
        nullable=False
    )

    descripcion = db.Column(
        db.String(255)
    )

    # =====================================
    # RELACION CON ROLES
    # =====================================

    roles = db.relationship(
        "Rol",
        secondary=rol_ambitos,
        back_populates="ambitos"
    )

    def __repr__(self):
        return f"<Ambito {self.codigo}>"