# AgroSense

Prototipo local para simular y visualizar cuatro variables ambientales de un cafetal: temperatura del aire, humedad relativa, humedad del suelo y precipitación. Incluye un plano interactivo rectangular o poligonal donde se puede distribuir sensores automáticamente o colocarlos manualmente; las coordenadas y zonas se guardan en cada lectura.

## Ejecutar

Requiere Python 3.10 o superior y no instala dependencias externas.

```powershell
cd agrosense_app
python main.py
```

Abre `http://127.0.0.1:8000` en el navegador. En el plano, ajusta ancho y largo; puedes conservar el rectángulo, dibujar un polígono con clics o usar la forma automática. Después distribuye sensores automáticamente o pulsa **Colocar sensores** y haz clic sobre el terreno. **Deshacer punto** retira el último vértice o sensor. Usa **Generar JSON** para descargar una simulación completa o **Iniciar tiempo real** para ver lecturas sintéticas llegando progresivamente. La sesión en vivo avanza un intervalo por cada 1,5 segundos y se detiene al completar la duración configurada; por ejemplo, dos días con intervalo de 30 minutos requieren 97 instantes. El modo en vivo es una simulación acelerada/configurable, no está conectado a sensores físicos.

## Estructura

- `main.py`: punto de entrada.
- `agrosense/config.py`: configuración y validación de escenarios.
- `agrosense/models.py`: modelos de configuración y lectura.
- `agrosense/simulator.py`: generador sintético con ciclos diarios, persistencia de lluvia, variación espacial y escenarios.
- `agrosense/service.py`: coordina sesiones en vivo y exportaciones.
- `agrosense/server.py`: servidor HTTP/SSE y endpoint para futura integración.
- `static/`: interfaz HTML, CSS, JavaScript y logo animado hecho con CSS.

## Integración futura

`POST /api/ingest` recibe JSON con `sensor_id`, `timestamp`, `air_temperature_c`, `relative_humidity_pct`, `soil_moisture_pct` y `precipitation_mm`. El endpoint valida las lecturas y las publica en el mismo flujo SSE usado por la interfaz. Es una interfaz local de prototipo; antes de exponerla en una red se debe añadir autenticación y transporte seguro.

Los rangos y ecuaciones del simulador son supuestos configurables para datos sintéticos educativos; no son recomendaciones agronómicas ni garantizan calidad de taza. Ajustarlos con mediciones y asesoría agronómica local antes de tomar decisiones reales.
