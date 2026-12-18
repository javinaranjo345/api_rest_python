import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from plotly.subplots import make_subplots


st.set_page_config(page_title="Clima: Madrid y Londres", layout="wide")

CITY_URLS = {
    "Madrid": "https://meteometrics.rlopez.org/clean-historical-data/MAD",
    "Londres": "https://meteometrics.rlopez.org/clean-historical-data/LON",
}
CITY_COLORS = {"Madrid": "#d62728", "Londres": "#1f77b4"}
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


@st.cache_data(ttl=3600)
def load_weather_data():
    city_data = []
    for city, url in CITY_URLS.items():
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        records = response.json()
        if not isinstance(records, list) or not records:
            raise ValueError(f"La API no devolvió datos válidos para {city}.")

        city_df = pd.json_normalize(records)
        city_df["city"] = city
        city_data.append(city_df)

    df = pd.concat(city_data, ignore_index=True)
    required_columns = [
        "year",
        "month",
        "metrics.temperature.max",
        "metrics.temperature.avg",
        "metrics.temperature.min",
        "metrics.temperature.unit",
        "metrics.precipitation.avg",
        "metrics.precipitation.unit",
    ]
    missing_columns = [column for column in required_columns if column not in df]
    if missing_columns:
        raise ValueError(f"Faltan columnas requeridas: {missing_columns}")

    numeric_columns = [
        "year",
        "month",
        "metrics.temperature.max",
        "metrics.temperature.avg",
        "metrics.temperature.min",
        "metrics.precipitation.avg",
    ]
    for column in numeric_columns:
        df[column] = pd.to_numeric(df[column], errors="raise")
    df["year"] = df["year"].astype(int)
    df["month"] = df["month"].astype(int)

    # Convierte solo los registros cuya unidad original es Fahrenheit.
    fahrenheit = df["metrics.temperature.unit"].eq("F")
    for metric in ("max", "avg", "min"):
        column = f"metrics.temperature.{metric}"
        df.loc[fahrenheit, column] = (df.loc[fahrenheit, column] - 32) * 5 / 9
    df.loc[fahrenheit, "metrics.temperature.unit"] = "C"

    # Convierte la lluvia a milímetros para que ambas ciudades sean comparables.
    inches = df["metrics.precipitation.unit"].eq("inches")
    df.loc[inches, "metrics.precipitation.avg"] *= 25.4
    df.loc[inches, "metrics.precipitation.unit"] = "mm"

    df["month_name"] = df["month"].map(MONTH_NAMES)
    if df["month_name"].isna().any():
        raise ValueError("La API devolvió un mes fuera del rango 1-12.")
    df["date"] = pd.to_datetime(
        {"year": df["year"], "month": df["month"], "day": 1},
        errors="raise",
    )
    return df.sort_values(["city", "date"]).reset_index(drop=True)


def build_temperature_chart(df):
    fig = go.Figure()
    fill_colors = {
        "Madrid": "rgba(214, 39, 40, 0.18)",
        "Londres": "rgba(31, 119, 180, 0.18)",
    }

    for city in CITY_URLS:
        city_df = df[df["city"] == city].sort_values("date")
        color = CITY_COLORS[city]

        # La banda se rellena entre las trazas de máximas y mínimas.
        fig.add_trace(
            go.Scatter(
                x=city_df["date"],
                y=city_df["metrics.temperature.max"],
                mode="lines",
                line={"color": color, "width": 0.8},
                name=f"{city} — máxima",
                showlegend=False,
                hovertemplate=(
                    "%{x|%b %Y}<br>Máxima: %{y:.1f} °C<extra>" + city + "</extra>"
                ),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=city_df["date"],
                y=city_df["metrics.temperature.min"],
                mode="lines",
                line={"color": color, "width": 0.8},
                fill="tonexty",
                fillcolor=fill_colors[city],
                name=f"{city} — rango mín.–máx.",
                hovertemplate=(
                    "%{x|%b %Y}<br>Mínima: %{y:.1f} °C<extra>" + city + "</extra>"
                ),
            )
        )
        fig.add_trace(
            go.Scatter(
                x=city_df["date"],
                y=city_df["metrics.temperature.avg"],
                mode="lines",
                line={"color": color, "width": 2.5},
                name=f"{city} — media",
                hovertemplate=(
                    "%{x|%b %Y}<br>Media: %{y:.1f} °C<extra>" + city + "</extra>"
                ),
            )
        )

    fig.update_layout(
        title="Evolución mensual de la temperatura",
        xaxis_title="Mes y año",
        yaxis_title="Temperatura (°C)",
        hovermode="x unified",
        template="plotly_white",
        height=520,
        legend={"orientation": "h", "y": 1.08},
        margin={"t": 90, "b": 40},
    )
    return fig


