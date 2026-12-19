from pathlib import Path

import pandas as pd
import requests


URL = "https://meteometrics.rlopez.org/all"


def load_data():
    response = requests.get(URL)
    response.raise_for_status()
    raw_data = response.json()

    df = pd.json_normalize(
        raw_data,
        record_path=["location", "historical_data"],
        meta=[["location", "city_name"]],
    )
    df.columns = df.columns.str.split(".").str[-1]
    df = df.loc[:, ~df.columns.duplicated()]
    df = df[["city_name", "year", "month", "max", "unit"]]

    initial_records = len(df)
    metric_columns = ["year", "month", "max"]

    # Corrige el separador decimal en todas las columnas numéricas.
    df[metric_columns] = df[metric_columns].apply(
        lambda column: column.astype("string").str.replace(",", ".", regex=False)
    )

    numeric_columns = [
        column for column in df.columns if column not in ("city_name", "unit")
    ]

    # Convierte los textos a números; los valores no válidos pasan a nulos.
    df[numeric_columns] = df[numeric_columns].apply(
        pd.to_numeric, errors="coerce"
    )

    # Los valores centinela representan datos ausentes.
    df[numeric_columns] = df[numeric_columns].replace(-999.0, float("nan"))

    # Conserva un solo registro por ciudad, año y mes y ordena cronológicamente.
    df = df.drop_duplicates(subset=["city_name", "year", "month"])
    df = df.sort_values(
        ["city_name", "year", "month"]
    ).reset_index(drop=True)

    # Convierte solo las temperaturas en Fahrenheit a grados Celsius.
    fahrenheit_rows = df["unit"].eq("F")
    df.loc[fahrenheit_rows, "max"] = (
        df.loc[fahrenheit_rows, "max"] - 32
    ) * 5 / 9
    df.loc[fahrenheit_rows, "unit"] = "C"

    deleted_records = initial_records - len(df)
    report = (
        f"Registros iniciales: {initial_records}\n"
        f"Registros borrados: {deleted_records}\n"
        f"Registros finales: {len(df)}\n"
    )
    Path(__file__).with_name("informe_limpieza.txt").write_text(
        report, encoding="utf-8"
    )

    # Calcula las referencias usando solo los registros históricos reales.
    df["data_type"] = "real"
    df["promedio_mensual"] = df.groupby(
        ["city_name", "month"]
    )["max"].transform("mean")
    df["diferencia_temperatura_maxima"] = df["max"] - df["promedio_mensual"]
    monthly_averages = (
        df.groupby(["city_name", "month"], as_index=False)["max"]
        .mean()
        .rename(columns={"max": "promedio_mensual"})
    )

    # Ajusta una tendencia lineal independiente para cada ciudad y mes.
    valid_data = df.loc[df["unit"].eq("C")].dropna(
        subset=["city_name", "year", "month", "max"]
    )
    trend_stats = (
        valid_data.assign(
            year_squared=valid_data["year"] ** 2,
            year_max=valid_data["year"] * valid_data["max"],
        )
        .groupby(["city_name", "month"], as_index=False)
        .agg(
            observations=("max", "count"),
            year_count=("year", "nunique"),
            year_sum=("year", "sum"),
            max_sum=("max", "sum"),
            year_squared_sum=("year_squared", "sum"),
            year_max_sum=("year_max", "sum"),
        )
    )
    trend_stats = trend_stats.loc[trend_stats["year_count"] >= 2].copy()

    if not valid_data.empty and not trend_stats.empty:
        # Extiende la recta histórica desde el último año observado.
        # La pendiente se calcula por mínimos cuadrados usando sumas agrupadas.
        trend_stats["slope"] = (
            trend_stats["observations"] * trend_stats["year_max_sum"]
            - trend_stats["year_sum"] * trend_stats["max_sum"]
        ) / (
            trend_stats["observations"] * trend_stats["year_squared_sum"]
            - trend_stats["year_sum"] ** 2
        )
        trend_stats["mean_year"] = (
            trend_stats["year_sum"] / trend_stats["observations"]
        )
        trend_stats["mean_max"] = (
            trend_stats["max_sum"] / trend_stats["observations"]
        )

        latest_year = int(valid_data["year"].max())
        future_years = pd.DataFrame(
            {"year": range(latest_year + 1, latest_year + 11)}
        )
        estimated = trend_stats.merge(future_years, how="cross")
        estimated["max"] = estimated["mean_max"] + estimated["slope"] * (
            estimated["year"] - estimated["mean_year"]
        )
        estimated["unit"] = "C"
        estimated["data_type"] = "estimado"
        estimated = estimated.merge(
            monthly_averages,
            on=["city_name", "month"],
            how="left",
        )
        estimated["diferencia_temperatura_maxima"] = (
            estimated["max"] - estimated["promedio_mensual"]
        )
        estimated = estimated[
            [
                "city_name",
                "year",
                "month",
                "max",
                "unit",
                "data_type",
                "promedio_mensual",
                "diferencia_temperatura_maxima",
            ]
        ]

        # Evita estimaciones incompletas o duplicadas con registros reales.
        estimated = estimated.dropna(
            subset=["city_name", "year", "month", "max"]
        ).drop_duplicates(subset=["city_name", "year", "month"])
        existing_records = df[["city_name", "year", "month"]].drop_duplicates()
        estimated = estimated.merge(
            existing_records,
            on=["city_name", "year", "month"],
            how="left",
            indicator=True,
        )
        estimated = estimated.loc[estimated["_merge"].eq("left_only")].drop(
            columns="_merge"
        )
        df = pd.concat([df, estimated], ignore_index=True)

    return df.sort_values(
        ["city_name", "year", "month"]
    ).reset_index(drop=True)


def main():
    try:
        print(load_data())
    except requests.exceptions.RequestException as error:
        print(f"Error en la petición: {error}")


if __name__ == "__main__":
    main()
