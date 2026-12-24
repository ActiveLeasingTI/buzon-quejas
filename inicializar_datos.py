# ==========================================================
# INICIALIZACION DE DATOS
# BUZON ACTIVE LEASING
# ==========================================================

import os
import getpass

from app import app
from models import db

from models.usuario import Usuario
from models.rol import Rol
from models.permiso import Permiso
from models.ambito import Ambito

from models.tipo_reporte import TipoReporte
from models.categoria import Categoria
from models.departamento import Departamento


# ==========================================================
# CATALOGOS INICIALES
# ==========================================================

TIPOS_REPORTE = [
    "Queja",
    "Sugerencia",
    "Reconocimiento",
    "Conducta indebida",
    "Otro"
]

CATEGORIAS = [
    "Ambiente laboral",
    "Liderazgo y supervisión",
    "Acoso, hostigamiento o discriminación",
    "Condiciones de trabajo",
    "Comunicación interna",
    "Procesos internos",
    "Prestaciones y beneficios",
    "Seguridad y salud",
    "Ética e integridad",
    "Otro"
]

DEPARTAMENTOS = [
    "Administración",
    "Comercial",
    "Dirección",
    "Diseño e Innovación",
    "Enlace Comercial",
    "Factoraje",
    "Finanzas",
    "Legal",
    "Operaciones",
    "Riesgos",
    "Talento Humano",
    "Tecnologías de la Información"
]


# ==========================================================
# ROLES INICIALES
# ==========================================================

ROLES_INICIALES = [
    {
        "codigo": "ADMIN",
        "nombre": "Administrador General",
        "descripcion": "Administración general del sistema.",
        "protegido": True
    },
    {
        "codigo": "TH",
        "nombre": "Talento Humano",
        "descripcion": "Gestión de expedientes de Talento Humano.",
        "protegido": True
    },
    {
        "codigo": "OMBUDSMAN",
        "nombre": "Ombudsman",
        "descripcion": "Gestión de expedientes canalizados a Ombudsman.",
        "protegido": True
    }
]


# ==========================================================
# PERMISOS INICIALES
# ==========================================================

PERMISOS_INICIALES = [
    ("dashboard.ver", "Ver Dashboard", "Dashboard"),

    ("expedientes.ver", "Consultar expedientes", "Expedientes"),
    ("expedientes.editar", "Editar expedientes", "Expedientes"),
    ("expedientes.prioridad", "Cambiar prioridad", "Expedientes"),
    ("expedientes.comentar", "Agregar comentarios", "Expedientes"),
    ("expedientes.cerrar", "Cerrar expedientes", "Expedientes"),
    ("expedientes.reactivar", "Reactivar expedientes", "Expedientes"),
    ("expedientes.exportar", "Exportar expedientes", "Expedientes"),

    ("usuarios.ver", "Consultar usuarios", "Usuarios"),
    ("usuarios.crear", "Crear usuarios", "Usuarios"),
    ("usuarios.editar", "Editar usuarios", "Usuarios"),
    ("usuarios.activar", "Activar usuarios", "Usuarios"),

    ("roles.ver", "Consultar roles", "Roles"),
    ("roles.crear", "Crear roles", "Roles"),
    ("roles.editar", "Editar roles", "Roles"),
    ("roles.permisos", "Administrar permisos", "Roles"),

    ("auditoria.ver", "Consultar auditoría", "Auditoria")
]


# ==========================================================
# PERMISOS OPERATIVOS
# ==========================================================

PERMISOS_OPERATIVOS = {
    "dashboard.ver",
    "expedientes.ver",
    "expedientes.editar",
    "expedientes.prioridad",
    "expedientes.comentar",
    "expedientes.cerrar",
    "expedientes.reactivar",
    "expedientes.exportar"
}


# ==========================================================
# FUNCIONES AUXILIARES
# ==========================================================

def obtener_o_crear(modelo, campo, valor, **datos):

    registro = modelo.query.filter(
        getattr(modelo, campo) == valor
    ).first()

    if registro is None:

        registro = modelo(
            **{campo: valor},
            **datos
        )

        db.session.add(registro)
        db.session.flush()

    return registro