def build_radar_chart(temperature_profile, precipitation_profile):
    month_labels = [MONTH_NAMES[month] for month in range(1, 13)]
    closed_month_labels = month_labels + [month_labels[0]]
    fig = make_subplots(
        rows=1,
        cols=2,
        specs=[[{"type": "polar"}, {"type": "polar"}]],
        subplot_titles=("Temperatura media (°C)", "Precipitación media (mm)"),
        horizontal_spacing=0.12,
    )

    for city in CITY_URLS:
        color = CITY_COLORS[city]
        temperature_values = temperature_profile[city].tolist()
        precipitation_values = precipitation_profile[city].tolist()

        fig.add_trace(
            go.Scatterpolar(
                r=temperature_values + [temperature_values[0]],
                theta=closed_month_labels,
                fill="toself",
                fillcolor=(
                    "rgba(214, 39, 40, 0.12)"
                    if city == "Madrid"
                    else "rgba(31, 119, 180, 0.12)"
                ),
                line={"color": color, "width": 2},
                name=city,
                legendgroup=city,
                showlegend=True,
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatterpolar(
                r=precipitation_values + [precipitation_values[0]],
                theta=closed_month_labels,
                fill="toself",
                fillcolor=(
                    "rgba(214, 39, 40, 0.12)"
                    if city == "Madrid"
                    else "rgba(31, 119, 180, 0.12)"
                ),
                line={"color": color, "width": 2},
                name=city,
                legendgroup=city,
                showlegend=False,
            ),
            row=1,
            col=2,
        )

    fig.update_layout(
        title="Perfil climático medio por mes",
        template="plotly_white",
        height=620,
        legend={
            "orientation": "h",
            "y": -0.08,
            "x": 0.5,
            "xanchor": "center",
            "groupclick": "togglegroup",
        },
        margin={"t": 90, "b": 80},
    )
    fig.update_polars(
        angularaxis={"direction": "clockwise"},
        radialaxis={"showline": True},
    )
    return fig


st.title("Comparativa climática: Madrid y Londres")
st.caption(
    "Datos históricos mensuales. Las temperaturas se muestran en °C y la "
    "precipitación en mm."
)

try:
    df_total = load_weather_data()
except (
    requests.exceptions.RequestException,
    ValueError,
    KeyError,
    TypeError,
) as error:
    st.error(f"No se pudieron cargar o procesar los datos meteorológicos: {error}")
    st.stop()

st.subheader("Resumen instantáneo")
st.caption("Resumen del último mes disponible; no representa condiciones en tiempo real.")
latest_by_city = (
    df_total.sort_values("date")
    .groupby("city", sort=False)
    .tail(1)
    .set_index("city")
)
summary_columns = st.columns(2)
for column, city, marker in zip(summary_columns, CITY_URLS, ("🔴", "🔵")):
    latest = latest_by_city.loc[city]
    with column:
        st.markdown(f"### {marker} {city}")
        metric_columns = st.columns(2)
        metric_columns[0].metric(
            "Temperatura media",
            f"{latest['metrics.temperature.avg']:.1f} °C",
        )
        metric_columns[1].metric(
            "Precipitación media",
            f"{latest['metrics.precipitation.avg']:.1f} mm",
        )
        st.metric(
            "Máxima / mínima",
            f"{latest['metrics.temperature.max']:.1f} / "
            f"{latest['metrics.temperature.min']:.1f} °C",
        )
        st.caption(
            f"Último dato: {latest['month_name']} {int(latest['year'])}"
        )

st.divider()
st.subheader("Evolución de la temperatura")
st.plotly_chart(build_temperature_chart(df_total), width="stretch")

extreme_summaries = []
for city in CITY_URLS:
    city_df = df_total[df_total["city"] == city]
    highest = city_df.loc[city_df["metrics.temperature.max"].idxmax()]
    lowest = city_df.loc[city_df["metrics.temperature.min"].idxmin()]
    extreme_summaries.append(
        f"**{city}:** máxima mensual de "
        f"{highest['metrics.temperature.max']:.1f} °C en "
        f"{highest['month_name']} {int(highest['year'])}; mínima mensual de "
        f"{lowest['metrics.temperature.min']:.1f} °C en "
        f"{lowest['month_name']} {int(lowest['year'])}."
    )
st.markdown(
    "**Interpretación:** la banda sombreada representa el intervalo entre la "
    "temperatura mínima y máxima de cada mes; la línea de cada color es la "
    "temperatura media. " + " ".join(extreme_summaries)
)

st.divider()
st.subheader("Perfil climático mensual: gráficos de radar")
temperature_profile = (
    df_total.pivot_table(
        index="month",
        columns="city",
        values="metrics.temperature.avg",
        aggfunc="mean",
    )
    .reindex(range(1, 13))
    .reindex(columns=list(CITY_URLS))
)
precipitation_profile = (
    df_total.pivot_table(
        index="month",
        columns="city",
        values="metrics.precipitation.avg",
        aggfunc="mean",
    )
    .reindex(range(1, 13))
    .reindex(columns=list(CITY_URLS))
)
st.caption(
    "Se muestran dos radares con los promedios históricos de cada mes: "
    "temperatura y precipitación usan escalas separadas para no mezclar unidades."
)
st.plotly_chart(
    build_radar_chart(temperature_profile, precipitation_profile),
    width="stretch",
)

comparable_temperature = temperature_profile.dropna(subset=list(CITY_URLS))
comparable_precipitation = precipitation_profile.dropna(subset=list(CITY_URLS))
warmer_months = int(
    (
        comparable_temperature["Madrid"]
        > comparable_temperature["Londres"]
    ).sum()
)
wetter_months = int(
    (
        comparable_precipitation["Londres"]
        > comparable_precipitation["Madrid"]
    ).sum()
)
st.markdown(
    "**Interpretación:** en el promedio histórico mensual, Madrid es más cálido "
    f"que Londres en {warmer_months} de {len(comparable_temperature)} meses "
    "comparables. Londres registra más precipitación media en "
    f"{wetter_months} de {len(comparable_precipitation)} meses comparables."
)
