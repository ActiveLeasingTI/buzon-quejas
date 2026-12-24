import os
import re
import secrets
import hashlib

from datetime import datetime, date, timedelta, timezone
from flask import (Flask, render_template, request, redirect, url_for, session, flash, abort)
from werkzeug.utils import secure_filename
from flask_wtf.csrf import CSRFProtect, CSRFError
from flask_login import (LoginManager, login_user, logout_user, login_required, current_user)
from config import Config
from models import db

# ==========================================================================
# MODELOS DEL SISTEMA
# ==========================================================================

from models.usuario import Usuario
from models.reporte import Reporte
from models.evidencia import Evidencia
from models.seguimiento import Seguimiento, obtener_fecha_mexico
from models.tipo_reporte import TipoReporte
from models.categoria import Categoria
from models.departamento import Departamento
from models.invitacion import Invitacion

# ==========================================================================
# MODELOS DE ROLES Y PERMISOS
# ==========================================================================

from models.rol import Rol
from models.permiso import Permiso
from models.ambito import Ambito



app = Flask(__name__)

app.config.from_object(Config)

# ==========================================================================
# PROTECCIÓN CSRF
# ==========================================================================

csrf = CSRFProtect(app)

# ==========================================================================
# BASE DE DATOS
# ==========================================================================

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

patron_correo = r"^[A-Za-z0-9._%+-]+@activeleasing\.com\.mx$"

# ==========================================================================
# CARGAR USUARIO AUTENTICADO
# ==========================================================================

@login_manager.user_loader
def load_user(user_id):
    try:
        usuario_id = int(user_id)
    except (TypeError, ValueError):
        return None
    usuario = db.session.get(Usuario, usuario_id)
    if usuario is None:
        return None
    if not usuario.activo:
        return None
    if usuario.rol is None:
        return None
    if not usuario.rol.activo:
        return None
    return usuario

# ==========================================================================
# TIEMPO DE SESIÓN
# ==========================================================================

app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(minutes=120)

# ==========================================================================
# PANTALLA INICIAL / FLASK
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
# UTILIDADES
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

def generar_token_invitacion():
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    return token, token_hash

@app.errorhandler(CSRFError)
def manejar_error_csrf(error):
    # Consulta pública de solicitudes
    if request.path == "/consultar":
        flash("La sesión de consulta ha expirado. " "Por favor, introduce nuevamente tus datos.", "warning")
        return redirect(url_for("consultar_estado"), code=303)
    # Otros formularios
    app.logger.warning("Error CSRF en %s: %s", request.path, error.description)
    return ("La solicitud no pudo validarse. " "Actualiza el formulario e inténtalo nuevamente.", 400)

# ==========================================================================
# VALIDACIÓN DE ACCESO A REPORTES
# ==========================================================================

def validar_acceso_reporte(reporte):
    if not current_user.is_authenticated:
        abort(401)
    if not tiene_permiso(current_user, "expedientes.ver"):
        abort(403)
    if not tiene_ambito(current_user, reporte.canal):
        abort(403)

# ==========================================================================
# VALIDAR ADMINISTRADOR
# ==========================================================================

def validar_admin():
    if not current_user.is_authenticated:
        abort(401)
    if not current_user.activo:
        abort(403)
    if current_user.rol is None:
        abort(403)
    if not current_user.rol.activo:
        abort(403)
    if current_user.rol.codigo != "ADMIN":
        abort(403)

# ==========================================================================
# COMPROBAR PERMISOS
# ==========================================================================

def tiene_permiso(usuario, codigo_permiso):
    if not usuario.is_authenticated:
        return False
    if not usuario.activo:
        return False
    if usuario.rol is None:
        return False
    if not usuario.rol.activo:
        return False
    return any(permiso.codigo == codigo_permiso for permiso in usuario.rol.permisos)

# ==========================================================================
# VALIDAR AMBITOS
# ==========================================================================

