Tempo-otel-sre
Distributed tracing lab on Kubernetes: an OpenTelemetry Collector receives traces over OTLP, forwards them to Grafana Tempo, and Grafana is used to search and view them. Everything runs on a local k3d (k3s-in-Docker) cluster, inside a GitHub Codespace.

 telemetrygen / send_traces.py
            │  OTLP gRPC :4317
            ▼
 OpenTelemetry Collector ──OTLP :4317──▶ Tempo (query :3200) ◀── Grafana (Explore, TraceQL)
            └──────────── namespace: monitoring (k3d cluster: ai-devops-lab) ────────────┘

Repository and Codespaces

Repository contents
File	Purpose
otel-traces-values.yaml	Helm values for the OpenTelemetry Collector (OTLP receiver, Tempo exporter)
tempo-values.yaml	Helm values for Grafana Tempo
grafana-values.yaml	Helm values for Grafana
send_traces.py	Python script that sends sample traces
Prerequisites
A GitHub account with Codespaces enabled (or any Linux machine with Docker)
kubectl and helm (preinstalled in most Codespaces images)
Ability to download from GitHub and the Helm chart repositories
Quick start
# 1. Install k3d and create the cluster (Traefik disabled)
curl -s https://raw.githubusercontent.com/k3d-io/k3d/main/install.sh | bash
k3d cluster create ai-devops-lab --servers 1 --agents 0 \
  --k3s-arg "--disable=traefik@server:0"
kubectl get nodes -o wide

# 2. Add Helm repos and create the namespace
helm repo add grafana https://grafana.github.io/helm-charts
helm repo add open-telemetry https://open-telemetry.github.io/opentelemetry-helm-charts
helm repo update
kubectl create namespace monitoring

# 3. Install the stack
helm upgrade --install otel-collector open-telemetry/opentelemetry-collector \
  --namespace monitoring --values otel-traces-values.yaml
helm upgrade --install tempo grafana/tempo --namespace monitoring \
  --values tempo-values.yaml \
  --set serviceMonitor.enabled=false --set tempoQuery.serviceMonitor.enabled=false
helm upgrade --install grafana grafana/grafana --namespace monitoring \
  --values grafana-values.yaml
kubectl get pods -n monitoring

# 4. Open Grafana (Codespaces forwards port 3000 automatically)
kubectl port-forward -n monitoring svc/grafana 3000:80

Terminal history of the setup commands

Connect Grafana to Tempo
Log in to Grafana, then Connections → Data sources → Tempo and set the URL to:

http://tempo.monitoring.svc.cluster.local:3200

Authentication: No Authentication. Click Save & test.

Login	Data source
Grafana login	Tempo data source
Send test traces
kubectl run telemetrygen -n monitoring --rm -i --restart=Never \
  --image=ghcr.io/open-telemetry/opentelemetry-collector-contrib/telemetrygen:latest \
  -- traces \
  --otlp-endpoint otel-collector-opentelemetry-collector.monitoring.svc.cluster.local:4317 \
  --otlp-insecure --traces 5

(send_traces.py does the same from Python.)

View traces
In Grafana open Explore, pick the Tempo data source, choose TraceQL, and run:

{ resource.service.name = "telemetrygen" }

You should see rows with service telemetrygen and span name lets-go.

Traces in Grafana Explore

Collector self-telemetry can be queried the same way with { resource.service.name = "otelcol-k8s" }.

Troubleshooting
If no traces appear, check each hop of the pipeline in order:

# Are all pods Running?
kubectl get pods,svc -n monitoring

# Collector logs: look for export errors
kubectl logs -n monitoring deployment/otel-collector-opentelemetry-collector --since=15m \
  | grep -Ei 'error|failed|retry|tempo|export'

# Tempo logs
kubectl logs -n monitoring tempo-0 -c tempo --since=15m

# Can the cluster resolve and reach Tempo's OTLP port?
kubectl run tempo-test -n monitoring --image=nicolaka/netshoot --restart=Never -- sleep 3600
kubectl exec -n monitoring tempo-test -- nslookup tempo.monitoring.svc.cluster.local
kubectl exec -n monitoring tempo-test -- nc -vz tempo.monitoring.svc.cluster.local 4317

# Is Tempo counting received spans?
kubectl run tempo-metrics-check -n monitoring --rm -i --restart=Never \
  --image=curlimages/curl:latest -- sh -c \
  'curl -s http://tempo:3200/metrics | grep -Ei "distributor|ingester|received_spans"'

# What values is the collector actually running with?
helm get values otel-collector -n monitoring -a

Common cause: the collector's OTLP exporter endpoint in otel-traces-values.yaml does not point at tempo.monitoring.svc.cluster.local:4317 (with TLS set to insecure). After editing, re-run the helm upgrade --install otel-collector ... command.

Troubleshooting command history

Clean up
k3d cluster delete ai-devops-lab
