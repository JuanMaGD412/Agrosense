# AgroSense Analytics

Aplicación independiente para interpretar datos ambientales del generador AgroSense. Presenta el mapa del terreno, organiza señales por sensor y zona, y ofrece análisis temporales, espaciales y de resumen.

## Ejecutar

No requiere paquetes Python para los seis módulos base. Inicia las dos aplicaciones en terminales separadas:

```powershell
cd "..\agrosense_app"
python main.py
```

```powershell
cd "..\agrosense_analytics"
python main.py
```

El generador queda en `http://127.0.0.1:8000`; Analytics, en `http://127.0.0.1:8100`. En modo en vivo, inicia la simulación desde AgroSense y pulsa **Conectar** en Analytics. Analytics solo recibe y analiza; desconectarlo no detiene el generador. También puedes conectar Analytics primero y encender la simulación después. Al terminar o detener la simulación, Analytics cierra la recepción y analiza las lecturas guardadas. Con 2 días e intervalo de 30 minutos, el generador emite 97 instantes (incluyendo el inicial) con 1,5 segundos entre instantes.

## Funciones de análisis

- **Desviación en sensores próximos:** grafo espacial k-NN, comparación local y agrupación de sensores conectados; PageRank calcula centralidad en la red. Se evalúa la última marca de tiempo.
- **Lecturas fuera del historial:** estimación online de media y varianza por sensor con Welford; cada nueva lectura se contrasta con su estado previo.
- **Periodos de estrés ambiental:** recurrencia de máximo subarreglo (Kadane) para localizar tramos contiguos con mayor puntaje por zona.
- **Resumen por zona:** combinación de sumas y conteos por bloques, con procesos paralelos cuando el volumen lo justifica.
- **Estimación representativa:** reservoir sampling (Algorithm R) con semilla reproducible y cotas conservadoras de Hoeffding para las medias.
- **Búsqueda de lecturas parecidas:** LSH con hiperplanos aleatorios; el recall se audita frente a búsqueda exacta en una muestra.
- **Resumen distribuido:** implementación RDD de Spark con `map` y `reduceByKey`. Es opcional porque requiere instalar PySpark y contar con un runtime Java compatible. Sin Spark instalado, las demás funciones siguen disponibles.

Para habilitar Spark, desde esta carpeta instala `pyspark` en el mismo entorno Python que ejecuta la app:

```powershell
python -m pip install pyspark
```

## Arquitectura

- `main.py`: punto de entrada.
- `agrosense_analysis/algorithms/`: una implementación independiente por función y utilidades comunes de lectura.
- `agrosense_analysis/connectors/simulator_client.py`: cliente HTTP/SSE del generador.
- `agrosense_analysis/service.py`: gestión del flujo, búfer y ejecución de análisis.
- `agrosense_analysis/server.py`: servidor HTTP local y API.
- `static/`: interfaz HTML, CSS y JavaScript.

API local: `POST /api/analyze/json`, `POST /api/live/connect`, `GET /api/live/stream`, `POST /api/analyze/live`, `POST /api/live/disconnect`.

## Límites e interpretación

- Los métodos son implementaciones educativas, no diagnósticos agronómicos. Rangos, umbrales de desviación y puntajes DP deben justificarse y calibrarse con datos locales.
- El búfer vivo guarda hasta las 30.000 lecturas más recientes para el análisis comparativo; el estado Welford se actualiza acumulativamente mientras la sesión está activa.
- LSH indexa como máximo 15.000 lecturas por ejecución para mantener la interfaz interactiva e indica cuándo usa un subconjunto.
- El archivo puede incluir hasta 200.000 lecturas válidas por análisis.
- La app informa las lecturas de anomalía inyectadas en el simulador como referencia para validación; los algoritmos calculan sus propios resultados sin usar esa etiqueta como regla de detección.