def tiene_ambito(usuario, codigo_ambito):
    if not usuario.is_authenticated:
        return False
    if not usuario.activo:
        return False
    if usuario.rol is None:
        return False
    if not usuario.rol.activo:
        return False
    return any(ambito.codigo == codigo_ambito for ambito in usuario.rol.ambitos)

# ==========================================================================
# LOGIN
# ==========================================================================

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":

        # =====================================
        # OBTENER CREDENCIALES / BUSCAR USUARIO
        # =====================================
        correo = request.form.get("correo", "").strip().lower()
        password = request.form.get("password", "")
        usuario = Usuario.query.filter_by(correo=correo).first()
        # =====================================
        # VALIDAR CREDENCIALES/ACTIVA
        # =====================================
        if not usuario or not usuario.check_password(password):
            return render_template("login.html", error="Correo o contraseña incorrectos.")
        if not usuario.activo:
            return render_template("login.html", error=("Tu cuenta se encuentra desactivada. Contacta al administrador del sistema."))
        # =====================================
        # VALIDAR ROL ASIGNADO/ACTIVO
        # =====================================
        if usuario.rol is None:
            return render_template("login.html", error=("Tu cuenta no tiene un rol asignado. Contacta al administrador."))
        if not usuario.rol.activo:
            return render_template("login.html", error=("El rol de tu cuenta está desactivado. Contacta al administrador."))
        # =====================================
        # VALIDAR PERMISO DE DASHBOARD
        # =====================================
        if not tiene_permiso(usuario, "dashboard.ver"):
            return render_template("login.html", error=("Tu rol no tiene permiso para acceder al Dashboard."))
        # =====================================
        # INICIAR SESION/ULTIMO ACCESO
        # =====================================
        session.permanent = True
        if not login_user(usuario):
            return render_template("login.html", error="No fue posible iniciar sesión.")
        usuario.ultimo_acceso = datetime.utcnow()
        db.session.commit()
        return redirect(url_for("dashboard"))
    return render_template("login.html")


@login_manager.unauthorized_handler
def unauthorized():
    flash("Su sesión ha expirado o necesita iniciar sesión.", "warning")
    return redirect(url_for("login"))

# ==========================================================================
# DASHBOARD
# ==========================================================================

