from flask import(render_template, request, redirect, url_for, Flask, session, flash, abort)
import os

from config import Config
from models import db

from datetime import datetime, date, timedelta
from werkzeug.utils import secure_filename

from models.reporte import Reporte
from models.usuario import Usuario
from models.evidencia import Evidencia
from models.seguimiento import Seguimiento
from models.tipo_reporte import TipoReporte
from models.categoria import Categoria
from models.departamento import Departamento

from flask_login import (LoginManager, login_user, logout_user, login_required, current_user)


app = Flask(__name__)

app.config.from_object(Config)

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return Usuario.query.get(int(user_id))

# ==========================================================================
# Tiempo de Sesión
# ==========================================================================

app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=20)

# ==========================================================================
# Pantalla Inicial/Flask
# ==========================================================================

@app.route("/")
def inicio():
    return redirect(url_for("nuevo_reporte"))

@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = ("no-store, no-cache, must-revalidate, max-age=0")
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

@app.before_request
def renovar_sesion():
    if current_user.is_authenticated:
        session.modified = True


# ==========================================================================
# Utilidades
# ==========================================================================

def generar_folio():
    ultimo = Reporte.query.order_by(Reporte.id.desc()).first()
    consecutivo = 1
    if ultimo:
        consecutivo = ultimo.id + 1
        fecha = datetime.now().strftime("%Y%m%d")
        return f"AL-{fecha}-{consecutivo:04d}"


@app.route("/fecha-hoy")
def fecha_hoy():
    tipos = TipoReporte.query.filter_by(activo=True).all()
    categorias = Categoria.query.filter_by(activo=True).all()
    return render_template("nuevo_reporte.html", tipos=tipos, categorias=categorias, fecha_hoy=datetime.now().strftime("%Y-%m-%d"))


# ==========================================================================
# Login
# ==========================================================================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        correo = request.form["correo"]
        password = request.form["password"]
        usuario = Usuario.query.filter_by(correo=correo).first()
        if usuario and usuario.check_password(password):
            session.permanent = True
            login_user(usuario)
            return redirect(url_for("dashboard"))
        return render_template("login.html", error="Correo o contraseña incorrectos")
    return render_template("login.html")

@login_manager.unauthorized_handler
def unauthorized():
    flash("Su sesión ha expirado por inactividad.", "warning")
    return redirect(url_for("login"))

# ==========================================================================
# Dashboard
# ==========================================================================

@app.route("/dashboard")
@login_required
def dashboard():

    # =====================================
    # FILTRO POR ROL
    # =====================================
    if current_user.rol == "ADMIN":
        query = Reporte.query
        titulo_dashboard = "Dashboard General"
    elif current_user.rol == "TH":
        query = Reporte.query.filter_by(canal="TH")
        titulo_dashboard = "Dashboard Talento Humano"
    elif current_user.rol == "OMBUDSMAN":
        query = Reporte.query.filter_by(canal="OMBUDSMAN")
        titulo_dashboard = "Dashboard Ombudsman"
    else:
        abort(403)

    # =====================================
    # KPIs
    # =====================================

    total_reportes = query.count()
    recibidos = query.filter(Reporte.estatus == "RECIBIDO").count()
    en_proceso = query.filter(Reporte.estatus == "EN PROCESO").count()
    cerrados = query.filter(Reporte.estatus == "CERRADO").count()

    # =====================================
    # TABLA
    # =====================================

    reportes = query.order_by(Reporte.fecha_registro.desc()).all()

    # =====================================
    # VISTA
    # =====================================
    return render_template("dashboard.html", titulo_dashboard=titulo_dashboard, total_reportes=total_reportes, recibidos=recibidos, en_proceso=en_proceso, cerrados=cerrados, reportes=reportes)


@app.route("/reporte/<int:id>")
@login_required
def detalle_reporte(id):
    reporte = Reporte.query.get_or_404(id)
    if (current_user.rol == "TH" and reporte.canal != "TH"):
        abort(403)
    if (current_user.rol == "OMBUDSMAN" and reporte.canal != "OMBUDSMAN"):
        abort(403)
    return render_template("detalle_reporte.html", reporte=reporte)

