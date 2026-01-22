from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import requests
import sqlite3
import threading
import time

app = FastAPI()
templates = Jinja2Templates(directory="templates")

# --- Database setup ---
conn = sqlite3.connect("db.sqlite", check_same_thread=False)
c = conn.cursor()
c.execute("""CREATE TABLE IF NOT EXISTS filtres (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                marque TEXT,
                categorie TEXT,
                taille TEXT,
                prix_min REAL,
                prix_max REAL,
                mots_cles TEXT
            )""")
c.execute("""CREATE TABLE IF NOT EXISTS annonces_vues (
                id_vinted TEXT PRIMARY KEY
            )""")
conn.commit()

# --- Scraping ---
stop_bot = False

def surveiller_filtre(filtre):
    global stop_bot
    while not stop_bot:
        # Exemple de requête Vinted (JSON)
        url = "https://www.vinted.fr/api/v2/catalog/items"  # simplifié
        params = {
            "search_text": filtre['mots_cles'] or "",
            "brand_id": filtre['marque'] or "",
            "category_id": filtre['categorie'] or "",
            "size_id": filtre['taille'] or "",
            "price_from": filtre['prix_min'] or 0,
            "price_to": filtre['prix_max'] or 10000,
            "per_page": 20
        }
        headers = {
            "User-Agent": "Mozilla/5.0"
        }
        try:
            response = requests.get(url, params=params, headers=headers).json()
            items = response.get("items", [])
            for item in items:
                id_vinted = str(item["id"])
                c.execute("SELECT id_vinted FROM annonces_vues WHERE id_vinted=?", (id_vinted,))
                if not c.fetchone():
                    c.execute("INSERT INTO annonces_vues(id_vinted) VALUES(?)", (id_vinted,))
                    conn.commit()
        except Exception as e:
            print("Erreur:", e)
        time.sleep(7)  # refresh toutes les 7 secondes

# --- Routes ---
@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    c.execute("SELECT * FROM filtres")
    filtres = c.fetchall()
    return templates.TemplateResponse("index.html", {"request": request, "filtres": filtres})

@app.post("/ajouter_filtre")
async def ajouter_filtre(
    marque: str = Form(""),
    categorie: str = Form(""),
    taille: str = Form(""),
    prix_min: float = Form(0),
    prix_max: float = Form(10000),
    mots_cles: str = Form("")
):
    c.execute("INSERT INTO filtres(marque,categorie,taille,prix_min,prix_max,mots_cles) VALUES (?,?,?,?,?,?)",
              (marque,categorie,taille,prix_min,prix_max,mots_cles))
    conn.commit()
    return {"success": True}

@app.post("/start_bot")
async def start_bot():
    global stop_bot
    stop_bot = False
    c.execute("SELECT * FROM filtres")
    filtres = c.fetchall()
    for f in filtres:
        filtre = {
            "marque": f[1],
            "categorie": f[2],
            "taille": f[3],
            "prix_min": f[4],
            "prix_max": f[5],
            "mots_cles": f[6]
        }
        threading.Thread(target=surveiller_filtre, args=(filtre,)).start()
    return {"success": True}

@app.post("/stop_bot")
async def stop_bot_route():
    global stop_bot
    stop_bot = True
    return {"success": True}

@app.get("/annonces")
async def get_annonces():
    c.execute("SELECT id_vinted FROM annonces_vues ORDER BY id_vinted DESC")
    annonces = c.fetchall()
    return {"annonces": [a[0] for a in annonces]}
