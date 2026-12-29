import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# ==============================================================================
# CONFIGURACIÓN DE RUTAS RELATIVAS Y PARÁMETROS DE NEGOCIO
# ==============================================================================
BASE_DIR = Path(__file__).resolve().parent

CARPETA_RAW = BASE_DIR / "data" / "raw"
CARPETA_CLEAN = BASE_DIR / "data" / "clean"
CARPETA_REVISION = BASE_DIR / "data" / "revision"
CARPETA_REPORTES = BASE_DIR / "reportes"

# Crear directorios si no existen
for carpeta in [CARPETA_RAW, CARPETA_CLEAN, CARPETA_REVISION, CARPETA_REPORTES]:
    carpeta.mkdir(parents=True, exist_ok=True)

FECHA_HOY = date.today().isoformat()
RUTA_ENTRADA = CARPETA_RAW / "ventas_tienda_demo.csv"

# Salidas históricas (con fecha)
RUTA_CLEAN_HIST = CARPETA_CLEAN / f"ventas_aprobadas_{FECHA_HOY}.csv"
RUTA_REV_HIST = CARPETA_REVISION / f"ventas_para_revision_{FECHA_HOY}.csv"
RUTA_EXCEL_HIST = CARPETA_REPORTES / f"plan_reposicion_stock_{FECHA_HOY}.xlsx"

# Salidas fijas (maestras para conexión directa en Power BI)
RUTA_CLEAN_PBI = CARPETA_CLEAN / "ventas_limpio_actual.csv"
RUTA_REV_PBI = CARPETA_REVISION / "ventas_revision_actual.csv"
RUTA_EXCEL_PBI = CARPETA_REPORTES / "plan_reposicion_actual.xlsx"

# Reglas de negocio y parámetros
COLUMNAS_OBLIGATORIAS = {
    "id_venta", "fecha_venta", "producto", "categoria", "cantidad",
    "precio_unitario_ars", "ciudad", "canal", "stock_disponible",
    "estado_disponibilidad", "calificacion", "resena"
}
UMBRAL_CRITICO = 5
STOCK_OBJETIVO = 15


# ==============================================================================
# FUNCIONES DEL PIPELINE
# ==============================================================================
def cargar_y_validar_estructura(ruta_csv: Path) -> pd.DataFrame:
    """Lee el CSV crudo y verifica la presencia de columnas obligatorias."""
    if not ruta_csv.exists():
        raise FileNotFoundError(f"💣 ALERTA CRÍTICA: No se encontró el archivo de entrada en {ruta_csv}")

    df = pd.read_csv(ruta_csv)
    faltantes = COLUMNAS_OBLIGATORIAS - set(df.columns)
    if faltantes:
        raise ValueError(f"💣 ALERTA CRÍTICA: Faltan columnas obligatorias: {sorted(faltantes)}")

    return df


def limpiar_y_normalizar(df_crudo: pd.DataFrame) -> pd.DataFrame:
    """Estandariza textos, fechas y tipos numéricos."""
    df = df_crudo.copy()

    # Quitar espacios en todas las columnas de texto
    columnas_texto = df.select_dtypes(include=["object", "string"]).columns
    for col in columnas_texto:
        df[col] = df[col].str.strip()

    # Normalizar formato Título en campos categóricos
    for col in ["producto", "categoria", "ciudad", "canal", "estado_disponibilidad"]:
        df[col] = df[col].str.title().str.strip()


    # Lee las fechas con formato año-mes-día
    fechas_iso = pd.to_datetime(df["fecha_venta"], format="%Y-%m-%d", errors="coerce")
    # Lee las fechas con formato día/mes/año o día-mes-año
    fechas_locales = pd.to_datetime(df["fecha_venta"].str.replace("-", "/"), format="%d/%m/%Y", errors="coerce")
    # Une ambos resultados en la columna original
    df["fecha_venta"] = fechas_iso.fillna(fechas_locales)

    # Limpieza segura de precios (solo si vienen como texto)
    if not pd.api.types.is_numeric_dtype(df["precio_unitario_ars"]):
        df["precio_unitario_ars"] = (
            df["precio_unitario_ars"]
            .astype(str)
            .str.replace(".", "", regex=False)
            .str.replace(",", ".", regex=False)
        )

    df["precio_unitario_ars"] = pd.to_numeric(df["precio_unitario_ars"], errors="coerce")
    df["cantidad"] = pd.to_numeric(df["cantidad"], errors="coerce")
    df["stock_disponible"] = pd.to_numeric(df["stock_disponible"], errors="coerce")
    df["calificacion"] = pd.to_numeric(df["calificacion"], errors="coerce")

    return df


