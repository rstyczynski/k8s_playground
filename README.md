# Hello Kubernetes HelloWorld

This quick-start walks you through bootstrapping a local Minikube cluster with the Podman driver, deploying the HelloWorld Flask app with round robin load balancing, and adjusting replicas up or down. Every section includes copy/paste-ready commands.

## Features

- **Round Robin Load Balancing**: Requests are distributed evenly across multiple pod replicas
- **Pod Identification**: Each response includes the pod name and uptime for load balancing verification
- **Graceful Shutdown**: Application handles SIGTERM signals with proper cleanup sequence
- **Health Checks**: Kubernetes liveness, readiness, and startup probes
- **Status Dashboard**: Real-time monitoring UI at `/` endpoint
- **REST API**: JSON endpoints for `/hello`, `/status`, and `/health`

## Podman Initialization

If you're starting from scratch, first install and initialize Podman:

```bash
# Install Podman (macOS with Homebrew)
brew install podman

# Initialize and start the Podman machine with 4 CPUs and 8GB RAM
podman machine init --cpus 4 --memory 8192
podman machine start

# Verify Podman is working
podman version
podman info
```

## Cluster Init

```bash
# Ensure the Podman machine is running
podman machine start podman-machine-default

# Start Minikube with the Podman driver and containerd runtime
minikube start --driver=podman --container-runtime=containerd

# Optional: enable the ingress addon if you plan to use k8s/ingress.yaml
minikube addons enable ingress
```

## App Deployment

```bash
# Build the application image directly in Minikube
minikube image build -t localhost/helloworld-app:v1.2 .

# Apply the Kubernetes manifests
minikube kubectl -- apply -f k8s/

# Verify pods are ready (2 replicas with round robin load balancing)
minikube kubectl -- get pods -l app=helloworld
minikube kubectl -- get svc helloworld-service
```

## Scale Up Pods to 3 Replicas

```bash
minikube kubectl -- scale deployment/helloworld-app --replicas=3
minikube kubectl -- get pods -l app=helloworld
```

## Scale Down Pods to 0 Replicas

```bash
minikube kubectl -- scale deployment/helloworld-app --replicas=0
minikube kubectl -- get pods -l app=helloworld
```

## Access Application

### Quick Access (Port Forward)
```bash
# Start port forward
minikube kubectl -- port-forward service/helloworld-service 8080:80

# Access the application
curl http://localhost:8080/hello
# Or browse http://localhost:8080 for the status dashboard
```

**Note**: Port forwarding maintains persistent connections, so you'll always hit the same pod. This is normal behavior, not a bug!

### Test Round Robin Load Balancing
```bash
# Test from inside cluster (shows alternating pods)
minikube kubectl -- run test-pod --image=curlimages/curl --rm -it --restart=Never -- sh -c "for i in \$(seq 1 8); do echo \"Request \$i:\"; curl -s http://helloworld-service/hello | grep -o '\"pod_name\":\"[^\"]*\"'; done"

# Expected output: alternating pod names
# "pod_name":"helloworld-app-xxx-abc123"
# "pod_name":"helloworld-app-xxx-def456"
# "pod_name":"helloworld-app-xxx-abc123"
# etc.
```

### Alternative Access Methods
```bash
# Option 1: LoadBalancer with tunnel
minikube tunnel
# In another terminal:
minikube kubectl -- get svc helloworld-service
# Use the EXTERNAL-IP to access the service

# Option 2: Multiple port forwards (workaround for round robin testing)
minikube kubectl -- port-forward service/helloworld-service 8080:80 &
minikube kubectl -- port-forward service/helloworld-service 8081:80 &
# Then alternate: curl http://localhost:8080/hello && curl http://localhost:8081/hello

# Option 3: Minikube service helper
minikube service helloworld-service --url
# Keep terminal open and use the returned URL
```

## API Endpoints

- **`/`** - Status dashboard with real-time monitoring
- **`/hello`** - Main API endpoint (shows pod name and uptime)
- **`/status`** - JSON status information
- **`/health`** - Kubernetes health check endpoint

