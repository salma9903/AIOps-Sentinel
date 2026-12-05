"""Moteur d'analyse d'incidents par LLM.

Interface indépendante du fournisseur : demo (sans API), gemini ou groq.
En cas d'erreur API, on bascule automatiquement sur le mode démo pour que
la démonstration ne tombe jamais.
"""
import requests

from config import LLM_API_KEY, LLM_MODEL, LLM_PROVIDER, METRIC_LABELS
from llm_engine.prompts import ASSISTANT_PROMPT, INCIDENT_PROMPT, SYSTEM_PROMPT

DEFAULT_MODELS = {"gemini": "gemini-2.0-flash", "groq": "llama-3.3-70b-versatile"}


# ---------------------------------------------------------------- fournisseurs
def _call_gemini(prompt, model):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2},
    }
    r = requests.post(url, params={"key": LLM_API_KEY}, json=body, timeout=60)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def _call_groq(prompt, model):
    r = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {LLM_API_KEY}"},
        json={"model": model, "temperature": 0.2,
              "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                           {"role": "user", "content": prompt}]},
        timeout=60,
    )
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


class LLMClient:
    def __init__(self, provider=LLM_PROVIDER):
        self.provider = provider if (provider in DEFAULT_MODELS and LLM_API_KEY) else "demo"
        self.model = LLM_MODEL or DEFAULT_MODELS.get(self.provider, "rule-based")
        self.last_error = None

    def generate(self, prompt):
        """Renvoie le texte du LLM, ou None en mode démo / en cas d'erreur."""
        if self.provider == "demo":
            return None
        try:
            fn = _call_gemini if self.provider == "gemini" else _call_groq
            return fn(prompt, self.model)
        except Exception as e:  # réseau, quota, clé invalide...
            self.last_error = str(e)
            return None


# ---------------------------------------------------------------- mode démo
def _demo_analysis(inc, baseline):
    p, m = inc["peak"], set(inc["abnormal_metrics"])
    overload = p["cpu_usage"] >= 85 or p["memory_usage"] >= 85
    network = p["packet_loss"] >= 2 or p["latency_ms"] >= 150 or "bandwidth_mbps" in m
    kind = ("surcharge de ressources combinée à une dégradation réseau" if overload and network
            else "surcharge de ressources" if overload
            else "dégradation des performances réseau" if network
            else "comportement inhabituel des métriques")

    facts = [f"- **{METRIC_LABELS[k]}** : {p[k]} (référence ≈ {round(float(baseline[k]), 1)})"
             for k in ["cpu_usage", "memory_usage", "latency_ms", "packet_loss", "bandwidth_mbps"]
             if k in m] or ["- Aucune métrique isolée très éloignée de la référence : "
                            "c'est la combinaison des valeurs qui est inhabituelle."]
    causes, impact, reco, cmds = [], [], [], []
    if overload:
        causes += ["Processus consommateur de CPU/RAM (job batch, boucle applicative, fuite mémoire)",
                   "Pic de charge utilisateur ou ressources sous-dimensionnées"]
        impact += ["Temps de réponse applicatifs dégradés, risque de saturation mémoire (OOM)"]
        reco += ["Identifier les processus les plus consommateurs",
                 "Vérifier les déploiements ou tâches planifiées récents",
                 "Envisager un scaling horizontal/vertical si la charge est légitime"]
        cmds += ["top -o %CPU", "ps aux --sort=-%mem | head", "free -h", "vmstat 1 5",
                 "journalctl -p err --since '1 hour ago'"]
    if network:
        causes += ["Congestion réseau ou saturation d'un lien",
                   "Problème sur un équipement intermédiaire (routeur, interface en erreur)"]
        impact += ["Lenteurs et timeouts pour les utilisateurs, retransmissions TCP"]
        reco += ["Mesurer la latence et la perte sur le chemin réseau",
                 "Contrôler les erreurs/drops sur les interfaces",
                 "Analyser les flux dominants (trafic anormal, sauvegarde, DDoS)"]
        cmds += ["ping -c 20 <gateway>", "mtr -rwc 50 <destination>", "ip -s link",
                 "ss -s", "iftop -i <interface>"]
    if not causes:
        causes = ["Variation inhabituelle sans cause évidente dans les métriques disponibles"]
        impact = ["Impact incertain : surveiller l'évolution"]
        reco = ["Corréler avec les logs applicatifs et système sur la même période"]
        cmds = ["journalctl --since '<début incident>'"]

    bullet = lambda xs: "\n".join(f"- {x}" for x in xs)
    return f"""### 1. Description de l'incident
Le moteur ML a détecté **{inc['n_points']} mesures anormales** sur **{inc['device']}**
entre {inc['start_time']} et {inc['end_time']} (score minimal {inc['min_score']}).
Le profil observé évoque une **{kind}**.

### 2. Métriques anormales (faits observés)
{chr(10).join(facts)}

### 3. Causes possibles (hypothèses)
{bullet(causes)}

*Ces causes sont des hypothèses : aucune n'est confirmée par les données disponibles.*

### 4. Impact potentiel
{bullet(impact)}

### 5. Recommandations de troubleshooting
{bullet(reco)}

### 6. Commandes de diagnostic (à exécuter manuellement)
```bash
{chr(10).join(cmds)}
```
"""


