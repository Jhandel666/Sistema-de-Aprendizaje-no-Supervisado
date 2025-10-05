from flask import Flask, request, redirect, render_template
import mysql.connector

app = Flask(__name__)

# -----------------------------
# Página de login
# -----------------------------
@app.route('/', methods=['GET'])
def login_form():
    return render_template('index.html')

@app.route('/login', methods=['POST'])
def login():
    nombre = request.form['nombre']
    clave = request.form['clave']

    # Conectar a la base de datos
    conn = mysql.connector.connect(
        host='localhost',
        user='root',
        password='',
        database='spotify'
    )
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM usuarios WHERE nombre=%s AND clave=%s", (nombre, clave))
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    if user:
        if user['rol'] == 'admin':
            return "Bienvenido Admin"  # Puedes hacer otra página para admin si quieres
        elif user['rol'] == 'usuario':
            return redirect('/usuario')  # Redirige a ventana_usuario.html
    else:
        return "Usuario o clave incorrecta"

# -----------------------------
# Ventana del usuario
# -----------------------------
@app.route('/usuario')
def ventana_usuario():
    return render_template('ventana_usuario.html')  # Archivo HTML con la interfaz del usuario

# -----------------------------
if __name__ == '__main__':
    app.run(debug=True)
