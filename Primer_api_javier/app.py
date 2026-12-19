import json
from pathlib import Path

from flask import Flask, jsonify, send_file

# Creación de la aplicación Flask
app = Flask(__name__)


@app.route('/', methods=['GET'])
def home():
    return """<!doctype html>
<html lang="es">
<head>
    <meta charset="utf-8">
    <title>API de clientes</title>
</head>
<body>
    <h1>Índice de endpoints</h1>
    <table>
        <thead>
            <tr>
                <th>Método</th>
                <th>Descripción</th>
                <th>Ruta</th>
                <th>Ejemplo de uso</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td>GET</td>
                <td>Obtener todos los clientes en formato JSON</td>
                <td>/clientes</td>
                <td><a href="/clientes">Consultar clientes</a></td>
            </tr>
            <tr>
                <td>GET</td>
                <td>Descargar los clientes en formato CSV</td>
                <td>/clientescsv</td>
                <td><a href="/clientescsv">Descargar CSV</a></td>
            </tr>
            <tr>
                <td>GET</td>
                <td>Obtener un cliente por su ID</td>
                <td>/clientes/&lt;id_cliente&gt;</td>
                <td><a href="/clientes/CLI-2026-894021">Consultar un cliente de ejemplo</a></td>
            </tr>
        </tbody>
    </table>
</body>
</html>"""


# Definición de la ruta (/clientes) con un método GET
@app.route('/clientes', methods=['GET'])
def obtener_clientes():
    ruta_json = Path(__file__).resolve().parent / "data" / "datos_clientes.json"
    with ruta_json.open(encoding="utf-8") as archivo:
        clientes = json.load(archivo)

    # Devolvemos la lista de clientes y omitimos el código de estado (200 por defecto)
    return jsonify(clientes)


@app.route('/clientescsv', methods=['GET'])
def obtener_clientes_csv():
    ruta_csv = Path(__file__).resolve().parent / "data" / "datos_clientes.csv"
    return send_file(
        ruta_csv,
        mimetype="text/csv",
        as_attachment=True,
        download_name="datos_clientes.csv",
    )


@app.route('/clientes/<id_cliente>', methods=['GET'])
def obtener_cliente_id(id_cliente):
    ruta_json = Path(__file__).resolve().parent / "data" / "datos_clientes.json"
    with ruta_json.open(encoding="utf-8") as archivo:
        clientes = json.load(archivo)

    cliente = next(
        (cliente for cliente in clientes if cliente["id_cliente"] == id_cliente),
        None,
    )
    if cliente is None:
        return jsonify({"error": "Cliente no encontrado"}), 404
    return jsonify(cliente)


if __name__ == '__main__':
    app.run(debug=True, port=5000)