# Dockerfile unique pour les 4 pods-états.
# Le proto est compilé AU BUILD (grpcio-tools n'est pas versionné dans le dépôt).
# L'état concret est choisi via l'argument de build STATE.
#
# Build depuis la RACINE du dépôt (contexte = racine) :
#   docker build -f states/Dockerfile --build-arg STATE=stable       -t bacterie-stable .
#   docker build -f states/Dockerfile --build-arg STATE=hypertrophie -t bacterie-hypertrophie .
#   docker build -f states/Dockerfile --build-arg STATE=atrophie     -t bacterie-atrophie .
#   docker build -f states/Dockerfile --build-arg STATE=impasse      -t bacterie-impasse .

FROM python:3.12-slim AS build

WORKDIR /build
COPY states/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Génère les stubs gRPC à partir du proto (source de vérité).
COPY proto/bacterie.proto ./proto/bacterie.proto
RUN python -m grpc_tools.protoc -Iproto \
      --python_out=. --grpc_python_out=. proto/bacterie.proto

# ---- Image finale : runtime seul, sans grpcio-tools ----
FROM python:3.12-slim

ARG STATE
ENV STATE=${STATE}
WORKDIR /app

# Runtime minimal (pas de grpcio-tools dans l'image finale).
RUN pip install --no-cache-dir grpcio==1.82.1 protobuf prometheus-client==0.21.1

# Stubs générés au build + code applicatif.
COPY --from=build /build/bacterie_pb2.py /build/bacterie_pb2_grpc.py ./
COPY states/common.py ./common.py
COPY states/${STATE}/app.py ./app.py

EXPOSE 50051 8000
CMD ["python", "app.py"]
