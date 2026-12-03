from flask import Flask, render_template, redirect, request, url_for, session, flash
from flask_mysqldb import MySQL
import MySQLdb
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

app.config["TEMPLATES_AUTO_RELOAD"] = True
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'flasktiid'

app.secret_key = 'mysecretkey'

# Conexión a la base de datos de usuarios
mysql = MySQL(app)


# Conexión independiente a la base de datos de papelería
def conectar_papeleria():
    return MySQLdb.connect(
        host='localhost',
        user='root',
        passwd='',
        db='crud_papeleria'
    )


# --------------------------------
# INICIO
# --------------------------------

@app.route("/")
def home():
    return render_template("login.html")


# --------------------------------
# REGISTRO
# --------------------------------

@app.route("/registro", methods=["GET", "POST"])
def registro():

    if request.method == "POST":

        nombres = request.form["nombre"]
        apellido_p = request.form["apellido_p"]
        apellido_m = request.form["apellido_m"]
        correo = request.form["correo"]

        password = request.form.get("password") or request.form.get("password_hash")

        id_rol = request.form.get("id_rol", "2")

        password_hash = generate_password_hash(password)

        cursor = mysql.connection.cursor()

        cursor.execute(
            "SELECT id FROM usuarios WHERE correo = %s",
            (correo,)
        )

        if cursor.fetchone():
            cursor.close()
            flash("El correo ya está registrado")
            return render_template(
                "registro.html",
                error="El correo ya está registrado"
            )

        cursor.execute("""
            INSERT INTO usuarios
            (nombre, apellido_p, apellido_m, correo, password_hash, id_rol)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            nombres,
            apellido_p,
            apellido_m,
            correo,
            password_hash,
            id_rol
        ))

        mysql.connection.commit()
        cursor.close()

        flash("Usuario registrado correctamente")

        if session.get("rol") == "Administrador":
            return redirect(url_for("admin"))

        return redirect(url_for("home"))

    return render_template("registro.html")


# --------------------------------
# LOGIN
# --------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        correo = request.form["correo"]
        password = request.form["password"]

        cursor = mysql.connection.cursor()

        sql = """
            SELECT usuarios.id, usuarios.nombre, usuarios.apellido_p,
            usuarios.apellido_m, usuarios.correo, usuarios.password_hash,
            roles.nombre
            FROM usuarios
            INNER JOIN roles ON usuarios.id_rol = roles.id
            WHERE usuarios.correo = %s
        """

        cursor.execute(sql, (correo,))
        usuario = cursor.fetchone()

        cursor.close()

        if usuario and check_password_hash(usuario[5], password):

            session["id_usuario"] = usuario[0]
            session["nombre"] = usuario[1]
            session["rol"] = usuario[6]

            if session["rol"] == "Administrador":
                return redirect(url_for("admin"))

            return redirect(url_for("usuario"))

        flash("Correo o contraseña incorrectos")

        return render_template(
            "login.html",
            error="Correo o contraseña incorrectos"
        )

    return render_template("login.html")


# --------------------------------
# PANEL ADMINISTRADOR
# --------------------------------

@app.route("/admin")
def admin():

    if "id_usuario" not in session:
        return redirect(url_for("login"))

    if session.get("rol") != "Administrador":
        return "Acceso Denegado", 403

    con = mysql.connection.cursor()

    con.execute("""
        SELECT usuarios.id, usuarios.nombre, usuarios.apellido_p,
        usuarios.apellido_m, usuarios.correo, roles.nombre
        FROM usuarios
        INNER JOIN roles ON usuarios.id_rol = roles.id
    """)

    conUsuarios = con.fetchall()

    con.close()

    return render_template(
        "administrador.html",
        nombre=session["nombre"],
        listUsers=conUsuarios
    )


# --------------------------------
# ELIMINAR USUARIO
# --------------------------------

@app.route("/admin/eliminar/<int:id_usuario>", methods=["POST"])
def eliminar_usuario(id_usuario):

    if "id_usuario" not in session:
        return redirect(url_for("login"))

    if session.get("rol") != "Administrador":
        return "Acceso Denegado", 403

    if session.get("id_usuario") == id_usuario:

        flash("No puedes eliminar tu propio usuario mientras tienes sesión activa")
        return redirect(url_for("admin"))

    cursor = mysql.connection.cursor()

    try:

        cursor.execute(
            "SELECT id FROM usuarios WHERE id = %s",
            (id_usuario,)
        )

        if not cursor.fetchone():

            flash("El usuario no existe en la base de datos")
            return redirect(url_for("admin"))

        cursor.execute(
            "DELETE FROM usuarios WHERE id = %s",
            (id_usuario,)
        )

        mysql.connection.commit()

        flash("Usuario eliminado correctamente de la base de datos")

    except Exception as e:

        mysql.connection.rollback()
        flash(f"Error al eliminar en la base de datos: {e}")

    finally:
        cursor.close()

    return redirect(url_for("admin"))


# --------------------------------
# PANEL USUARIO
# --------------------------------

@app.route("/usuario")
def usuario():

    if "id_usuario" not in session:
        return redirect(url_for("login"))

    if session.get("rol") != "Usuario":
        return "Acceso Denegado", 403

    conexion = conectar_papeleria()
    cursor = conexion.cursor()

    cursor.execute("SELECT * FROM tb_papeleria")

    listPapeleria = cursor.fetchall()

    cursor.close()
    conexion.close()

    return render_template(
        "usuario.html",
        nombre=session["nombre"],
        listPapeleria=listPapeleria
    )


# --------------------------------
# GUARDAR PRODUCTO
# --------------------------------

@app.route("/guardar_papeleria", methods=["POST"])
def guardar_papeleria():

    if "id_usuario" not in session:
        return redirect(url_for("login"))

    if session.get("rol") != "Usuario":
        return "Acceso Denegado", 403

    nombre = request.form["txtNombre"]
    descripcion = request.form["txtDescripcion"]
    costo = request.form["txtCosto"]
    stock = request.form["txtStock"]

    conexion = conectar_papeleria()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            INSERT INTO tb_papeleria
            (nombre, descripcion, costo, stock)
            VALUES (%s, %s, %s, %s)
        """, (nombre, descripcion, costo, stock))

        conexion.commit()

        flash("Producto agregado correctamente")

    except Exception as e:

        conexion.rollback()
        flash(f"Error al guardar el producto: {e}")

    finally:

        cursor.close()
        conexion.close()

    return redirect(url_for("usuario"))