# ==========================================================================
# Circulación
# ==========================================================================

@app.route("/nuevo-reporte")
def nuevo_reporte():
    tipos = TipoReporte.query.filter_by(activo=True).all()
    categorias = Categoria.query.filter_by(activo=True).all()
    departamentos = Departamento.query.filter_by(activo=True).all()
    return render_template("nuevo_reporte.html", tipos=tipos, categorias=categorias, departamentos=departamentos)

@app.route("/guardar-reporte", methods=["POST"])
def guardar_reporte():
    try:
        # =====================================
        # CONFIDENCIALIDAD
        # =====================================
        confidencialidad = request.form.get("confidencialidad")
        es_anonimo = (confidencialidad == "anonimo")
        # =====================================
        # DEPARTAMENTO
        # =====================================
        departamento_id = request.form.get("departamento_id")
        if es_anonimo:
            departamento_anonimo = (Departamento.query.filter_by(nombre="ANONIMO").first())
            if departamento_anonimo:
                departamento_id = (departamento_anonimo.id)
        # =====================================
        # CANAL DE ATENCIÓN
        # =====================================

        if confidencialidad == "alternativo":
            canal = "OMBUDSMAN"
            prefijo = "ALOM"
        else:
            canal = "TH"
            prefijo = "ALTH"
        # =====================================
        # GENERACIÓN DE FOLIO
        # =====================================
        ultimo = Reporte.query.filter_by(canal=canal).order_by(Reporte.id.desc()).first()
        consecutivo = 1
        if ultimo:
            try:
                consecutivo = int(ultimo.folio.split("-")[-1]) + 1
            except:
                consecutivo = 1
        fecha_actual = datetime.now().strftime("%Y%m%d")
        folio = (f"{prefijo}-{fecha_actual}-{consecutivo:04d}")
        # =====================================
        # FECHA DE OCURRENCIA
        # =====================================
        fecha_ocurrencia = request.form.get("fecha_ocurrencia")
        if fecha_ocurrencia:
            fecha_ocurrencia = datetime.strptime(fecha_ocurrencia, "%Y-%m-%d").date()
        else:
            fecha_ocurrencia = None
        # =====================================
        # CREAR REPORTE
        # =====================================
        reporte = Reporte(
            folio=folio,
            canal=canal,
            anonimo=es_anonimo,
            tratamiento=request.form.get("confidencialidad"),
            nombre=(None
                if es_anonimo
                else request.form.get("nombre")),
            correo=(None
                if es_anonimo
                else request.form.get("correo")),
            departamento_id=departamento_id,
            tipo_id=request.form.get("tipo_id"),
            otro_tipo=request.form.get("otro_tipo"),
            categoria_id=request.form.get("categoria_id"),
            otra_categoria=request.form.get("otra_categoria"),
            fecha_ocurrencia=fecha_ocurrencia,
            frecuencia=request.form.get("frecuencia"),
            reportado_previamente=(request.form.get("reportado_previamente") == "SI"),
            reportado_a=request.form.get("reportado_a"),
            descripcion=request.form.get("descripcion"),
            apoyo_rh=request.form.get("apoyo_rh"),
            estatus="RECIBIDO",
            prioridad="MEDIA")
        db.session.add(reporte)
        db.session.commit()
        # =====================================
        # GUARDAR EVIDENCIAS
        # =====================================
        archivos = request.files.getlist("evidencias")
        archivos_validos = [
            archivo
            for archivo in archivos
            if archivo.filename
        ]
        if archivos_validos:
            carpeta_folio = os.path.join(app.static_folder, "uploads", folio)
            os.makedirs(carpeta_folio, exist_ok=True)
            for archivo in archivos_validos:
                nombre_archivo = secure_filename(archivo.filename)
                # Ruta física real
                ruta_fisica = os.path.join(carpeta_folio, nombre_archivo)
                archivo.save(ruta_fisica)
                # Ruta para la BD
                ruta_bd = os.path.join("uploads", folio, nombre_archivo).replace("\\", "/")
                evidencia = Evidencia(reporte_id=reporte.id, archivo=ruta_bd)
                db.session.add(evidencia)
        db.session.commit()
        return redirect(url_for("reporte_exitoso", folio=folio, anonimo=es_anonimo))
    except Exception as e:
        db.session.rollback()
        return f"""
        <h3>Error al guardar reporte</h3>
        <p>{str(e)}</p>"""

