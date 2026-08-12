# FactureIA

FactureIA est une application web qui permet à un indépendant ou une petite
entreprise de décrire une prestation en langage naturel — *« 3 jours de
développement web à 450€/jour, 1 logo à 200€, remise de 10% »* — et d'obtenir
automatiquement des lignes de facture structurées, vérifiables et modifiables,
avant de télécharger un PDF de facture conforme.

L'IA ne génère jamais de facture définitive sans relecture humaine : toutes
les lignes restent éditables avant l'export PDF.

## Fonctionnalités

- Landing page présentant le produit et son fonctionnement.
- Formulaire de création : émetteur, client, informations de facturation +
  description libre de la prestation.
- Extraction automatique des lignes de facture par l'IA (désignation,
  quantité, prix unitaire, TVA et remise si mentionnées).
- Écran de vérification avec tableau de lignes entièrement éditable
  (ajout/suppression/modification) et calcul des totaux en temps réel.
- Génération d'un PDF de facture incluant les mentions légales obligatoires
  en France (numéro, SIRET, TVA ou mention de non-applicabilité, pénalités
  de retard, indemnité forfaitaire de recouvrement).
- Expérience entièrement responsive (mobile, tablette, desktop).
- Icônes [Lucide](https://lucide.dev) exclusivement.
- Aucune clé API exposée côté client.

## Technologies

- **Backend** : Python, Flask, Jinja2
- **Frontend** : HTML5, CSS3, JavaScript vanilla (aucun framework, aucune étape de build)
- **IA** : API Gemini (Free Tier)
- **PDF** : fpdf2 (bibliothèque 100% Python, aucune dépendance système)
- **Déploiement** : Render (Web Service Python natif), Gunicorn

## Structure du projet

```text
facture-ia/
├── app.py                       # Routes Flask + APIs /api/extract-lines et /api/generate-pdf
├── services/
│   ├── gemini_service.py        # Extraction des lignes de facture via Gemini
│   └── pdf_service.py           # Génération du PDF (fpdf2, dessin direct)
├── templates/
│   └── base.html, index.html, create.html, review.html   # Pages de l'application
├── static/
│   ├── css/style.css
│   ├── js/app.js
│   └── fonts/                   # DejaVu Sans (embarquée pour un rendu Unicode fiable partout)
├── requirements.txt
├── render.yaml
├── .env.example
└── .gitignore
```

## Installation locale

```bash
git clone <url-du-repository>
cd facture-ia
python -m venv venv
source venv/bin/activate   # Windows : venv\Scripts\activate
pip install -r requirements.txt
```

Aucune bibliothèque système n'est nécessaire : `fpdf2` est une dépendance
Python pure, l'installation fonctionne à l'identique sur Windows, macOS,
Linux et Render.

Créez un fichier `.env` à partir de `.env.example` :

```text
GEMINI_API_KEY=votre_cle_api
```

Une clé API Gemini gratuite est disponible sur
[Google AI Studio](https://aistudio.google.com/app/apikey).

### Lancement local

```bash
python app.py
```

L'application est accessible sur `http://localhost:5000`.

## Déploiement sur Render

1. Poussez ce repository sur GitHub.
2. Sur [Render](https://render.com), cliquez sur **New → Blueprint** et
   sélectionnez ce repository. Le fichier `render.yaml` configure
   automatiquement un **Web Service Python natif** (`pip install -r
   requirements.txt` puis `gunicorn app:app`) — aucun Docker, aucune
   compilation nécessaire.
3. Dans l'onglet **Environment**, ajoutez la variable `GEMINI_API_KEY` avec
   votre clé (jamais écrite dans `render.yaml` ni versionnée).
4. Déployez.

## Sécurité

- `GEMINI_API_KEY` est lue exclusivement côté serveur
  (`services/gemini_service.py`) et n'est jamais transmise au navigateur.
- `.env` est exclu du contrôle de version via `.gitignore`.
- Les erreurs affichées à l'utilisateur sont des messages génériques ;
  aucun traceback Python n'est exposé.

## Avertissement

FactureIA est un outil d'assistance à la rédaction de factures. Il ne
constitue pas un conseil comptable ou fiscal ; vérifiez toujours les
mentions légales et taux applicables à votre situation avant l'envoi d'une
facture.