@app.route("/dashboard")
@login_required
def dashboard():
    # =====================================
    # VALIDAR PERMISO
    # =====================================

    if not tiene_permiso(current_user, "dashboard.ver"):
        abort(403)
    # =====================================
    # VALIDAR ROL
    # =====================================
    rol = current_user.rol
    if rol is None or not rol.activo:
        abort(403)
    # =====================================
    # OBTENER AMBITOS AUTORIZADOS
    # =====================================
    ambitos_autorizados = [ambito.codigo for ambito in rol.ambitos]
    if not ambitos_autorizados:
        abort(403)
    # =====================================
    # FILTRAR REPORTES POR AMBITO
    # =====================================
    query_base = Reporte.query.filter(Reporte.canal.in_(ambitos_autorizados))
    # =====================================
    # TITULO DEL DASHBOARD
    # =====================================
    if rol.codigo == "ADMIN":
        titulo_dashboard = "Dashboard General"
    elif rol.codigo == "TH":
        titulo_dashboard = "Dashboard Talento Humano"
    elif rol.codigo == "OMBUDSMAN":
        titulo_dashboard = "Dashboard Ombudsman"
    else:
        titulo_dashboard = f"Dashboard {rol.nombre}"
    # =====================================
    # KPIs
    # =====================================
    total_reportes = query_base.count()
    recibidos = query_base.filter(Reporte.estatus == "RECIBIDO").count()
    en_proceso = query_base.filter(Reporte.estatus == "EN PROCESO").count()
    cerrados = query_base.filter(Reporte.estatus == "CERRADO").count()
    prioridad_alta = query_base.filter(Reporte.prioridad == "ALTA").count()
    sin_prioridad = query_base.filter(db.or_(Reporte.prioridad == "SIN-PRIORIDAD",Reporte.prioridad == "SIN PRIORIDAD", Reporte.prioridad.is_(None))).count()
    # =====================================
    # PARAMETROS DE TABLA
    # =====================================
    pagina = max(1, request.args.get("pagina", 1, type=int))
    limite = request.args.get("limite", 5, type=int)
    if limite not in [5, 10, 25, 50]:
        limite = 5
    orden = request.args.get("orden", "fecha")
    direccion = request.args.get("direccion", "desc")
    if direccion not in ["asc", "desc"]:
        direccion = "desc"
    folio = request.args.get("folio", "").strip()
    tipo_id = request.args.get("tipo_id", type=int)
    departamento_id = request.args.get("departamento_id", type=int)
    estatus = request.args.get("estatus", "").strip().upper()
    prioridad = request.args.get("prioridad", "").strip().upper()
    # =====================================
    # FILTROS
    # =====================================
    query = query_base
    if folio:
        query = query.filter(Reporte.folio.ilike(f"%{folio}%"))
    if tipo_id:
        query = query.filter(Reporte.tipo_id == tipo_id)
    if departamento_id:
        query = query.filter(Reporte.departamento_id == departamento_id)
    if estatus in ["RECIBIDO", "EN PROCESO", "CERRADO"]:
        query = query.filter(Reporte.estatus == estatus)
    if prioridad in ["SIN-PRIORIDAD", "SIN PRIORIDAD", "SIN-IMPORTANCIA"]:
        query = query.filter(
            db.or_(
                Reporte.prioridad == "SIN-PRIORIDAD",
                Reporte.prioridad == "SIN PRIORIDAD",
                Reporte.prioridad == "SIN-IMPORTANCIA",
                Reporte.prioridad.is_(None)
            )
        )
    elif prioridad in ["BAJA", "MEDIA", "ALTA"]:
        query = query.filter(Reporte.prioridad == prioridad)
    # =====================================
    # ORDENAMIENTO
    # =====================================
    columnas = {
        "fecha": Reporte.fecha_registro,
        "folio": Reporte.folio,
        "tipo": TipoReporte.nombre,
        "departamento": Departamento.nombre,
        "estatus": Reporte.estatus,
        "prioridad": Reporte.prioridad
    }
    if orden not in columnas:
        orden = "fecha"
    if orden == "tipo":
        query = query.join(Reporte.tipo)
    elif orden == "departamento":
        query = query.outerjoin(Reporte.departamento)
    columna = columnas[orden]
    if direccion == "asc":
        query = query.order_by(columna.asc(), Reporte.id.asc())
    else:
        query = query.order_by(columna.desc(), Reporte.id.desc())
    # =====================================
    # PAGINACION
    # =====================================
    paginacion = query.paginate(page=pagina, per_page=limite, error_out=False)
    reportes = paginacion.items
    # =====================================
    # CATALOGOS
    # =====================================
    tipos = TipoReporte.query.filter_by(activo=True).order_by(TipoReporte.nombre).all()
    departamentos = Departamento.query.filter_by(activo=True).order_by(Departamento.nombre).all()
    # =====================================
    # RENDERIZAR
    # =====================================
    return render_template("dashboard.html", titulo_dashboard=titulo_dashboard, total_reportes=total_reportes, recibidos=recibidos, en_proceso=en_proceso,
        cerrados=cerrados, prioridad_alta=prioridad_alta, sin_prioridad=sin_prioridad, reportes=reportes, paginacion=paginacion, tipos=tipos,
        departamentos=departamentos, limite=limite, orden=orden, direccion=direccion, folio=folio, tipo_id=tipo_id, departamento_id=departamento_id,
        estatus=estatus, prioridad=prioridad)

# ==========================================================================
# DETALLE DEL EXPEDIENTE
# ==========================================================================

