import requests
import pandas as pd

url_mad = "https://meteometrics.rlopez.org/clean-historical-data/MAD"
url_lon = "https://meteometrics.rlopez.org/clean-historical-data/LON"
try:
    # Realiza la petición para Madrid
    response = requests.get(url_mad)
    response.raise_for_status()
    raw_data_madrid = response.json()

    # Realiza la petición para Londres
    response = requests.get(url_lon)
    response.raise_for_status()
    raw_data_londres = response.json()

    df_madrid = pd.json_normalize(raw_data_madrid)
    df_madrid["city"] = "Madrid"

    df_london = pd.json_normalize(raw_data_londres)
    df_london["city"] = "London"

    df_total = pd.concat([df_madrid, df_london], ignore_index=True)

    # Las máscaras permiten convertir únicamente las filas en Fahrenheit.
    temperature_in_fahrenheit = df_total["metrics.temperature.unit"].eq("F")
    for metric in ("max", "avg", "min"):
        column = f"metrics.temperature.{metric}"
        df_total.loc[temperature_in_fahrenheit, column] = (
            df_total.loc[temperature_in_fahrenheit, column] - 32
        ) * 5 / 9
    df_total.loc[temperature_in_fahrenheit, "metrics.temperature.unit"] = "C"

    # 1 pulgada equivale a 25.4 mm; se aplica solo a las filas en inches.
    precipitation_in_inches = df_total["metrics.precipitation.unit"].eq("inches")
    df_total.loc[precipitation_in_inches, "metrics.precipitation.avg"] *= 25.4
    df_total.loc[precipitation_in_inches, "metrics.precipitation.unit"] = "mm"

    # Ordena los meses antes de acumular la lluvia dentro de cada año y ciudad.
    df_total = df_total.sort_values(
        ["city", "year", "month"]
    ).reset_index(drop=True)
    df_total["thermal_range"] = (
        df_total["metrics.temperature.max"] - df_total["metrics.temperature.min"]
    )
    df_total["cumulative_rain_year"] = df_total.groupby(
        ["city", "year"]
    )["metrics.precipitation.avg"].cumsum()

    # Si no llueve, el índice queda indefinido (NaN) en lugar de infinito.
    monthly_rain = df_total["metrics.precipitation.avg"]
    df_total["kpi.heat_stress_index"] = df_total[
        "metrics.temperature.max"
    ].div(monthly_rain.where(monthly_rain.ne(0)))

    # Compara cada mes con la media y desviación histórica de su ciudad.
    city_temperature = df_total.groupby("city")["metrics.temperature.avg"]
    historical_mean = city_temperature.transform("mean")
    historical_std = city_temperature.transform("std")
    df_total["kpi.temp_zscore"] = (
        df_total["metrics.temperature.avg"] - historical_mean
    ).div(historical_std)

    print(f"Datos enriquecidos: {len(df_total)} registros")
    print(
        df_total[
            [
                "city",
                "year",
                "month",
                "thermal_range",
                "cumulative_rain_year",
                "kpi.heat_stress_index",
                "kpi.temp_zscore",
            ]
        ].head()
    )
except requests.exceptions.RequestException as e:
    print(f'Error en la petición: {e}')