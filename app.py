from flask import Flask, jsonify, render_template, request, redirect, url_for
import mysql.connector
import pandas as pd
import pickle
import os

app = Flask(__name__)

# -----------------------------
# 📂 Configuración de carpetas
# -----------------------------
MUSIC_FOLDER = os.path.join(app.root_path, 'static', 'canciones')
IMG_FOLDER = os.path.join(app.root_path, 'static', 'img')
DEFAULT_IMG = '/static/img/default.png'

os.makedirs(MUSIC_FOLDER, exist_ok=True)
os.makedirs(IMG_FOLDER, exist_ok=True)

# -----------------------------
# 📌 Cargar modelo de clustering
# -----------------------------
with open('modelo.pkl', 'rb') as f:
    model = pickle.load(f)   # Ejemplo: KMeans

# -----------------------------
# 📌 Funciones auxiliares
# -----------------------------
def get_user_songs(user_id):
    """Obtiene canciones del historial de un usuario (features)."""
    conn = mysql.connector.connect(host='localhost', user='root', password='', database='spotify')
    query = f"""
    SELECT m.id_musica, m.cancion, {','.join([f'm.f{i}' for i in range(1,27)])}
    FROM musica m
    JOIN historial_musica h ON m.id_musica = h.id_musica
    WHERE h.id_usuario = %s
    """
    df = pd.read_sql(query, conn, params=[user_id])
    conn.close()
    return df

def build_song_paths(cancion, genero):
    archivo = f"/static/canciones/{genero}/{cancion}.mp3"
    portada = f"/static/img/{genero}/{cancion}.png"
    if not os.path.exists(os.path.join(IMG_FOLDER, genero, f"{cancion}.png")):
        portada = DEFAULT_IMG
    return archivo, portada

# -----------------------------
# Rutas principales
# -----------------------------
@app.route('/', methods=['GET'])
def login_form():
    return render_template('index.html')

@app.route('/login', methods=['POST'])
def login():
    nombre = request.form['nombre']
    clave = request.form['clave']

    conn = mysql.connector.connect(host='localhost', user='root', password='', database='spotify')
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM usuarios WHERE nombre=%s AND clave=%s", (nombre, clave))
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    if user:
        if user['rol'] == 'admin':
            return "Bienvenido Admin"
        elif user['rol'] == 'usuario':
            return redirect(f'/usuario/{user["id_usuario"]}')
    else:
        return "Usuario o clave incorrecta"

@app.route('/usuario/<int:user_id>')
def ventana_usuario(user_id):
    return render_template('ventana_usuario.html', user_id=user_id)

# -----------------------------
# 🎵 Recomendaciones
# -----------------------------
@app.route("/recomendaciones/<int:user_id>")
def recomendaciones(user_id):
    conn = mysql.connector.connect(
        host='localhost',
        user='root',
        password='',
        database='spotify'
    )
    cursor = conn.cursor(dictionary=True)

    # 1) Historial del usuario
    cursor.execute("""
        SELECT m.id_musica, m.cancion, COUNT(*) AS veces
        FROM historial_musica h
        JOIN musica m ON m.id_musica = h.id_musica
        WHERE h.id_usuario = %s
        GROUP BY m.id_musica, m.cancion
        ORDER BY veces DESC
    """, (user_id,))
    rows = cursor.fetchall()

    if not rows:
        cursor.close()
        conn.close()
        return jsonify({
            "usuario": user_id,
            "mensaje": "⚠️ No hay historial para este usuario.",
            "top_canciones": [],
            "recomendaciones": []
        })

    import pandas as pd
    from sklearn.cluster import KMeans

    df = pd.DataFrame(rows)

    # 2) Top canciones (máx 5)
    top_canciones = []
    for row in rows[:5]:
        archivo, portada = buscar_archivos(row["cancion"])
        top_canciones.append({
            "id_musica": row["id_musica"],
            "titulo": row["cancion"],
            "archivo": archivo,
            "portada": portada
        })

    # 3) Clustering para recomendaciones
    X = df[["veces"]].values
    k = min(3, len(df))
    recomendaciones = []

    if k >= 2:
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        df["cluster"] = kmeans.fit_predict(X)

        cluster_mean = df.groupby("cluster")["veces"].mean()
        best_cluster = cluster_mean.idxmax()

        rec_rows = df[df["cluster"] == best_cluster].head(5).to_dict(orient="records")
        for row in rec_rows:
            archivo, portada = buscar_archivos(row["cancion"])
            recomendaciones.append({
                "id_musica": row["id_musica"],
                "titulo": row["cancion"],
                "archivo": archivo,
                "portada": portada
            })

    cursor.close()
    conn.close()

    return jsonify({
        "usuario": user_id,
        "top_canciones": top_canciones,
        "recomendaciones": recomendaciones
    })