def cargar_catalogo(modelo, nombres):

    for nombre in nombres:

        obtener_o_crear(
            modelo,
            "nombre",
            nombre,
            activo=True
        )


# ==========================================================
# INICIALIZAR SISTEMA
# ==========================================================

def inicializar_sistema():

    print("\nInicializando Buzon Active Leasing...\n")

    with app.app_context():

        # =====================================
        # CREAR TABLAS
        # =====================================

        db.create_all()

        # =====================================
        # CARGAR CATALOGOS
        # =====================================

        cargar_catalogo(
            TipoReporte,
            TIPOS_REPORTE
        )

        cargar_catalogo(
            Categoria,
            CATEGORIAS
        )

        cargar_catalogo(
            Departamento,
            DEPARTAMENTOS
        )

        # =====================================
        # CREAR ROLES
        # =====================================

        roles = {}

        for datos in ROLES_INICIALES:

            rol = obtener_o_crear(
                Rol,
                "codigo",
                datos["codigo"],
                nombre=datos["nombre"],
                descripcion=datos["descripcion"],
                activo=True,
                protegido=datos["protegido"]
            )

            roles[rol.codigo] = rol

        # =====================================
        # CREAR PERMISOS
        # =====================================

        permisos = {}

        for codigo, nombre, modulo in PERMISOS_INICIALES:

            permiso = obtener_o_crear(
                Permiso,
                "codigo",
                codigo,
                nombre=nombre,
                modulo=modulo
            )

            permisos[codigo] = permiso

        # =====================================
        # CREAR AMBITOS
        # =====================================

        ambitos = {}

        for codigo, nombre in [
            ("TH", "Talento Humano"),
            ("OMBUDSMAN", "Ombudsman")
        ]:

            ambito = obtener_o_crear(
                Ambito,
                "codigo",
                codigo,
                nombre=nombre
            )

            ambitos[codigo] = ambito

        # =====================================
        # ASIGNAR PERMISOS A ROLES
        # =====================================

        admin = roles["ADMIN"]

        admin.permisos = list(permisos.values())

        admin.ambitos = list(ambitos.values())

        for codigo_rol, codigo_ambito in [
            ("TH", "TH"),
            ("OMBUDSMAN", "OMBUDSMAN")
        ]:

            rol = roles[codigo_rol]

            rol.permisos = [
                permisos[codigo]
                for codigo in PERMISOS_OPERATIVOS
            ]

            rol.ambitos = [
                ambitos[codigo_ambito]
            ]

        db.session.flush()

        # =====================================
        # CREAR CUENTAS INICIALES
        # =====================================

        cuentas = [
            (
                "Administrador General",
                "admin@activeleasing.com.mx",
                "ADMIN",
                True
            ),
            (
                "Recursos Humanos",
                "rh@activeleasing.com.mx",
                "TH",
                False
            ),
            (
                "Ombudsman",
                "ombudsman@activeleasing.com.mx",
                "OMBUDSMAN",
                False
            )
        ]

        for nombre, correo, codigo_rol, activo in cuentas:

            usuario = Usuario.query.filter_by(
                correo=correo
            ).first()

            if usuario is not None:
                continue

            print(f"\nConfigurando cuenta: {correo}")

            while True:

                password = getpass.getpass(
                    "Contraseña: "
                )

                confirmacion = getpass.getpass(
                    "Confirmar contraseña: "
                )

                if password != confirmacion:

                    print(
                        "Las contraseñas no coinciden."
                    )

                    continue

                if len(password) < 12:

                    print(
                        "La contraseña debe tener al menos 12 caracteres."
                    )

                    continue

                break

            usuario = Usuario(
                nombre=nombre,
                correo=correo,
                rol=roles[codigo_rol],
                activo=activo
            )

            usuario.set_password(password)

            db.session.add(usuario)

        # =====================================
        # GUARDAR
        # =====================================

        try:

            db.session.commit()

            print(
                "\nSistema inicializado correctamente."
            )

        except Exception:

            db.session.rollback()

            raise


if __name__ == "__main__":

    inicializar_sistema()