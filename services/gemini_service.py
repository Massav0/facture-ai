"""
Service dédié à l'API Gemini : transforme une description en langage naturel
d'une prestation en lignes de facture structurées. N'invente jamais de
prestation non mentionnée par l'utilisateur.
"""

import os
import json

import requests

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.6-flash")
GEMINI_ENDPOINT = (
    f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
)
REQUEST_TIMEOUT = 30


class GeminiConfigError(Exception):
    pass


class GeminiRequestError(Exception):
    pass


class GeminiResponseError(Exception):
    pass


SYSTEM_INSTRUCTION = """Tu es un assistant de facturation pour des indépendants et petites \
entreprises françaises. Tu reçois une description en langage naturel d'une prestation ou \
d'une vente, et tu dois la transformer en lignes de facture structurées, claires et \
professionnelles.

Règles strictes :
- N'invente JAMAIS de prestation, quantité ou prix qui ne figure pas dans le texte fourni.
- Reformule les désignations de façon professionnelle et concise, sans changer leur sens.
- Si un taux de TVA est explicitement mentionné, renvoie-le en pourcentage (ex. 20). Sinon, \
renvoie null — ne suppose jamais un taux par défaut.
- Si une remise globale est mentionnée (pourcentage ou montant), renvoie-la. Sinon null.
- Si une information est ambiguë ou manquante (prix, quantité), signale-le dans le champ \
"notes" plutôt que de l'inventer.
- Réponds exclusivement en français, uniquement avec un objet JSON valide conforme au schéma \
demandé, sans texte avant/après ni balises markdown."""

RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "lignes": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "designation": {"type": "STRING"},
                    "quantite": {"type": "NUMBER"},
                    "unite": {"type": "STRING"},
                    "prix_unitaire": {"type": "NUMBER"},
                },
                "required": ["designation", "quantite", "prix_unitaire"],
            },
        },
        "remise_globale_pourcentage": {"type": "NUMBER", "nullable": True},
        "taux_tva_detecte": {"type": "NUMBER", "nullable": True},
        "notes": {"type": "STRING"},
    },
    "required": ["lignes", "notes"],
}


def _build_prompt(description):
    return (
        "Description de la prestation ou de la vente à structurer :\n"
        f"\"\"\"\n{description}\n\"\"\"\n\n"
        "Produis le JSON des lignes de facture correspondant strictement à ce texte."
    )


def extract_invoice_lines(description):
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise GeminiConfigError("GEMINI_API_KEY is not set")

    body = {
        "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": [{"role": "user", "parts": [{"text": _build_prompt(description)}]}],
        "generationConfig": {
            "temperature": 0.2,
            "response_mime_type": "application/json",
            "response_schema": RESPONSE_SCHEMA,
        },
    }

    try:
        response = requests.post(
            GEMINI_ENDPOINT, params={"key": api_key}, json=body, timeout=REQUEST_TIMEOUT
        )
    except requests.RequestException as exc:
        raise GeminiRequestError(str(exc)) from exc

    if response.status_code in (401, 403):
        raise GeminiConfigError(f"Gemini auth error: {response.status_code}")
    if response.status_code >= 400:
        raise GeminiRequestError(f"Gemini HTTP error: {response.status_code} — {response.text[:300]}")

    try:
        payload = response.json()
        candidates = payload.get("candidates") or []
        if not candidates:
            raise GeminiResponseError("No candidates returned by Gemini")
        parts = candidates[0].get("content", {}).get("parts", [])
        raw_text = "".join(p.get("text", "") for p in parts).strip()
        if not raw_text:
            raise GeminiResponseError("Empty text returned by Gemini")
        data = json.loads(raw_text)
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        raise GeminiResponseError(str(exc)) from exc

    lignes = []
    for l in data.get("lignes") or []:
        try:
            lignes.append({
                "designation": str(l.get("designation", "")).strip() or "Prestation",
                "quantite": float(l.get("quantite", 1)),
                "unite": str(l.get("unite", "") or "").strip(),
                "prix_unitaire": float(l.get("prix_unitaire", 0)),
            })
        except (TypeError, ValueError):
            continue

    return {
        "lignes": lignes,
        "remise_globale_pourcentage": data.get("remise_globale_pourcentage"),
        "taux_tva_detecte": data.get("taux_tva_detecte"),
        "notes": data.get("notes", ""),
    }
