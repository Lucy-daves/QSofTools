import io
import base64
from flask import Flask, request, render_template_string
import barcode
from barcode.writer import ImageWriter
import qrcode

app = Flask(__name__)
MAX_ITEMS = 100

TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Barcode & QR Studio</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: sans-serif; }
        body { padding: 2rem; background: #f4f6f8; }
        .card { background: white; max-width: 500px; margin: 0 auto; padding: 1.5rem; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
        h1 { margin-bottom: 1rem; color: #1a365d; font-size: 1.5rem; }
        label { display: block; margin: 0.75rem 0 0.25rem; font-weight: bold; }
        input, select, button { width: 100%; padding: 0.5rem; margin-bottom: 0.5rem; border: 1px solid #ccc; border-radius: 4px; }
        button { background: #2b6cb0; color: white; border: none; cursor: pointer; font-weight: bold; }
        button:hover { background: #2c5282; }
        .preview { margin-top: 1.5rem; text-align: center; }
        img { max-width: 100%; height: auto; }
    </style>
</head>
<body>
<div class="card">
    <h1>Barcode & QR Studio</h1>
    <form method="POST">
        <label for="data">Payload / Text</label>
        <input type="text" id="data" name="data" required value="{{ data or '' }}">
        <label for="type">Format</label>
        <select id="type" name="type">
            <option value="qr" {% if ftype == 'qr' %}selected{% endif %}>QR Code</option>
            <option value="code128" {% if ftype == 'code128' %}selected{% endif %}>Code 128 Barcode</option>
        </select>
        <button type="submit">Generate</button>
    </form>
    {% if img_data %}
    <div class="preview">
        <img src="data:image/png;base64,{{ img_data }}" alt="Generated Output">
    </div>
    {% endif %}
</div>
</body>
</html>
"""

@app.route("/", methods=["GET", "POST"])
def index():
    img_data = None
    data = None
    ftype = "qr"
    if request.method == "POST":
        data = request.form.get("data", "").strip()
        ftype = request.form.get("type", "qr")
        if data:
            buf = io.BytesIO()
            if ftype == "qr":
                img = qrcode.make(data)
                img.save(buf, format="PNG")
            else:
                code_cls = barcode.get_barcode_class("code128")
                code = code_cls(data, writer=ImageWriter())
                code.write(buf)
            img_data = base64.b64encode(buf.getvalue()).decode("utf-8")
    return render_template_string(TEMPLATE, img_data=img_data, data=data, ftype=ftype)

if __name__ == "__main__":
    app.run(port=5000, debug=True)
