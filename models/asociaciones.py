from models import db


# ==========================================================
# RELACION ROLES - PERMISOS
# ==========================================================

rol_permisos = db.Table(

    "rol_permisos",

    db.Column(
        "rol_id",
        db.Integer,
        db.ForeignKey("roles.id"),
        primary_key=True
    ),

    db.Column(
        "permiso_id",
        db.Integer,
        db.ForeignKey("permisos.id"),
        primary_key=True
    )
)


# ==========================================================
# RELACION ROLES - AMBITOS
# ==========================================================

rol_ambitos = db.Table(

    "rol_ambitos",

    db.Column(
        "rol_id",
        db.Integer,
        db.ForeignKey("roles.id"),
        primary_key=True
    ),

    db.Column(
        "ambito_id",
        db.Integer,
        db.ForeignKey("ambitos.id"),
        primary_key=True
    )
)