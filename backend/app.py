import os
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from flask import Flask, jsonify, request, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import UniqueConstraint, func, text
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash


db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)



class Branch(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    location = db.Column(db.String(160), nullable=False, default="Kigali, Rwanda")
    active = db.Column(db.Boolean, nullable=False, default=True)


class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    sku = db.Column(db.String(40), unique=True, nullable=False)
    price = db.Column(db.Numeric(10, 2), nullable=False)
    cost_price = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    # Kept for compatibility with the first FreshMart release. BranchInventory
    # is the authoritative stock record for branch-aware operations.
    stock = db.Column(db.Integer, nullable=False, default=0)


class BranchInventory(db.Model):
    __table_args__ = (UniqueConstraint("branch_id", "product_id", name="uq_branch_product"),)
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branch.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)


class Supplier(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(40), default="")


class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(40), default="")
    loyalty_points = db.Column(db.Integer, nullable=False, default=0)


class Sale(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey("branch.id"), nullable=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customer.id"), nullable=True)
    customer_name = db.Column(db.String(120), nullable=False, default="Walk-in customer")
    total = db.Column(db.Numeric(12, 2), nullable=False)
    loyalty_points_earned = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class SaleItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sale_id = db.Column(db.Integer, db.ForeignKey("sale.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    product_name = db.Column(db.String(120), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)


class PurchaseOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("supplier.id"), nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey("branch.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="ordered")
    total = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    received_at = db.Column(db.DateTime, nullable=True)


class PurchaseOrderItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    purchase_order_id = db.Column(db.Integer, db.ForeignKey("purchase_order.id"), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey("product.id"), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_cost = db.Column(db.Numeric(10, 2), nullable=False)


def _as_int(value, field, minimum=0):
    try:
        result = int(value)
        if result < minimum:
            raise ValueError
        return result
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be an integer greater than or equal to {minimum}")


def _as_decimal(value, field, minimum=Decimal("0")):
    try:
        result = Decimal(str(value))
        if not result.is_finite() or result < minimum:
            raise InvalidOperation
        return result.quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{field} must be a valid non-negative amount")


def _branch_or_error(branch_id):
    branch = db.session.get(Branch, branch_id)
    if branch is None or not branch.active:
        return None
    return branch


def _inventory_for(branch_id, product_id):
    return BranchInventory.query.filter_by(branch_id=branch_id, product_id=product_id).first()


def product_json(product, branch_id=None):
    inventory = _inventory_for(branch_id, product.id) if branch_id else None
    return {
        "id": product.id,
        "name": product.name,
        "sku": product.sku,
        "price": float(product.price),
        "cost_price": float(product.cost_price or 0),
        "stock": inventory.quantity if inventory else product.stock,
        "branch_id": branch_id,
    }


def sale_receipt_json(sale):
    items = SaleItem.query.filter_by(sale_id=sale.id).order_by(SaleItem.id).all()
    branch = db.session.get(Branch, sale.branch_id) if sale.branch_id else None
    return {
        "id": sale.id,
        "receipt_number": f"FM-{sale.id:06d}",
        "branch_id": sale.branch_id,
        "branch_name": branch.name if branch else "Legacy branch",
        "customer_id": sale.customer_id,
        "customer_name": sale.customer_name,
        "total": float(sale.total),
        "loyalty_points_earned": sale.loyalty_points_earned,
        "created_at": sale.created_at.isoformat(),
        "items": [{
            "product_name": item.product_name,
            "quantity": item.quantity,
            "unit_price": float(item.unit_price),
            "line_total": round(float(item.unit_price) * item.quantity, 2),
        } for item in items],
    }


def create_app(test_config=None):
    application = Flask(__name__)
    database_url = os.getenv("DATABASE_URL", "sqlite:///freshmart.db")
    database_url = database_url.replace("postgresql+psycopg2://", "postgresql://")
    application.config.update(
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JSON_SORT_KEYS=False,
        SECRET_KEY=os.getenv("SECRET_KEY", "change-this-secret-before-production"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
    )
    if test_config:
        application.config.update(test_config)
    db.init_app(application)

    @application.before_request
    def require_login():
        if request.path.startswith("/api/") and request.path not in ("/api/health", "/api/auth/signup", "/api/auth/login", "/api/auth/me"):
            if "user_id" not in session:
                return jsonify(error="Authentication required. Please log in."), 401

    @application.post("/api/auth/signup")
    def signup():
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        if not name or not email or len(password) < 8:
            return jsonify(error="Name, valid email and password (at least 8 characters) are required"), 400
        if User.query.filter_by(email=email).first():
            return jsonify(error="An account with this email already exists"), 409
        user = User(name=name, email=email, password_hash=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        session.clear()
        session["user_id"] = user.id
        session["user_name"] = user.name
        return jsonify({"id": user.id, "name": user.name, "email": user.email}), 201

    @application.post("/api/auth/login")
    def login():
        data = request.get_json(silent=True) or {}
        email = str(data.get("email", "")).strip().lower()
        password = str(data.get("password", ""))
        user = User.query.filter_by(email=email).first()
        if not user or not check_password_hash(user.password_hash, password):
            return jsonify(error="Incorrect email or password"), 401
        session.clear()
        session["user_id"] = user.id
        session["user_name"] = user.name
        return jsonify({"id": user.id, "name": user.name, "email": user.email})

    @application.post("/api/auth/logout")
    def logout():
        session.clear()
        return jsonify(message="Logged out successfully")

    @application.get("/api/auth/me")
    def current_user():
        if "user_id" not in session:
            return jsonify(authenticated=False), 401
        user = db.session.get(User, session["user_id"])
        if not user:
            session.clear()
            return jsonify(authenticated=False), 401
        return jsonify(authenticated=True, id=user.id, name=user.name, email=user.email)

    @application.get("/api/health")
    def health():
        try:
            db.session.execute(text("SELECT 1"))
            return jsonify(status="healthy", service="freshmart-api")
        except Exception:
            db.session.rollback()
            return jsonify(status="unhealthy"), 503

    @application.get("/api/branches")
    def branches():
        return jsonify([{"id": b.id, "name": b.name, "location": b.location} for b in Branch.query.filter_by(active=True).order_by(Branch.id)])

    @application.get("/api/products")
    def products():
        branch_id = request.args.get("branch_id", type=int)
        if branch_id and not _branch_or_error(branch_id):
            return jsonify(error="Branch not found"), 404
        rows = Product.query.order_by(Product.name).all()
        return jsonify([product_json(p, branch_id) for p in rows])

    @application.post("/api/products")
    def add_product():
        data = request.get_json(silent=True) or {}
        name, sku = str(data.get("name", "")).strip(), str(data.get("sku", "")).strip()
        if not name or not sku:
            return jsonify(error="name and sku are required"), 400
        try:
            price = _as_decimal(data.get("price", 0), "price")
            cost_price = _as_decimal(data.get("cost_price", 0), "cost_price")
            stock = _as_int(data.get("stock", 0), "stock")
            branch_id = _as_int(data.get("branch_id", 1), "branch_id", 1)
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        if not _branch_or_error(branch_id):
            return jsonify(error="Branch not found"), 404
        product = Product(name=name, sku=sku, price=price, cost_price=cost_price, stock=stock)
        db.session.add(product)
        try:
            db.session.flush()
            db.session.add(BranchInventory(branch_id=branch_id, product_id=product.id, quantity=stock))
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            return jsonify(error="SKU already exists"), 409
        return jsonify(product_json(product, branch_id)), 201

    @application.patch("/api/products/<int:product_id>/stock")
    def update_stock(product_id):
        product = db.session.get(Product, product_id)
        if not product:
            return jsonify(error="Product not found"), 404
        data = request.get_json(silent=True) or {}
        try:
            quantity = _as_int(data.get("quantity"), "quantity")
            branch_id = _as_int(data.get("branch_id", 1), "branch_id", 1)
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        if not _branch_or_error(branch_id):
            return jsonify(error="Branch not found"), 404
        inventory = _inventory_for(branch_id, product_id)
        if inventory is None:
            inventory = BranchInventory(branch_id=branch_id, product_id=product_id, quantity=0)
            db.session.add(inventory)
        inventory.quantity = quantity
        db.session.commit()
        return jsonify(product_json(product, branch_id))

    @application.get("/api/suppliers")
    def suppliers():
        return jsonify([{"id": s.id, "name": s.name, "phone": s.phone} for s in Supplier.query.order_by(Supplier.name)])

    @application.post("/api/suppliers")
    def add_supplier():
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        if not name:
            return jsonify(error="supplier name is required"), 400
        supplier = Supplier(name=name, phone=str(data.get("phone", "")))
        db.session.add(supplier)
        db.session.commit()
        return jsonify({"id": supplier.id, "name": supplier.name, "phone": supplier.phone}), 201

    @application.get("/api/customers")
    def customers():
        return jsonify([{"id": c.id, "name": c.name, "phone": c.phone, "loyalty_points": c.loyalty_points} for c in Customer.query.order_by(Customer.name)])

    @application.post("/api/customers")
    def add_customer():
        data = request.get_json(silent=True) or {}
        name = str(data.get("name", "")).strip()
        if not name:
            return jsonify(error="customer name is required"), 400
        customer = Customer(name=name, phone=str(data.get("phone", "")))
        db.session.add(customer)
        db.session.commit()
        return jsonify({"id": customer.id, "name": customer.name, "phone": customer.phone, "loyalty_points": customer.loyalty_points}), 201

    @application.get("/api/purchase-orders")
    def purchase_orders():
        orders = PurchaseOrder.query.order_by(PurchaseOrder.created_at.desc()).all()
        output = []
        for order in orders:
            supplier, branch = db.session.get(Supplier, order.supplier_id), db.session.get(Branch, order.branch_id)
            lines = PurchaseOrderItem.query.filter_by(purchase_order_id=order.id).all()
            output.append({"id": order.id, "supplier_id": order.supplier_id, "supplier_name": supplier.name if supplier else "", "branch_id": order.branch_id, "branch_name": branch.name if branch else "", "status": order.status, "total": float(order.total), "created_at": order.created_at.isoformat(), "items": [{"product_id": x.product_id, "product_name": db.session.get(Product, x.product_id).name, "quantity": x.quantity, "unit_cost": float(x.unit_cost)} for x in lines]})
        return jsonify(output)

    @application.post("/api/purchase-orders")
    def create_purchase_order():
        data = request.get_json(silent=True) or {}
        items = data.get("items")
        try:
            supplier_id = _as_int(data.get("supplier_id"), "supplier_id", 1)
            branch_id = _as_int(data.get("branch_id"), "branch_id", 1)
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        if not db.session.get(Supplier, supplier_id):
            return jsonify(error="Supplier not found"), 404
        if not _branch_or_error(branch_id):
            return jsonify(error="Branch not found"), 404
        if not isinstance(items, list) or not items:
            return jsonify(error="at least one purchase order item is required"), 400
        try:
            order_lines, total = [], Decimal("0.00")
            for item in items:
                product = db.session.get(Product, _as_int(item.get("product_id"), "product_id", 1))
                quantity = _as_int(item.get("quantity"), "quantity", 1)
                unit_cost = _as_decimal(item.get("unit_cost"), "unit_cost")
                if not product:
                    return jsonify(error="Product not found"), 404
                order_lines.append((product, quantity, unit_cost))
                total += quantity * unit_cost
        except (ValueError, AttributeError) as exc:
            return jsonify(error=str(exc)), 400
        order = PurchaseOrder(supplier_id=supplier_id, branch_id=branch_id, total=total)
        db.session.add(order)
        db.session.flush()
        for product, quantity, unit_cost in order_lines:
            db.session.add(PurchaseOrderItem(purchase_order_id=order.id, product_id=product.id, quantity=quantity, unit_cost=unit_cost))
        db.session.commit()
        return jsonify({"id": order.id, "status": order.status, "total": float(order.total)}), 201

    @application.post("/api/purchase-orders/<int:order_id>/receive")
    def receive_purchase_order(order_id):
        order = db.session.get(PurchaseOrder, order_id)
        if not order:
            return jsonify(error="Purchase order not found"), 404
        if order.status == "received":
            return jsonify(error="Purchase order has already been received"), 409
        lines = PurchaseOrderItem.query.filter_by(purchase_order_id=order.id).all()
        for line in lines:
            inventory = _inventory_for(order.branch_id, line.product_id)
            if inventory is None:
                inventory = BranchInventory(branch_id=order.branch_id, product_id=line.product_id, quantity=0)
                db.session.add(inventory)
            inventory.quantity += line.quantity
        order.status, order.received_at = "received", datetime.utcnow()
        db.session.commit()
        return jsonify({"id": order.id, "status": order.status, "received_at": order.received_at.isoformat()})

    @application.post("/api/sales")
    def create_sale():
        data = request.get_json(silent=True) or {}
        items = data.get("items")
        if not isinstance(items, list) or not items:
            return jsonify(error="at least one sale item is required"), 400
        try:
            branch_id = _as_int(data.get("branch_id", 1), "branch_id", 1)
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
        if not _branch_or_error(branch_id):
            return jsonify(error="Branch not found"), 404
        customer = None
        if data.get("customer_id"):
            customer = db.session.get(Customer, _as_int(data["customer_id"], "customer_id", 1))
            if not customer:
                return jsonify(error="Customer not found"), 404
        sale_lines, total = [], Decimal("0.00")
        try:
            for item in items:
                product = db.session.get(Product, _as_int(item.get("product_id"), "product_id", 1))
                quantity = _as_int(item.get("quantity"), "quantity", 1)
                if not product:
                    return jsonify(error="Product not found"), 404
                inventory = _inventory_for(branch_id, product.id)
                if inventory is None or inventory.quantity < quantity:
                    return jsonify(error=f"Insufficient stock for {product.name} at this branch"), 409
                line_total = Decimal(product.price) * quantity
                sale_lines.append((product, inventory, quantity))
                total += line_total
        except (ValueError, AttributeError) as exc:
            return jsonify(error=str(exc)), 400
        points = int(total // Decimal("1000")) if customer else 0
        sale = Sale(branch_id=branch_id, customer_id=customer.id if customer else None, customer_name=(customer.name if customer else str(data.get("customer_name") or "Walk-in customer")), total=total, loyalty_points_earned=points)
        db.session.add(sale)
        db.session.flush()
        for product, inventory, quantity in sale_lines:
            inventory.quantity -= quantity
            db.session.add(SaleItem(sale_id=sale.id, product_id=product.id, product_name=product.name, quantity=quantity, unit_price=product.price))
        if customer:
            customer.loyalty_points += points
        db.session.commit()
        return jsonify(sale_receipt_json(sale)), 201

    @application.get("/api/sales/<int:sale_id>/receipt")
    def get_sale_receipt(sale_id):
        sale = db.session.get(Sale, sale_id)
        if sale is None:
            return jsonify(error="Sale not found"), 404
        return jsonify(sale_receipt_json(sale))

    @application.get("/api/sales")
    def sales():
        query = Sale.query.order_by(Sale.created_at.desc())
        if request.args.get("branch_id", type=int):
            query = query.filter_by(branch_id=request.args.get("branch_id", type=int))
        return jsonify([{"id": s.id, "branch_id": s.branch_id, "customer_name": s.customer_name, "total": float(s.total), "created_at": s.created_at.isoformat()} for s in query.limit(100).all()])

    @application.get("/api/reports/daily")
    def daily_report():
        report_date = date.fromisoformat(request.args.get("date", date.today().isoformat()))
        branch_id = request.args.get("branch_id", type=int)
        query = Sale.query.filter(func.date(Sale.created_at) == report_date)
        if branch_id:
            query = query.filter_by(branch_id=branch_id)
        rows = query.all()
        return jsonify({"date": report_date.isoformat(), "branch_id": branch_id, "sales_count": len(rows), "revenue": round(sum(float(s.total) for s in rows), 2), "products_in_catalog": Product.query.count()})

    @application.get("/api/reports/branches/daily")
    def branch_daily_report():
        report_date = date.fromisoformat(request.args.get("date", date.today().isoformat()))
        result = []
        for branch in Branch.query.filter_by(active=True).order_by(Branch.id):
            rows = Sale.query.filter(func.date(Sale.created_at) == report_date, Sale.branch_id == branch.id).all()
            result.append({"branch_id": branch.id, "branch_name": branch.name, "sales_count": len(rows), "revenue": round(sum(float(s.total) for s in rows), 2)})
        return jsonify({"date": report_date.isoformat(), "branches": result, "total_revenue": round(sum(x["revenue"] for x in result), 2), "total_sales": sum(x["sales_count"] for x in result)})

    return application


def seed_demo_data():
    branch_specs = [("Kigali Central", "Kigali, Rwanda"), ("Remera Branch", "Remera, Kigali, Rwanda"), ("Nyamirambo Branch", "Nyamirambo, Kigali, Rwanda")]
    for name, location in branch_specs:
        if not Branch.query.filter_by(name=name).first():
            db.session.add(Branch(name=name, location=location))
    db.session.commit()
    if Product.query.count() == 0:
        db.session.add_all([
            Product(name="Rice 5kg", sku="FM-RICE-05", price=8500, cost_price=6500, stock=40),
            Product(name="Cooking Oil 1L", sku="FM-OIL-01", price=4200, cost_price=3200, stock=55),
            Product(name="Sugar 1kg", sku="FM-SUGAR-1", price=1800, cost_price=1400, stock=70),
            Product(name="Milk 1L", sku="FM-MILK-1", price=1500, cost_price=1100, stock=35),
        ])
        db.session.commit()
    branches = Branch.query.order_by(Branch.id).all()
    for product in Product.query.all():
        for branch in branches:
            if not _inventory_for(branch.id, product.id):
                db.session.add(BranchInventory(branch_id=branch.id, product_id=product.id, quantity=product.stock))
    if Supplier.query.count() == 0:
        db.session.add(Supplier(name="Kigali Wholesale Ltd", phone="0788000000"))
    db.session.commit()


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