@app.route("/reporte/<int:id>")
@login_required
def detalle_reporte(id):
    if not tiene_permiso(current_user, "expedientes.ver"):
        abort(403)
    reporte = Reporte.query.get_or_404(id)
    if not tiene_ambito(current_user, reporte.canal):
        abort(403)
    puede_editar = tiene_permiso(current_user, "expedientes.editar")
    puede_comentar = tiene_permiso(current_user, "expedientes.comentar")
    puede_reactivar = tiene_permiso(current_user, "expedientes.reactivar")
    seguimientos = (Seguimiento.query.filter_by(reporte_id=reporte.id).order_by(Seguimiento.fecha_movimiento.desc(), Seguimiento.id.desc()).all())
    return render_template("detalle_reporte.html", reporte=reporte, seguimientos=seguimientos, puede_editar=puede_editar, 
                           puede_comentar=puede_comentar, puede_reactivar=puede_reactivar)

# ==========================================================================
# PANEL DE ADMINISTRACION
# ==========================================================================

@app.route("/admin")
@login_required
def admin_panel():
    validar_admin()
    total_usuarios = Usuario.query.count()
    usuarios_activos = Usuario.query.filter_by(activo=True).count()
    usuarios_inactivos = Usuario.query.filter_by(activo=False).count()
    total_administradores = (Usuario.query.join(Usuario.rol).filter(Rol.codigo == "ADMIN").count())
    usuarios_recientes = (Usuario.query.order_by(Usuario.id.desc()).limit(5).all())
    return render_template("admin_panel.html", total_usuarios=total_usuarios, usuarios_activos=usuarios_activos, usuarios_inactivos=usuarios_inactivos,
        total_administradores=total_administradores, usuarios_recientes=usuarios_recientes)

# ==========================================================================
# CIRCULACIÓN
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
        # Prioridad
        # =====================================
        prioridad = request.form.get("prioridad")
        if prioridad:
            prioridad = prioridad.upper()
        else:
            prioridad = "SIN-PRIORIDAD"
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
            prioridad=prioridad)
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
                ruta_fisica = os.path.join(carpeta_folio, nombre_archivo)
                archivo.save(ruta_fisica)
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

# ==========================================================================
# CONSULTA PUBLICA DE SOLICITUDES
# ==========================================================================

# Tiempo permitido para visualizar una consulta
TIEMPO_CONSULTA_MINUTOS = 15


@app.route("/consultar", methods=["GET"])
def consultar_estado():
    session.pop("consulta_reporte_id", None)
    session.pop("consulta_expira", None)
    return render_template("consultar_estado.html")


@app.route("/consultar", methods=["POST"])
def buscar_estado():
    folio = request.form.get("folio", "").strip()
    correo = request.form.get("correo", "").strip().lower()
    reporte = Reporte.query.filter(Reporte.folio == folio, Reporte.correo == correo).first()
    if not reporte:
        return render_template("consultar_estado.html", error=("No se encontró ninguna solicitud " "con el folio y correo proporcionados."))
    if reporte.anonimo:
        return render_template("consultar_estado.html", error=("Las solicitudes anónimas no pueden " "consultarse mediante este portal."))
    fecha_expiracion = (datetime.now(timezone.utc) + timedelta(minutes=TIEMPO_CONSULTA_MINUTOS))
    session["consulta_reporte_id"] = reporte.id
    session["consulta_expira"] = (fecha_expiracion.timestamp())
    return redirect(url_for("mostrar_estado_solicitud"),code=303)


@app.route("/estado-solicitud", methods=["GET"])
def mostrar_estado_solicitud():
    reporte_id = session.get("consulta_reporte_id")
    fecha_expiracion = session.get("consulta_expira")
    if not reporte_id or not fecha_expiracion:
        flash("Debes realizar una nueva consulta " "para visualizar tu solicitud.", "warning")
        return redirect(url_for("consultar_estado"))
    fecha_actual = datetime.now(timezone.utc).timestamp()
    if fecha_actual >= fecha_expiracion:
        session.pop("consulta_reporte_id", None)
        session.pop("consulta_expira", None)
        flash("El tiempo de consulta ha expirado. " "Introduce nuevamente tu folio y correo.", "warning")
        return redirect(url_for("consultar_estado"))
    reporte = Reporte.query.get(reporte_id)
    if not reporte or reporte.anonimo:
        session.pop("consulta_reporte_id", None)
        session.pop("consulta_expira", None)
        flash("No fue posible recuperar la solicitud. " "Realiza una nueva consulta.", "warning")
        return redirect(url_for("consultar_estado"))
    return render_template("estado_solicitud.html", reporte=reporte)


