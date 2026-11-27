"""
AgroSense - Generador visual de datos sintéticos para un cultivo de café
Versión inicial: terreno rectangular o poligonal, zonas, sensores, simulación temporal y exportación CSV.

Requisitos:
    pip install matplotlib numpy

Tkinter normalmente viene incluido con Python en Windows.
Ejecutar:
    python agrosense.py
"""

import csv
import math
import random
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from datetime import datetime, timedelta

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.path import Path as MplPath
from matplotlib.patches import Polygon as MplPolygon, Rectangle


class AgroSenseApp:
    def __init__(self, root):
        self.root = root
        self.root.title("AgroSense | Generador de datos para cafetales")
        self.root.geometry("1250x800")
        self.root.minsize(1050, 680)

        self.polygon_points = []
        self.drawing_polygon = False
        self.terrain_polygon = None
        self.sensor_positions = []
        self.last_rows = []
        self.rng = np.random.default_rng()

        self._build_ui()
        self._draw_terrain()

    def _build_ui(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        main = ttk.Frame(self.root, padding=10)
        main.pack(fill="both", expand=True)

        controls = ttk.Frame(main, width=310)
        controls.pack(side="left", fill="y", padx=(0, 10))
        controls.pack_propagate(False)

        ttk.Label(controls, text="AgroSense", font=("Segoe UI", 19, "bold")).pack(anchor="w")
        ttk.Label(
            controls,
            text="Generador de escenarios ambientales para café",
            wraplength=290
        ).pack(anchor="w", pady=(0, 12))

        terrain_box = ttk.LabelFrame(controls, text="1. Terreno", padding=8)
        terrain_box.pack(fill="x", pady=4)

        self.shape_var = tk.StringVar(value="rectangular")
        ttk.Label(terrain_box, text="Forma").grid(row=0, column=0, sticky="w")
        shape_combo = ttk.Combobox(
            terrain_box, textvariable=self.shape_var, state="readonly",
            values=["rectangular", "poligonal"]
        )
        shape_combo.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        shape_combo.bind("<<ComboboxSelected>>", lambda _e: self._shape_changed())

        self.width_var = tk.StringVar(value="100")
        self.length_var = tk.StringVar(value="80")
        self.zone_var = tk.StringVar(value="4")
        self.sensor_var = tk.StringVar(value="24")

        self._field(terrain_box, "Ancho (m)", self.width_var, 1)
        self._field(terrain_box, "Largo (m)", self.length_var, 2)
        self._field(terrain_box, "Zonas", self.zone_var, 3)
        self._field(terrain_box, "Sensores", self.sensor_var, 4)
        terrain_box.columnconfigure(1, weight=1)

        btnrow = ttk.Frame(terrain_box)
        btnrow.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Button(btnrow, text="Aplicar terreno", command=self._apply_terrain).pack(
            side="left", fill="x", expand=True
        )
        ttk.Button(btnrow, text="Dibujar polígono", command=self._start_polygon).pack(
            side="left", fill="x", expand=True, padx=(5, 0)
        )

        sim_box = ttk.LabelFrame(controls, text="2. Simulación", padding=8)
        sim_box.pack(fill="x", pady=4)
        self.days_var = tk.StringVar(value="7")
        self.interval_var = tk.StringVar(value="60")
        self.seed_var = tk.StringVar(value="42")
        self.anomaly_var = tk.StringVar(value="ninguna")
        self.start_var = tk.StringVar(value="2026-01-15")

        self._field(sim_box, "Duración (días)", self.days_var, 0)
        self._field(sim_box, "Intervalo (min)", self.interval_var, 1)
        self._field(sim_box, "Semilla aleatoria", self.seed_var, 2)
        self._field(sim_box, "Fecha inicial", self.start_var, 3)

        ttk.Label(sim_box, text="Escenario opcional").grid(row=4, column=0, sticky="w", pady=(5, 0))
        anomaly_combo = ttk.Combobox(
            sim_box, textvariable=self.anomaly_var, state="readonly",
            values=["ninguna", "sequía localizada", "exceso de humedad", "sensor defectuoso", "ola de calor"]
        )
        anomaly_combo.grid(row=4, column=1, sticky="ew", padx=(8, 0), pady=(5, 0))
        sim_box.columnconfigure(1, weight=1)

        ttk.Button(
            controls, text="Generar datos sintéticos", command=self._generate_data
        ).pack(fill="x", pady=(9, 4), ipady=5)
        ttk.Button(
            controls, text="Exportar CSV...", command=self._export_csv
        ).pack(fill="x", pady=4, ipady=3)

        self.status_var = tk.StringVar(value="Define el terreno y genera una simulación.")
        ttk.Label(
            controls, textvariable=self.status_var, wraplength=290,
            foreground="#245b46"
        ).pack(anchor="w", pady=(8, 2))

        notes = (
            "Criterios del modelo\n"
            "• El clima cambia suavemente en el tiempo.\n"
            "• Los sensores cercanos comparten parte de la señal ambiental.\n"
            "• El pH cambia lentamente, no como una variable minuto a minuto.\n"
            "• Las anomalías se activan solo si las seleccionas.\n"
            "• La semilla permite reproducir la misma simulación."
        )
        ttk.Label(controls, text=notes, wraplength=290, justify="left").pack(
            anchor="w", pady=(10, 0)
        )

        visual = ttk.Frame(main)
        visual.pack(side="left", fill="both", expand=True)

        self.figure = Figure(figsize=(8.5, 6.5), dpi=100, constrained_layout=True)
        self.ax = self.figure.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.figure, master=visual)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.mpl_connect("button_press_event", self._on_plot_click)

    def _field(self, parent, label, variable, row):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2)
        ttk.Entry(parent, textvariable=variable, width=11).grid(
            row=row, column=1, sticky="ew", padx=(8, 0), pady=2
        )

    def _shape_changed(self):
        if self.shape_var.get() == "poligonal":
            self.status_var.set("Para un terreno poligonal, pulsa «Dibujar polígono» y marca sus vértices.")
        else:
            self.status_var.set("Introduce ancho y largo y pulsa «Aplicar terreno».")

    def _get_dimensions(self):
        width = float(self.width_var.get())
        length = float(self.length_var.get())
        zones = int(self.zone_var.get())
        sensors = int(self.sensor_var.get())
        if width <= 0 or length <= 0:
            raise ValueError("El ancho y el largo deben ser mayores que cero.")
        if not 1 <= zones <= 30:
            raise ValueError("Usa entre 1 y 30 zonas.")
        if not 1 <= sensors <= 500:
            raise ValueError("Usa entre 1 y 500 sensores.")
        return width, length, zones, sensors

    def _apply_terrain(self):
        try:
            width, length, zones, sensors = self._get_dimensions()
        except Exception as exc:
            messagebox.showerror("Revisa los parámetros", str(exc))
            return

        if self.shape_var.get() == "rectangular":
            self.terrain_polygon = np.array([[0, 0], [width, 0], [width, length], [0, length]])
            self.polygon_points = self.terrain_polygon.tolist()
            self._place_sensors_and_draw(zones, sensors)
        elif self.terrain_polygon is None or len(self.terrain_polygon) < 3:
            messagebox.showinfo(
                "Dibuja el terreno",
                "Pulsa «Dibujar polígono», haz clic en al menos 3 vértices dentro del gráfico y luego pulsa «Terminar polígono»."
            )
            self._start_polygon()

    def _start_polygon(self):
        self.shape_var.set("poligonal")
        self.drawing_polygon = True
        self.polygon_points = []
        self.terrain_polygon = None
        self.ax.clear()
        try:
            width, length, _, _ = self._get_dimensions()
        except Exception:
            width, length = 100, 80
        self.ax.set_xlim(0, width)
        self.ax.set_ylim(0, length)
        self.ax.set_aspect("equal", adjustable="box")
        self.ax.set_title("Haz clic para marcar los vértices del terreno")
        self.ax.set_xlabel("X (metros)")
        self.ax.set_ylabel("Y (metros)")
        self.ax.grid(True, alpha=0.25)
        self.canvas.draw()
        self.status_var.set("Marca al menos 3 vértices en el gráfico; después confirma el polígono.")
        # A temporary button makes the drawing workflow explicit.
        if hasattr(self, "finish_button"):
            self.finish_button.destroy()
        self.finish_button = ttk.Button(
            self.root, text="Terminar polígono", command=self._finish_polygon
        )
        self.finish_button.place(relx=0.88, rely=0.02, anchor="ne")

    def _on_plot_click(self, event):
        if not self.drawing_polygon or event.inaxes != self.ax or event.xdata is None:
            return
        self.polygon_points.append([float(event.xdata), float(event.ydata)])
        xs = [p[0] for p in self.polygon_points]
        ys = [p[1] for p in self.polygon_points]
        self.ax.plot(xs, ys, "o-", color="#287a55")
        self.canvas.draw()

    def _finish_polygon(self):
        if len(self.polygon_points) < 3:
            messagebox.showwarning("Faltan vértices", "Marca al menos 3 vértices.")
            return
        self.drawing_polygon = False
        self.terrain_polygon = np.array(self.polygon_points, dtype=float)
        if hasattr(self, "finish_button"):
            self.finish_button.destroy()
        try:
            _, _, zones, sensors = self._get_dimensions()
            self._place_sensors_and_draw(zones, sensors)
        except Exception as exc:
            messagebox.showerror("Revisa los parámetros", str(exc))

    def _sample_points_in_polygon(self, polygon, count, rng):
        min_x, min_y = polygon.min(axis=0)
        max_x, max_y = polygon.max(axis=0)
        path = MplPath(polygon)
        points = []
        attempts = 0
        while len(points) < count and attempts < count * 1000:
            attempts += 1
            candidate = [rng.uniform(min_x, max_x), rng.uniform(min_y, max_y)]
            if path.contains_point(candidate):
                points.append(candidate)
        if len(points) < count:
            raise ValueError("No se pudieron ubicar todos los sensores dentro del polígono.")
        return np.array(points)

    def _place_sensors_and_draw(self, zones, sensor_count):
        if self.terrain_polygon is None or len(self.terrain_polygon) < 3:
            return
        seed = self._safe_seed()
        rng = np.random.default_rng(seed)
        self.sensor_positions = self._sample_points_in_polygon(self.terrain_polygon, sensor_count, rng)
        self._draw_terrain(zones)
        self.status_var.set(
            f"Terreno listo: {len(self.terrain_polygon)} vértices, {zones} zonas y {sensor_count} sensores."
        )

    def _safe_seed(self):
        try:
            return int(self.seed_var.get())
        except ValueError:
            return 42

    def _draw_terrain(self, zones=None):
        # Restaurar una sola gráfica al volver a la vista del terreno.
        self.figure.clear()
        self.ax = self.figure.add_subplot(111)
        if self.terrain_polygon is None:
            try:
                width, length, _, _ = self._get_dimensions()
            except Exception:
                width, length = 100, 80
            self.ax.add_patch(Rectangle((0, 0), width, length, fill=False, linewidth=2, edgecolor="#287a55"))
            self.ax.set_xlim(-2, width + 2)
            self.ax.set_ylim(-2, length + 2)
            self.ax.set_title("Vista del terreno")
        else:
            self.ax.add_patch(MplPolygon(self.terrain_polygon, closed=True, fill=True,
                                         facecolor="#d8ead7", edgecolor="#287a55", linewidth=2, alpha=0.85))
            min_x, min_y = self.terrain_polygon.min(axis=0)
            max_x, max_y = self.terrain_polygon.max(axis=0)
            padx = max(2, (max_x - min_x) * 0.05)
            pady = max(2, (max_y - min_y) * 0.05)
            self.ax.set_xlim(min_x - padx, max_x + padx)
            self.ax.set_ylim(min_y - pady, max_y + pady)
            self.ax.set_title("Terreno y distribución de sensores")
        self.ax.set_xlabel("X (metros)")
        self.ax.set_ylabel("Y (metros)")
        self.ax.set_aspect("equal", adjustable="box")
        self.ax.grid(True, alpha=0.25)

        if self.terrain_polygon is not None and len(self.sensor_positions):
            self.ax.scatter(
                self.sensor_positions[:, 0], self.sensor_positions[:, 1],
                s=34, c="#174ea6", edgecolors="white", linewidths=0.6, zorder=3, label="Sensores"
            )
            for i, (x, y) in enumerate(self.sensor_positions):
                self.ax.annotate(f"S{i+1}", (x, y), xytext=(3, 3), textcoords="offset points", fontsize=7)
            self.ax.legend(loc="upper right")
        self.canvas.draw()

    def _generate_data(self):
        if self.terrain_polygon is None:
            self._apply_terrain()
        if self.terrain_polygon is None or len(self.sensor_positions) == 0:
            return

        try:
            days = float(self.days_var.get())
            interval = int(self.interval_var.get())
            seed = int(self.seed_var.get())
            start_date = datetime.strptime(self.start_var.get(), "%Y-%m-%d")
            zones = int(self.zone_var.get())
            if days <= 0 or days > 365:
                raise ValueError("La duración debe estar entre 0 y 365 días.")
            if interval < 5 or interval > 1440:
                raise ValueError("El intervalo debe estar entre 5 y 1440 minutos.")
        except Exception as exc:
            messagebox.showerror("Parámetros inválidos", str(exc))
            return

        rng = np.random.default_rng(seed)
        random.seed(seed)
        n_sensors = len(self.sensor_positions)
        steps = int(days * 24 * 60 / interval) + 1
        if steps * n_sensors > 1_500_000:
            messagebox.showerror("Simulación grande", "La combinación genera más de 1.500.000 registros. Reduce días, sensores o frecuencia.")
            return

        positions = self.sensor_positions
        poly = self.terrain_polygon
        min_xy = poly.min(axis=0)
        max_xy = poly.max(axis=0)
        span = np.maximum(max_xy - min_xy, 1.0)
        normalized = (positions - min_xy) / span
        # Gradientes espaciales moderados: no crean zonas críticas por defecto.
        altitude = 1450 + 180 * normalized[:, 1] + rng.normal(0, 18, n_sensors)
        slope = np.clip(3 + 12 * normalized[:, 0] + rng.normal(0, 2.5, n_sensors), 0, 35)
        shade = np.clip(0.25 + 0.35 * normalized[:, 1] + rng.normal(0, 0.10, n_sensors), 0.05, 0.85)
        soil_type = rng.choice(["franco", "franco-arcilloso", "franco-arenoso"], size=n_sensors, p=[0.55, 0.30, 0.15])
        zone_ids = self._assign_zones(positions, zones, rng)

        # Condiciones del suelo fijas o de cambio muy lento por sensor.
        ph_base = np.clip(rng.normal(5.4, 0.35, n_sensors), 4.4, 6.5)
        ec_base = np.clip(rng.normal(0.35, 0.08, n_sensors), 0.12, 0.75)
        organic = np.clip(rng.normal(5.0, 1.0, n_sensors), 2.0, 8.0)
        nitrogen = np.clip(rng.normal(35, 8, n_sensors), 12, 60)
        phosphorus = np.clip(rng.normal(18, 6, n_sensors), 4, 40)
        potassium = np.clip(rng.normal(0.35, 0.10, n_sensors), 0.10, 0.75)

        # Procesos temporales compartidos + ruido autocorrelacionado por sensor.
        times = np.arange(steps) * interval
        rows = []
        soil_moisture = np.clip(rng.normal(48, 5, n_sensors), 30, 65)
        temp_bias = rng.normal(0, 0.6, n_sensors)
        humidity_bias = rng.normal(0, 2.0, n_sensors)
        sensor_fault_id = int(rng.integers(0, n_sensors)) if self.anomaly_var.get() == "sensor defectuoso" else -1
        drought_zone = int(rng.integers(1, zones + 1)) if self.anomaly_var.get() == "sequía localizada" else -1
        wet_zone = int(rng.integers(1, zones + 1)) if self.anomaly_var.get() == "exceso de humedad" else -1
        anomaly_start = int(steps * 0.35)
        anomaly_end = int(steps * 0.70)

        # Lluvia en eventos, con persistencia corta, no como ruido independiente cada fila.
        rain_state = 0.0
        ar_temp = np.zeros(n_sensors)
        ar_hum = np.zeros(n_sensors)
        ar_soil = np.zeros(n_sensors)
        ar_wind = np.zeros(n_sensors)
        spatial_temp = rng.normal(0, 0.35, n_sensors)
        spatial_moist = rng.normal(0, 2.0, n_sensors)

        for t_idx, minutes in enumerate(times):
            timestamp = start_date + timedelta(minutes=float(minutes))
            hour = timestamp.hour + timestamp.minute / 60
            day_index = minutes / 1440.0

            # Ciclo diario de temperatura: mínimo al amanecer, máximo a media tarde.
            temp_cycle = math.sin(2 * math.pi * (hour - 9) / 24)
            seasonal = 0.7 * math.sin(2 * math.pi * day_index / 30)
            shared_temp = 20.0 + 4.0 * temp_cycle + seasonal + rng.normal(0, 0.22)

            # Probabilidad de lluvia persistente en pequeños episodios.
            if rain_state > 0:
                rain_state = max(0.0, rain_state - rng.uniform(0.4, 2.0))
            elif rng.random() < 0.035:
                rain_state = rng.uniform(0.5, 5.0)
            rain_mm = max(0.0, rain_state + rng.normal(0, 0.15)) if rain_state > 0 else 0.0
            if rain_mm < 0.1:
                rain_mm = 0.0

            daylight = max(0.0, math.sin(math.pi * (hour - 6) / 12))
            radiation = max(0, 720 * daylight * (1 - min(rain_mm / 8, 0.8)))
            shared_humidity = np.clip(79 - 0.95 * (shared_temp - 20) + (8 if rain_mm > 0 else 0) + rng.normal(0, 1.2), 45, 98)
            shared_wind = max(0, rng.gamma(2.0, 0.7) + (0.8 if rain_mm > 0 else 0))

            # AR(1) produce ruido suave y persistente, en lugar de saltos independientes.
            ar_temp = 0.82 * ar_temp + rng.normal(0, 0.28, n_sensors)
            ar_hum = 0.86 * ar_hum + rng.normal(0, 1.1, n_sensors)
            ar_soil = 0.93 * ar_soil + rng.normal(0, 0.55, n_sensors)
            ar_wind = 0.65 * ar_wind + rng.normal(0, 0.25, n_sensors)

            temp_air = shared_temp + temp_bias + spatial_temp + ar_temp - 1.3 * shade
            humidity_air = np.clip(shared_humidity + humidity_bias + ar_hum + 3.0 * shade, 35, 100)
            wind = np.clip(shared_wind + ar_wind, 0, 12)

            # Humedad del suelo: lluvia la incrementa, radiación/temperatura la reducen.
            # Balance simplificado de agua en el suelo:
            # la lluvia infiltra agua y la evaporación aumenta con la radiación
            # y el calor. Las unidades son puntos porcentuales por intervalo.
            infiltration = rain_mm * 0.65
            evapotranspiration = (
                0.025
                + 0.00007 * radiation
                + 0.012 * np.maximum(temp_air - 20, 0)
            )
            soil_moisture += infiltration - evapotranspiration
            soil_moisture += ar_soil * 0.35 + spatial_moist * 0.01
            # Límites plausibles para este indicador sintético de humedad volumétrica.
            soil_moisture = np.clip(soil_moisture, 12, 75)

            if self.anomaly_var.get() == "sequía localizada" and anomaly_start <= t_idx <= anomaly_end:
                soil_moisture[zone_ids == drought_zone] = np.maximum(8, soil_moisture[zone_ids == drought_zone] - 0.20)
            if self.anomaly_var.get() == "exceso de humedad" and anomaly_start <= t_idx <= anomaly_end:
                soil_moisture[zone_ids == wet_zone] = np.minimum(90, soil_moisture[zone_ids == wet_zone] + 0.25)
            if self.anomaly_var.get() == "ola de calor" and anomaly_start <= t_idx <= anomaly_end:
                temp_air = temp_air + 4.0
                humidity_air = np.clip(humidity_air - 8.0, 25, 100)

            # Temperatura del suelo responde lentamente a la del aire y al sombreado.
            soil_temp = 17.0 + 0.55 * (temp_air - 18) + 0.8 * daylight - 1.0 * shade + rng.normal(0, 0.18, n_sensors)
            ph_measured = ph_base + rng.normal(0, 0.025, n_sensors)  # cambios de medición pequeños
            ec_measured = np.maximum(0.01, ec_base + rng.normal(0, 0.012, n_sensors))

            for s in range(n_sensors):
                fault = False
                temp_value = float(temp_air[s] + rng.normal(0, 0.18))
                hum_value = float(np.clip(humidity_air[s] + rng.normal(0, 0.8), 0, 100))
                soil_value = float(np.clip(soil_moisture[s] + rng.normal(0, 1.0), 0, 100))
                rain_value = float(max(0, rain_mm + rng.normal(0, 0.05))) if rain_mm else 0.0
                rad_value = float(max(0, radiation + rng.normal(0, 12)))
                wind_value = float(max(0, wind[s] + rng.normal(0, 0.15))
                )

                if s == sensor_fault_id and anomaly_start <= t_idx <= anomaly_end:
                    fault = True
                    # Simula una lectura atascada, típica de un fallo de sensor.
                    temp_value = 32.0
                    hum_value = 99.0
                    soil_value = 5.0

                missing = bool(rng.random() < 0.002)  # 0.2% de lecturas faltantes de forma independiente
                rows.append({
                    "timestamp": timestamp.isoformat(sep=" "),
                    "sensor_id": f"S{s+1:03d}",
                    "zone_id": int(zone_ids[s]),
                    "x_m": round(float(positions[s, 0]), 2),
                    "y_m": round(float(positions[s, 1]), 2),
                    "altitude_m": round(float(altitude[s]), 2),
                    "slope_deg": round(float(slope[s]), 2),
                    "shade_fraction": round(float(shade[s]), 3),
                    "soil_type": str(soil_type[s]),
                    "air_temperature_c": "" if missing else round(temp_value, 2),
                    "relative_humidity_pct": "" if missing else round(hum_value, 2),
                    "soil_moisture_pct": "" if missing else round(soil_value, 2),
                    "soil_temperature_c": "" if missing else round(float(soil_temp[s]), 2),
                    "precipitation_mm": "" if missing else round(rain_value, 2),
                    "solar_radiation_w_m2": "" if missing else round(rad_value, 2),
                    "wind_speed_m_s": "" if missing else round(wind_value, 2),
                    "soil_ph": round(float(ph_measured[s]), 2),
                    "electrical_conductivity_ds_m": round(float(ec_measured[s]), 3),
                    "organic_matter_pct": round(float(organic[s]), 2),
                    "nitrogen_mg_kg": round(float(nitrogen[s]), 2),
                    "phosphorus_mg_kg": round(float(phosphorus[s]), 2),
                    "potassium_cmol_kg": round(float(potassium[s]), 3),
                    "is_injected_anomaly": int(fault or (
                        self.anomaly_var.get() in ["sequía localizada", "exceso de humedad", "ola de calor"]
                        and anomaly_start <= t_idx <= anomaly_end
                        and ((self.anomaly_var.get() == "sequía localizada" and zone_ids[s] == drought_zone)
                             or (self.anomaly_var.get() == "exceso de humedad" and zone_ids[s] == wet_zone)
                             or self.anomaly_var.get() == "ola de calor")
                    )),
                    "is_missing_reading": int(missing),
                    "sensor_fault": int(fault),
                })

        self.last_rows = rows
        self._plot_preview(rows)
        self.status_var.set(
            f"Listo: {len(rows):,} registros, {n_sensors} sensores, {steps} instantes. "
            f"Escenario: {self.anomaly_var.get()}."
        )
        messagebox.showinfo(
            "Simulación completada",
            f"Se generaron {len(rows):,} registros.\n"
            f"Los datos están en memoria. Pulsa «Exportar CSV...» para guardarlos."
        )

    def _assign_zones(self, positions, zones, rng):
        # División reproducible por franjas del eje X; cada zona puede tener diferente número de sensores.
        if zones <= 1:
            return np.ones(len(positions), dtype=int)
        poly = self.terrain_polygon
        min_x, max_x = float(poly[:, 0].min()), float(poly[:, 0].max())
        if max_x == min_x:
            return rng.integers(1, zones + 1, size=len(positions))
        ids = np.floor((positions[:, 0] - min_x) / (max_x - min_x) * zones).astype(int) + 1
        return np.clip(ids, 1, zones)

    def _plot_preview(self, rows):
        """Muestra las variables ambientales en paneles separados."""
        sensor_id = rows[0]["sensor_id"]
        sample = [r for r in rows if r["sensor_id"] == sensor_id]
        if len(sample) > 500:
            stride = max(1, len(sample) // 500)
            sample = sample[::stride]

        x = list(range(len(sample)))

        def values(key):
            return [float(r[key]) if r[key] != "" else np.nan for r in sample]

        temp = values("air_temperature_c")
        soil = values("soil_moisture_pct")
        air_humidity = values("relative_humidity_pct")
        rain = values("precipitation_mm")

        self.figure.clear()
        axes = self.figure.subplots(4, 1, sharex=True)
        self.ax = axes[0]

        axes[0].plot(x, temp, color="#2878bd", linewidth=1.5)
        axes[0].set_ylabel("Temperatura (°C)")
        axes[0].set_title(f"Vista previa ambiental: {sensor_id}")
        axes[0].grid(True, alpha=0.25)

        axes[1].plot(x, soil, color="#278653", linewidth=1.5)
        axes[1].set_ylabel("Humedad suelo (%)")
        axes[1].set_ylim(0, 100)
        axes[1].grid(True, alpha=0.25)

        axes[2].plot(x, air_humidity, color="#168bc1", linewidth=1.4)
        axes[2].set_ylabel("Humedad aire (%)")
        axes[2].set_ylim(0, 100)
        axes[2].grid(True, alpha=0.25)

        axes[3].bar(x, np.nan_to_num(rain, nan=0.0), color="#77b7e5", alpha=0.8)
        axes[3].set_ylabel("Lluvia (mm)")
        axes[3].set_xlabel("Tiempo (muestra; cada muestra = intervalo configurado)")
        axes[3].grid(True, axis="y", alpha=0.25)

        self.figure.set_constrained_layout(True)
        self.canvas.draw()

    def _export_csv(self):
        if not self.last_rows:
            messagebox.showwarning("Sin datos", "Primero genera una simulación.")
            return
        path = filedialog.asksaveasfilename(
            title="Guardar datos de AgroSense",
            defaultextension=".csv",
            filetypes=[("Archivo CSV", "*.csv")],
            initialfile="agrosense_datos_sinteticos.csv"
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=list(self.last_rows[0].keys()))
                writer.writeheader()
                writer.writerows(self.last_rows)
            self.status_var.set(f"CSV exportado: {path}")
            messagebox.showinfo("Exportación exitosa", f"Archivo guardado en:\n{path}")
        except OSError as exc:
            messagebox.showerror("Error al guardar", str(exc))


def main():
    root = tk.Tk()
    app = AgroSenseApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
