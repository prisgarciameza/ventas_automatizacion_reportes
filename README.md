# 📊 Diagnóstico y Automatización del Proceso de Ventas — Tienda Nexo
<!-- Etiquetas de herramientas y estado del proyecto -->
![Python](https://img.shields.io/badge/Python-3776AB)
![Pandas](https://img.shields.io/badge/Pandas-150458)
![Power BI](https://img.shields.io/badge/Power_BI-F2C811)
![Estado](https://img.shields.io/badge/Estado-Final-brightgreen)


> **Analista de Datos:** Juana Priscila Garcia Meza  
> **Nota:** Este proyecto utiliza un conjunto de datos sintético (`ventas_tienda_demo.csv`) creado con fines de demostración técnica y portafolio profesional.

---

## 🎯 Problema de Negocio y Objetivo

**Tienda Nexo** (comercio minorista omnicanal con ventas en *Web*, *Local* y *Marketplace*) realizaba la consolidación de sus registros comerciales de forma manual, exponiéndose a errores de carga, duplicados, quiebres de inventario no detectados y ventas registradas sin respaldo de stock.

**Objetivo del proyecto:** Diseñar e implementar una arquitectura de datos *End-to-End* que automatice la ingesta, validación de calidad, separación en cuarentena, cálculo de reposición de stock y actualización de reportes ejecutivos en Excel y Power BI.

---

## 🏗️ Arquitectura del Pipeline

```mermaid
flowchart TD
    classDef origen fill:#F2F4F5,stroke:#263238,stroke-width:2px,color:#263238
    classDef python fill:#174A5B,stroke:#174A5B,stroke-width:2px,color:#FFFFFF
    classDef alerta fill:#E76F51,stroke:#B5482E,stroke-width:2px,color:#FFFFFF
    classDef salida fill:#2A9D8F,stroke:#174A5B,stroke-width:2px,color:#FFFFFF
    classDef bi fill:#263238,stroke:#174A5B,stroke-width:2px,color:#FFFFFF

    A["⏰ Disparador Automático<br/>(Task Scheduler / Cron - 07:00 AM)"]:::origen --> B["📥 Ingesta CSV Crudo<br/>(data/raw/ventas_tienda_demo.csv)"]:::origen
    B --> C{"🔍 Validación Estructural<br/>¿Están las 12 columnas?"}:::python
    
    C -- "No" --> D["💣 ALERTA CRÍTICA<br/>Detener flujo y notificar error"]:::alerta
    C -- "Sí" --> E["🧹 Limpieza y Normalización<br/>(Fechas, precios, textos y tipos)"]:::python
    
    E --> F{"🛡️ Reglas de Calidad y Negocio<br/>(Duplicados, rangos, estado Sin Stock)"}:::python
    
    F -- "Con incidencias" --> G["⚠️ Cuarentena / Revisión Humana<br/>(data/revision/ventas_revision_actual.csv)"]:::alerta
    F -- "Registros válidos" --> H["✅ Dataset Limpio<br/>(data/clean/ventas_limpio_actual.csv)"]:::salida
    
    H --> I["📦 Cálculo de Quiebres de Stock<br/>(reportes/plan_reposicion_actual.xlsx)"]:::salida
    
    H --> J["☁️ Carpeta Sincronizada<br/>(OneDrive / SharePoint)"]:::salida
    G --> J
    I --> J
    
    J --> K["📊 Power BI Service<br/>(Actualización Programada - 07:30 AM)"]:::bi
    K --> L["📈 Tablero Ejecutivo (2 Páginas)<br/>Resumen | Control de Stock y Reposición"]:::bi
```

---

## 🔍 Hallazgos Principales del Diagnóstico

* **Rango de fecha:** Los datos cubren desde el 3 de Enero al 12 de Febrero del 2026, no hay meses suficientes ni datos del año anterior, por lo que *no* se analizan tendencias ni estacionalidad. Febrero esta incompleto, su promedio diario de facturación fue 21,6 % menor que el de Enero. El período es muy corto para hablar de tendencia o estacionalidad.
 **Concentración de ingresos:** El canal **Web** concentra el **47,65 %** de la facturación total, seguido por *Marketplace* (27,02 %) y *Local* (25,33 %). A nivel geográfico, **CABA** lidera con el **31,6 %** de los ingresos.
* **Desempeño por categoría y producto:** **Hogar** es la categoría de mayor facturación (**33,0 %**), mientras que **Mochila Urbana** es el producto estrella (31,6 % del total).
* **Auditoría de inventario y calidad:** Se detectaron **15 ventas registradas bajo estado `Sin Stock`**, **1 registro duplicado exacto (`V005`)** y múltiples puntos de venta en quiebre crítico (`stock <= 5`), lo que permitió generar una orden de compra automatizada para llevar cada sucursal al stock objetivo (15 unidades).
* **Experiencia del cliente:** El **82,0 %** de las ventas válidas cuenta con reseña (calificación promedio de **3,95 / 5**). *Librería* alcanza un 100 % de valoraciones positivas, mientras que *Electrónica* y el canal *Marketplace* concentran las oportunidades de mejora.

---


## 📁 Estructura del Repositorio

```text
├── diagnostico_ventas_tienda_nexo.ipynb   # Cuaderno completo con análisis exploratorio y visualizaciones
├── pipeline_ventas.py                     # Script automatizado de ETL, cuarentena y generación de reportes
├── tema_tienda_nexo.json                  # Tema corporativo personalizado para Power BI
├── requirements.txt                       # Dependencias del proyecto
│
├── data/
│   ├── raw/                               # Datos crudos de entrada (ventas_tienda_demo.csv)
│   ├── clean/                             # Datos aprobados listos para BI (ventas_limpio_actual.csv)
│   └── revision/                          # Registros aislados en cuarentena para auditoría humana
│
├── iconos/                                # GIF de estrellas para las calificaciones del tablero
├── tablero_nexo/                          # Reporte interactivo de Power BI (.pbix) y capturas del dashboard
├── reportes/                              # Órdenes de compra y alertas de stock formateadas en Excel
└── graficos/                              # Visualizaciones exportadas en alta resolución (PNG)
```


## 📊 Dashboard Interactivo en Power BI (`tablero_nexo/`)

A partir de los datos procesados por el pipeline de ETL, se desarrolló un tablero ejecutivo en **Power BI** diseñado bajo identidad visual personalizada (`tema_nexo.json`) para monitorear el desempeño comercial, la satisfacción del cliente y las alertas de reposición de inventario.

> 🔗 **[Explorar Dashboard Interactivo en Power BI Service](https://economicasuba-my.sharepoint.com/:u:/g/personal/63ga35420753_campus_economicas_uba_ar/IQCP2F5VSQtLSKr3V5zmzQFCAeToZSUFiEYMjpRTiipAeSA?e=y82frY)** 
---

### 🏗️ Arquitectura y Modelado de Datos

El modelo se estructuró siguiendo un **Esquema Constelación** optimizado para rendimiento y escalabilidad en DAX:

* **Tablas de Hechos (`FACT`):**
  * `FACT_ventas`: Registro transaccional de operaciones, montos y calificaciones de clientes.
  * `FACT_stock`: Fotografía actualizada del inventario disponible y unidades requeridas por producto y canal.
  * `FACT_alerta_repo`: Seguimiento específico de alertas críticas de reposición.
* **Tablas de Dimensiones (`Dim`):** `Dim_producto`, `Dim_ciudad`, `Dim_canal`, `Dim_estado` y una tabla `Dim_Calendario` generada dinámicamente en DAX.
* **Buenas prácticas aplicadas:** Relaciones estrictas de cardinalidad **uno a muchos (`1:*`)** con dirección de filtro única, ocultamiento de claves foráneas en la vista de informe y centralización de cálculos en una tabla dedicada (`_Medidas`).

![Modelo de Datos en Power BI](tablero_nexo/modelo_datos.png)

---

### 📐 Principales Métricas y Lógica DAX

Se desarrollaron indicadores clave utilizando funciones iteradoras y contextos de filtro dinámicos (`CALCULATE`, `SUMX`, `RELATED`, `DISTINCTCOUNT`, `DIVIDE`):

* **Comerciales:** Facturación Total, Ticket Promedio, Cantidad de Operaciones y `% Ventas Sin Stock`.
* **Experiencia del Cliente:** Tasa de Calificación, Calificación Promedio y distribución porcentual de reseñas (*Positivas*, *Neutras*, *Negativas* y *Sin calificar*).
* **Inventario y Reposición:** Valorización económica del stock (`SUMX` cruzando disponibilidad y precio unitario), `Productos a Reponer` (productos únicos afectados) y `Unidades a Reponer` (volumen físico a solicitar).

---

### 🖥️ Vistas del Tablero e Insights Clave

#### 1. RESUMEN
![Vista General de Ventas](tablero_nexo/resumen.png)

* **Concentración por canal:** El canal **Web** lidera la distribución de ingresos concentrando el **48%** de la facturación total.
* **Desempeño por categoría y producto:** La categoría **Hogar** encabeza los ingresos generales, impulsada por la **Mochila Urbana** como el producto estrella en recaudación.
* **Liderazgo geográfico:** **CABA** aporta la mayor porción de la facturación regional.

#### 2. Control de Stock y Reposición
![Vista de Inventario y Reposición](tablero_nexo/control_stock_nexo.png)

* **Quiebre crítico:** La **Mochila Urbana** presenta **0 unidades disponibles** en todos los canales, demandando una orden de compra inmediata de **105 unidades** (45 en Web, 30 en Marketplace y 30 en Local).
* **Riesgo de faltante:** La **Botella Térmica** opera con niveles mínimos (apenas 2 unidades en Web) y requiere **95 unidades** adicionales.
* **Cobertura óptima:** El **Cuaderno A5** lidera el inventario físico (**161 unidades**) y no requiere reposición en ningún canal.

## 🚀 Cómo Ejecutar el Proyecto

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/prisgarciameza/ventas_automatizacion_reportes.git
   cd ventas_automatizacion_reportes
   ```

2. **Instalar dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Ejecutar el pipeline automatizado:**
   ```bash
   python pipeline_ventas.py
   ```
   *Al finalizar, se imprimirá el reporte de control en consola y se actualizarán los archivos en `data/clean/`, `data/revision/` y `reportes/`.*

---

## 🎨 Identidad Visual (Paleta Tienda Nexo)

| Rol | Color | Código Hex |
| :--- | :--- | :--- |
| **Principal** | Azul Petróleo | `#174A5B` |
| **Positivo / Líder** | Turquesa | `#2A9D8F` |
| **Alerta / Crítico** | Coral | `#E76F51` |
| **Fondo** | Gris Claro | `#F2F4F5` |
| **Texto** | Gris Oscuro | `#263238` |
