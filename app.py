"""
FactureIA — application Flask.

Déclare les pages (accueil, création, vérification) et deux routes API :
- /api/extract-lines : transforme une description libre en lignes de facture (Gemini)
- /api/generate-pdf  : génère le PDF final à partir des données validées par l'utilisateur

Toute la logique sensible (clé API, calculs de totaux, génération PDF) reste
côté serveur.
"""

import os
import logging
from datetime import date

from flask import Flask, render_template, request, jsonify, send_file
from dotenv import load_dotenv

from services.gemini_service import (
    extract_invoice_lines,
    GeminiConfigError,
    GeminiRequestError,
    GeminiResponseError,
)
from services.pdf_service import build_invoice_pdf

load_dotenv()


def check_gemini_config():
    """Vérifie que la clé Gemini est bien chargée depuis .env."""
    api_key = os.environ.get("GEMINI_API_KEY")

    print("\n" + "=" * 50)
    print("   MANUSCRIPT ANALYZER — Vérification")
    print("=" * 50)

    if not api_key:
        print("❌ GEMINI_API_KEY introuvable dans .env")
        print("   Vérifie que ton fichier .env contient :")
        print("   GEMINI_API_KEY=ta_cle_api")
        print("=" * 50 + "\n")
        return False

    print("✅ GEMINI_API_KEY détectée")
    print(f"   Clé chargée : {api_key[:6]}...{api_key[-4:]}")
    print(
        "   Modèle :",
        os.environ.get("GEMINI_MODEL", "gemini-3.6-flash")
    )
    print("=" * 50 + "\n")

    return True


check_gemini_config()

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("facture_ia")

MIN_DESCRIPTION_LENGTH = 15


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/create")
def create_page():
    return render_template("create.html")


@app.route("/review")
def review_page():
    return render_template("review.html")


# --------------------------------------------------------------------------
# API — extraction des lignes via Gemini
# --------------------------------------------------------------------------

@app.route("/api/extract-lines", methods=["POST"])
def api_extract_lines():
    payload = request.get_json(silent=True) or {}
    description = (payload.get("description") or "").strip()

    if not description:
        return jsonify({
            "error": "empty_description",
            "message": "Veuillez décrire la prestation avant de lancer la génération."
        }), 400

    if len(description) < MIN_DESCRIPTION_LENGTH:
        return jsonify({
            "error": "description_too_short",
            "message": "La description est trop courte pour être analysée correctement."
        }), 400

    try:
        result = extract_invoice_lines(description)
        return jsonify({"data": result}), 200

    except GeminiConfigError:
        logger.exception("Erreur de configuration Gemini")
        return jsonify({
            "error": "config_error",
            "message": "Le service de génération n'est pas correctement configuré. Veuillez contacter l'administrateur."
        }), 500

    except GeminiRequestError:
        logger.exception("Erreur réseau lors de l'appel à Gemini")
        return jsonify({
            "error": "network_error",
            "message": "Une erreur réseau est survenue. Veuillez réessayer dans quelques instants."
        }), 502

    except GeminiResponseError:
        logger.exception("Réponse Gemini invalide")
        return jsonify({
            "error": "invalid_response",
            "message": "La génération n'a pas pu être finalisée. Veuillez réessayer dans quelques instants."
        }), 502

    except Exception:
        logger.exception("Erreur inattendue pendant l'extraction")
        return jsonify({
            "error": "server_error",
            "message": "Une erreur est survenue. Veuillez réessayer dans quelques instants."
        }), 500


# --------------------------------------------------------------------------
# API — génération du PDF final
# --------------------------------------------------------------------------

@app.route("/api/generate-pdf", methods=["POST"])
def api_generate_pdf():
    payload = request.get_json(silent=True) or {}

    emetteur = payload.get("emetteur") or {}
    client = payload.get("client") or {}
    lignes = payload.get("lignes") or []
    tva_taux = payload.get("tva_taux")
    remise_pourcentage = payload.get("remise_pourcentage") or 0
    numero_facture = (payload.get("numero_facture") or "").strip()
    date_facture = (payload.get("date_facture") or "").strip() or date.today().isoformat()
    date_prestation = (payload.get("date_prestation") or "").strip()
    conditions_paiement = (payload.get("conditions_paiement") or "").strip()

    if not emetteur.get("nom"):
        return jsonify({"error": "missing_emitter", "message": "Le nom de l'émetteur est obligatoire."}), 400
    if not client.get("nom"):
        return jsonify({"error": "missing_client", "message": "Le nom du client est obligatoire."}), 400
    if not lignes:
        return jsonify({"error": "missing_lines", "message": "Ajoutez au moins une ligne à la facture."}), 400
    if not numero_facture:
        return jsonify({"error": "missing_number", "message": "Le numéro de facture est obligatoire."}), 400

    try:
        tva_taux = float(tva_taux) if tva_taux not in (None, "") else 0.0
    except (TypeError, ValueError):
        tva_taux = 0.0

    try:
        remise_pourcentage = float(remise_pourcentage)
    except (TypeError, ValueError):
        remise_pourcentage = 0.0

    clean_lines = []
    total_ht = 0.0
    for l in lignes:
        try:
            quantite = float(l.get("quantite", 0))
            prix_unitaire = float(l.get("prix_unitaire", 0))
        except (TypeError, ValueError):
            continue
        designation = (l.get("designation") or "").strip()
        if not designation or quantite <= 0:
            continue
        montant = round(quantite * prix_unitaire, 2)
        total_ht += montant
        clean_lines.append({
            "designation": designation,
            "quantite": quantite,
            "unite": (l.get("unite") or "").strip(),
            "prix_unitaire": prix_unitaire,
            "montant": montant,
        })

    if not clean_lines:
        return jsonify({"error": "missing_lines", "message": "Ajoutez au moins une ligne valide à la facture."}), 400

    remise_montant = round(total_ht * (remise_pourcentage / 100), 2) if remise_pourcentage else 0.0
    total_ht_apres_remise = round(total_ht - remise_montant, 2)
    total_tva = round(total_ht_apres_remise * (tva_taux / 100), 2) if tva_taux else 0.0
    total_ttc = round(total_ht_apres_remise + total_tva, 2)

    invoice = {
        "numero_facture": numero_facture,
        "date_facture": date_facture,
        "date_prestation": date_prestation,
        "emetteur": emetteur,
        "client": client,
        "lignes": clean_lines,
        "tva_taux": tva_taux,
        "tva_non_applicable": tva_taux == 0,
        "remise_pourcentage": remise_pourcentage,
        "remise_montant": remise_montant,
        "total_ht": round(total_ht, 2),
        "total_ht_apres_remise": total_ht_apres_remise,
        "total_tva": total_tva,
        "total_ttc": total_ttc,
        "conditions_paiement": conditions_paiement,
    }

    try:
        pdf_io = build_invoice_pdf(invoice)
    except Exception:
        logger.exception("Erreur lors de la génération du PDF")
        return jsonify({
            "error": "pdf_error",
            "message": "Une erreur est survenue pendant la génération du PDF. Veuillez réessayer."
        }), 500

    filename = f"facture-{numero_facture}.pdf".replace(" ", "-")
    return send_file(
        pdf_io,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )


# --------------------------------------------------------------------------
# Gestion des erreurs
# --------------------------------------------------------------------------

@app.errorhandler(404)
def not_found(_e):
    return render_template("index.html"), 404


@app.errorhandler(500)
def server_error(_e):
    return jsonify({"error": "server_error", "message": "Une erreur est survenue. Veuillez réessayer."}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
