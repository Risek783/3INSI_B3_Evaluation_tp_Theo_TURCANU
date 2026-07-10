"""
Frontend web de la bactérie.

Rôle :
  - garde l'état courant de LA bactérie (volume, état, last_change_ts)
    en mémoire du process (v1 : une seule bactérie ; la persistance
    multi-bactéries est traitée dans la partie Evolution) ;
  - appelle en gRPC le pod correspondant à l'état courant pour appliquer
    la transition de volume (la règle des 10s vit côté pod) ;
  - fait respecter les contraintes de passage d'un état à l'autre ;
  - sert une page HTML minimale : état + volume + boutons de transition.

Les adresses gRPC des pods-états sont injectées par variables
d'environnement (Services Kubernetes).
"""
import os
import time

import grpc
from flask import Flask, jsonify, render_template_string

import bacterie_pb2
import bacterie_pb2_grpc

app = Flask(__name__)

# Adresses gRPC des états (host:port des Services k8s).
TARGETS = {
    "stable": os.environ.get("STABLE_ADDR", "localhost:50051"),
    "hypertrophie": os.environ.get("HYPER_ADDR", "localhost:50052"),
    "atrophie": os.environ.get("ATRO_ADDR", "localhost:50053"),
    "impasse": os.environ.get("IMPASSE_ADDR", "localhost:50054"),
}

# Transitions autorisées (source -> destinations demandables par l'UI).
ALLOWED = {
    "stable": {"hypertrophie", "atrophie"},
    "hypertrophie": {"stable"},
    "atrophie": {"stable", "impasse"},
    "impasse": set(),  # terminal
}

VIABILITY_THRESHOLD = 0.001  # cohérent avec le pod atrophie

# État courant de la bactérie. Départ : stable, volume 1 m3.
state = {"volume": 1.0, "state": "stable", "last_change_ts": 0.0}


def call_state(state_name, volume, last_ts):
    """Appelle le pod-état en gRPC et renvoie la réponse TransitionReply."""
    with grpc.insecure_channel(TARGETS[state_name]) as chan:
        stub = bacterie_pb2_grpc.StateServiceStub(chan)
        req = bacterie_pb2.Bacterie(volume=volume, last_change_ts=last_ts)
        return stub.Apply(req, timeout=5)


def refresh():
    """Réapplique l'état courant sur la bactérie (tick de volume)."""
    reply = call_state(state["state"], state["volume"], state["last_change_ts"])
    state["volume"] = reply.bacterie.volume
    state["last_change_ts"] = reply.bacterie.last_change_ts
    return reply


PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bacterie</title></head>
<body>
<h1>Bacterie</h1>
<p>Etat : <b id="state"></b></p>
<p>Volume : <b id="volume"></b> m3</p>
<div id="actions"></div>
<script>
const ALLOWED = {{ allowed|tojson }};
async function tick(){
  const r = await fetch('/api/state'); const d = await r.json();
  document.getElementById('state').textContent = d.state;
  document.getElementById('volume').textContent = d.volume.toFixed(4);
  const box = document.getElementById('actions'); box.innerHTML='';
  (ALLOWED[d.state]||[]).forEach(dst=>{
    const b=document.createElement('button');
    b.textContent = 'Passer en '+dst;
    b.onclick = async ()=>{
      const rep = await fetch('/api/transition/'+dst,{method:'POST'});
      if(!rep.ok){ const e = await rep.json(); alert(e.error); }
      tick();
    };
    box.appendChild(b);
  });
}
setInterval(tick, 2000); tick();
</script>
</body></html>"""


@app.get("/")
def index():
    return render_template_string(
        PAGE, allowed={k: sorted(v) for k, v in ALLOWED.items()}
    )


@app.get("/api/state")
def api_state():
    refresh()  # tick de volume à chaque lecture
    return jsonify(state)


@app.post("/api/transition/<dest>")
def api_transition(dest):
    src = state["state"]
    if dest not in ALLOWED.get(src, set()):
        return jsonify({"error": f"transition {src} -> {dest} interdite"}), 400
    # Contrainte : impasse seulement si volume <= 0 (via seuil de viabilité).
    if dest == "impasse" and state["volume"] > VIABILITY_THRESHOLD:
        return jsonify({"error": "impasse impossible : volume > 0"}), 400
    state["state"] = dest
    state["last_change_ts"] = 0.0  # ré-arme le chrono du nouvel état
    refresh()
    return jsonify(state)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
