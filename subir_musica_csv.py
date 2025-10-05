# subir_musica_csv.py

import librosa
import numpy as np

def extraer_caracteristicas(ruta_mp3):
    """
    Extrae 26 características numéricas de un archivo mp3.
    Ejemplo con librosa: puedes extraer MFCCs, chroma, tonnetz, etc.
    
    Parámetros:
    - ruta_mp3: str, ruta local al archivo mp3
    
    Retorna:
    - list de 26 floats (f1..f26)
    """
    try:
        y, sr = librosa.load(ruta_mp3, sr=None)  # carga el audio sin resamplear

        # Extraer 13 MFCCs promedio a lo largo del tiempo
        mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
        mfccs_mean = np.mean(mfccs, axis=1)

        # Extraer 12 chroma features promedio
        chroma = librosa.feature.chroma_stft(y=y, sr=sr)
        chroma_mean = np.mean(chroma, axis=1)

        # Extraer tonnetz features (6 dimensiones)
        tonnetz = librosa.feature.tonnetz(y=librosa.effects.harmonic(y), sr=sr)
        tonnetz_mean = np.mean(tonnetz, axis=1)

        # Ahora tenemos 13 + 12 + 6 = 31 > 26, recortamos o combinamos
        features = np.concatenate([mfccs_mean, chroma_mean, tonnetz_mean])
        features = features[:26]  # solo primeros 26

        return features.tolist()
    except Exception as e:
        print(f"Error extrayendo características: {e}")
        # Devolver lista de ceros para evitar que rompa
        return [0.0] * 26
