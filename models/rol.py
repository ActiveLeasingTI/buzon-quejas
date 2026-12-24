from models import db
from models.asociaciones import rol_permisos, rol_ambitos


# ==========================================================
# MODELO ROL
# ==========================================================

class Rol(db.Model):

    __tablename__ = "roles"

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

    activo = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    protegido = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    # =====================================
    # RELACION CON PERMISOS
    # =====================================

    permisos = db.relationship(
        "Permiso",
        secondary=rol_permisos,
        back_populates="roles"
    )

    # =====================================
    # RELACION CON AMBITOS
    # =====================================

    ambitos = db.relationship(
        "Ambito",
        secondary=rol_ambitos,
        back_populates="roles"
    )

    # =====================================
    # RELACION CON USUARIOS
    # =====================================

    usuarios = db.relationship(
        "Usuario",
        back_populates="rol"
    )

    def __repr__(self):
        return f"<Rol {self.codigo}>"