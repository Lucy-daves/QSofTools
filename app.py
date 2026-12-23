import io
import re
import base64
import string
import random
import sqlite3
import zipfile
from flask import Flask, render_template_string, request, redirect, send_file, abort
from werkzeug.utils import secure_filename
import qrcode
import barcode
from barcode.writer import ImageWriter

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB max upload
DB_PATH = "urls.db"


# --- Database Setup (URL Shortener) ---
def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS urls (
                code TEXT PRIMARY KEY,
                original_url TEXT NOT NULL,
                clicks INTEGER DEFAULT 0
            )
        """)


def generate_short_code(length=6):
    chars = string.ascii_letters + string.digits
    return "".join(random.choices(chars, k=length))


def get_recent_urls(limit=5):
    with sqlite3.connect(DB_PATH) as conn:
        return conn.execute(
            "SELECT code, original_url, clicks FROM urls ORDER BY rowid DESC LIMIT ?",
            (limit,)
        ).fetchall()


# --- Sentence Evaluator Helpers ---
POSITIVE_WORDS = {
    "good", "great", "excellent", "amazing", "awesome", "happy", "love",
    "wonderful", "best", "nice", "fantastic", "positive", "success", "clean", "fast"
}
NEGATIVE_WORDS = {
    "bad", "terrible", "awful", "hate", "worst", "sad", "poor", "horrible",
    "slow", "broken", "negative", "fail", "error", "wrong", "boring"
}


def count_syllables(word):
    word = re.sub(r"[^a-z]", "", word.lower())
    if not word:
        return 0
    if len(word) <= 3:
        return 1
    word = re.sub(r"(?:[^laeiouy]es|ed|[^laeiouy]e)$", "", word)
    word = re.sub(r"^y", "", word)
    vowels = re.findall(r"[aeiouy]{1,2}", word)
    return max(1, len(vowels))


def evaluate_text(text):
    words = re.findall(r"\b\w+\b", text)
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    word_count = len(words)
    sentence_count = max(1, len(sentences))
    char_count = len(text)
    char_no_spaces = len(text.replace(" ", "").replace("\n", ""))
    avg_word_len = round(sum(len(w) for w in words) / word_count, 2) if word_count else 0
    reading_time_sec = max(1, round((word_count / 200) * 60)) if word_count else 0

    syllables = sum(count_syllables(w) for w in words)
    if word_count > 0:
        flesch = round(
            206.835 - 1.015 * (word_count / sentence_count) - 84.6 * (syllables / word_count),
            1
        )
    else:
        flesch = 0.0

    if flesch >= 70:
        readability = "Easy"
    elif flesch >= 50:
        readability = "Moderate"
    else:
        readability = "Complex"

    lower_words = [w.lower() for w in words]
    pos = sum(1 for w in lower_words if w in POSITIVE_WORDS)
    neg = sum(1 for w in lower_words if w in NEGATIVE_WORDS)
    sentiment = "Positive" if pos > neg else ("Negative" if neg > pos else "Neutral")

    return {
        "words": word_count,
        "characters": char_count,
        "characters_no_spaces": char_no_spaces,
        "sentences": len(sentences),
        "avg_word_length": avg_word_len,
        "reading_time": f"{reading_time_sec}s",
        "flesch_score": flesch,
        "readability": readability,
        "sentiment": sentiment,
    }


# --- Aesthetic Glassmorphism UI Template ---
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Utility Studio</title>
    <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --bg: #0b0f19;
            --card: rgba(255, 255, 255, 0.04);
            --card-border: rgba(255, 255, 255, 0.09);
            --text: #f8fafc;
            --muted: #94a3b8;
            --accent: #6366f1;
            --accent-hover: #818cf8;
            --accent-glow: rgba(99, 102, 241, 0.35);
            --danger: #f87171;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body {
            font-family: 'Plus Jakarta Sans', -apple-system, sans-serif;
            background-color: var(--bg);
            background-image:
                radial-gradient(at 15% 15%, rgba(99, 102, 241, 0.18) 0px, transparent 45%),
                radial-gradient(at 85% 80%, rgba(14, 165, 233, 0.15) 0px, transparent 45%);
            color: var(--text);
            min-height: 100vh;
            padding: 40px 16px;
            display: flex;
            justify-content: center;
            align-items: flex-start;
        }
        .shell {
            width: 100%;
            max-width: 780px;
            background: var(--card);
            backdrop-filter: blur(20px);
            -webkit-backdrop-filter: blur(20px);
            border: 1px solid var(--card-border);
            border-radius: 24px;
            box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
            overflow: hidden;
        }
        header {
            padding: 28px 32px 20px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid var(--card-border);
        }
        .brand h1 {
            font-size: 22px;
            font-weight: 700;
            letter-spacing: -0.02em;
            background: linear-gradient(135deg, #fff 30%, #a5b4fc 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .brand p { font-size: 13px; color: var(--muted); margin-top: 4px; }
        nav {
            display: flex;
            gap: 8px;
            padding: 16px 24px;
            background: rgba(0, 0, 0, 0.2);
            overflow-x: auto;
            border-bottom: 1px solid var(--card-border);
        }
        nav a {
            padding: 10px 16px;
            border-radius: 999px;
            text-decoration: none;
            color: var(--muted);
            font-weight: 600;
            font-size: 13.5px;
            white-space: nowrap;
            transition: all 0.2s ease;
        }
        nav a:hover { color: #fff; background: rgba(255, 255, 255, 0.06); }
        nav a.active {
            color: #fff;
            background: var(--accent);
            box-shadow: 0 4px 16px var(--accent-glow);
        }
        .content { padding: 32px; }
        h2 { font-size: 19px; font-weight: 600; margin-bottom: 6px; }
        .subtitle { font-size: 13.5px; color: var(--muted); margin-bottom: 22px; }
        label { display: block; font-size: 13px; font-weight: 500; color: var(--muted); margin-bottom: 6px; }
        input[type="text"], textarea, select {
            width: 100%;
            padding: 12px 16px;
            margin-bottom: 16px;
            background: rgba(15, 23, 42, 0.7);
            border: 1px solid var(--card-border);
            border-radius: 12px;
            color: var(--text);
            font-family: inherit;
            font-size: 14.5px;
            outline: none;
            transition: border-color 0.2s, box-shadow 0.2s;
        }
        input[type="text"]:focus, textarea:focus, select:focus {
            border-color: var(--accent);
            box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.2);
        }
        textarea { min-height: 130px; resize: vertical; }
        .row { display: grid; grid-template-columns: 2fr 1fr; gap: 14px; }
        @media (max-width: 600px) { .row { grid-template-columns: 1fr; } }
        button {
            background: linear-gradient(135deg, #6366f1, #4f46e5);
            color: #fff;
            border: none;
            padding: 12px 24px;
            border-radius: 12px;
            font-family: inherit;
            font-weight: 600;
            font-size: 14.5px;
            cursor: pointer;
            transition: transform 0.15s ease, box-shadow 0.2s ease;
            box-shadow: 0 6px 20px var(--accent-glow);
        }
        button:hover { transform: translateY(-1px); box-shadow: 0 8px 25px rgba(99, 102, 241, 0.5); }
        button:active { transform: translateY(0); }
        .result-card {
            margin-top: 26px;
            padding: 22px;
            background: rgba(15, 23, 42, 0.55);
            border: 1px solid var(--card-border);
            border-radius: 16px;
        }
        .preview-box { text-align: center; }
        .preview-box img {
            max-width: 100%;
            border-radius: 12px;
            background: #fff;
            padding: 14px;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.3);
        }
        .download-link {
            display: inline-block;
            margin-top: 16px;
            padding: 10px 20px;
            border-radius: 10px;
            background: rgba(255, 255, 255, 0.08);
            color: #fff;
            text-decoration: none;
            font-size: 13.5px;
            font-weight: 600;
            transition: background 0.2s;
        }
        .download-link:hover { background: rgba(255, 255, 255, 0.15); }
        .error-box {
            margin-top: 16px;
            padding: 12px 16px;
            border-radius: 10px;
            background: rgba(248, 113, 113, 0.12);
            border: 1px solid rgba(248, 113, 113, 0.35);
            color: var(--danger);
            font-size: 13.5px;
        }
        .short-url-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            flex-wrap: wrap;
        }
        .short-url-row a { color: #a5b4fc; font-weight: 600; text-decoration: none; word-break: break-all; }
        .copy-btn {
            padding: 8px 14px;
            font-size: 12.5px;
            background: rgba(255, 255, 255, 0.1);
            box-shadow: none;
        }
        .copy-btn:hover { background: rgba(255, 255, 255, 0.18); box-shadow: none; }
        table { width: 100%; border-collapse: collapse; margin-top: 14px; font-size: 13.5px; }
        th { text-align: left; color: var(--muted); font-weight: 500; padding: 10px 8px; border-bottom: 1px solid var(--card-border); }
        td { padding: 10px 8px; border-bottom: 1px solid rgba(255,255,255,0.04); }
        td a { color: #a5b4fc; text-decoration: none; }
        .stats-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
            gap: 12px;
        }
        .stat-tile {
            background: rgba(255, 255, 255, 0.03);
            border: 1px solid var(--card-border);
            border-radius: 12px;
            padding: 14px;
        }
        .stat-tile small { color: var(--muted); font-size: 12px; display: block; margin-bottom: 4px; }
        .stat-tile strong { font-size: 18px; color: #fff; }
        .dropzone {
            border: 2px dashed rgba(99, 102, 241, 0.4);
            border-radius: 16px;
            padding: 36px 20px;
            text-align: center;
            background: rgba(99, 102, 241, 0.04);
            margin-bottom: 18px;
            transition: border-color 0.2s, background 0.2s;
        }
        .dropzone:hover { border-color: var(--accent); background: rgba(99, 102, 241, 0.08); }
        .dropzone input[type="file"] { color: var(--muted); font-size: 14px; }
    </style>
</head>
<body>
<div class="shell">
    <header>
        <div class="brand">
            <h1>Utility Studio</h1>
            <p>All-in-one developer &amp; productivity toolkit</p>
        </div>
    </header>

    <nav>
        <a href="/?tab=qr" class="{{ 'active' if tab == 'qr' else '' }}">QR Code</a>
        <a href="/?tab=barcode" class="{{ 'active' if tab == 'barcode' else '' }}">Barcode</a>
        <a href="/?tab=url" class="{{ 'active' if tab == 'url' else '' }}">URL Shortener</a>
        <a href="/?tab=eval" class="{{ 'active' if tab == 'eval' else '' }}">Sentence Evaluator</a>
        <a href="/?tab=zip" class="{{ 'active' if tab == 'zip' else '' }}">File Compressor</a>
    </nav>

    <div class="content">
        {% if tab == 'qr' %}
            <h2>QR Code Generator</h2>
            <p class="subtitle">Turn any URL, text, or contact info into a crisp downloadable PNG.</p>
            <form method="POST" action="/qr">
                <label>Content</label>
                <input type="text" name="data" placeholder="https://example.com or any text..." value="{{ qr_data or '' }}" required>
                <button type="submit">Generate QR Code</button>
            </form>
            {% if qr_img %}
                <div class="result-card preview-box">
                    <img src="data:image/png;base64,{{ qr_img }}" alt="Generated QR Code">
                    <br>
                    <a class="download-link" href="data:image/png;base64,{{ qr_img }}" download="qrcode.png">Download PNG</a>
                </div>
            {% endif %}

        {% elif tab == 'barcode' %}
            <h2>Barcode Generator</h2>
            <p class="subtitle">Create scannable retail or inventory barcodes in seconds.</p>
            <form method="POST" action="/barcode">
                <div class="row">
                    <div>
                        <label>Barcode Value</label>
                        <input type="text" name="data" placeholder="e.g. ITEM-2026 or 123456789012" value="{{ bc_data or '' }}" required>
                    </div>
                    <div>
                        <label>Format</label>
                        <select name="bc_type">
                            <option value="code128" {{ 'selected' if bc_type == 'code128' else '' }}>Code 128 (Any text)</option>
                            <option value="code39" {{ 'selected' if bc_type == 'code39' else '' }}>Code 39 (Alphanumeric)</option>
                            <option value="ean13" {{ 'selected' if bc_type == 'ean13' else '' }}>EAN-13 (12 digits)</option>
                            <option value="upca" {{ 'selected' if bc_type == 'upca' else '' }}>UPC-A (11 digits)</option>
                        </select>
                    </div>
                </div>
                <button type="submit">Generate Barcode</button>
            </form>
            {% if bc_error %}
                <div class="error-box">{{ bc_error }}</div>
            {% endif %}
            {% if bc_img %}
                <div class="result-card preview-box">
                    <img src="data:image/png;base64,{{ bc_img }}" alt="Generated Barcode">
                    <br>
                    <a class="download-link" href="data:image/png;base64,{{ bc_img }}" download="barcode.png">Download PNG</a>
                </div>
            {% endif %}

        {% elif tab == 'url' %}
            <h2>URL Shortener</h2>
            <p class="subtitle">Shrink long links and track clicks automatically.</p>
            <form method="POST" action="/shorten">
                <label>Destination URL</label>
                <input type="text" name="long_url" placeholder="https://example.com/very/long/path" required>
                <button type="submit">Shorten Link</button>
            </form>
            {% if short_url %}
                <div class="result-card short-url-row">
                    <div>
                        <small style="color: var(--muted); display:block; margin-bottom:4px;">Your Short Link</small>
                        <a id="shortLink" href="{{ short_url }}" target="_blank">{{ short_url }}</a>
                    </div>
                    <button type="button" class="copy-btn" onclick="copyLink()">Copy</button>
                </div>
            {% endif %}
            {% if recent_urls %}
                <div class="result-card">
                    <strong style="font-size: 14px;">Recent Links</strong>
                    <table>
                        <tr><th>Short</th><th>Original</th><th>Clicks</th></tr>
                        {% for code, orig, clicks in recent_urls %}
                        <tr>
                            <td><a href="/s/{{ code }}" target="_blank">/s/{{ code }}</a></td>
                            <td style="word-break: break-all; color: var(--muted);">{{ orig }}</td>
                            <td>{{ clicks }}</td>
                        </tr>
                        {% endfor %}
                    </table>
                </div>
            {% endif %}

        {% elif tab == 'eval' %}
            <h2>Sentence Evaluator</h2>
            <p class="subtitle">Analyze readability, word metrics, and sentiment instantly.</p>
            <form method="POST" action="/evaluate">
                <label>Your Text</label>
                <textarea name="text" placeholder="Paste or type your paragraph here..." required>{{ eval_text or '' }}</textarea>
                <button type="submit">Evaluate Text</button>
            </form>
            {% if stats %}
                <div class="result-card">
                    <div class="stats-grid">
                        <div class="stat-tile"><small>Words</small><strong>{{ stats.words }}</strong></div>
                        <div class="stat-tile"><small>Characters</small><strong>{{ stats.characters }}</strong></div>
                        <div class="stat-tile"><small>No Spaces</small><strong>{{ stats.characters_no_spaces }}</strong></div>
                        <div class="stat-tile"><small>Sentences</small><strong>{{ stats.sentences }}</strong></div>
                        <div class="stat-tile"><small>Avg Word Len</small><strong>{{ stats.avg_word_length }}</strong></div>
                        <div class="stat-tile"><small>Reading Time</small><strong>{{ stats.reading_time }}</strong></div>
                        <div class="stat-tile"><small>Flesch Score</small><strong>{{ stats.flesch_score }}</strong></div>
                        <div class="stat-tile"><small>Readability</small><strong>{{ stats.readability }}</strong></div>
                        <div class="stat-tile"><small>Sentiment</small><strong>{{ stats.sentiment }}</strong></div>
                    </div>
                </div>
            {% endif %}

        {% elif tab == 'zip' %}
            <h2>File Compressor</h2>
            <p class="subtitle">Bundle one or multiple files into a high-compression ZIP archive.</p>
            <form method="POST" action="/compress" enctype="multipart/form-data">
                <div class="dropzone">
                    <p style="margin-bottom: 12px; font-weight: 500;">Choose files to compress</p>
                    <input type="file" name="files" multiple required>
                </div>
                <button type="submit">Compress &amp; Download ZIP</button>
            </form>
        {% endif %}
    </div>
</div>

<script>
function copyLink() {
    const text = document.getElementById("shortLink").href;
    navigator.clipboard.writeText(text).then(() => {
        const btn = document.querySelector(".copy-btn");
        btn.textContent = "Copied!";
        setTimeout(() => btn.textContent = "Copy", 1800);
    });
}
</script>
</body>
</html>
"""


