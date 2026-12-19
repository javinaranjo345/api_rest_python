from io import BytesIO

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import requests
import streamlit as st

from app import load_data


st.set_page_config(page_title="Proyección meteorológica", layout="wide")
st.title("Temperaturas máximas mensuales")


@st.cache_data(ttl=3600)
def get_dashboard_data():
    data = load_data()
    data = data.replace(-999.0, np.nan)
    return data.where(data.notna(), np.nan)


try:
    df = get_dashboard_data()
except requests.exceptions.RequestException as error:
    st.error(f"No se pudieron cargar los datos meteorológicos: {error}")
    st.stop()

city_names = sorted(df["city_name"].dropna().astype(str).unique())
selected_city = st.selectbox("Ciudad para las gráficas", ["Todas", *city_names])
chart_data = (
    df
    if selected_city == "Todas"
    else df.loc[df["city_name"].astype("string").eq(selected_city)]
)

line_data = chart_data.dropna(
    subset=["year", "month", "max", "data_type"]
).copy()
line_data = line_data.loc[
    line_data["year"].mod(1).eq(0) & line_data["month"].mod(1).eq(0)
]
line_data["date"] = pd.to_datetime(
    {
        "year": line_data["year"].astype(int),
        "month": line_data["month"].astype(int),
        "day": 1,
    },
    errors="coerce",
)
line_data = line_data.dropna(subset=["date"]).sort_values("date")

st.subheader("Evolución y tendencia interanual")
if line_data.empty:
    st.info("No hay temperaturas válidas para mostrar.")
else:
    line_figure = px.line(
        line_data,
        x="date",
        y="max",
        color="data_type",
        markers=True,
        color_discrete_map={"real": "#1f77b4", "estimado": "#ff7f0e"},
        labels={
            "date": "Mes",
            "max": "Temperatura máxima (°C)",
            "data_type": "Tipo de dato",
        },
    )
    time_in_years = (
        line_data["year"].to_numpy(dtype=float)
        + (line_data["month"].to_numpy(dtype=float) - 1) / 12
    )
    # La media anual evita que la estacionalidad mensual domine la pendiente.
    annual_data = line_data.groupby("year", as_index=False)["max"].mean()
    annual_years = annual_data["year"].to_numpy(dtype=float)
    annual_temperatures = annual_data["max"].to_numpy(dtype=float)
    if len(annual_years) >= 2:
        centered_years = annual_years - annual_years.mean()
        slope, intercept = np.polyfit(centered_years, annual_temperatures, 1)
        trend = np.polyval(
            [slope, intercept], time_in_years - annual_years.mean()
        )
        line_figure.add_trace(
            go.Scatter(
                x=line_data["date"],
                y=trend,
                mode="lines",
                name=f"Tendencia ({slope:.2f} °C/año)",
                line={"color": "#222222", "dash": "dash", "width": 2},
            )
        )
    line_figure.update_layout(legend_title_text="Tipo de dato")
    st.plotly_chart(line_figure, width="stretch")

bar_data = chart_data.dropna(
    subset=[
        "year",
        "month",
        "max",
        "promedio_mensual",
        "diferencia_temperatura_maxima",
    ]
).copy()
bar_data = bar_data.loc[
    bar_data["year"].mod(1).eq(0) & bar_data["month"].mod(1).eq(0)
]
bar_data["date"] = pd.to_datetime(
    {
        "year": bar_data["year"].astype(int),
        "month": bar_data["month"].astype(int),
        "day": 1,
    },
    errors="coerce",
)
bar_data = bar_data.dropna(subset=["date"]).sort_values("date")

st.subheader("Anomalía de temperatura máxima")
if bar_data.empty:
    st.info("No hay datos válidos para calcular anomalías.")
else:
    anomaly_figure = go.Figure()
    above_average = bar_data.loc[
        bar_data["diferencia_temperatura_maxima"] >= 0
    ]
    below_average = bar_data.loc[
        bar_data["diferencia_temperatura_maxima"] < 0
    ]
    anomaly_figure.add_trace(
        go.Bar(
            x=above_average["date"],
            y=above_average["diferencia_temperatura_maxima"],
            base=above_average["promedio_mensual"],
            name="Por encima de la media",
            marker_color="#d62728",
            customdata=above_average[
                ["max", "promedio_mensual", "data_type"]
            ].to_numpy(),
            hovertemplate=(
                "%{x|%Y-%m}<br>Máxima: %{customdata[0]:.1f} °C"
                "<br>Promedio histórico: %{customdata[1]:.1f} °C"
                "<br>Anomalía: %{y:+.1f} °C"
                "<br>Tipo: %{customdata[2]}<extra></extra>"
            ),
        )
    )
    anomaly_figure.add_trace(
        go.Bar(
            x=below_average["date"],
            y=below_average["diferencia_temperatura_maxima"],
            base=below_average["promedio_mensual"],
            name="Por debajo de la media",
            marker_color="#1f77b4",
            customdata=below_average[
                ["max", "promedio_mensual", "data_type"]
            ].to_numpy(),
            hovertemplate=(
                "%{x|%Y-%m}<br>Máxima: %{customdata[0]:.1f} °C"
                "<br>Promedio histórico: %{customdata[1]:.1f} °C"
                "<br>Anomalía: %{y:+.1f} °C"
                "<br>Tipo: %{customdata[2]}<extra></extra>"
            ),
        )
    )
    anomaly_figure.add_trace(
        go.Scatter(
            x=bar_data["date"],
            y=bar_data["promedio_mensual"],
            mode="lines",
            name="Promedio mensual histórico",
            line={"color": "#444444", "dash": "dot"},
        )
    )
    anomaly_figure.update_layout(
        barmode="overlay",
        xaxis_title="Mes",
        yaxis_title="Temperatura máxima (°C)",
        legend_title_text="Anomalía",
    )
    st.plotly_chart(anomaly_figure, width="stretch")

st.subheader("Datos meteorológicos")
st.caption("La tabla incluye todas las ciudades y los registros reales y estimados.")
st.dataframe(
    df,
    width="stretch",
    height=500,
    hide_index=True,
)

csv_data = df.to_csv(index=False).encode("utf-8-sig")
excel_buffer = BytesIO()
with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
    df.to_excel(writer, index=False, sheet_name="Datos")

csv_button, excel_button = st.columns(2)
csv_button.download_button(
    "Descargar CSV",
    data=csv_data,
    file_name="datos_meteorologicos.csv",
    mime="text/csv",
)
excel_button.download_button(
    "Descargar Excel",
    data=excel_buffer.getvalue(),
    file_name="datos_meteorologicos.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
)
