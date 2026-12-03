##############################
# API de dons fictifs, lus dans donations.json.
# Elle joue le rôle du système de paiement d'Ubik : le pipeline y lit les dons à traiter
# donations.json contient des cas sales voulus : majuscules et espaces dans les e-mails, des personnes avec deux dons, une personne sans consentement.
# Ils servent à tester le nettoyage du pipeline. Ne pas les corriger dans donations.json.
# Lancement, accessible depuis la machine uniquement : python -m uvicorn fake_api.app:app --host 127.0.0.1 --port 8001
##############################
import datetime
import json
from pathlib import Path

from fastapi import FastAPI
from pydantic import BaseModel

DATA_FILE = Path(__file__).parent / "donations.json"
# Évite une fuite d'adresse IP vers un CDN et du code externe avec accès aux dons : /docs et /redoc désactivées
app = FastAPI(docs_url=None, redoc_url=None)


class Donation(BaseModel):
    donation_id: str
    name: str
    # Les e-mails arrivent au pipeline tels quels (string), cas sales compris
    email: str
    amount_cents: int
    donated_at: datetime.date
    email_marketing_consent: bool


@app.get("/donations", response_model=list[Donation])
def list_donations() -> list[Donation]:
    # Le fichier est relu à chaque requête : une modification des données s'applique sans redémarrer l'API.
    return [Donation(**d) for d in json.loads(DATA_FILE.read_text(encoding="utf-8"))]