# --- Routes ---
@app.route("/")
def index():
    tab = request.args.get("tab", "qr")
    recent_urls = get_recent_urls() if tab == "url" else []
    return render_template_string(HTML_TEMPLATE, tab=tab, recent_urls=recent_urls)


@app.route("/qr", methods=["POST"])
def generate_qr():
    data = request.form.get("data", "").strip()
    qr_img = None
    if data:
        qr = qrcode.QRCode(version=1, box_size=10, border=4)
        qr.add_data(data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        qr_img = base64.b64encode(buf.getvalue()).decode("utf-8")
    return render_template_string(HTML_TEMPLATE, tab="qr", qr_img=qr_img, qr_data=data)


@app.route("/barcode", methods=["POST"])
def generate_barcode():
    data = request.form.get("data", "").strip()
    bc_type = request.form.get("bc_type", "code128")
    bc_img = None
    bc_error = None

    if data:
        try:
            bc_class = barcode.get_barcode_class(bc_type)
            buf = io.BytesIO()
            bc_instance = bc_class(data, writer=ImageWriter())
            bc_instance.write(buf)
            bc_img = base64.b64encode(buf.getvalue()).decode("utf-8")
        except Exception as e:
            bc_error = f"Invalid input for {bc_type.upper()}: {e}"

    return render_template_string(
        HTML_TEMPLATE,
        tab="barcode",
        bc_img=bc_img,
        bc_data=data,
        bc_type=bc_type,
        bc_error=bc_error
    )


@app.route("/shorten", methods=["POST"])
def shorten_url():
    long_url = request.form.get("long_url", "").strip()
    if long_url and not long_url.startswith(("http://", "https://")):
        long_url = "https://" + long_url

    code = generate_short_code()
    with sqlite3.connect(DB_PATH) as conn:
        while conn.execute("SELECT 1 FROM urls WHERE code = ?", (code,)).fetchone():
            code = generate_short_code()
        conn.execute("INSERT INTO urls (code, original_url) VALUES (?, ?)", (code, long_url))

    short_url = f"{request.host_url}s/{code}"
    return render_template_string(
        HTML_TEMPLATE,
        tab="url",
        short_url=short_url,
        recent_urls=get_recent_urls()
    )


@app.route("/s/<code>")
def redirect_short_url(code):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT original_url FROM urls WHERE code = ?", (code,)).fetchone()
        if not row:
            abort(404)
        conn.execute("UPDATE urls SET clicks = clicks + 1 WHERE code = ?", (code,))
        return redirect(row[0])


@app.route("/evaluate", methods=["POST"])
def evaluate():
    text = request.form.get("text", "").strip()
    stats = evaluate_text(text) if text else None
    return render_template_string(HTML_TEMPLATE, tab="eval", eval_text=text, stats=stats)


@app.route("/compress", methods=["POST"])
def compress_files():
    uploaded_files = request.files.getlist("files")
    if not uploaded_files or all(f.filename == "" for f in uploaded_files):
        return redirect("/?tab=zip")

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for file in uploaded_files:
            if file.filename:
                filename = secure_filename(file.filename)
                zf.writestr(filename, file.read())

    zip_buffer.seek(0)
    return send_file(
        zip_buffer,
        mimetype="application/zip",
        as_attachment=True,
        download_name="compressed_files.zip"
    )


if __name__ == "__main__":
    init_db()
    app.run(debug=True)