# -----------------------------
# 🔍 Función auxiliar para buscar audio y portada en carpetas
# -----------------------------
def buscar_archivos(nombre_cancion):
    # Buscar el mp3 en todas las carpetas
    archivo = None
    portada = DEFAULT_IMG

    for root, dirs, files in os.walk(MUSIC_FOLDER):
        for file in files:
            if file.lower() == f"{nombre_cancion.lower()}.mp3":
                genero = os.path.basename(root)
                archivo = f"/static/canciones/{genero}/{file}"

                # Buscar portada en carpeta img/{genero}
                portada_path = os.path.join(IMG_FOLDER, genero, f"{nombre_cancion}.png")
                if os.path.exists(portada_path):
                    portada = f"/static/img/{genero}/{nombre_cancion}.png"
                return archivo, portada

    return archivo, portada


# -----------------------------
# Obtener géneros
# -----------------------------
@app.route('/generos')
def obtener_generos():
    generos = []
    if os.path.exists(MUSIC_FOLDER):
        generos = [d for d in os.listdir(MUSIC_FOLDER) if os.path.isdir(os.path.join(MUSIC_FOLDER, d))]
    return jsonify(generos)

# -----------------------------
# Canciones por género
# -----------------------------
@app.route('/canciones_por_genero')
def canciones_por_genero():
    genero = request.args.get('genero', '').strip()
    if not genero:
        return jsonify([])

    genero_path = os.path.join(MUSIC_FOLDER, genero)
    if not os.path.exists(genero_path):
        return jsonify([])

    canciones = []
    for f in os.listdir(genero_path):
        if os.path.isfile(os.path.join(genero_path, f)):
            nombre = os.path.splitext(f)[0]
            portada_path = f"/static/img/{genero}/{nombre}.png"
            if not os.path.exists(os.path.join(IMG_FOLDER, genero, f"{nombre}.png")):
                portada_path = DEFAULT_IMG
            canciones.append({
                "titulo": nombre,
                "genero": genero,
                "archivo": f"/static/canciones/{genero}/{f}",
                "portada": portada_path
            })

    return jsonify(canciones[:50])

