from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import pandas as pd
import requests
import seaborn as sns


API_URL = "https://meteometrics.rlopez.org/clean-historical-data/MAD"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"
MONTH_NAMES = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}
MONTH_ORDER = list(MONTH_NAMES.values())


def create_charts(df):
    required_columns = [
        "year",
        "month",
        "metrics.temperature.max",
        "metrics.temperature.avg",
        "metrics.precipitation.avg",
        "metrics.uv_index_max",
    ]
    missing_columns = [column for column in required_columns if column not in df.columns]
    if missing_columns:
        raise ValueError(f"Faltan columnas necesarias en la respuesta: {missing_columns}")

    df = df.copy()
    numeric_columns = required_columns
    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="raise")

    if df[numeric_columns].isna().any().any():
        raise ValueError("La respuesta contiene valores vacíos en las métricas necesarias.")

    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)
    df["month_name"] = df["month"].map(MONTH_NAMES)
    if df["month_name"].isna().any():
        raise ValueError("La respuesta contiene números de mes fuera del rango 1-12.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    august = df[df["month"] == 8].sort_values("year")
    if august.empty:
        raise ValueError("No hay datos para el mes de agosto.")

    fig, ax = plt.subplots(figsize=(10, 6))
    sns.lineplot(
        data=august,
        x="year",
        y="metrics.temperature.max",
        marker="o",
        color="red",
        ax=ax,
    )
    ax.set(
        title="Temperatura máxima en agosto a lo largo de los años",
        xlabel="Año",
        ylabel="Temperatura máxima (°C)",
    )
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "temperatura_maxima_agosto.png", dpi=150)
    plt.close(fig)

    august = august.copy()
    august["year_label"] = august["year"].astype(str)
    fig, temperature_ax = plt.subplots(figsize=(11, 6))
    precipitation_ax = temperature_ax.twinx()
    temperature_ax.set_zorder(precipitation_ax.get_zorder() + 1)
    temperature_ax.patch.set_visible(False)
    sns.barplot(
        data=august,
        x="year_label",
        y="metrics.precipitation.avg",
        color="#8ecae6",
        ax=precipitation_ax,
    )
    sns.lineplot(
        data=august,
        x="year_label",
        y="metrics.temperature.avg",
        marker="o",
        color="#d62828",
        ax=temperature_ax,
    )
    temperature_ax.set(
        title="Climograma de agosto: temperatura media y precipitación",
        xlabel="Año",
        ylabel="Temperatura media (°C)",
    )
    precipitation_ax.set_ylabel("Precipitación media (mm)")
    temperature_ax.legend(
        handles=[
            Line2D([0], [0], color="#d62828", marker="o", label="Temperatura media"),
            Patch(facecolor="#8ecae6", label="Precipitación media"),
        ],
        loc="upper left",
    )
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "climograma_agosto.png", dpi=150)
    plt.close(fig)

    temperature_by_month = df.pivot(
        index="year",
        columns="month_name",
        values="metrics.temperature.avg",
    ).reindex(columns=MONTH_ORDER)
    fig, ax = plt.subplots(figsize=(13, 8))
    sns.heatmap(
        temperature_by_month,
        cmap="YlOrRd",
        annot=True,
        fmt=".1f",
        linewidths=0.5,
        mask=temperature_by_month.isna(),
        cbar_kws={"label": "Temperatura media (°C)"},
        ax=ax,
    )
    ax.set(
        title="Mapa de calor de temperatura media mensual y su evolución",
        xlabel="Mes",
        ylabel="Año",
    )
    fig.tight_layout()
    fig.savefig(OUTPUT_DIR / "mapa_calor_temperaturas.png", dpi=150)
    plt.close(fig)

    temperature_peak = df.loc[df["metrics.temperature.max"].idxmax()]
    uv_peak = df.loc[df["metrics.uv_index_max"].idxmax()]
    peaks_coincide = (
        temperature_peak["year"] == uv_peak["year"]
        and temperature_peak["month"] == uv_peak["month"]
    )
    peak_summary = (
        f"Pico de temperatura: {temperature_peak['month_name']} "
        f"{temperature_peak['year']} ({temperature_peak['metrics.temperature.max']:.1f} °C)\n"
        f"Pico UV: {uv_peak['month_name']} {uv_peak['year']} "
        f"({uv_peak['metrics.uv_index_max']:.1f})\n"
        f"¿Coinciden? {'Sí' if peaks_coincide else 'No'}"
    )
    fig, ax = plt.subplots(figsize=(12, 7))
    sns.scatterplot(
        data=df,
        x="metrics.temperature.max",
        y="metrics.uv_index_max",
        hue="month_name",
        hue_order=MONTH_ORDER,
        palette=sns.color_palette("husl", n_colors=len(MONTH_ORDER)),
        s=75,
        alpha=0.8,
        ax=ax,
    )
    ax.set(
        title="Temperatura máxima mensual e índice UV máximo",
        xlabel="Temperatura máxima mensual (°C)",
        ylabel="Índice UV máximo mensual",
    )
    ax.text(
        0.02,
        0.98,
        peak_summary,
        transform=ax.transAxes,
        va="top",
        bbox={"boxstyle": "round", "facecolor": "white", "alpha": 0.85},
    )
    ax.legend(title="Mes", bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    fig.savefig(
        OUTPUT_DIR / "dispersion_temperatura_indice_uv.png",
        dpi=150,
        bbox_inches="tight",
    )
    plt.close(fig)


def main():
    try:
        response = requests.get(API_URL, timeout=30)
        response.raise_for_status()
        df = pd.json_normalize(response.json())
        create_charts(df)
        print(f"Las cuatro gráficas se crearon correctamente en: {OUTPUT_DIR}")
    except (
        requests.exceptions.RequestException,
        ValueError,
        KeyError,
        TypeError,
        OSError,
        RuntimeError,
    ) as error:
        print(f"Error al crear las gráficas: {error}")
        raise


if __name__ == "__main__":
    main()