# ==========================================================================
# ESTADOS DE REPORTE
# ==========================================================================

@app.route("/reporte/<int:id>/comentario", methods=["POST"])
@login_required
def agregar_comentario(id):
    reporte = Reporte.query.get_or_404(id)
    validar_acceso_reporte(reporte)
    comentario = request.form.get("comentario", "").strip()
    if not tiene_permiso(current_user, "expedientes.comentar"):
        abort(403)
    if reporte.estatus == "CERRADO":
        flash("No puedes agregar comentarios a un expediente cerrado", "warning")
        return redirect(url_for("detalle_reporte", id=id))
    if not comentario:
        flash("Debes escribir un comentario.", "warning")
        return redirect(url_for("detalle_reporte", id=id))
    if len(comentario) > 3000:
        abort(400)
    seguimiento = Seguimiento(reporte_id=reporte.id, usuario_id=current_user.id, responsable=current_user.nombre, tipo_movimiento="COMENTARIO", 
                              comentario=comentario, estatus=reporte.estatus)
    try:
        db.session.add(seguimiento)
        db.session.commit()
        flash("Comentario registrado correctamente.", "success")
    except Exception:
        db.session.rollback()
        flash("No fue posible guardar el comentario.", "danger")
    return redirect(url_for("detalle_reporte", id=id))


@app.route("/reporte/<int:id>/actualizar", methods=["POST"])
@login_required
def actualizar_reporte(id):
    reporte = Reporte.query.get_or_404(id)
    validar_acceso_reporte(reporte)
    nuevo_estatus = request.form.get("estatus", "").strip().upper()
    nueva_prioridad = request.form.get("prioridad", "").strip().upper()
    estatus_validos = ["RECIBIDO", "EN PROCESO", "CERRADO"]
    prioridades_validas = ["SIN-PRIORIDAD", "BAJA", "MEDIA", "ALTA"]
    if not tiene_permiso(current_user, "expedientes.editar"):
        abort(403)
    if reporte.estatus == "CERRADO":
        flash("Este expediente está cerrado. ""Debes reactivarlo para realizar modificaciones.", "warning")
        return redirect(url_for("detalle_reporte", id=id))
    if nuevo_estatus not in estatus_validos:
        abort(400)
    if nueva_prioridad not in prioridades_validas:
        abort(400)
    estatus_anterior = reporte.estatus
    prioridad_anterior = reporte.prioridad
    cambio_estatus = (nuevo_estatus != estatus_anterior)
    cambio_prioridad = (nueva_prioridad != prioridad_anterior)
    if not cambio_estatus and not cambio_prioridad:
        flash("No se detectaron cambios.", "info")
        return redirect(url_for("detalle_reporte", id=id))
    try:
        if cambio_estatus:
            seguimiento_estatus = Seguimiento(reporte_id=reporte.id, usuario_id=current_user.id, responsable=current_user.nombre,
                tipo_movimiento="CAMBIO_ESTATUS", valor_anterior=estatus_anterior, valor_nuevo=nuevo_estatus, estatus=nuevo_estatus)
            db.session.add(seguimiento_estatus)
            reporte.estatus = nuevo_estatus
        if cambio_prioridad:
            seguimiento_prioridad = Seguimiento(reporte_id=reporte.id, usuario_id=current_user.id, responsable=current_user.nombre,
                tipo_movimiento="CAMBIO_PRIORIDAD", valor_anterior=prioridad_anterior, valor_nuevo=nueva_prioridad, estatus=reporte.estatus)
            db.session.add(seguimiento_prioridad)
            reporte.prioridad = nueva_prioridad
        reporte.fecha_actualizacion = obtener_fecha_mexico()
        db.session.commit()
        flash("Expediente actualizado correctamente.", "success")
    except Exception:
        db.session.rollback()
        app.logger.exception("Error al actualizar el expediente %s", id)
        flash("No fue posible actualizar el expediente.", "danger")
    return redirect(url_for("detalle_reporte", id=id))

