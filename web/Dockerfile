# Dockerfile du frontend web (Flask + client gRPC).
# Le proto est compilé au build, comme pour les états.
#
# Build depuis la RACINE du dépôt :
#   docker build -f web/Dockerfile -t bacterie-web .

FROM python:3.12-slim AS build

WORKDIR /build
COPY web/requirements.txt .
RUN pip install --no-cache-dir grpcio-tools==1.82.1

COPY proto/bacterie.proto ./proto/bacterie.proto
RUN python -m grpc_tools.protoc -Iproto \
      --python_out=. --grpc_python_out=. proto/bacterie.proto

# ---- Image finale ----
FROM python:3.12-slim

WORKDIR /app
RUN pip install --no-cache-dir flask==3.1.3 grpcio==1.82.1 protobuf

COPY --from=build /build/bacterie_pb2.py /build/bacterie_pb2_grpc.py ./
COPY web/app.py ./app.py

EXPOSE 5000
CMD ["python", "app.py"]
