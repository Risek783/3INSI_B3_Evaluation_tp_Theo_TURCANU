"""
Serveur gRPC générique pour un état de la bactérie.

Chaque pod-état importe ce module et fournit :
  - STATE_NAME    : nom de l'état
  - REACHABLE     : liste des états joignables depuis cet état
  - transition(volume, last_ts, now) -> (new_volume, new_last_ts)

Ce module expose :
  - le service gRPC StateService.Apply
  - un endpoint HTTP /metrics (Prometheus) avec :
      * bacterie_state_traversals_total{state=...} : nb de traversées
      * bacterie_current_volume{state=...}         : dernier volume vu

La logique métier (règle des 10s, seuil d'impasse) est portée par la
fonction transition() propre à chaque état. common.py ne fait que la
plomberie gRPC + métriques.
"""
import os
import time
from concurrent import futures

import grpc
from prometheus_client import Counter, Gauge, start_http_server

import bacterie_pb2
import bacterie_pb2_grpc

# Constantes métier partagées.
STEP_SECONDS = 10.0        # règle des 10 secondes
VIABILITY_THRESHOLD = 0.001  # en dessous, volume considéré comme nul (impasse)


def build_servicer(state_name, reachable, transition_fn):
    """Construit le servicer gRPC avec ses métriques Prometheus."""
    traversals = Counter(
        "bacterie_state_traversals_total",
        "Nombre de fois que cet état a été traversé",
        ["state"],
    )
    current_volume = Gauge(
        "bacterie_current_volume",
        "Dernier volume observé par cet état (m3)",
        ["state"],
    )

    class Servicer(bacterie_pb2_grpc.StateServiceServicer):
        def Apply(self, request, context):
            now = time.time()
            traversals.labels(state=state_name).inc()

            new_volume, new_ts = transition_fn(
                request.volume, request.last_change_ts, now
            )
            current_volume.labels(state=state_name).set(new_volume)

            bact = bacterie_pb2.Bacterie(
                volume=new_volume, last_change_ts=new_ts
            )
            return bacterie_pb2.TransitionReply(
                bacterie=bact,
                current_state=state_name,
                reachable_states=reachable,
            )

    return Servicer()


def serve(state_name, reachable, transition_fn):
    """Démarre le serveur gRPC + l'exposition des métriques."""
    grpc_port = int(os.environ.get("GRPC_PORT", "50051"))
    metrics_port = int(os.environ.get("METRICS_PORT", "8000"))

    start_http_server(metrics_port)  # /metrics pour Prometheus

    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    bacterie_pb2_grpc.add_StateServiceServicer_to_server(
        build_servicer(state_name, reachable, transition_fn), server
    )
    server.add_insecure_port(f"[::]:{grpc_port}")
    server.start()
    print(
        f"[{state_name}] gRPC=:{grpc_port} metrics=:{metrics_port}",
        flush=True,
    )
    server.wait_for_termination()