@app.route("/reporte<int:id>/reactivar", methods=["POST"])
@login_required
def reactivar_reporte(id):
    reporte = Reporte.query.get_or_404(id)
    validar_acceso_reporte(reporte)
    if not tiene_permiso(current_user, "expedientes.reactivar"):
        abort(403)
    if reporte.estatus != "CERRADO":
        flash("El expediente ya se encuentra activo.", "info")
        return redirect(url_for("detalle_reporte", id=id))
    try:
        estado_anterior = reporte.estatus
        reporte.estatus = "EN PROCESO"
        reporte.fecha_actualizacion = obtener_fecha_mexico()
        movimiento = Seguimiento(reporte_id=reporte.id, usuario_id=current_user.id, responsable=current_user.nombre, tipo_movimiento="REACTIVACION",
                valor_anterior=estado_anterior, valor_nuevo="EN PROCESO", estatus="EN PROCESO", comentario="Expediente reactivado para continuar su atencion.")
        db.session.add(movimiento)
        db.session.commit()
        flash("El expediente se reativó correctamente.", "success")
    except Exception:
        db.session.rollback()
        app.logger.exception("Error al reactivar el expendiente %s", id)
        flash("No fue posible reactivar el expediente", "danger")
    return redirect(url_for("detalle_reporte", id=id))

# ==========================================================================
# ADMINISTRACIÓN DE USUARIOS
# ==========================================================================

@app.route("/admin/usuarios")
@login_required
def admin_usuarios():
    validar_admin()
    buscar = request.args.get("buscar", "").strip()
    rol = request.args.get("rol", "").strip().upper()
    estado = request.args.get("estado", "").strip()
    roles = Rol.query.order_by(Rol.nombre.asc()).all()
    query = Usuario.query
    if buscar:
        query = query.filter(db.or_(Usuario.nombre.ilike(f"%{buscar}%"), Usuario.correo.ilike(f"%{buscar}%")))
    # =====================================
    # FILTRAR POR ROL DINAMICO
    # =====================================
    if rol:
        query = query.join(Usuario.rol).filter(Rol.codigo == rol)
    # =====================================
    # FILTRAR POR ESTADO
    # =====================================
    if estado == "activo":
        query = query.filter(Usuario.activo.is_(True))
    elif estado == "inactivo":
        query = query.filter(Usuario.activo.is_(False))
    # =====================================
    # ORDENAR RESULTADOS
    # =====================================
    usuarios = query.order_by(Usuario.nombre.asc()).all()
    return render_template("admin_usuarios.html", usuarios=usuarios, roles=roles, buscar=buscar, rol=rol, estado=estado)


@app.route("/admin/usuarios/<int:id>/estado", methods=["POST"])
@login_required
def admin_cambiar_estado_usuario(id):
    validar_admin()
    usuario = Usuario.query.get_or_404(id)
    # =====================================
    # PROTEGER CUENTA PROPIA
    # =====================================
    if usuario.id == current_user.id:
        flash("No puedes modificar el estado de tu propia cuenta.", "warning")
        return redirect(url_for("admin_usuarios"))
    # =====================================
    # PROTEGER ULTIMO ADMIN ACTIVO
    # =====================================
    if (usuario.rol and usuario.rol.codigo == "ADMIN" and usuario.activo):
        administradores_activos = (
            Usuario.query.join(Usuario.rol).filter(
                Rol.codigo == "ADMIN",
                Usuario.activo.is_(True)
            ).count())
        if administradores_activos <= 1:
            flash("No puedes desactivar al último administrador activo.", "warning")
            return redirect(url_for("admin_usuarios"))
    # =====================================
    # CAMBIAR ESTADO
    # =====================================
    try:
        usuario.activo = not usuario.activo
        db.session.commit()
        flash("Estado del usuario actualizado correctamente.", "success")
    except Exception:
        db.session.rollback()
        app.logger.exception("Error al modificar el usuario %s", id)
        flash("No fue posible actualizar el usuario.", "danger")
    return redirect(url_for("admin_usuarios"))

