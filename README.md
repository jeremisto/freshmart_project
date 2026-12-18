# FreshMart Supermarket Management System

FreshMart is a three-branch supermarket management prototype for Kigali, Rwanda. It provides a web frontend, Flask REST API and PostgreSQL database, packaged and deployed using the DevOps workflow in this repository.

## Business features

- **Three branches:** Kigali Central, Remera Branch and Nyamirambo Branch are seeded automatically. Select a branch to view and manage its own stock and sales.
- **Point of Sale:** create a sale for the selected branch, reduce that branch's inventory, generate a numbered receipt and print it.
- **Inventory control:** products have selling and cost prices; stock is tracked per branch and can be adjusted independently.
- **Supplier management:** maintain supplier records and contact details.
- **Supplier ordering:** create a purchase order for a supplier and branch; mark the delivery received to increase that branch's inventory. A purchase order cannot be received twice.
- **Customer loyalty:** register customers; registered customers earn one loyalty point for every RWF 1,000 spent on a completed sale.
- **Daily reporting:** view sales count and revenue for the selected branch and compare daily totals across all three branches.
- **User accounts:** sign up and log in with an email and password; the dashboard and business API require an authenticated session. Passwords are stored as secure hashes, not plain text.
- **Session logout:** users can end their session using the Log out button.

This is a teaching prototype. Loyalty points are an example rule and can be changed to the supermarket's real policy.

## Authentication and sessions

The backend uses Flask signed-cookie sessions. Passwords are hashed with Werkzeug's password-hashing helpers. The signup endpoint requires a name, email and password of at least eight characters. A successful signup or login starts a session; logout clears it. All business API endpoints require an authenticated session, while `/api/health` remains public for Docker and Kubernetes health checks.

For local development, copy `.env.example` to `.env` and replace `SECRET_KEY` with a long random value. Use the same secret key for all backend replicas. Enable `SESSION_COOKIE_SECURE=true` when serving the application over HTTPS.

## Architecture

- `frontend/`: responsive HTML/CSS/JavaScript served by Nginx; `/api` requests are proxied to Flask.
- `backend/`: Flask REST API, session authentication, SQLAlchemy data models, database readiness check and initialization.
- `db`: PostgreSQL with a named Docker volume in Compose.
- `k8s/`: Minikube manifests.
- `helm/freshmart/`: Helm chart.
- `.github/workflows/ci.yml`: tests, Bandit SAST and GHCR image releases.
- `Jenkinsfile`: declarative build, tests, SAST and Compose deployment pipeline.

## Run with Docker Compose (Windows PowerShell)

```powershell
docker compose up --build -d
docker compose ps
```

Open `http://localhost:8081`. Create your first account from the **Create account** tab. After signing up, the dashboard opens automatically. Later visits require your email and password.

Set a private session key in your local `.env` file (copy `.env.example` first). Do not use the example key for a public deployment.

The health endpoint is public for container health checks. All business API endpoints require a logged-in session.

Stop containers without deleting data:

```powershell
docker compose down
```

`docker compose down -v` deletes the database volume. Do not use it unless you intentionally want to erase local data.

## Tests and SAST

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:DATABASE_URL="sqlite:///freshmart-test.db"
pytest -v
bandit -r app.py -ll
```

Or run the test container from the project root:

```powershell
docker compose --profile test run --build --rm tests
```

## REST API overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Public API/database health check |
| POST | `/api/auth/signup` | Create an account and start a session |
| POST | `/api/auth/login` | Authenticate and start a session |
| GET | `/api/auth/me` | Return the current session user |
| POST | `/api/auth/logout` | End the current session |
| GET | `/api/branches` | List the three branches |
| GET | `/api/products?branch_id=1` | List products with branch stock |
| POST | `/api/products` | Add product and opening stock at a branch |
| PATCH | `/api/products/{id}/stock` | Adjust stock for a branch |
| GET/POST | `/api/suppliers` | List/register suppliers |
| GET/POST | `/api/customers` | List/register loyalty customers |
| POST | `/api/sales` | Complete POS sale and award points |
| GET | `/api/sales` | List sales (optional `branch_id`) |
| GET | `/api/sales/{id}/receipt` | Retrieve a saved receipt |
| GET/POST | `/api/purchase-orders` | List/create supplier orders |
| POST | `/api/purchase-orders/{id}/receive` | Receive order and update branch stock |
| GET | `/api/reports/daily` | Daily report (optional `branch_id` and `date`) |
| GET | `/api/reports/branches/daily` | Compare all branches for a date |

### Example sale

```json
{
  "branch_id": 1,
  "customer_id": 1,
  "items": [{"product_id": 1, "quantity": 2}]
}
```

### Example purchase order

```json
{
  "supplier_id": 1,
  "branch_id": 2,
  "items": [{"product_id": 1, "quantity": 20, "unit_cost": 6500}]
}
```

## Existing database upgrade

The backend initialization adds the new `cost_price`, `loyalty_points`, `branch_id`, `customer_id` and `loyalty_points_earned` columns when upgrading the earlier single-branch schema. It creates branch inventory and purchase-order tables and seeds the three branch records. Existing sales and products are retained. Back up your database before upgrading any important data.

## DevOps assignment mapping

1. **Docker:** backend and frontend Dockerfiles.
2. **Docker Compose:** frontend, backend and PostgreSQL services; persistent volume and health checks.
3. **Jenkins declarative pipeline:** root `Jenkinsfile` builds images.
4. **Automated tests:** pytest unit/integration tests run in Jenkins and GitHub Actions.
5. **SAST:** Bandit runs before release/deployment.
6. **GitHub Actions releases:** successful main-branch workflow publishes both images to GHCR with `latest` and commit-SHA tags.
7. **Jenkins deployment:** main-branch pipeline deploys with Docker Compose.
8. **Minikube:** manifests in `k8s/`; see `k8s/README.md`.
9. **Helm:** chart in `helm/freshmart/`; see `helm/freshmart/README.md`.

## Demo / production limitations

This is an educational prototype, not a production-ready retail or accounting system. It does not yet provide authentication/role-based access, real payment processing, tax/fiscal-device integration, a formal stock ledger, production secrets management, or multi-user audit controls. The three branch names and loyalty formula are demo defaults. Do not use the sample credentials or demo data for real operations.