# --------------------------------
# CARGAR PRODUCTO PARA EDITAR
# --------------------------------

@app.route("/editar_papeleria/<int:id>")
def editar_papeleria(id):

    if "id_usuario" not in session:
        return redirect(url_for("login"))

    if session.get("rol") != "Usuario":
        return "Acceso Denegado", 403

    conexion = conectar_papeleria()
    cursor = conexion.cursor()

    cursor.execute(
        "SELECT * FROM tb_papeleria WHERE id = %s",
        (id,)
    )

    Papeleria = cursor.fetchone()

    cursor.close()
    conexion.close()

    if not Papeleria:
        flash("El producto no existe")
        return redirect(url_for("usuario"))

    conexion = conectar_papeleria()
    cursor = conexion.cursor()

    cursor.execute("SELECT * FROM tb_papeleria")
    listPapeleria = cursor.fetchall()

    cursor.close()
    conexion.close()

    return render_template(
        "usuario.html",
        nombre=session["nombre"],
        Papeleria=Papeleria,
        listPapeleria=listPapeleria
    )


# --------------------------------
# ACTUALIZAR PRODUCTO
# --------------------------------

@app.route("/actualizar_papeleria/<int:id>", methods=["POST"])
def actualizar_papeleria(id):

    if "id_usuario" not in session:
        return redirect(url_for("login"))

    if session.get("rol") != "Usuario":
        return "Acceso Denegado", 403

    nombre = request.form["txtNombre"]
    descripcion = request.form["txtDescripcion"]
    costo = request.form["txtCosto"]
    stock = request.form["txtStock"]

    conexion = conectar_papeleria()
    cursor = conexion.cursor()

    try:

        cursor.execute("""
            UPDATE tb_papeleria
            SET nombre = %s,
                descripcion = %s,
                costo = %s,
                stock = %s
            WHERE id = %s
        """, (nombre, descripcion, costo, stock, id))

        conexion.commit()

        flash("Producto actualizado correctamente")

    except Exception as e:

        conexion.rollback()
        flash(f"Error al actualizar el producto: {e}")

    finally:

        cursor.close()
        conexion.close()

    return redirect(url_for("usuario"))


# --------------------------------
# ELIMINAR PRODUCTO
# --------------------------------

@app.route("/eliminar_papeleria/<int:id>", methods=["POST"])
def eliminar_papeleria(id):

    if "id_usuario" not in session:
        return redirect(url_for("login"))

    if session.get("rol") != "Usuario":
        return "Acceso Denegado", 403

    conexion = conectar_papeleria()
    cursor = conexion.cursor()

    try:

        cursor.execute(
            "DELETE FROM tb_papeleria WHERE id = %s",
            (id,)
        )

        conexion.commit()

        flash("Producto eliminado correctamente")

    except Exception as e:

        conexion.rollback()
        flash(f"Error al eliminar el producto: {e}")

    finally:

        cursor.close()
        conexion.close()

    return redirect(url_for("usuario"))


# --------------------------------
# CERRAR SESIÓN
# --------------------------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# --------------------------------
# EJECUTAR APLICACIÓN
# --------------------------------

if __name__ == "__main__":
    app.run(port=5000, debug=True)