@app.route("/reporte-exitoso")
def reporte_exitoso():
    folio = request.args.get("folio")
    anonimo = request.args.get("anonimo") == "True"
    return render_template("reporte_exitoso.html", folio=folio, anonimo=anonimo)

@app.route("/consultar")
def consultar_estado():
    return render_template("consultar_estado.html")

# ==========================================================================
# Logout
# ==========================================================================

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

# ==========================================================================
# Temportal
# ==========================================================================

with app.app_context():
    db.create_all()



# ==========================================================================
# Usuario Temporal
# ==========================================================================

@app.route("/crear-admin")
def crear_admin():

    usuarios_creados = []

    # =====================================
    # ADMIN
    # =====================================

    if not Usuario.query.filter_by(
        correo="admin@activeleasing.com.mx"
    ).first():

        admin = Usuario(
            nombre="Administrador General",
            correo="admin@activeleasing.com.mx",
            rol="ADMIN"
        )

        admin.set_password("Admin123")

        db.session.add(admin)

        usuarios_creados.append("ADMIN")

    # =====================================
    # RH
    # =====================================

    if not Usuario.query.filter_by(
        correo="rh@activeleasing.com.mx"
    ).first():

        rh = Usuario(
            nombre="Recursos Humanos",
            correo="rh@activeleasing.com.mx",
            rol="TH"
        )

        rh.set_password("Admin123")

        db.session.add(rh)

        usuarios_creados.append("TH")

    # =====================================
    # OMBUDSMAN
    # =====================================

    if not Usuario.query.filter_by(
        correo="ombudsman@activeleasing.com.mx"
    ).first():

        ombudsman = Usuario(
            nombre="Ombudsman",
            correo="ombudsman@activeleasing.com.mx",
            rol="OMBUDSMAN"
        )

        ombudsman.set_password("Admin123")

        db.session.add(ombudsman)

        usuarios_creados.append("OMBUDSMAN")

    db.session.commit()

    return f"""
    <h3>Usuarios creados correctamente</h3>

    <ul>
        {''.join(f'<li>{u}</li>' for u in usuarios_creados)}
    </ul>
    """

@app.route("/cargar-catalogos")
def cargar_catalogos():

    # ==========================
    # TIPOS DE REPORTE
    # ==========================

    tipos = [

        "Queja",
        "Sugerencia",
        "Reconocimiento",
        "Conducta indebida",
        "Otro"

    ]

    for nombre in tipos:

        existe = TipoReporte.query.filter_by(
            nombre=nombre
        ).first()

        if not existe:

            db.session.add(

                TipoReporte(
                    nombre=nombre,
                    activo=True
                )

            )

    # ==========================
    # CATEGORÍAS
    # ==========================

    categorias = [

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

    for nombre in categorias:

        existe = Categoria.query.filter_by(
            nombre=nombre
        ).first()

        if not existe:

            db.session.add(

                Categoria(
                    nombre=nombre,
                    activo=True
                )

            )

    # ==========================
    # DEPARTAMENTOS
    # ==========================

    departamentos = [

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

    for nombre in departamentos:

        existe = Departamento.query.filter_by(
            nombre=nombre
        ).first()

        if not existe:

            db.session.add(

                Departamento(
                    nombre=nombre,
                    activo=True
                )

            )

    db.session.commit()

    return (
        "Catálogos cargados correctamente."
    )

# ==========================================================================
# Fin Temporal
# ==========================================================================

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)