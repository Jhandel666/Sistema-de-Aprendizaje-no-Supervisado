import pandas as pd
import mysql.connector
from sklearn.cluster import KMeans
import pickle

# -----------------------------
# 1️⃣ Conexión a la base de datos
# -----------------------------
try:
    conn = mysql.connector.connect(
        host='localhost',
        user='root',
        password='',
        database='spotify'
    )

    # -----------------------------
    # 2️⃣ Leer datos de canciones
    # -----------------------------
    df = pd.read_sql('SELECT * FROM musica', conn)

finally:
    conn.close()

# Vector de características: f1 a f26
X = df[[f'f{i}' for i in range(1, 27)]].fillna(0)

# -----------------------------
# 3️⃣ Entrenar modelo no supervisado (KMeans)
# -----------------------------
kmeans = KMeans(n_clusters=5, random_state=42, n_init=10)
kmeans.fit(X)

# -----------------------------
# 4️⃣ Guardar modelo entrenado
# -----------------------------
with open('modelo.pkl', 'wb') as f:
    pickle.dump(kmeans, f)

print("Modelo entrenado y guardado como 'modelo.pkl'")
