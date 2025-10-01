from flask import Flask
from datetime import datetime

# Instancia Flask
app = Flask(__name__)

# Ruta para obtener la fecha y hora actual
@app.route("/datetime")
def get_datetime():
    now = datetime.now()
    return now.strftime("%d/%m/%Y %H:%M:%S")

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
