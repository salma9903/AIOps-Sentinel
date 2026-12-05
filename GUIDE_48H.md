# Guide pas à pas — AIOps Sentinel en 48 heures

Le code est déjà complet et testé. Ton travail : **le faire tourner, le comprendre
module par module, le personnaliser, et préparer la démo + la défense**.
Règle d'or : à la fin de chaque étape, tout doit fonctionner, puis tu fais un `git commit`.

---

## JOUR 1 — Comprendre et faire tourner le cœur du système

### Étape 1 · Environnement (1 h)
```bash
cd AIOps-Sentinel
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
git init && git add . && git commit -m "Initial structure"
```
Crée le dépôt GitHub et pousse. Vérifie que `.env` n'apparaît PAS dans `git status`.

✅ Point de contrôle : `python -m pytest -q` affiche `4 passed`.

### Étape 2 · Les données (2 h) — `data_generator/generate_metrics.py`
```bash
python -m data_generator.generate_metrics
```
Ouvre `data/infrastructure_metrics.csv` dans Excel / VS Code.
À comprendre :
- 4 équipements × 2000 minutes = 8000 lignes.
- Les 3 scénarios (`normal`, `resource_overload`, `network_degradation`).
- Pourquoi `scenario_label` est dans un fichier **séparé** (data leakage).
- Le cycle sinusoïdal = charge jour/nuit, pour que le « normal » ne soit pas plat.

Exercice : change `n_incidents` ou les plages, régénère, observe.

### Étape 3 · Prétraitement (1 h) — `preprocessing/data_processor.py`
À comprendre : interpolation par équipement, bornes physiques, et surtout
`cpu_change` / `latency_change` calculées **par équipement** (`groupby("device").diff()`),
sinon on comparerait le CPU d'un serveur à celui d'un autre.

### Étape 4 · Machine Learning (3 h) — `ml_engine/` ⭐ le plus important
```bash
python train.py
python -m ml_engine.model_evaluation
```
À comprendre et savoir expliquer :
- **Isolation Forest** : arbres aléatoires qui coupent les données ; une anomalie est
  isolée en peu de coupes → chemin court → score bas.
- `predict()` → 1 normal / -1 anomalie ; `decision_function()` → score (pas une probabilité).
- `StandardScaler` dans un `Pipeline` : met les métriques à la même échelle (sinon le
  débit en centaines de Mbps écraserait la perte de paquets en %).
- `contamination` : hypothèse de proportion d'anomalies. Regarde le tableau produit :
  0.03 → recall bas, 0.10 → precision basse. Tu as choisi 0.06 **parce que** c'est le
  meilleur F1 : c'est un argument à donner au jury.
- `explain_row` : quelles métriques sont loin de la normale (médiane / IQR) → objectif 4.
- `group_incidents` : des points anormaux consécutifs = 1 incident ; un point isolé = bruit.

✅ Point de contrôle : F1 ≈ 0.95, tu sais dessiner la matrice de confusion au tableau.

### Étape 5 · LLM (2 h) — `llm_engine/`
1. Lis `prompts.py` : les règles anti-hallucination (faits vs hypothèses).
2. Crée une clé gratuite (Gemini via Google AI Studio, ou Groq), puis dans `.env` :
   `LLM_PROVIDER=gemini` (ou `groq`) et `LLM_API_KEY=...`.
3. Si le nom du modèle par défaut a changé chez le fournisseur, mets le bon dans `LLM_MODEL`.
4. Teste :
```bash
python -c "from ml_engine.anomaly_detector import AnomalyDetector, group_incidents; from preprocessing.data_processor import *; from config import *; from llm_engine.incident_analyzer import IncidentAnalyzer; d=AnomalyDetector.load(); inc=group_incidents(d.detect(add_features(load_metrics(METRICS_FILE))))[0]; a=IncidentAnalyzer(d.baseline['median']); print(a.mode); print(a.analyze(inc))"
```
À comprendre : l'interface est indépendante du fournisseur, et le **mode démo** garantit
que la démo marche même sans Internet le jour J.

---

## JOUR 2 — Dashboard, démo, défense

### Étape 6 · Dashboard (3 h) — `app.py` + `dashboard/`
```bash
streamlit run app.py
```
Parcours les 5 pages. À comprendre :
- `st.session_state` garde l'état entre les clics (collecteur, historique, chat).
- `@st.cache_resource` : le modèle n'est chargé/entraîné qu'une fois.
- Le bouton « Déclencher l'incident » = collecte → features → ML → incident → LLM → SQLite.
  C'est **tout le pipeline** en un clic.

Personnalise (ça rend le projet à toi) : couleurs, logo, un KPI en plus, la langue.

### Étape 7 · Historique (1 h) — `storage/incident_history.py`
SQLite, contrainte `UNIQUE(device, start_time)` pour éviter les doublons, statuts
open → acknowledged → resolved, export CSV + rapport Markdown.

### Étape 8 · Répéter la démo (2 h)
Suis le scénario du README 5 fois de suite, chronomètre (cible : 5 minutes).
Fais des captures d'écran et un GIF pour le README GitHub.
Prévois le plan B : `LLM_PROVIDER=demo` si le Wi-Fi tombe.

### Étape 9 · Bonus si tu as du temps (Docker)
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0"]
```

### Étape 10 · Préparer la défense (2 h)
Questions probables et éléments de réponse :

| Question | Réponse courte |
|---|---|
| Pourquoi Isolation Forest et pas un modèle supervisé ? | En production on n'a presque jamais d'incidents étiquetés ; IF apprend le « normal » sans labels, rapide, multivarié. |
| Comment évaluez-vous un modèle non supervisé ? | Avec les labels des scénarios simulés, gardés à part : precision, recall, F1, FPR, matrice de confusion. |
| Vos scores sont presque parfaits, c'est suspect ? | Oui, car les anomalies simulées sont nettes. Sur données réelles ce serait plus bas ; c'est pourquoi la V3 vise Node Exporter. |
| Que se passe-t-il si le LLM hallucine ? | Il ne détecte rien : il reçoit uniquement les faits du ML, le prompt impose faits vs hypothèses, et l'humain décide. |
| Pourquoi pas un seuil fixe (CPU > 90 %) ? | Un seuil ne voit pas les combinaisons inhabituelles ni les hausses brutales ; IF regarde toutes les métriques ensemble. |
| Le score d'anomalie est-il une probabilité de panne ? | Non, c'est une mesure de rareté relative. |
| Sécurité ? | Clé API dans `.env` ignoré par Git, aucune donnée sensible envoyée au LLM. |
| Limites ? | Données simulées, un modèle global pour tous les équipements, pas de saisonnalité long terme, pas de logs. |
| Évolutions ? | Prometheus/Grafana, Node Exporter, Docker/AWS, prévision temporelle, RAG sur les logs. |

---

## Planning récapitulatif

| Bloc | Durée | Livrable |
|---|---|---|
| J1 matin | 4 h | Environnement + données + prétraitement compris |
| J1 après-midi | 5 h | ML entraîné, évalué, compris ; LLM connecté |
| J2 matin | 4 h | Dashboard personnalisé + historique |
| J2 après-midi | 4 h | Démo répétée, README avec captures, défense préparée |
