# FreshMart Helm chart

Lint and render the chart:

```powershell
helm lint helm/freshmart
helm template freshmart helm/freshmart -n freshmart
```

Deploy:

```powershell
helm upgrade --install freshmart helm/freshmart -n freshmart --create-namespace
helm status freshmart -n freshmart
kubectl get pods -n freshmart
```

The chart deploys PostgreSQL, two backend replicas and two frontend replicas. Backend containers wait for the database before schema initialization and API startup. The frontend service is exposed as NodePort 30080; `minikube service freshmart-frontend -n freshmart --url` is the recommended local access command.

For production, move database credentials to Kubernetes Secrets, add persistent storage for PostgreSQL, configure resource requests/limits and add ingress/TLS and authentication.
