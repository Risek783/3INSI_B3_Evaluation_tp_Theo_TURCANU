"""
Frontend web v2 -- partie EVOLUTION.

Différences avec la v1 (web/app.py) :
  - gère N bactéries au lieu d'une seule ;
  - l'état des bactéries est PERSISTÉ dans Redis (pod dédié) au lieu
    d'être gardé en mémoire du process. Le web devient ainsi stateless :
    il survit à un redémarrage du pod / à une pause de l'environnement,
    et peut être scalé en plusieurs replicas sans incohérence.

Modèle de données Redis :
  - clé  "bacteries"          : SET des ids de bactéries existantes
  - clé  "bacterie:<id>"      : HASH { volume, state, last_change_ts }

La logique de transition (contraintes + appels gRPC aux pods-états) est
identique à la v1 ; seule la source de l'état change (Redis au lieu d'une
variable process).
"""
import os
import uuid

import grpc
import redis
from flask import Flask, jsonify, render_template_string, request

import bacterie_pb2
import bacterie_pb2_grpc

app = Flask(__name__)

TARGETS = {
    "stable": os.environ.get("STABLE_ADDR", "localhost:50051"),
    "hypertrophie": os.environ.get("HYPER_ADDR", "localhost:50052"),
    "atrophie": os.environ.get("ATRO_ADDR", "localhost:50053"),
    "impasse": os.environ.get("IMPASSE_ADDR", "localhost:50054"),
}

ALLOWED = {
    "stable": {"hypertrophie", "atrophie"},
    "hypertrophie": {"stable"},
    "atrophie": {"stable", "impasse"},
    "impasse": set(),
}

VIABILITY_THRESHOLD = 0.001

# --- Connexion Redis (injectable pour les tests via set_store) ---
_store = None


def get_store():
    global _store
    if _store is None:
        _store = redis.Redis(
            host=os.environ.get("REDIS_HOST", "redis.bacterie"),
            port=int(os.environ.get("REDIS_PORT", "6379")),
            decode_responses=True,
        )
    return _store


def set_store(store):
    """Injecte un client Redis (utilisé par les tests avec fakeredis)."""
    global _store
    _store = store


# --- Persistance ---
def create_bacterie():
    bid = uuid.uuid4().hex[:8]
    r = get_store()
    r.hset(f"bacterie:{bid}", mapping={
        "volume": 1.0, "state": "stable", "last_change_ts": 0.0,
    })
    r.sadd("bacteries", bid)
    return bid


def load(bid):
    r = get_store()
    h = r.hgetall(f"bacterie:{bid}")
    if not h:
        return None
    return {
        "id": bid,
        "volume": float(h["volume"]),
        "state": h["state"],
        "last_change_ts": float(h["last_change_ts"]),
    }


def save(b):
    get_store().hset(f"bacterie:{b['id']}", mapping={
        "volume": b["volume"], "state": b["state"],
        "last_change_ts": b["last_change_ts"],
    })


def list_ids():
    return sorted(get_store().smembers("bacteries"))


# --- gRPC ---
def call_state(state_name, volume, last_ts):
    with grpc.insecure_channel(TARGETS[state_name]) as chan:
        stub = bacterie_pb2_grpc.StateServiceStub(chan)
        req = bacterie_pb2.Bacterie(volume=volume, last_change_ts=last_ts)
        return stub.Apply(req, timeout=5)


def refresh(b):
    """Tick de volume sur une bactérie donnée, puis persiste."""
    reply = call_state(b["state"], b["volume"], b["last_change_ts"])
    b["volume"] = reply.bacterie.volume
    b["last_change_ts"] = reply.bacterie.last_change_ts
    save(b)
    return b


PAGE = """<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Bacteries</title></head>
<body>
<h1>Bacteries</h1>
<button onclick="creer()">Nouvelle bacterie</button>
<table border="1" cellpadding="4" id="tbl">
<thead><tr><th>id</th><th>etat</th><th>volume (m3)</th><th>actions</th></tr></thead>
<tbody></tbody></table>
<script>
const ALLOWED = {{ allowed|tojson }};
async function creer(){ await fetch('/api/bacteries',{method:'POST'}); tick(); }
async function tick(){
  const r = await fetch('/api/bacteries'); const list = await r.json();
  const tb = document.querySelector('#tbl tbody'); tb.innerHTML='';
  list.forEach(b=>{
    const tr=document.createElement('tr');
    tr.innerHTML='<td>'+b.id+'</td><td>'+b.state+'</td><td>'+b.volume.toFixed(4)+'</td>';
    const td=document.createElement('td');
    (ALLOWED[b.state]||[]).forEach(dst=>{
      const btn=document.createElement('button');
      btn.textContent=dst;
      btn.onclick=async()=>{
        const rep=await fetch('/api/bacteries/'+b.id+'/transition/'+dst,{method:'POST'});
        if(!rep.ok){const e=await rep.json();alert(e.error);}
        tick();
      };
      td.appendChild(btn);
    });
    tr.appendChild(td); tb.appendChild(tr);
  });
}
setInterval(tick,2000); tick();
</script>
</body></html>"""


@app.get("/")
def index():
    return render_template_string(
        PAGE, allowed={k: sorted(v) for k, v in ALLOWED.items()}
    )


@app.get("/api/bacteries")
def api_list():
    result = []
    for bid in list_ids():
        b = load(bid)
        if b:
            refresh(b)          # tick de volume
            result.append(b)
    return jsonify(result)


@app.post("/api/bacteries")
def api_create():
    bid = create_bacterie()
    return jsonify(load(bid)), 201


@app.post("/api/bacteries/<bid>/transition/<dest>")
def api_transition(bid, dest):
    b = load(bid)
    if b is None:
        return jsonify({"error": "bacterie inconnue"}), 404
    src = b["state"]
    if dest not in ALLOWED.get(src, set()):
        return jsonify({"error": f"transition {src} -> {dest} interdite"}), 400
    if dest == "impasse" and b["volume"] > VIABILITY_THRESHOLD:
        return jsonify({"error": "impasse impossible : volume > 0"}), 400
    b["state"] = dest
    b["last_change_ts"] = 0.0
    save(b)
    refresh(b)
    return jsonify(b)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
