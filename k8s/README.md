# Deploy FreshMart to Minikube

Build/publish the images using GitHub Actions, then pull and load them into Minikube:

```powershell
docker pull ghcr.io/jeremisto/freshmart-backend:latest
docker pull ghcr.io/jeremisto/freshmart-frontend:latest
minikube image load ghcr.io/jeremisto/freshmart-backend:latest
minikube image load ghcr.io/jeremisto/freshmart-frontend:latest
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/
kubectl get pods -n freshmart
```

The namespace and manifests create PostgreSQL, two backend replicas and two frontend replicas. Backend startup waits for PostgreSQL and serializes schema initialization using a PostgreSQL advisory lock. Existing database schema is upgraded additively.

Access the frontend:

```powershell
minikube service freshmart-frontend -n freshmart --url
```

Check the API through a port-forward:

```powershell
kubectl port-forward svc/freshmart-backend 5000:5000 -n freshmart
Invoke-RestMethod http://localhost:5000/api/health
```
