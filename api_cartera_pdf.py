"""
API para Análisis de Cartera de Copropiedad desde PDF
Versión: Filtrado > 1.000 (Ignora saldos a favor)
"""

from flask import Flask, request, jsonify, render_template_string
from flask_cors import CORS
from werkzeug.utils import secure_filename
import os
import re
from datetime import datetime

# Intentar importar pdfplumber
try:
    import pdfplumber
except ImportError:
    os.system("pip install pdfplumber")
    import pdfplumber

app = Flask(__name__)
CORS(app)

# Configuración
UPLOAD_FOLDER = 'uploads_temp'
ALLOWED_EXTENSIONS = {'pdf'}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# --- HTML TEMPLATE (Se mantiene igual pero con avisos de filtro) ---
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Análisis Cartera PDF - Copropiedad</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Segoe UI', sans-serif; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); min-height: 100vh; padding: 20px; }
        .container { background: white; padding: 30px; border-radius: 20px; box-shadow: 0 20px 60px rgba(0,0,0,0.3); max-width: 1200px; margin: 0 auto; }
        h1 { color: #667eea; text-align: center; margin-bottom: 5px; }
        .subtitle { text-align: center; color: #666; margin-bottom: 30px; }
        .upload-section { background: #f8f9ff; padding: 30px; border-radius: 15px; margin-bottom: 30px; }
        .upload-area { border: 3px dashed #667eea; border-radius: 15px; padding: 40px; text-align: center; cursor: pointer; background: white; }
        .upload-area:hover { background: #f0f4ff; }
        input[type="file"] { display: none; }
        .file-name { margin: 15px 0; padding: 10px; background: #d4edda; border-radius: 8px; color: #155724; font-weight: bold; text-align: center; }
        button { width: 100%; padding: 15px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; border-radius: 10px; font-size: 18px; font-weight: bold; cursor: pointer; }
        button:disabled { background: #ccc; }
        .results-section { display: none; margin-top: 30px; }
        .results-section.active { display: block; }
        .stats-cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 30px; }
        .stat-card { background: #764ba2; color: white; padding: 20px; border-radius: 12px; text-align: center; }
        .value { font-size: 24px; font-weight: bold; }
        table { width: 100%; border-collapse: collapse; margin-top: 20px; }
        th { background: #f8f9ff; padding: 15px; text-align: left; color: #667eea; border-bottom: 2px solid #667eea; }
        td { padding: 12px 15px; border-bottom: 1px solid #eee; }
        .money { color: #10b981; font-weight: bold; }
        .error-message { background: #f8d7da; color: #721c24; padding: 15px; border-radius: 8px; margin: 20px 0; }
        .filter-info { background: #fff3cd; color: #856404; padding: 10px; border-radius: 8px; margin-bottom: 20px; text-align: center; font-size: 14px; border: 1px solid #ffeeba; }
    </style>
</head>
<body>
    <div class="container">
        <h1>📊 ANÁLISIS DE CARTERA</h1>
        <p class="subtitle">Filtro: Saldo Anterior > $1.000</p>
        
        <div class="upload-section">
            <div class="upload-area" id="uploadArea">
                <p><strong>Haz clic o arrastra el PDF aquí</strong></p>
                <input type="file" id="archivo" accept=".pdf">
            </div>
            <div id="fileName" class="file-name" style="display: none;"></div>
            <button id="btnProcesar" onclick="procesarPDF()" disabled>ANALIZAR CARTERA</button>
        </div>

        <div id="errorContainer"></div>

        <div id="resultsSection" class="results-section">
            <div class="filter-info">ℹ️ Se han omitido saldos a favor (en paréntesis) y deudas menores a $1.000</div>
            <div class="stats-cards" id="statsCards"></div>
            <div style="overflow-x: auto;">
                <table>
                    <thead>
                        <tr>
                            <th>APARTAMENTO</th>
                            <th>SALDO ANTERIOR</th>
                            <th>TOTAL A PAGAR</th>
                        </tr>
                    </thead>
                    <tbody id="tableBody"></tbody>
                </table>
            </div>
        </div>
    </div>

    <script>
        const uploadArea = document.getElementById('uploadArea');
        const archivoInput = document.getElementById('archivo');
        const fileName = document.getElementById('fileName');
        const btnProcesar = document.getElementById('btnProcesar');
        const resultsSection = document.getElementById('resultsSection');

        uploadArea.onclick = () => archivoInput.click();
        archivoInput.onchange = (e) => {
            if (e.target.files.length > 0) {
                fileName.innerText = "✅ " + e.target.files[0].name;
                fileName.style.display = 'block';
                btnProcesar.disabled = false;
            }
        };

        async function procesarPDF() {
            const formData = new FormData();
            formData.append('archivo', archivoInput.files[0]);
            btnProcesar.innerText = "Procesando...";
            btnProcesar.disabled = true;

            try {
                const response = await fetch('/procesar_pdf', { method: 'POST', body: formData });
                const datos = await response.json();
                
                if (response.ok) {
                    mostrarResultados(datos);
                } else {
                    document.getElementById('errorContainer').innerHTML = `<div class="error-message">${datos.error}</div>`;
                }
            } catch (e) {
                alert("Error de conexión con el servidor");
            } finally {
                btnProcesar.innerText = "ANALIZAR CARTERA";
                btnProcesar.disabled = false;
            }
        }

        function mostrarResultados(datos) {
            document.getElementById('statsCards').innerHTML = `
                <div class="stat-card"><h3>MOROSOS</h3><div class="value">${datos.total_apartamentos}</div></div>
                <div class="stat-card"><h3>TOTAL DEUDA</h3><div class="value">${formatear(datos.total_saldos_anteriores)}</div></div>
            `;
            
            let html = "";
            datos.apartamentos.forEach(a => {
                html += `<tr><td><strong>${a.apartamento}</strong></td><td class="money">${formatear(a.saldo_anterior)}</td><td class="money">${formatear(a.total_pagar)}</td></tr>`;
            });
            document.getElementById('tableBody').innerHTML = html;
            resultsSection.classList.add('active');
        }

        function formatear(v) { return new Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 }).format(v); }
    </script>
</body>
</html>
"""

def limpiar_valor_numerico(texto):
    """Limpia el texto y devuelve el valor. Si está en paréntesis, devuelve 0 o negativo."""
    if not texto or str(texto).strip() in ['', '-']:
        return 0
    
    texto_str = str(texto).strip()
    
    # IMPORTANTE: Si tiene paréntesis, lo tratamos como saldo a favor (negativo)
    es_negativo = False
    if '(' in texto_str and ')' in texto_str:
        es_negativo = True
    
    # Quitar símbolos
    texto_limpio = texto_str.replace('$', '').replace(',', '').replace('(', '').replace(')', '').replace(' ', '')
    
    try:
        valor = float(texto_limpio)
        return -valor if es_negativo else valor
    except:
        return 0

def extraer_datos_pdf(filepath):
    """Lógica principal de extracción y filtrado"""
    apartamentos = []
    
    try:
        with pdfplumber.open(filepath) as pdf:
            for page in pdf.pages:
                texto = page.extract_text()
                if not texto: continue
                
                lineas = texto.split('\n')
                apto_temp = None
                saldo_anter_temp = 0
                
                for linea in lineas:
                    # 1. Detectar Apartamento
                    if 'CASA / APTO' in linea or 'CASA/APTO' in linea:
                        match = re.search(r'(\d{4})', linea)
                        if match: apto_temp = match.group(1)
                    
                    # 2. Detectar Saldo Anterior
                    if 'Administracion Anterior' in linea:
                        # Extraer todos los números o formatos (xxx) de la línea
                        bloques = re.findall(r'\(?[\d,.]+\)?', linea)
                        if bloques:
                            saldo_anter_temp = limpiar_valor_numerico(bloques[0])
                    
                    # 3. Detectar Total y Guardar si cumple condición
                    if (linea.strip().startswith('T O T A L') or 'TOTAL ===>' in linea) and apto_temp:
                        bloques_total = re.findall(r'\(?[\d,.]+\)?', linea)
                        total_final = limpiar_valor_numerico(bloques_total[-1]) if bloques_total else 0
                        
                        # FILTRO CRÍTICO: Solo mayores a 1.000 (esto excluye negativos y ceros)
                        if saldo_anter_temp > 1000:
                            apartamentos.append({
                                'apartamento': apto_temp,
                                'saldo_anterior': saldo_anter_temp,
                                'total_pagar': total_final
                            })
                        
                        # Reset para el siguiente bloque/página
                        apto_temp = None
                        saldo_anter_temp = 0
                        
        return apartamentos
    except Exception as e:
        print(f"Error: {e}")
        return []

@app.route('/')
def home(): return render_template_string(HTML_TEMPLATE)

@app.route('/procesar_pdf', methods=['POST'])
def procesar():
    file = request.files['archivo']
    if not file: return jsonify({"error": "No hay archivo"}), 400
    
    path = os.path.join(app.config['UPLOAD_FOLDER'], secure_filename(file.filename))
    file.save(path)
    
    datos = extraer_datos_pdf(path)
    os.remove(path)
    
    if not datos:
        return jsonify({"error": "No se encontraron apartamentos con deuda > $1.000"}), 404
        
    return jsonify({
        "total_apartamentos": len(datos),
        "total_saldos_anteriores": sum(a['saldo_anterior'] for a in datos),
        "total_a_pagar": sum(a['total_pagar'] for a in datos),
        "apartamentos": datos
    })

if __name__ == '__main__':
    app.run(debug=True, port=5000)