def _demo_assistant(question, incidents):
    q = question.lower()
    if not incidents:
        return "Aucun incident n'est enregistré pour le moment : l'infrastructure semble normale."
    last = incidents[0]
    if any(w in q for w in ["combien", "how many", "nombre"]):
        return f"{len(incidents)} incident(s) enregistré(s). Le plus récent concerne {last['device']}."
    if any(w in q for w in ["latence", "latency"]):
        lat = [i for i in incidents if "latency_ms" in i["abnormal_metrics"]]
        if not lat:
            return "Aucun incident récent ne présente de latence anormale."
        i = lat[0]
        return (f"Sur {i['device']}, la latence a atteint {i['peak']['latency_ms']} ms avec "
                f"{i['peak']['packet_loss']} % de perte. Hypothèses : congestion réseau, "
                "équipement intermédiaire en difficulté, ou surcharge du serveur qui ralentit "
                "le traitement des paquets. À vérifier avec ping/mtr et les compteurs d'interface.")
    if any(w in q for w in ["first", "d'abord", "en premier", "priorit"]):
        worst = min(incidents, key=lambda i: i["min_score"])
        return (f"Commence par {worst['device']} (incident du {worst['start_time']}), qui a le "
                f"score d'anomalie le plus bas ({worst['min_score']}). Métriques en cause : "
                f"{', '.join(worst['abnormal_metrics']) or 'combinaison de métriques'}.")
    return (f"Le dernier incident ({last['device']}, {last['start_time']}) a été détecté par "
            "Isolation Forest car la combinaison des métriques s'écarte du comportement normal "
            f"appris. Métriques en cause : {', '.join(last['abnormal_metrics']) or 'combinaison'}. "
            "Ouvre l'onglet AI Incident Analysis pour le détail.")


# ---------------------------------------------------------------- API publique
class IncidentAnalyzer:
    def __init__(self, baseline, provider=LLM_PROVIDER):
        self.client = LLMClient(provider)
        self.baseline = baseline  # médianes "normales" fournies par le détecteur

    @property
    def mode(self):
        return f"{self.client.provider} ({self.client.model})"

    def build_prompt(self, inc):
        base = "\n".join(f"- {METRIC_LABELS[k]} : {round(float(v), 1)}"
                         for k, v in self.baseline.items())
        return INCIDENT_PROMPT.format(
            device=inc["device"], start_time=inc["start_time"], end_time=inc["end_time"],
            n_points=inc["n_points"], min_score=inc["min_score"],
            abnormal_metrics=", ".join(inc["abnormal_metrics"]) or "combinaison de métriques",
            baseline=base, **inc["peak"])

    def analyze(self, incident):
        text = self.client.generate(self.build_prompt(incident))
        return text or _demo_analysis(incident, self.baseline)

    def ask(self, question, incidents, metrics_summary=""):
        ctx_lines = [metrics_summary] + [
            f"- [{i['status']}] {i['device']} {i['start_time']}→{i['end_time']} | "
            f"score {i['min_score']} | métriques: {', '.join(i['abnormal_metrics'])} | "
            f"pics: {i['peak']}" for i in incidents[:15]]
        prompt = ASSISTANT_PROMPT.format(context="\n".join(ctx_lines), question=question)
        return self.client.generate(prompt) or _demo_assistant(question, incidents)