# -----------------------------
# Reproducir canción + registrar historial
# -----------------------------
@app.route('/reproducir', methods=['POST'])
def reproducir():
    data = request.get_json() or {}
    id_usuario = data.get('id_usuario')
    nombre_cancion = (data.get('nombre_cancion') or '').strip()
    archivo = data.get('archivo')

    if not id_usuario:
        return jsonify({"ok": False, "msg": "Datos insuficientes: id_usuario faltante"})

    found_path = None
    found_genero = None
    found_title = None

    if archivo:
        real_path = os.path.join(app.root_path, archivo.lstrip('/'))
        if os.path.exists(real_path):
            found_path = os.path.relpath(real_path, os.path.join(app.root_path, 'static', 'canciones')).replace("\\", "/")
            found_genero = os.path.basename(os.path.dirname(real_path))
            found_title = os.path.splitext(os.path.basename(real_path))[0]
    else:
        if not nombre_cancion:
            return jsonify({"ok": False, "msg": "nombre_cancion o archivo requerido"})
        for root, dirs, files in os.walk(MUSIC_FOLDER):
            for file in files:
                if os.path.splitext(file)[0].lower() == nombre_cancion.lower():
                    rel_path = os.path.relpath(os.path.join(root, file), MUSIC_FOLDER).replace("\\", "/")
                    found_path = rel_path
                    found_genero = os.path.basename(root)
                    found_title = nombre_cancion
                    break
            if found_path:
                break

    if not found_path:
        return jsonify({"ok": False, "msg": "Canción no encontrada"})

    try:
        conn = mysql.connector.connect(host='localhost', user='root', password='', database='spotify')
        cursor = conn.cursor()

        cursor.execute("SELECT id_musica FROM musica WHERE LOWER(TRIM(cancion)) = LOWER(TRIM(%s)) LIMIT 1", (found_title,))
        row = cursor.fetchone()

        if row:
            id_musica = row[0]
        else:
            cursor.execute("INSERT INTO musica (cancion) VALUES (%s)", (found_title,))
            conn.commit()
            id_musica = cursor.lastrowid

        cursor.execute("INSERT INTO historial_musica (id_usuario, id_musica) VALUES (%s, %s)", (id_usuario, id_musica))
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print("Error DB:", e)
        pass

    portada_path = f"/static/img/{found_genero}/{found_title}.png"
    if not os.path.exists(os.path.join(IMG_FOLDER, found_genero, f"{found_title}.png")):
        portada_path = DEFAULT_IMG

    return jsonify({
        "ok": True,
        "url": f'/static/canciones/{found_path}',
        "portada": portada_path
    })

# -----------------------------
# Agregar música
# -----------------------------
@app.route("/agregar_musica", methods=["POST"])
def agregar_musica():
    try:
        titulo = request.form["titulo"].strip()
        genero = request.form["genero"].strip()
        archivo_mp3 = request.files["archivo_mp3"]
        portada = request.files["portada"]

        path_canciones = os.path.join(MUSIC_FOLDER, genero)
        path_imgs = os.path.join(IMG_FOLDER, genero)
        os.makedirs(path_canciones, exist_ok=True)
        os.makedirs(path_imgs, exist_ok=True)

        safe_title = titulo
        path_mp3 = os.path.join(path_canciones, f"{safe_title}.mp3")
        path_img = os.path.join(path_imgs, f"{safe_title}.png")
        archivo_mp3.save(path_mp3)
        portada.save(path_img)

        try:
            from subir_musica_csv import extraer_caracteristicas
            features = extraer_caracteristicas(path_mp3)
        except Exception:
            features = [0.0] * 26

        if not isinstance(features, (list, tuple)) or len(features) != 26:
            features = [float(x) for x in (features if isinstance(features, (list, tuple)) else [0.0]*26)]
        else:
            features = [float(x) for x in features]

        conn = mysql.connector.connect(host="localhost", user="root", password="", database="spotify")
        cursor = conn.cursor()
        sql = """
            INSERT INTO musica (cancion, f1, f2, f3, f4, f5, f6, f7, f8, f9, f10,
                                f11, f12, f13, f14, f15, f16, f17, f18, f19, f20, f21,
                                f22, f23, f24, f25, f26)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s)
        """
        valores = [titulo] + features
        cursor.execute(sql, valores)
        conn.commit()
        cursor.close()
        conn.close()

        return jsonify({"ok": True, "msg": f"✅ La canción '{titulo}' se agregó correctamente."})

    except Exception as e:
        return jsonify({"ok": False, "msg": f"❌ No se pudo agregar la canción. Detalle: {str(e)}"})

# -----------------------------
# Run
# -----------------------------
if __name__ == '__main__':
    app.run(debug=True)