@app.route("/admin/usuarios/<int:id>/editar", methods=["GET", "POST"])
@login_required
def admin_editar_usuario(id):
    validar_admin()
    usuario = Usuario.query.get_or_404(id)
    # =====================================
    # CONSULTAR ROLES ACTIVOS
    # =====================================
    roles_permitidos = Rol.query.filter_by(activo=True).order_by(Rol.nombre.asc()).all()
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        correo = request.form.get("correo", "").strip().lower()
        rol_codigo = request.form.get("rol", "").strip().upper()
        # =====================================
        # VALIDAR CAMPOS
        # =====================================
        if not nombre or not correo or not rol_codigo:
            flash("Todos los campos son obligatorios.", "warning")
            return redirect(url_for("admin_editar_usuario", id=id))
        if len(nombre) > 200 or len(correo) > 255:
            flash(
                "El nombre o correo supera la longitud permitida.", "warning")
            return redirect(url_for("admin_editar_usuario", id=id))
        # =====================================
        # VALIDAR DOMINIO CORPORATIVO
        # =====================================
        patron_correo = (r"[A-Za-z0-9._%+\-]+@activeleasing\.com\.mx")
        if not re.fullmatch(patron_correo, correo):
            flash("El correo debe pertenecer al dominio @activeleasing.com.mx.", "warning")
            return redirect(url_for("admin_editar_usuario", id=id))
        # =====================================
        # VALIDAR ROL
        # =====================================
        nuevo_rol = Rol.query.filter_by(codigo=rol_codigo, activo=True).first()
        if nuevo_rol is None:
            flash("El rol seleccionado no existe o está desactivado.", "danger")
            return redirect(url_for("admin_editar_usuario", id=id))
        # =====================================
        # VALIDAR CORREO DUPLICADO
        # =====================================
        correo_existente = Usuario.query.filter(db.func.lower(Usuario.correo) == correo, Usuario.id != usuario.id).first()
        if correo_existente:
            flash("El correo electrónico ya está registrado en otra cuenta.", "warning")
            return redirect(url_for("admin_editar_usuario", id=id))
        # =====================================
        # PROTEGER ROL DEL ADMIN ACTUAL
        # =====================================
        if (usuario.id == current_user.id and nuevo_rol.codigo != "ADMIN"):
            flash("No puedes quitarte tu propio rol de administrador.", "warning")
            return redirect(url_for("admin_editar_usuario", id=id))
        # =====================================
        # PROTEGER ULTIMO ADMIN ACTIVO
        # =====================================
        if (usuario.rol and usuario.rol.codigo == "ADMIN" and usuario.activo and nuevo_rol.codigo != "ADMIN"):
            administradores_activos = (
                Usuario.query.join(Usuario.rol).filter(
                    Rol.codigo == "ADMIN",
                    Usuario.activo.is_(True)
                ).count())
            if administradores_activos <= 1:
                flash("No puedes cambiar el rol del último administrador activo.", "warning")
                return redirect(url_for("admin_editar_usuario", id=id))
        try:
            usuario.nombre = nombre
            usuario.correo = correo
            usuario.rol = nuevo_rol
            db.session.commit()
            flash("Los datos del usuario se actualizaron correctamente.", "success")
            return redirect(url_for("admin_usuarios"))
        except Exception:
            db.session.rollback()
            app.logger.exception("Error al editar el usuario %s", id)
            flash("No fue posible actualizar los datos.", "danger")
    return render_template("admin_editar_usuario.html", usuario=usuario, roles_permitidos=roles_permitidos)



# ==========================================================================
# LOGOUT
# ==========================================================================

@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

# ==========================================================================
# TEMPORAL
# ==========================================================================

with app.app_context():
    db.create_all()

# ==========================================================================
# FIN TEMPORAL
# ==========================================================================


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)