### Example Response
```json
{
  "message": "Hello at 20:08:30.330 (uptime: 112.1s, pod: helloworld-app-cb55b8cb8-qrzlx)",
  "pod_name": "helloworld-app-cb55b8cb8-qrzlx",
  "uptime": "112.1s",
  "timestamp": "2025-10-29T20:08:30.330912",
  "buffer_size": 10
}
```

## Understanding Load Balancing

### Why Port Forward Doesn't Show Round Robin

When you use `kubectl port-forward`, it creates a **persistent connection** between your local machine and the Kubernetes service. This means:

- All your `curl` requests go through the same connection
- The load balancer sees it as one client with one connection
- Requests are routed to the same pod (this is normal behavior)

### How to See Round Robin in Action

**From inside the cluster** (most reliable):
```bash
minikube kubectl -- run test-pod --image=curlimages/curl --rm -it --restart=Never -- sh -c "for i in \$(seq 1 8); do echo \"Request \$i:\"; curl -s http://helloworld-service/hello | grep -o '\"pod_name\":\"[^\"]*\"'; done"
```

**From your host** (workaround):
```bash
# Use multiple port forwards
minikube kubectl -- port-forward service/helloworld-service 8080:80 &
minikube kubectl -- port-forward service/helloworld-service 8081:80 &

# Alternate between them
curl http://localhost:8080/hello
curl http://localhost:8081/hello
curl http://localhost:8080/hello
curl http://localhost:8081/hello
```

### Expected Round Robin Output
```
Request 1: "pod_name":"helloworld-app-xxx-abc123"
Request 2: "pod_name":"helloworld-app-xxx-def456"  
Request 3: "pod_name":"helloworld-app-xxx-abc123"
Request 4: "pod_name":"helloworld-app-xxx-def456"
```

## Inspect Logs

```bash
# View logs from one pod (pick first pod matching label)
POD=$(minikube kubectl -- get pods -l app=helloworld -o name | head -n1)
minikube kubectl -- logs "$POD" -c helloworld --tail=200 -f

# Stream logs from all pods in the deployment (Kubernetes v1.23+)
minikube kubectl -- logs deploy/helloworld-app -c helloworld --tail=200 -f --prefix

# See recent events for quick troubleshooting
minikube kubectl -- get events --sort-by=.lastTimestamp | tail -n 50

# Check service and pod status
minikube kubectl -- get svc helloworld-service
minikube kubectl -- get pods -l app=helloworld -o wide
```

## Stop and Cleanup

### Stop the Application
```bash
# Scale down to 0 replicas (graceful shutdown)
minikube kubectl -- scale deployment/helloworld-app --replicas=0

# Or delete the deployment entirely
minikube kubectl -- delete deployment helloworld-app
```

### Stop Services and Cleanup
```bash
# Stop port forwarding (if running)
pkill -f "port-forward.*helloworld-service"

# Stop minikube tunnel (if running)
pkill -f "minikube tunnel"

# Delete all resources
minikube kubectl -- delete -f k8s/

# Or delete specific resources
minikube kubectl -- delete service helloworld-service
minikube kubectl -- delete ingress helloworld-ingress
```

### Stop Minikube Cluster

```bash
# Stop Minikube cluster
minikube stop

# Delete Minikube cluster (complete cleanup)
minikube delete

# Stop Podman machine (if using Podman driver)
podman machine stop
```

### Verify Cleanup

```bash
# Check if pods are gone
minikube kubectl -- get pods -l app=helloworld

# Check if services are gone
minikube kubectl -- get svc helloworld-service

# Check cluster status
minikube status
```

## Configuration

- **Replicas**: 2 (configurable in `k8s/deployment.yaml`)
- **Load Balancing**: Round robin (no session affinity)
- **Service Type**: LoadBalancer
- **Health Checks**: Liveness, readiness, and startup probes on `/health`
- **Graceful Shutdown**: 40-second termination grace period
