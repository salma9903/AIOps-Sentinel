# 🛰️ AIOps Sentinel

**AI-Powered Network & Cloud Infrastructure Monitoring and Incident Analysis**

Plateforme d'observabilité intelligente qui combine :
- **Monitoring** de métriques Cloud et réseau (CPU, RAM, latence, perte de paquets, débit)
- **Détection d'anomalies par Machine Learning** (Isolation Forest, non supervisé)
- **Analyse d'incidents par LLM** (explication, hypothèses, recommandations, commandes)
- **Dashboard interactif** Streamlit + Plotly, avec assistant IA et historique

## Architecture

```
Infrastructure simulée ──> Metrics Collector ──> Data Processing ──> Isolation Forest
 (4 équipements)            (monitoring/)        (preprocessing/)     (ml_engine/)
                                                                           │
                                                                  Anomalie ?│
                                                    ┌─── Non : monitoring normal
                                                    └─── Oui : regroupement en incident
                                                                  │
                          Streamlit Dashboard <── LLM Analysis Engine <──┘
                          (dashboard/)            (llm_engine/)
                                │
                          Incident History (SQLite, storage/)
```

**Séparation des rôles** : le ML détecte (faits statistiques), le LLM explique
(hypothèses), l'administrateur décide. Le LLM ne déclare jamais seul un incident.

## Installation

```bash
python -m venv venv
venv\Scripts\activate          # Windows  (Linux/Mac : source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env         # Linux/Mac : cp .env.example .env
```

## Lancement

```bash
python train.py                # génère les données, entraîne, évalue, sauvegarde le modèle
streamlit run app.py           # ouvre le dashboard
python -m pytest -q            # tests
python -m ml_engine.model_evaluation   # comparer plusieurs valeurs de contamination
```

`app.py` génère les données et entraîne le modèle automatiquement s'ils n'existent pas.

## Démonstration (scénario cible)

1. Ouvrir **Overview** : 4 équipements supervisés, état global.
2. Barre latérale → scénario « Surcharge CPU + dégradation réseau », cible `Cloud-Server-01`
   → **Déclencher l'incident**.
3. Le ML détecte l'anomalie (Overview passe en « Dégradé », points rouges dans Monitoring).
4. **AI Incident Analysis** : analyse générée automatiquement (description, faits,
   hypothèses, impact, recommandations, commandes de diagnostic).
5. Changer le statut (open → acknowledged → resolved), exporter le rapport.
6. **AI Assistant** : « What should I investigate first? ».

## Mode LLM

| `LLM_PROVIDER` | Comportement |
|---|---|
| `demo` | Analyse à base de règles, aucune API (démo sans Internet) |
| `gemini` | API Google Gemini (`LLM_API_KEY`) |
| `groq` | API Groq, compatible OpenAI (`LLM_API_KEY`) |

En cas d'erreur API, bascule automatique sur `demo`. Seules des métriques
simulées sont envoyées au LLM : jamais de logs sensibles ni de secrets.

## Résultats ML (données simulées, contamination = 0.06)

| Precision | Recall | F1 | False Positive Rate |
|---|---|---|---|
| 0.915 | 1.0 | 0.955 | 0.005 |

Les labels de scénario sont stockés à part (`data/test_scenarios.csv`) et ne sont
jamais donnés au modèle (pas de data leakage). Ces scores sont élevés parce que
les anomalies simulées sont nettes : sur des données réelles, ils seraient plus bas.

## Structure

```
app.py                     Point d'entrée Streamlit
config.py                  Configuration centrale
train.py                   Pipeline hors dashboard
data_generator/            Générateur de métriques synthétiques (3 scénarios)
monitoring/                Collecteur (remplaçable par Prometheus)
preprocessing/             Nettoyage + features (cpu_change, latency_change)
ml_engine/                 Isolation Forest, regroupement en incidents, évaluation
llm_engine/                Prompts + client LLM multi-fournisseur + mode démo
dashboard/                 Pages Overview, Monitoring, Incidents, Assistant, Evaluation
storage/                   Historique SQLite
tests/                     Tests pytest
```

## Lancement avec Docker

```bash
cp .env.example .env        # puis renseigner LLM_PROVIDER et LLM_API_KEY
docker compose up --build
```
Ouvrir http://localhost:8501. La clé API est injectée au lancement (`env_file`)
et n'est jamais copiée dans l'image (`.dockerignore`).

## Évolutions

V2 Prometheus + Grafana · V3 Node Exporter (collecte Linux réelle) · V4 Docker + AWS ·
V5 prédiction temporelle · V6 analyse de logs avec RAG et corrélation multi-incidents.