def aplicar_reglas_y_cuarentena(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Evalúa reglas de calidad, separa incidencias y enriquece registros válidos."""
    reglas_revision = {
        "ID duplicado": df["id_venta"].duplicated(keep="first"),
        "Fecha inválida": df["fecha_venta"].isna(),
        "Cantidad <= 0 o nula": df["cantidad"].le(0) | df["cantidad"].isna(),
        "Precio < 0 o nulo": df["precio_unitario_ars"].lt(0) | df["precio_unitario_ars"].isna(),
        "Calificación fuera de 1-5": df["calificacion"].notna() & ~df["calificacion"].between(1, 5),
        "Venta registrada 'Sin Stock'": df["estado_disponibilidad"].str.lower() == "sin stock",
    }

    df_control = df.copy()
    df_control["motivo_revision"] = ""

    for nombre_regla, mascara in reglas_revision.items():
        df_control.loc[mascara, "motivo_revision"] += nombre_regla + " | "

    df_control["motivo_revision"] = df_control["motivo_revision"].str.rstrip(" | ")

    # Separar aprobados y cuarentena
    df_aprobados = df_control[df_control["motivo_revision"] == ""].drop(columns=["motivo_revision"]).copy()
    df_revision = df_control[df_control["motivo_revision"] != ""].copy()

    # Enriquecer dataset aprobado con métricas calculadas para Power BI
    df_aprobados["facturacion_ars"] = df_aprobados["cantidad"] * df_aprobados["precio_unitario_ars"]

    condiciones_calif = [
        df_aprobados["calificacion"] >= 4,
        df_aprobados["calificacion"] == 3,
        df_aprobados["calificacion"] <= 2,
    ]
    etiquetas_calif = ["Positiva", "Neutra", "Negativa"]
    df_aprobados["calificacion_texto"] = np.select(condiciones_calif, etiquetas_calif, default="Sin calificar")

    return df_aprobados, df_revision


def calcular_reposicion(df_base: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Calcula la foto actual de stock y la orden de compra sugerida."""
    df_ordenado = df_base.sort_values(by=["fecha_venta", "id_venta"], ascending=True)
    stock_actual_df = df_ordenado.drop_duplicates(subset=["producto", "ciudad", "canal"], keep="last").copy()

    condiciones = [
        stock_actual_df["stock_disponible"] == 0,
        stock_actual_df["stock_disponible"] <= UMBRAL_CRITICO,
        stock_actual_df["stock_disponible"] > UMBRAL_CRITICO,
    ]
    etiquetas = ["Sin Stock (Urgente)", "Stock Crítico", "Ok"]
    stock_actual_df["alerta_reposicion"] = np.select(condiciones, etiquetas, default="Revisar")

    lista_reposicion = (
        stock_actual_df[stock_actual_df["alerta_reposicion"] != "Ok"]
        .sort_values(by=["stock_disponible", "producto", "ciudad"], ascending=[True, True, True])[
            ["producto", "ciudad", "canal", "stock_disponible", "alerta_reposicion"]
        ]
        .copy()
    )

    lista_reposicion["unidades_a_reponer"] = (STOCK_OBJETIVO - lista_reposicion["stock_disponible"]).clip(lower=0)

    orden_compra = (
        lista_reposicion.groupby("producto", as_index=False)["unidades_a_reponer"]
        .sum()
        .sort_values(by="unidades_a_reponer", ascending=False)
    )

    # Calcular costos estimados
    precios_producto = stock_actual_df.groupby("producto")["precio_unitario_ars"].max()
    lista_reposicion["costo_estimado_ars"] = (
        lista_reposicion["unidades_a_reponer"] * lista_reposicion["producto"].map(precios_producto)
    )
    orden_compra["costo_estimado_ars"] = (
        orden_compra["unidades_a_reponer"] * orden_compra["producto"].map(precios_producto)
    )

    return lista_reposicion, orden_compra


def exportar_excel_formateado(lista_reposicion: pd.DataFrame, orden_compra: pd.DataFrame, rutas_destino: list[Path]) -> None:
    """Exporta el plan de reposición a Excel con estilos corporativos de Tienda Nexo."""
    header_fill = PatternFill(start_color="174A5B", end_color="174A5B", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)
    urgente_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    urgente_font = Font(color="9C0006", bold=True)
    critico_fill = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
    critico_font = Font(color="9C6500", bold=True)

    for ruta_archivo in rutas_destino:
        with pd.ExcelWriter(ruta_archivo, engine="openpyxl") as writer:
            lista_reposicion.to_excel(writer, sheet_name="Detalle por Sucursal y Canal", index=False)
            orden_compra.to_excel(writer, sheet_name="Orden de Compra Total", index=False)

            wb = writer.book
            for sheet_name in wb.sheetnames:
                ws = wb[sheet_name]
                ws.freeze_panes = "A2"

                col_costo_idx = None
                for idx, cell in enumerate(ws[1], start=1):
                    if cell.value == "costo_estimado_ars":
                        col_costo_idx = idx
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.alignment = Alignment(horizontal="center", vertical="center")

                for col in ws.columns:
                    max_length = 0
                    col_idx = col[0].column
                    col_letter = get_column_letter(col_idx)

                    for cell in col:
                        if cell.row > 1:
                            if col_idx == col_costo_idx:
                                cell.number_format = "$ #,##0.00"
                                cell.alignment = Alignment(horizontal="right")
                            elif isinstance(cell.value, (int, float)):
                                cell.alignment = Alignment(horizontal="center")

                        val = str(cell.value) if cell.value is not None else ""
                        max_length = max(max_length, len(val))

                    extra_ancho = 8 if col_idx == col_costo_idx else 5
                    ws.column_dimensions[col_letter].width = max_length + extra_ancho

            # Aplicar formato condicional de alertas en la primera hoja
            ws_detalle = wb["Detalle por Sucursal y Canal"]
            for row in ws_detalle.iter_rows(min_row=2, max_row=ws_detalle.max_row):
                celda_alerta = row[4]
                if celda_alerta.value == "Sin Stock (Urgente)":
                    celda_alerta.fill = urgente_fill
                    celda_alerta.font = urgente_font
                    celda_alerta.alignment = Alignment(horizontal="center")
                elif celda_alerta.value == "Stock Crítico":
                    celda_alerta.fill = critico_fill
                    celda_alerta.font = critico_font
                    celda_alerta.alignment = Alignment(horizontal="center")


# ==============================================================================
# EJECUCIÓN PRINCIPAL
# ==============================================================================
def ejecutar_pipeline() -> None:
    try:
        df_crudo = cargar_y_validar_estructura(RUTA_ENTRADA)
        df_normalizado = limpiar_y_normalizar(df_crudo)
        df_aprobados, df_revision = aplicar_reglas_y_cuarentena(df_normalizado)

        # Para el stock usamos todos los registros únicos por ID (incluyendo ventas sin stock)
        df_unicos = df_normalizado.drop_duplicates(subset=["id_venta"], keep="first").copy()
        lista_reposicion, orden_compra = calcular_reposicion(df_unicos)

        # Guardar salidas CSV (histórica y fija para Power BI)
        df_aprobados.to_csv(RUTA_CLEAN_HIST, index=False, encoding="utf-8-sig")
        df_aprobados.to_csv(RUTA_CLEAN_PBI, index=False, encoding="utf-8-sig")

        df_revision.to_csv(RUTA_REV_HIST, index=False, encoding="utf-8-sig")
        df_revision.to_csv(RUTA_REV_PBI, index=False, encoding="utf-8-sig")

        # Guardar reporte Excel (histórico y fijo para Power BI)
        exportar_excel_formateado(lista_reposicion, orden_compra, [RUTA_EXCEL_HIST, RUTA_EXCEL_PBI])

        # Imprimir log de control
        print("==================================================")
        print("=== REPORTE DE CONTROL AUTOMÁTICO - TIENDA NEXO ===")
        print("==================================================")
        print(f"Fecha de ejecución:      {FECHA_HOY}")
        print(f"Registros recibidos:     {len(df_crudo)}")
        print(f"Registros aprobados:     {len(df_aprobados)} -> {RUTA_CLEAN_PBI.name}")
        print(f"Registros en cuarentena: {len(df_revision)} -> {RUTA_REV_PBI.name}")
        print(f"Alertas de reposición:   {len(lista_reposicion)} sucursales/canales -> {RUTA_EXCEL_PBI.name}")

        if not df_revision.empty:
            print("\nDetalle de incidencias enviadas a revisión humana:")
            print(df_revision["motivo_revision"].value_counts().to_string())
        print("==================================================")

    except Exception as error:
        print(f"\n[ERROR DE EJECUCIÓN] {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    ejecutar_pipeline()
