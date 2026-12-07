import os
import base64
import hashlib
import hmac
from decimal import Decimal, InvalidOperation
from datetime import date, datetime, timedelta, timezone
import secrets
from typing import Any, Generator

import httpx
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, create_engine, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./znb_gallery.db")
if APP_ENV == "production" and not DATABASE_URL.startswith("postgresql+psycopg://"):
    raise RuntimeError("Production wajib menggunakan DATABASE_URL PostgreSQL dengan driver psycopg.")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

# Admin credentials and signing keys must be configured in the hosting environment.
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "")
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH", "")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
AUTO_CREATE_TABLES = os.getenv("AUTO_CREATE_TABLES", "true").lower() == "true"
if APP_ENV == "production":
    if AUTO_CREATE_TABLES:
        raise RuntimeError("AUTO_CREATE_TABLES wajib false di production; jalankan Alembic sebagai release job.")
    if not ADMIN_USERNAME or not ADMIN_PASSWORD_HASH:
        raise RuntimeError("ADMIN_USERNAME dan ADMIN_PASSWORD_HASH wajib dikonfigurasi di production.")
    if len(JWT_SECRET_KEY) < 32:
        raise RuntimeError("JWT_SECRET_KEY production wajib memiliki minimal 32 karakter acak.")
password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
optional_oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/customers/login", auto_error=False)


class Base(DeclarativeBase):
    pass


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    image_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    sizes: Mapped[str | None] = mapped_column(String(250), nullable=True)
    colors: Mapped[str | None] = mapped_column(String(250), nullable=True)
    tag: Mapped[str | None] = mapped_column(String(80), nullable=True, default="PRODUK BARU")
    variants: Mapped[list["ProductVariant"]] = relationship(back_populates="product", cascade="all, delete-orphan")


class ProductVariant(Base):
    __tablename__ = "product_variants"
    __table_args__ = (UniqueConstraint("sku", name="uq_product_variants_sku"), UniqueConstraint("product_id", "size", "color", name="uq_product_variant_option"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    sku: Mapped[str] = mapped_column(String(80), nullable=False)
    size: Mapped[str] = mapped_column(String(40), nullable=False)
    color: Mapped[str] = mapped_column(String(60), nullable=False)
    stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    price_override: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    product: Mapped["Product"] = relationship(back_populates="variants")


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"
    __table_args__ = (UniqueConstraint("idempotency_key", name="uq_inventory_movement_idempotency"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)
    variant_id: Mapped[int | None] = mapped_column(ForeignKey("product_variants.id", ondelete="SET NULL"), nullable=True, index=True)
    movement_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    quantity_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    stock_before: Mapped[int] = mapped_column(Integer, nullable=False)
    stock_after: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    reference_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str] = mapped_column(String(500), nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)


class InventoryAdjustmentInput(BaseModel):
    product_id: int = Field(gt=0)
    variant_id: int | None = Field(default=None, gt=0)
    quantity_delta: int = Field(ge=-100000, le=100000)
    reason: str = Field(min_length=3, max_length=500)
    idempotency_key: str = Field(min_length=16, max_length=120)


class ProductVariantInput(BaseModel):
    sku: str | None = Field(default=None, max_length=80)
    size: str = Field(min_length=1, max_length=40)
    color: str = Field(min_length=1, max_length=60)
    stock: int = Field(ge=0)
    price_override: int | None = Field(default=None, ge=0)
    is_active: bool = True


class ProductVariantOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sku: str
    size: str
    color: str
    stock: int
    price_override: int | None
    is_active: bool


class ProductInput(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    category: str = Field(min_length=2, max_length=80)
    price: int = Field(ge=0)
    stock: int = Field(default=0, ge=0)
    image_url: str | None = Field(default=None, max_length=1000)
    description: str | None = None
    sizes: str | None = None
    colors: str | None = None
    tag: str | None = "PRODUK BARU"
    variants: list[ProductVariantInput] | None = Field(default=None, max_length=200)


class ProductOutput(ProductInput):
    model_config = ConfigDict(from_attributes=True)
    id: int
    variants: list[ProductVariantOutput] = []


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    order_number: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    customer_name: Mapped[str] = mapped_column(String(160), nullable=False)
    customer_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    customer_email: Mapped[str | None] = mapped_column(String(180), nullable=True)
    shipping_address: Mapped[str] = mapped_column(Text, nullable=False)
    customer_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    subtotal: Mapped[int] = mapped_column(Integer, nullable=False)
    shipping_cost: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_method: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    payment_status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    payment_token: Mapped[str | None] = mapped_column(String(500), nullable=True)
    payment_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    payment_session_created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    discount_amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reward_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    order_status: Mapped[str] = mapped_column(String(30), nullable=False, default="pending")
    shipping_courier: Mapped[str | None] = mapped_column(String(60), nullable=True)
    shipping_service: Mapped[str | None] = mapped_column(String(120), nullable=True)
    shipping_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    shipping_quote_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    destination_postal_code: Mapped[str | None] = mapped_column(String(10), nullable=True)
    biteship_order_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    actual_shipping_cost: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tracking_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False, index=True)
    product_id: Mapped[int | None] = mapped_column(ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    variant_id: Mapped[int | None] = mapped_column(ForeignKey("product_variants.id", ondelete="SET NULL"), nullable=True)
    product_name: Mapped[str] = mapped_column(String(180), nullable=False)
    unit_price: Mapped[int] = mapped_column(Integer, nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    size: Mapped[str | None] = mapped_column(String(40), nullable=True)
    color: Mapped[str | None] = mapped_column(String(60), nullable=True)
    line_total: Mapped[int] = mapped_column(Integer, nullable=False)
    order: Mapped["Order"] = relationship(back_populates="items")


class OrderItemInput(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(ge=1, le=20)
    size: str | None = Field(default=None, max_length=40)
    color: str | None = Field(default=None, max_length=60)


class OrderCreateInput(BaseModel):
    customer_name: str = Field(min_length=2, max_length=160)
    customer_phone: str = Field(min_length=8, max_length=30)
    customer_email: str | None = Field(default=None, max_length=180)
    shipping_address: str = Field(min_length=10, max_length=2000)
    customer_notes: str | None = Field(default=None, max_length=1000)
    items: list[OrderItemInput] = Field(min_length=1, max_length=30)
    payment_method: str = Field(default="manual_transfer", pattern="^(manual_transfer|qris_manual|midtrans_snap|cod)$")
    shipping_quote_id: str | None = Field(default=None, max_length=64)
    reward_code: str | None = Field(default=None, max_length=40)
    destination_postal_code: str | None = Field(default=None, pattern=r"^\d{5}$")
    idempotency_key: str | None = Field(default=None, min_length=16, max_length=100)


class OrderItemOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    product_id: int | None
    variant_id: int | None = None
    product_name: str
    unit_price: int
    quantity: int
    size: str | None
    color: str | None
    line_total: int


class OrderOutput(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    order_number: str
    customer_name: str
    customer_phone: str
    customer_email: str | None
    shipping_address: str
    subtotal: int
    discount_amount: int
    reward_code: str | None
    shipping_cost: int
    total: int
    payment_method: str
    payment_status: str
    order_status: str
    shipping_courier: str | None
    shipping_service: str | None
    shipping_status: str | None
    shipping_quote_id: str | None
    destination_postal_code: str | None
    biteship_order_id: str | None
    actual_shipping_cost: int | None
    tracking_number: str | None
    created_at: datetime
    items: list[OrderItemOutput]


class CustomerOrderStatusOutput(BaseModel):
    order_number: str
    order_status: str
    payment_status: str
    payment_method: str
    subtotal: int
    discount_amount: int = 0
    reward_code: str | None = None
    shipping_cost: int
    total: int
    shipping_courier: str | None
    tracking_number: str | None
    shipping_service: str | None = None
    shipping_status: str | None = None
    destination_postal_code: str | None = None
    actual_shipping_cost: int | None = None
    created_at: datetime


class ShippingUpdateInput(BaseModel):
    shipping_courier: str = Field(min_length=2, max_length=60)
    tracking_number: str = Field(min_length=4, max_length=100)
    shipping_cost: int = Field(default=0, ge=0, le=10000000)


class AdminLoginInput(BaseModel):
    username: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=256)


class AdminTokenOutput(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def require_auth_configuration() -> None:
    if not ADMIN_USERNAME or not ADMIN_PASSWORD_HASH or not JWT_SECRET_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Admin authentication belum dikonfigurasi di environment server.",
        )


def create_access_token(subject: str) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES)
    return jwt.encode(
        {"sub": subject, "exp": expires_at},
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def get_current_admin(token: str = Depends(oauth2_scheme)) -> str:
    require_auth_configuration()
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Sesi admin tidak valid atau sudah kedaluwarsa.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        username = payload.get("sub")
        if username != ADMIN_USERNAME:
            raise credentials_error
        return username
    except JWTError:
        raise credentials_error


# Database tables are created after all model declarations below.

app = FastAPI(
    title="ZNB Gallery API",
    description="Backend API for ZNB Gallery modest fashion e-commerce",
    version="0.3.0",
)

allowed_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
cors_origin_list = [origin.strip() for origin in allowed_origins.split(",") if origin.strip()]
if APP_ENV == "production" and (
    not cors_origin_list
    or "*" in cors_origin_list
    or any(not origin.startswith("https://") or origin.endswith("/") for origin in cors_origin_list)
):
    raise RuntimeError("CORS_ORIGINS production wajib berisi origin frontend HTTPS yang spesifik tanpa wildcard atau trailing slash.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


@app.get("/")
def root():
    return {"app": "ZNB Gallery API", "status": "running", "version": "0.3.0"}


@app.get("/health")
def health():
    return {"status": "healthy", "service": "znb-gallery-api"}


@app.get("/ready")
def readiness(db: Session = Depends(get_db)):
    try:
        db.execute(select(1))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database belum dapat diakses.")
    return {"status": "ready", "database": "connected"}


@app.post("/api/auth/login", response_model=AdminTokenOutput)
def admin_login(payload: AdminLoginInput):
    require_auth_configuration()
    if payload.username != ADMIN_USERNAME or not password_hash.verify(
        payload.password, ADMIN_PASSWORD_HASH
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Username atau password admin salah.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return AdminTokenOutput(
        access_token=create_access_token(ADMIN_USERNAME),
        expires_in=JWT_EXPIRE_MINUTES * 60,
    )


@app.get("/api/auth/me")
def admin_me(current_admin: str = Depends(get_current_admin)):
    return {"username": current_admin, "role": "admin"}


def get_optional_customer(
    token: str | None = Depends(optional_oauth2_scheme),
    db: Session = Depends(get_db),
):
    if not token:
        return None
    require_customer_auth_configuration()
    unauthorized = HTTPException(
        status_code=401,
        detail="Sesi pelanggan tidak valid atau sudah kedaluwarsa.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        subject = payload.get("sub", "")
        if not isinstance(subject, str) or not subject.startswith("customer:"):
            raise unauthorized
        customer_id = int(subject.split(":", 1)[1])
    except (JWTError, ValueError, TypeError):
        raise unauthorized
    customer = db.get(Customer, customer_id)
    if not customer or not customer.is_active:
        raise unauthorized
    return customer


@app.post("/api/orders", response_model=OrderOutput, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreateInput,
    db: Session = Depends(get_db),
    customer = Depends(get_optional_customer),
):
    # Return the original order on a retried request so stock is never reserved twice.
    if payload.idempotency_key:
        existing_order = db.scalar(select(Order).where(Order.idempotency_key == payload.idempotency_key))
        if existing_order:
            return existing_order

    shipping_quote = None
    if payload.shipping_quote_id:
        shipping_quote = db.get(ShippingQuote, payload.shipping_quote_id)
        if not shipping_quote:
            raise HTTPException(status_code=404, detail="Pilihan ongkir tidak ditemukan. Silakan cek ongkir kembali.")
        quote_expiry = shipping_quote.expires_at
        if quote_expiry.tzinfo is None:
            quote_expiry = quote_expiry.replace(tzinfo=timezone.utc)
        if quote_expiry <= datetime.now(timezone.utc):
            raise HTTPException(status_code=409, detail="Pilihan ongkir sudah kedaluwarsa. Silakan cek ongkir kembali.")
        if shipping_quote.used_by_order_number:
            raise HTTPException(status_code=409, detail="Pilihan ongkir sudah digunakan untuk pesanan lain.")
        if payload.destination_postal_code != shipping_quote.destination_postal_code:
            raise HTTPException(status_code=409, detail="Kode pos tidak sesuai dengan pilihan ongkir.")
        if payload.payment_method == "cod" and not shipping_quote.available_for_cash_on_delivery:
            raise HTTPException(status_code=409, detail="Kurir ini tidak mendukung COD untuk alamat tujuan.")
    elif payload.payment_method == "midtrans_snap":
        raise HTTPException(status_code=422, detail="Pembayaran online memerlukan pilihan layanan pengiriman dan ongkir.")
    elif os.getenv("BITESHIP_API_KEY", "").strip():
        raise HTTPException(status_code=422, detail="Pilih layanan pengiriman terlebih dahulu dengan mengecek ongkir.")

    # Aggregate quantities only for stock validation; preserve each size/color line in the order.
    quantities: dict[int, int] = {}
    for item in payload.items:
        quantities[item.product_id] = quantities.get(item.product_id, 0) + item.quantity

    order_items: list[OrderItem] = []
    transaction_movements: list[InventoryMovement] = []
    subtotal = 0
    try:
        products: dict[int, Product] = {}
        for product_id, quantity in quantities.items():
            product = db.get(Product, product_id)
            if not product:
                raise HTTPException(status_code=404, detail=f"Produk dengan ID {product_id} tidak ditemukan.")
            active_variants = [variant for variant in product.variants if variant.is_active]
            if not active_variants:
                reservation = db.execute(
                    update(Product).where(Product.id == product_id, Product.stock >= quantity)
                    .values(stock=Product.stock - quantity)
                )
                if reservation.rowcount != 1:
                    db.refresh(product)
                    raise HTTPException(status_code=409, detail=f"Stok {product.name} tidak mencukupi. Sisa stok: {product.stock}.")
                stock_after = db.scalar(select(Product.stock).where(Product.id == product_id))
                movement = InventoryMovement(
                    product_id=product_id, movement_type="sale", quantity_delta=-quantity,
                    stock_before=int(stock_after) + quantity, stock_after=int(stock_after),
                    reference_type="order", reference_id="pending",
                    notes="Reservasi stok saat checkout",
                )
                db.add(movement)
                transaction_movements.append(movement)
            products[product_id] = db.scalar(
                select(Product).where(Product.id == product_id).execution_options(populate_existing=True)
            )

        for item in payload.items:
            product = products[item.product_id]
            active_variants = [variant for variant in product.variants if variant.is_active]
            selected_variant = None
            if active_variants:
                if not item.size or not item.color:
                    raise HTTPException(status_code=422, detail=f"Pilih ukuran dan warna untuk produk {product.name}.")
                selected_variant = next((v for v in active_variants if v.size.casefold() == item.size.casefold() and v.color.casefold() == item.color.casefold()), None)
                if not selected_variant:
                    raise HTTPException(status_code=404, detail=f"Kombinasi ukuran {item.size} dan warna {item.color} tidak tersedia untuk {product.name}.")
                reservation = db.execute(
                    update(ProductVariant).where(ProductVariant.id == selected_variant.id, ProductVariant.stock >= item.quantity, ProductVariant.is_active.is_(True))
                    .values(stock=ProductVariant.stock - item.quantity)
                )
                if reservation.rowcount != 1:
                    db.refresh(selected_variant)
                    raise HTTPException(status_code=409, detail=f"Stok varian {product.name} ({item.size}/{item.color}) tidak mencukupi.")
                variant_stock_after = db.scalar(select(ProductVariant.stock).where(ProductVariant.id == selected_variant.id))
                movement = InventoryMovement(
                    product_id=product.id,
                    variant_id=selected_variant.id,
                    movement_type="sale",
                    quantity_delta=-item.quantity,
                    stock_before=int(variant_stock_after) + item.quantity,
                    stock_after=int(variant_stock_after),
                    reference_type="order",
                    reference_id="pending",
                    notes="Reservasi stok saat checkout",
                )
                db.add(movement)
                transaction_movements.append(movement)
                aggregate_reservation = db.execute(
                    update(Product).where(Product.id == product.id, Product.stock >= item.quantity)
                    .values(stock=Product.stock - item.quantity)
                )
                if aggregate_reservation.rowcount != 1:
                    raise HTTPException(status_code=409, detail=f"Stok agregat {product.name} tidak mencukupi.")
                unit_price = selected_variant.price_override if selected_variant.price_override is not None else product.price
            else:
                unit_price = product.price
            line_total = unit_price * item.quantity
            subtotal += line_total
            order_items.append(OrderItem(
                product_id=product.id,
                variant_id=selected_variant.id if selected_variant else None,
                product_name=product.name,
                unit_price=unit_price,
                quantity=item.quantity,
                size=item.size,
                color=item.color,
                line_total=line_total,
            ))

        reward_redemption = None
        discount_amount = 0
        if payload.reward_code:
            if not customer:
                raise HTTPException(status_code=401, detail="Login diperlukan untuk menggunakan kode reward.")
            reward_redemption = db.scalar(
                select(RewardRedemption).where(
                    RewardRedemption.code == payload.reward_code.strip().upper(),
                    RewardRedemption.customer_id == customer.id,
                    RewardRedemption.status == "active",
                )
            )
            if not reward_redemption:
                raise HTTPException(status_code=404, detail="Kode reward tidak ditemukan atau sudah digunakan.")
            reward_expiry = reward_redemption.expires_at
            if reward_expiry.tzinfo is None:
                reward_expiry = reward_expiry.replace(tzinfo=timezone.utc)
            now_utc = datetime.now(timezone.utc)
            if reward_expiry <= now_utc:
                raise HTTPException(status_code=409, detail="Kode reward sudah kedaluwarsa.")
            # Claim the redemption atomically so two concurrent checkouts cannot spend one code twice.
            claim = db.execute(
                update(RewardRedemption)
                .where(
                    RewardRedemption.id == reward_redemption.id,
                    RewardRedemption.customer_id == customer.id,
                    RewardRedemption.status == "active",
                    RewardRedemption.expires_at > now_utc,
                )
                .values(status="applied")
                .execution_options(synchronize_session=False)
            )
            if claim.rowcount != 1:
                raise HTTPException(status_code=409, detail="Kode reward sudah digunakan atau kedaluwarsa.")
            reward_redemption.status = "applied"
            discount_amount = min(reward_redemption.discount_value, subtotal)
        order_number = "ZNB-" + datetime.now(timezone.utc).strftime("%Y%m%d") + "-" + secrets.token_hex(6).upper()
        if reward_redemption:
            reward_redemption.applied_order_number = order_number

        order = Order(
            customer_id=customer.id if customer else None,
            order_number=order_number,
            idempotency_key=payload.idempotency_key,
            customer_name=payload.customer_name,
            customer_phone=payload.customer_phone,
            customer_email=payload.customer_email,
            shipping_address=payload.shipping_address,
            customer_notes=payload.customer_notes,
            subtotal=subtotal,
            discount_amount=discount_amount,
            reward_code=reward_redemption.code if reward_redemption else None,
            shipping_cost=shipping_quote.price if shipping_quote else 0,
            total=subtotal - discount_amount + (shipping_quote.price if shipping_quote else 0),
            shipping_courier=shipping_quote.courier_name if shipping_quote else None,
            shipping_service=shipping_quote.service_name if shipping_quote else None,
            shipping_status="awaiting_booking" if shipping_quote else None,
            shipping_quote_id=shipping_quote.id if shipping_quote else None,
            destination_postal_code=shipping_quote.destination_postal_code if shipping_quote else payload.destination_postal_code,
            payment_method=payload.payment_method,
            payment_status="pending",
            order_status="pending",
            items=order_items,
        )
        db.add(order)
        db.flush()
        for movement in transaction_movements:
            movement.reference_id = order.order_number
        if shipping_quote:
            shipping_quote.used_by_order_number = order.order_number
        db.commit()
        db.refresh(order)
        return order
    except IntegrityError:
        db.rollback()
        # A concurrent retry may have inserted the same key after our initial lookup.
        if payload.idempotency_key:
            existing_order = db.scalar(select(Order).where(Order.idempotency_key == payload.idempotency_key))
            if existing_order:
                return existing_order
        raise HTTPException(status_code=409, detail="Permintaan pesanan bentrok. Silakan ulangi dengan kunci checkout baru.")
    except Exception:
        db.rollback()
        raise


@app.get("/api/orders/{order_number}/status", response_model=CustomerOrderStatusOutput)
def customer_order_status(
    order_number: str,
    phone: str = Query(min_length=8, max_length=30),
    db: Session = Depends(get_db),
):
    order = db.scalar(select(Order).where(Order.order_number == order_number))
    if not order or order.customer_phone.strip() != phone.strip():
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan. Periksa nomor pesanan dan WhatsApp.")
    return order


@app.get("/api/admin/orders", response_model=list[OrderOutput])
def list_admin_orders(
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    return list(db.scalars(select(Order).order_by(Order.created_at.desc())).all())


@app.patch("/api/admin/orders/{order_number}/status", response_model=OrderOutput)
def update_order_status(
    order_number: str,
    order_status: str = Query(pattern="^(pending|processing|shipped|completed|cancelled)$"),
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    order = db.scalar(select(Order).where(Order.order_number == order_number))
    if not order:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan.")
    allowed_transitions = {
        "pending": {"processing", "cancelled"},
        "processing": {"shipped", "cancelled"},
        "shipped": {"completed"},
        "completed": set(),
        "cancelled": set(),
    }
    if order_status != order.order_status and order_status not in allowed_transitions.get(order.order_status, set()):
        raise HTTPException(status_code=409, detail=f"Perubahan status dari {order.order_status} ke {order_status} tidak diizinkan.")
    if order_status == "shipped" and (not order.shipping_courier or not order.tracking_number):
        raise HTTPException(status_code=409, detail="Isi nama ekspedisi dan nomor resi sebelum mengubah status menjadi shipped.")
    if order_status == "shipped" and order.payment_method != "cod" and order.payment_status != "paid":
        raise HTTPException(status_code=409, detail="Pesanan non-COD harus lunas sebelum dikirim.")
    if order_status == "completed" and order.payment_status != "paid":
        raise HTTPException(status_code=409, detail="Pesanan hanya dapat diselesaikan setelah pembayaran dikonfirmasi.")

    if order_status == "cancelled" and order.order_status != "cancelled":
        if order.payment_status == "paid":
            raise HTTPException(status_code=409, detail="Pesanan sudah dibayar. Catat refund terlebih dahulu sebelum membatalkan.")
        for item in order.items:
            if item.product_id is not None:
                product = db.get(Product, item.product_id)
                if product:
                    if item.variant_id:
                        matching_variant = db.get(ProductVariant, item.variant_id)
                        if matching_variant:
                            before = matching_variant.stock
                            matching_variant.stock += item.quantity
                            if matching_variant.is_active:
                                product.stock += item.quantity
                            db.add(InventoryMovement(
                                product_id=product.id,
                                variant_id=matching_variant.id,
                                movement_type="cancellation_return",
                                quantity_delta=item.quantity,
                                stock_before=before,
                                stock_after=matching_variant.stock,
                                reference_type="order",
                                reference_id=order.order_number,
                                notes="Pengembalian stok karena pesanan dibatalkan",
                                created_by=current_admin,
                            ))
                    else:
                        before = product.stock
                        product.stock += item.quantity
                        db.add(InventoryMovement(
                            product_id=product.id,
                            movement_type="cancellation_return",
                            quantity_delta=item.quantity,
                            stock_before=before,
                            stock_after=product.stock,
                            reference_type="order",
                            reference_id=order.order_number,
                            notes="Pengembalian stok karena pesanan dibatalkan",
                            created_by=current_admin,
                        ))
        if order.reward_code:
            redemption = db.scalar(select(RewardRedemption).where(
                RewardRedemption.code == order.reward_code,
                RewardRedemption.status == "applied",
            ))
            if redemption:
                redemption.status = "active"
                redemption.applied_order_number = None

    order.order_status = order_status
    db.commit()
    db.refresh(order)
    return order


@app.patch("/api/admin/orders/{order_number}/payment-status", response_model=OrderOutput)
def update_payment_status(
    order_number: str,
    payment_status: str = Query(pattern="^(pending|paid|failed|refunded)$"),
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    order = db.scalar(select(Order).where(Order.order_number == order_number))
    if not order:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan.")
    if order.order_status == "cancelled" and payment_status == "paid":
        raise HTTPException(status_code=409, detail="Pesanan yang dibatalkan tidak dapat ditandai lunas.")
    allowed_payment_transitions = {
        "pending": {"paid", "failed"},
        "failed": {"pending"},
        "paid": {"refunded"},
        "refunded": set(),
    }
    if payment_status != order.payment_status and payment_status not in allowed_payment_transitions.get(order.payment_status, set()):
        raise HTTPException(status_code=409, detail=f"Perubahan pembayaran dari {order.payment_status} ke {payment_status} tidak diizinkan.")
    if payment_status == "paid" and order.order_status == "cancelled":
        raise HTTPException(status_code=409, detail="Pesanan yang dibatalkan tidak dapat ditandai lunas.")
    order.payment_status = payment_status
    db.commit()
    db.refresh(order)
    return order


@app.patch("/api/admin/orders/{order_number}/shipping", response_model=OrderOutput)
def update_order_shipping(
    order_number: str,
    payload: ShippingUpdateInput,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    order = db.scalar(select(Order).where(Order.order_number == order_number))
    if not order:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan.")
    if order.order_status == "cancelled":
        raise HTTPException(status_code=409, detail="Pesanan yang dibatalkan tidak dapat dikirim.")
    if order.order_status in {"shipped", "completed"}:
        raise HTTPException(status_code=409, detail="Data pengiriman tidak dapat diubah setelah pesanan dikirim.")
    if order.payment_status == "paid" and payload.shipping_cost != order.shipping_cost:
        raise HTTPException(status_code=409, detail="Ongkos kirim tidak dapat diubah setelah pembayaran dikonfirmasi.")
    order.shipping_courier = payload.shipping_courier.strip()
    order.tracking_number = payload.tracking_number.strip()
    order.shipping_cost = payload.shipping_cost
    order.total = order.subtotal + payload.shipping_cost
    if order.order_status == "pending":
        order.order_status = "processing"
    db.commit()
    db.refresh(order)
    return order


def inventory_movement_to_dict(row: InventoryMovement) -> dict[str, Any]:
    return {
        "id": row.id,
        "product_id": row.product_id,
        "variant_id": row.variant_id,
        "movement_type": row.movement_type,
        "quantity_delta": row.quantity_delta,
        "stock_before": row.stock_before,
        "stock_after": row.stock_after,
        "reference_type": row.reference_type,
        "reference_id": row.reference_id,
        "notes": row.notes,
        "created_by": row.created_by,
        "created_at": row.created_at,
    }


@app.get("/api/admin/inventory/movements")
def list_inventory_movements(
    product_id: int | None = Query(default=None, gt=0),
    variant_id: int | None = Query(default=None, gt=0),
    movement_type: str | None = Query(default=None, pattern="^(opening|restock|sale|cancellation_return|adjustment|return)$"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    statement = select(InventoryMovement).order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc())
    if product_id is not None:
        statement = statement.where(InventoryMovement.product_id == product_id)
    if variant_id is not None:
        statement = statement.where(InventoryMovement.variant_id == variant_id)
    if movement_type:
        statement = statement.where(InventoryMovement.movement_type == movement_type)
    rows = db.scalars(statement.offset(offset).limit(limit)).all()
    return {"items": [inventory_movement_to_dict(row) for row in rows], "limit": limit, "offset": offset}


@app.post("/api/admin/inventory/adjustments", status_code=status.HTTP_201_CREATED)
def adjust_inventory(
    payload: InventoryAdjustmentInput,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    if payload.quantity_delta == 0:
        raise HTTPException(status_code=422, detail="Perubahan stok tidak boleh nol.")
    existing = db.scalar(select(InventoryMovement).where(InventoryMovement.idempotency_key == payload.idempotency_key))
    if existing:
        return {**inventory_movement_to_dict(existing), "duplicate": True}
    product = db.get(Product, payload.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan.")
    active_product_variants = [variant for variant in product.variants if variant.is_active]
    if active_product_variants and payload.variant_id is None:
        raise HTTPException(status_code=422, detail="Pilih SKU/varian untuk penyesuaian stok produk ini.")
    if payload.variant_id is not None:
        variant = db.get(ProductVariant, payload.variant_id)
        if not variant or variant.product_id != product.id:
            raise HTTPException(status_code=404, detail="SKU tidak ditemukan pada produk tersebut.")
        new_stock = variant.stock + payload.quantity_delta
        if new_stock < 0:
            raise HTTPException(status_code=409, detail="Penyesuaian akan membuat stok SKU menjadi negatif.")
        if variant.is_active and product.stock + payload.quantity_delta < 0:
            raise HTTPException(status_code=409, detail="Penyesuaian akan membuat stok agregat produk menjadi negatif.")
        before = variant.stock
        variant.stock = new_stock
        if variant.is_active:
            product.stock += payload.quantity_delta
        movement = InventoryMovement(
            product_id=product.id, variant_id=variant.id, movement_type="restock" if payload.quantity_delta > 0 else "adjustment",
            quantity_delta=payload.quantity_delta, stock_before=before, stock_after=new_stock,
            reference_type="admin_adjustment", reference_id=payload.idempotency_key,
            idempotency_key=payload.idempotency_key, notes=payload.reason.strip(), created_by=current_admin,
        )
    else:
        new_stock = product.stock + payload.quantity_delta
        if new_stock < 0:
            raise HTTPException(status_code=409, detail="Penyesuaian akan membuat stok produk menjadi negatif.")
        before = product.stock
        product.stock = new_stock
        movement = InventoryMovement(
            product_id=product.id, movement_type="restock" if payload.quantity_delta > 0 else "adjustment",
            quantity_delta=payload.quantity_delta, stock_before=before, stock_after=new_stock,
            reference_type="admin_adjustment", reference_id=payload.idempotency_key,
            idempotency_key=payload.idempotency_key, notes=payload.reason.strip(), created_by=current_admin,
        )
    db.add(movement)
    try:
        db.commit()
        db.refresh(movement)
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(InventoryMovement).where(InventoryMovement.idempotency_key == payload.idempotency_key))
        if existing:
            return {**inventory_movement_to_dict(existing), "duplicate": True}
        raise HTTPException(status_code=409, detail="Penyesuaian stok bentrok. Silakan coba kembali.")
    return inventory_movement_to_dict(movement)


@app.get("/api/products", response_model=list[ProductOutput])
def list_products(category: str | None = None, search: str | None = None, db: Session = Depends(get_db)):
    statement = select(Product).order_by(Product.id.desc())
    if category and category.lower() != "semua":
        statement = statement.where(Product.category.ilike(category))
    if search:
        statement = statement.where(Product.name.ilike(f"%{search}%"))
    return list(db.scalars(statement).all())


@app.post("/api/products", response_model=ProductOutput, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: ProductInput,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    values = payload.model_dump(exclude={"variants"})
    product = Product(**values)
    db.add(product)
    db.flush()
    if payload.variants:
        for variant_data in payload.variants:
            variant = ProductVariant(product_id=product.id, sku=(variant_data.sku or "").strip() or "ZNB-" + secrets.token_hex(5).upper(), **variant_data.model_dump(exclude={"sku"}))
            db.add(variant)
            db.flush()
            if variant_data.stock:
                db.add(InventoryMovement(
                    product_id=product.id, variant_id=variant.id, movement_type="opening",
                    quantity_delta=variant_data.stock, stock_before=0, stock_after=variant_data.stock,
                    reference_type="product", reference_id=str(product.id),
                    notes="Stok awal saat produk dibuat", created_by=current_admin,
                ))
        product.stock = sum(v.stock for v in payload.variants if v.is_active)
    elif product.stock:
        db.add(InventoryMovement(
            product_id=product.id, movement_type="opening",
            quantity_delta=product.stock, stock_before=0, stock_after=product.stock,
            reference_type="product", reference_id=str(product.id),
            notes="Stok awal saat produk dibuat", created_by=current_admin,
        ))
    db.commit()
    db.refresh(product)
    return product


@app.get("/api/products/{product_id}", response_model=ProductOutput)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    return product


@app.put("/api/products/{product_id}", response_model=ProductOutput)
def update_product(
    product_id: int,
    payload: ProductInput,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    existing_variants = list(product.variants)
    original_product_stock = product.stock
    for key, value in payload.model_dump(exclude={"variants"}).items():
        setattr(product, key, value)

    if payload.variants is not None:
        existing_by_key = {(v.size.casefold(), v.color.casefold()): v for v in existing_variants}
        existing_by_sku = {v.sku: v for v in existing_variants}
        incoming_keys = set()
        incoming_skus = set()
        for variant_data in payload.variants:
            key = (variant_data.size.casefold(), variant_data.color.casefold())
            sku_value = (variant_data.sku or "").strip()
            if key in incoming_keys:
                raise HTTPException(status_code=409, detail="Kombinasi ukuran dan warna varian tidak boleh duplikat.")
            incoming_keys.add(key)
            if sku_value:
                if sku_value in incoming_skus:
                    raise HTTPException(status_code=409, detail="SKU varian tidak boleh duplikat.")
                incoming_skus.add(sku_value)
            variant = existing_by_sku.get(sku_value) if sku_value else None
            variant = variant or existing_by_key.get(key)
            if sku_value:
                duplicate_sku = db.scalar(select(ProductVariant).where(ProductVariant.sku == sku_value))
                if duplicate_sku and (variant is None or duplicate_sku.id != variant.id):
                    raise HTTPException(status_code=409, detail=f"SKU {sku_value} sudah digunakan produk lain.")
            if variant:
                before = variant.stock
                variant.sku = sku_value or variant.sku
                variant.size = variant_data.size
                variant.color = variant_data.color
                variant.stock = variant_data.stock
                variant.price_override = variant_data.price_override
                variant.is_active = variant_data.is_active
                delta = variant_data.stock - before
                if delta:
                    db.add(InventoryMovement(
                        product_id=product.id, variant_id=variant.id,
                        movement_type="restock" if delta > 0 else "adjustment",
                        quantity_delta=delta, stock_before=before, stock_after=variant_data.stock,
                        reference_type="product_edit", reference_id=str(product.id),
                        notes="Perubahan stok melalui formulir produk", created_by=current_admin,
                    ))
            else:
                new_variant = ProductVariant(
                    product_id=product.id,
                    sku=sku_value or "ZNB-" + secrets.token_hex(5).upper(),
                    size=variant_data.size,
                    color=variant_data.color,
                    stock=variant_data.stock,
                    price_override=variant_data.price_override,
                    is_active=variant_data.is_active,
                )
                db.add(new_variant)
                db.flush()
                if variant_data.stock:
                    db.add(InventoryMovement(
                        product_id=product.id, variant_id=new_variant.id, movement_type="opening",
                        quantity_delta=variant_data.stock, stock_before=0, stock_after=variant_data.stock,
                        reference_type="product_edit", reference_id=str(product.id),
                        notes="SKU baru ditambahkan melalui formulir produk", created_by=current_admin,
                    ))
        for variant in existing_variants:
            if (variant.size.casefold(), variant.color.casefold()) not in incoming_keys:
                variant.is_active = False
        product.stock = sum(v.stock for v in payload.variants if v.is_active)
    elif any(variant.is_active for variant in existing_variants):
        # Aggregate stock is derived from active SKUs and must not be edited independently.
        product.stock = sum(variant.stock for variant in existing_variants if variant.is_active)
    elif product.stock != original_product_stock:
        delta = product.stock - original_product_stock
        db.add(InventoryMovement(
            product_id=product.id, movement_type="restock" if delta > 0 else "adjustment",
            quantity_delta=delta, stock_before=original_product_stock, stock_after=product.stock,
            reference_type="product_edit", reference_id=str(product.id),
            notes="Perubahan stok melalui formulir produk", created_by=current_admin,
        ))
    db.commit()
    db.refresh(product)
    return product

@app.delete("/api/products/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Produk tidak ditemukan")
    db.delete(product)
    db.commit()
    return None


@app.get("/api/admin/inventory")
def admin_inventory(
    low_stock_threshold: int = Query(default=5, ge=0, le=1000),
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    products = db.scalars(select(Product).order_by(Product.name.asc())).all()
    low_stock = []
    for product in products:
        active_variants = [variant for variant in product.variants if variant.is_active]
        if active_variants:
            low_variants = [
                {
                    "sku": variant.sku,
                    "size": variant.size,
                    "color": variant.color,
                    "stock": variant.stock,
                }
                for variant in active_variants
                if variant.stock <= low_stock_threshold
            ]
            if low_variants:
                low_stock.append({
                    "product_id": product.id,
                    "name": product.name,
                    "stock": product.stock,
                    "low_stock_variants": low_variants,
                })
        elif product.stock <= low_stock_threshold:
            low_stock.append({
                "product_id": product.id,
                "name": product.name,
                "stock": product.stock,
                "low_stock_variants": [],
            })
    return {
        "total_products": len(products),
        "total_stock_units": sum(product.stock for product in products),
        "low_stock_threshold": low_stock_threshold,
        "low_stock_products": low_stock,
    }


@app.get("/api/admin/reports/sales")
def admin_sales_report(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="Tanggal awal tidak boleh melewati tanggal akhir.")
    statement = select(Order).order_by(Order.created_at.asc())
    orders = db.scalars(statement).all()
    if date_from:
        orders = [order for order in orders if order.created_at.date() >= date_from]
    if date_to:
        orders = [order for order in orders if order.created_at.date() <= date_to]

    paid_orders = [order for order in orders if order.payment_status == "paid" and order.order_status != "cancelled"]
    product_revenue = sum(max(0, order.subtotal - order.discount_amount) for order in paid_orders)
    shipping_revenue = sum(order.shipping_cost for order in paid_orders)
    gross_paid = sum(order.total for order in paid_orders)
    payment_methods: dict[str, dict[str, int]] = {}
    daily_sales: dict[str, dict[str, int]] = {}
    top_products: dict[str, dict[str, int]] = {}
    for order in paid_orders:
        method = order.payment_method
        payment_methods.setdefault(method, {"orders": 0, "amount": 0})
        payment_methods[method]["orders"] += 1
        payment_methods[method]["amount"] += order.total
        day = order.created_at.date().isoformat()
        daily_sales.setdefault(day, {"orders": 0, "revenue": 0})
        daily_sales[day]["orders"] += 1
        daily_sales[day]["revenue"] += order.total
        order_items = list(order.items)
        discount_shares = [
            (order.discount_amount * item.line_total) // order.subtotal if order.subtotal > 0 else 0
            for item in order_items
        ]
        discount_remaining = max(0, order.discount_amount - sum(discount_shares))
        for index, item in enumerate(order_items):
            extra_discount = min(discount_remaining, item.line_total - discount_shares[index])
            discount_shares[index] += extra_discount
            discount_remaining -= extra_discount
        for item, discount_share in zip(order_items, discount_shares):
            net_item_revenue = max(0, item.line_total - discount_share)
            row = top_products.setdefault(item.product_name, {"quantity": 0, "revenue": 0})
            row["quantity"] += item.quantity
            row["revenue"] += net_item_revenue

    return {
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "order_count": len(orders),
        "paid_order_count": len(paid_orders),
        "cancelled_order_count": sum(1 for order in orders if order.order_status == "cancelled"),
        "pending_payment_count": sum(1 for order in orders if order.payment_status == "pending" and order.order_status != "cancelled"),
        "gross_paid": gross_paid,
        "product_revenue": product_revenue,
        "shipping_revenue": shipping_revenue,
        "discount_total": sum(order.discount_amount for order in paid_orders),
        "average_order_value": round(gross_paid / len(paid_orders)) if paid_orders else 0,
        "payment_methods": payment_methods,
        "daily_sales": [{"date": key, **value} for key, value in sorted(daily_sales.items())],
        "top_products": [
            {"product_name": key, **value}
            for key, value in sorted(top_products.items(), key=lambda item: item[1]["revenue"], reverse=True)[:10]
        ],
    }


# ---------------------------------------------------------------------------
# Customer accounts and engagement games
# ---------------------------------------------------------------------------

class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    username: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(500), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    email: Mapped[str | None] = mapped_column(String(180), nullable=True)
    points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class PointTransaction(Base):
    __tablename__ = "point_transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    reason: Mapped[str] = mapped_column(String(120), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class GameActivity(Base):
    __tablename__ = "game_activities"
    __table_args__ = (UniqueConstraint("customer_id", "game_key", "activity_date", name="uq_customer_game_day"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    game_key: Mapped[str] = mapped_column(String(40), nullable=False)
    activity_date: Mapped[date] = mapped_column(nullable=False)
    points_awarded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)





class BiteshipWebhookEvent(Base):
    __tablename__ = "biteship_webhook_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    delivery_id: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    event: Mapped[str] = mapped_column(String(40), nullable=False)
    biteship_order_id: Mapped[str] = mapped_column(String(80), nullable=False)
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class Reward(Base):
    __tablename__ = "rewards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    points_cost: Mapped[int] = mapped_column(Integer, nullable=False)
    discount_value: Mapped[int] = mapped_column(Integer, nullable=False)
    stock: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class RewardRedemption(Base):
    __tablename__ = "reward_redemptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), nullable=False, index=True)
    reward_id: Mapped[int] = mapped_column(ForeignKey("rewards.id"), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    points_spent: Mapped[int] = mapped_column(Integer, nullable=False)
    discount_value: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")
    applied_order_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


class ShippingQuote(Base):
    __tablename__ = "shipping_quotes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    destination_postal_code: Mapped[str] = mapped_column(String(10), nullable=False)
    courier_company: Mapped[str] = mapped_column(String(60), nullable=False)
    courier_name: Mapped[str] = mapped_column(String(80), nullable=False)
    courier_type: Mapped[str] = mapped_column(String(40), nullable=False)
    service_name: Mapped[str] = mapped_column(String(120), nullable=False)
    service_code: Mapped[str] = mapped_column(String(40), nullable=False)
    price: Mapped[int] = mapped_column(Integer, nullable=False)
    duration: Mapped[str | None] = mapped_column(String(60), nullable=True)
    available_for_cash_on_delivery: Mapped[bool] = mapped_column(default=False, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_by_order_number: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)


# Re-run local create_all after customer and game models have been registered.
# Production continues to use explicit Alembic migrations.
if AUTO_CREATE_TABLES:
    Base.metadata.create_all(bind=engine)


class CustomerRegisterInput(BaseModel):
    username: str = Field(min_length=4, max_length=40, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(min_length=8, max_length=30)
    email: str | None = Field(default=None, max_length=180)


class CustomerLoginInput(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=128)


class CustomerOutput(BaseModel):
    id: int
    username: str
    full_name: str
    phone: str
    email: str | None
    points: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CustomerTokenOutput(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    customer: CustomerOutput


def jakarta_today() -> date:
    return datetime.now(ZoneInfo('Asia/Jakarta')).date()

QUIZ_QUESTIONS = [
    {"id": "modest-01", "question": "Aksesori yang umum digunakan untuk menutup kepala disebut?", "options": [{"label": "Hijab", "value": "hijab"}, {"label": "Ikat pinggang", "value": "belt"}, {"label": "Gelang", "value": "bracelet"}], "answer": "hijab"},
    {"id": "modest-02", "question": "Bahan yang dikenal ringan dan nyaman untuk pakaian harian di cuaca panas adalah?", "options": [{"label": "Katun", "value": "katun"}, {"label": "Wol tebal", "value": "wol"}, {"label": "Kulit sintetis", "value": "kulit"}], "answer": "katun"},
    {"id": "modest-03", "question": "Manakah yang termasuk warna netral dan mudah dipadukan?", "options": [{"label": "Krem", "value": "krem"}, {"label": "Neon menyala", "value": "neon"}, {"label": "Fluoresen", "value": "fluoresen"}], "answer": "krem"},
    {"id": "modest-04", "question": "Apa ciri utama potongan busana modest?", "options": [{"label": "Longgar dan tidak menerawang", "value": "loose"}, {"label": "Sangat ketat", "value": "ketat"}, {"label": "Transparan", "value": "transparan"}], "answer": "loose"},
    {"id": "modest-05", "question": "Apa fungsi furing pada busana?", "options": [{"label": "Lapisan bagian dalam", "value": "lapisan"}, {"label": "Hiasan sepatu", "value": "sepatu"}, {"label": "Pengikat pinggang", "value": "ikat"}], "answer": "lapisan"},
]


def daily_quiz_question(day: date) -> dict[str, Any]:
    question = QUIZ_QUESTIONS[day.toordinal() % len(QUIZ_QUESTIONS)]
    return {key: value for key, value in question.items() if key != "answer"}


def require_customer_auth_configuration() -> None:
    if not JWT_SECRET_KEY:
        raise HTTPException(status_code=503, detail="Autentikasi pelanggan belum dikonfigurasi di server.")


def create_customer_access_token(customer_id: int) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=JWT_EXPIRE_MINUTES)
    return jwt.encode(
        {"sub": f"customer:{customer_id}", "exp": expires_at},
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def get_current_customer(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Customer:
    require_customer_auth_configuration()
    unauthorized = HTTPException(
        status_code=401,
        detail="Sesi pelanggan tidak valid atau sudah kedaluwarsa.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        subject = payload.get("sub", "")
        if not isinstance(subject, str) or not subject.startswith("customer:"):
            raise unauthorized
        customer_id = int(subject.split(":", 1)[1])
    except (JWTError, ValueError, TypeError):
        raise unauthorized
    customer = db.get(Customer, customer_id)
    if not customer or not customer.is_active:
        raise unauthorized
    return customer


def add_customer_points(db: Session, customer: Customer, points: int, reason: str, reference: str | None = None) -> None:
    if points <= 0:
        raise ValueError("Poin yang diberikan harus lebih besar dari nol.")
    customer.points += points
    db.add(PointTransaction(customer_id=customer.id, points=points, reason=reason, reference=reference))


@app.post("/api/customers/register", response_model=CustomerTokenOutput, status_code=status.HTTP_201_CREATED)
def register_customer(payload: CustomerRegisterInput, db: Session = Depends(get_db)):
    require_customer_auth_configuration()
    username = payload.username.strip().lower()
    if db.scalar(select(Customer).where(Customer.username == username)):
        raise HTTPException(status_code=409, detail="Username sudah digunakan. Silakan pilih username lain.")
    customer = Customer(
        username=username,
        password_hash=password_hash.hash(payload.password),
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        email=payload.email.strip().lower() if payload.email else None,
    )
    db.add(customer)
    try:
        db.commit()
        db.refresh(customer)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Username sudah digunakan. Silakan pilih username lain.")
    return CustomerTokenOutput(
        access_token=create_customer_access_token(customer.id),
        expires_in=JWT_EXPIRE_MINUTES * 60,
        customer=customer,
    )


@app.post("/api/customers/login", response_model=CustomerTokenOutput)
def login_customer(payload: CustomerLoginInput, db: Session = Depends(get_db)):
    require_customer_auth_configuration()
    customer = db.scalar(select(Customer).where(Customer.username == payload.username.strip().lower()))
    if not customer or not customer.is_active or not password_hash.verify(payload.password, customer.password_hash):
        raise HTTPException(status_code=401, detail="Username atau password salah.")
    return CustomerTokenOutput(
        access_token=create_customer_access_token(customer.id),
        expires_in=JWT_EXPIRE_MINUTES * 60,
        customer=customer,
    )


@app.get("/api/customers/me", response_model=CustomerOutput)
def customer_me(customer: Customer = Depends(get_current_customer)):
    return customer


@app.get("/api/customers/me/orders", response_model=list[OrderOutput])
def customer_order_history(
    customer: Customer = Depends(get_current_customer),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(
            select(Order)
            .where(Order.customer_id == customer.id)
            .order_by(Order.created_at.desc())
        ).all()
    )


@app.get("/api/customers/me/points")
def customer_points(customer: Customer = Depends(get_current_customer), db: Session = Depends(get_db)):
    transactions = db.scalars(
        select(PointTransaction)
        .where(PointTransaction.customer_id == customer.id)
        .order_by(PointTransaction.created_at.desc())
        .limit(50)
    ).all()
    return {
        "balance": customer.points,
        "transactions": [
            {"points": row.points, "reason": row.reason, "reference": row.reference, "created_at": row.created_at}
            for row in transactions
        ],
    }


@app.get("/api/games")
def list_games():
    return [
        {"key": "daily_checkin", "name": "Daily Check-in", "description": "Klaim poin harian dengan masuk ke Game Center.", "points": 5, "frequency": "daily"},
        {"key": "daily_quiz", "name": "Fashion Quiz", "description": "Jawab satu kuis seputar fashion setiap hari.", "points": 10, "frequency": "daily"},
        {"key": "lucky_spin", "name": "Lucky Spin", "description": "Putar roda keberuntungan satu kali setiap hari.", "points": "0-20", "frequency": "daily"},
    ]


@app.get("/api/games/me")
def customer_game_status(customer: Customer = Depends(get_current_customer), db: Session = Depends(get_db)):
    today = jakarta_today()
    completed = set(db.scalars(
        select(GameActivity.game_key).where(
            GameActivity.customer_id == customer.id,
            GameActivity.activity_date == today,
        )
    ).all())
    return {"date": today.isoformat(), "completed": sorted(completed), "points": customer.points, "quiz": daily_quiz_question(today)}


@app.post("/api/games/daily-checkin")
def daily_checkin(customer: Customer = Depends(get_current_customer), db: Session = Depends(get_db)):
    today = jakarta_today()
    existing = db.scalar(select(GameActivity).where(
        GameActivity.customer_id == customer.id,
        GameActivity.game_key == "daily_checkin",
        GameActivity.activity_date == today,
    ))
    if existing:
        raise HTTPException(status_code=409, detail="Check-in hari ini sudah diklaim.")
    activity = GameActivity(customer_id=customer.id, game_key="daily_checkin", activity_date=today, points_awarded=5)
    db.add(activity)
    add_customer_points(db, customer, 5, "Daily check-in", today.isoformat())
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Check-in hari ini sudah diklaim.")
    return {"message": "Check-in berhasil.", "points_awarded": 5, "balance": customer.points}


class QuizAnswerInput(BaseModel):
    answer: str = Field(min_length=1, max_length=40)
    question_id: str | None = Field(default=None, max_length=40)


@app.post("/api/games/daily-quiz")
def daily_quiz(payload: QuizAnswerInput, customer: Customer = Depends(get_current_customer), db: Session = Depends(get_db)):
    today = jakarta_today()
    existing = db.scalar(select(GameActivity).where(
        GameActivity.customer_id == customer.id,
        GameActivity.game_key == "daily_quiz",
        GameActivity.activity_date == today,
    ))
    if existing:
        raise HTTPException(status_code=409, detail="Kuis hari ini sudah dijawab.")
    # The daily question is selected and validated by the server; clients cannot set their own reward.
    question = next(item for item in QUIZ_QUESTIONS if item["id"] == daily_quiz_question(today)["id"])
    if payload.question_id and payload.question_id != question["id"]:
        raise HTTPException(status_code=409, detail="Pertanyaan kuis sudah berganti. Muat ulang Game Center.")
    correct = payload.answer.strip().lower() == question["answer"]
    points = 10 if correct else 0
    db.add(GameActivity(customer_id=customer.id, game_key="daily_quiz", activity_date=today, points_awarded=points))
    if points:
        add_customer_points(db, customer, points, "Fashion quiz", today.isoformat())
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Kuis hari ini sudah dijawab.")
    return {"correct": correct, "points_awarded": points, "balance": customer.points, "message": "Benar! Kamu mendapat 10 poin." if correct else "Belum tepat. Coba lagi besok."}


@app.post("/api/games/lucky-spin")
def lucky_spin(customer: Customer = Depends(get_current_customer), db: Session = Depends(get_db)):
    today = jakarta_today()
    existing = db.scalar(select(GameActivity).where(
        GameActivity.customer_id == customer.id,
        GameActivity.game_key == "lucky_spin",
        GameActivity.activity_date == today,
    ))
    if existing:
        raise HTTPException(status_code=409, detail="Lucky Spin hari ini sudah digunakan.")
    reward = secrets.choice([0, 5, 10, 10, 15, 20])
    db.add(GameActivity(customer_id=customer.id, game_key="lucky_spin", activity_date=today, points_awarded=reward))
    if reward:
        add_customer_points(db, customer, reward, "Lucky Spin", today.isoformat())
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Lucky Spin hari ini sudah digunakan.")
    return {"points_awarded": reward, "balance": customer.points, "message": f"Kamu mendapat {reward} poin."}


class PaymentSessionInput(BaseModel):
    phone: str = Field(min_length=8, max_length=30)


class PaymentSessionOutput(BaseModel):
    order_number: str
    token: str
    redirect_url: str
    expires_at: datetime | None = None


@app.post("/api/payments/midtrans/{order_number}/snap", response_model=PaymentSessionOutput)
def create_midtrans_snap_session(
    order_number: str,
    payload: PaymentSessionInput,
    db: Session = Depends(get_db),
    customer = Depends(get_optional_customer),
):
    server_key = os.getenv("MIDTRANS_SERVER_KEY", "").strip()
    if not server_key:
        raise HTTPException(status_code=503, detail="Midtrans belum dikonfigurasi. Server key belum tersedia.")
    order = db.scalar(select(Order).where(Order.order_number == order_number))
    if not order:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan.")
    if order.payment_method != "midtrans_snap":
        raise HTTPException(status_code=409, detail="Pesanan ini tidak menggunakan pembayaran online Midtrans.")
    if order.order_status == "cancelled" or order.payment_status in {"paid", "refunded", "failed"}:
        raise HTTPException(status_code=409, detail="Pesanan tidak tersedia untuk pembayaran. Buat pesanan baru jika pembayaran sebelumnya gagal.")
    if order.customer_id is not None:
        if not customer or customer.id != order.customer_id:
            raise HTTPException(status_code=403, detail="Akun ini tidak memiliki akses ke pesanan tersebut.")
    elif order.customer_phone.strip() != payload.phone.strip():
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan. Periksa nomor WhatsApp.")

    now = datetime.now(timezone.utc)
    if order.payment_token and order.payment_url and order.payment_session_created_at:
        created_at = order.payment_session_created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        if now - created_at < timedelta(hours=23):
            return PaymentSessionOutput(
                order_number=order.order_number,
                token=order.payment_token,
                redirect_url=order.payment_url,
            )
        raise HTTPException(status_code=409, detail="Sesi pembayaran sudah kedaluwarsa. Periksa status pesanan dan buat pesanan baru jika belum dibayar.")

    is_production = os.getenv("MIDTRANS_IS_PRODUCTION", "false").lower() == "true"
    endpoint = (
        "https://app.midtrans.com/snap/v1/transactions"
        if is_production
        else "https://app.sandbox.midtrans.com/snap/v1/transactions"
    )
    auth = base64.b64encode(f"{server_key}:".encode("utf-8")).decode("ascii")
    request_body: dict[str, Any] = {
        "transaction_details": {
            "order_id": order.order_number,
            "gross_amount": int(order.total),
        },
        "customer_details": {
            "first_name": order.customer_name,
            "email": order.customer_email or "",
            "phone": order.customer_phone,
        },
        "expiry": {"unit": "hour", "duration": 24},
    }
    finish_url = os.getenv("MIDTRANS_FINISH_URL", "").strip()
    if finish_url:
        separator = "&" if "?" in finish_url else "?"
        request_body["callbacks"] = {"finish": f"{finish_url}{separator}order_id={order.order_number}"}

    try:
        response = httpx.post(
            endpoint,
            json=request_body,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/json",
                "Authorization": f"Basic {auth}",
            },
            timeout=20.0,
        )
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Tidak dapat menghubungi layanan pembayaran Midtrans.")
    if response.status_code not in (200, 201):
        try:
            provider_error = response.json()
            detail = provider_error.get("error_messages", ["Midtrans menolak pembuatan transaksi."])
            if isinstance(detail, list):
                detail = "; ".join(str(item) for item in detail)
        except ValueError:
            detail = "Midtrans menolak pembuatan transaksi."
        raise HTTPException(status_code=502, detail=str(detail)[:500])

    result = response.json()
    token = result.get("token")
    redirect_url = result.get("redirect_url")
    if not token or not redirect_url:
        raise HTTPException(status_code=502, detail="Respons Midtrans tidak memuat token dan URL pembayaran.")
    order.payment_token = token
    order.payment_url = redirect_url
    order.payment_session_created_at = now
    db.commit()
    return PaymentSessionOutput(
        order_number=order.order_number,
        token=token,
        redirect_url=redirect_url,
    )


@app.post("/api/payments/midtrans/notification")
def midtrans_payment_notification(payload: dict[str, Any], db: Session = Depends(get_db)):
    server_key = os.getenv("MIDTRANS_SERVER_KEY", "").strip()
    if not server_key:
        raise HTTPException(status_code=503, detail="Midtrans notification belum dikonfigurasi.")
    order_id = str(payload.get("order_id", ""))
    status_code = str(payload.get("status_code", ""))
    gross_amount = str(payload.get("gross_amount", ""))
    signature = str(payload.get("signature_key", ""))
    if not all((order_id, status_code, gross_amount, signature)):
        raise HTTPException(status_code=400, detail="Payload notifikasi Midtrans tidak lengkap.")
    signature_source = f"{order_id}{status_code}{gross_amount}{server_key}".encode("utf-8")
    expected_signature = hashlib.sha512(signature_source).hexdigest()
    if not hmac.compare_digest(expected_signature, signature.lower()):
        raise HTTPException(status_code=403, detail="Signature notifikasi Midtrans tidak valid.")

    order = db.scalar(select(Order).where(Order.order_number == order_id))
    if not order:
        raise HTTPException(status_code=404, detail="Pesanan untuk notifikasi pembayaran tidak ditemukan.")
    try:
        notified_amount = Decimal(gross_amount)
    except InvalidOperation:
        raise HTTPException(status_code=400, detail="Nilai pembayaran tidak valid.")
    if notified_amount != Decimal(order.total):
        raise HTTPException(status_code=409, detail="Nilai pembayaran tidak cocok dengan total pesanan.")

    transaction_status = str(payload.get("transaction_status", "")).lower()
    fraud_status = str(payload.get("fraud_status", "")).lower()
    next_status = None
    if transaction_status == "settlement" or (transaction_status == "capture" and fraud_status == "accept"):
        next_status = "paid"
    elif transaction_status in {"expire", "cancel", "deny"}:
        next_status = "failed"
    elif transaction_status in {"refund", "partial_refund"}:
        next_status = "refunded"

    if next_status == "paid":
        if order.payment_status not in {"paid", "refunded"}:
            order.payment_status = "paid"
            if order.order_status == "pending":
                order.order_status = "processing"
    elif next_status == "failed":
        if order.payment_status == "pending":
            order.payment_status = "failed"
    elif next_status == "refunded":
        if order.payment_status == "paid":
            order.payment_status = "refunded"

    db.commit()
    return {"status": "ok", "order_number": order.order_number, "payment_status": order.payment_status}


class ShippingQuoteRequest(BaseModel):
    destination_postal_code: str = Field(pattern=r"^\d{5}$")
    items: list[OrderItemInput] = Field(min_length=1, max_length=30)
    payment_method: str = Field(default="manual_transfer", pattern="^(manual_transfer|qris_manual|midtrans_snap|cod)$")


@app.post("/api/shipping/quotes")
def get_shipping_quotes(payload: ShippingQuoteRequest, db: Session = Depends(get_db)):
    api_key = os.getenv("BITESHIP_API_KEY", "").strip()
    origin_postal_code = os.getenv("BITESHIP_ORIGIN_POSTAL_CODE", "").strip()
    if not api_key or not origin_postal_code:
        raise HTTPException(status_code=503, detail="Biteship belum dikonfigurasi. API key dan kode pos asal diperlukan.")
    try:
        origin_postal = int(origin_postal_code)
        destination_postal = int(payload.destination_postal_code)
    except ValueError:
        raise HTTPException(status_code=503, detail="Kode pos asal atau tujuan tidak valid.")

    products: dict[int, Product] = {}
    for item in payload.items:
        product = db.get(Product, item.product_id)
        if not product:
            raise HTTPException(status_code=404, detail=f"Produk ID {item.product_id} tidak ditemukan.")
        if product.stock < item.quantity:
            raise HTTPException(status_code=409, detail=f"Stok {product.name} tidak mencukupi.")
        products[item.product_id] = product

    default_weight = max(1, int(os.getenv("BITESHIP_DEFAULT_ITEM_WEIGHT_GRAM", "500")))
    parcel_items = [
        {
            "name": products[item.product_id].name,
            "description": products[item.product_id].description or products[item.product_id].category,
            "category": "fashion",
            "value": products[item.product_id].price,
            "quantity": item.quantity,
            "weight": default_weight,
            "length": int(os.getenv("BITESHIP_DEFAULT_ITEM_LENGTH_CM", "30")),
            "width": int(os.getenv("BITESHIP_DEFAULT_ITEM_WIDTH_CM", "20")),
            "height": int(os.getenv("BITESHIP_DEFAULT_ITEM_HEIGHT_CM", "5")),
        }
        for item in payload.items
    ]
    subtotal = sum(products[item.product_id].price * item.quantity for item in payload.items)
    couriers = os.getenv("BITESHIP_COURIERS", "jne,jnt,sicepat,anteraja,tiki,pos")
    request_body: dict[str, Any] = {
        "origin_postal_code": origin_postal,
        "destination_postal_code": destination_postal,
        "couriers": couriers,
        "items": parcel_items,
    }
    if payload.payment_method == "cod":
        request_body["destination_cash_on_delivery"] = subtotal
        request_body["destination_cash_on_delivery_type"] = os.getenv("BITESHIP_COD_SETTLEMENT_DAYS", "7_days")

    try:
        response = httpx.post(
            "https://api.biteship.com/v1/rates/couriers",
            json=request_body,
            headers={"Authorization": api_key, "Content-Type": "application/json"},
            timeout=20.0,
        )
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Tidak dapat menghubungi layanan ongkir Biteship.")
    if response.status_code != 200:
        try:
            provider_error = response.json()
            detail = provider_error.get("error", provider_error.get("message", "Biteship menolak permintaan ongkir."))
        except ValueError:
            detail = "Biteship menolak permintaan ongkir."
        raise HTTPException(status_code=502, detail=str(detail)[:500])

    rates = response.json().get("pricing", [])
    if not isinstance(rates, list):
        raise HTTPException(status_code=502, detail="Format respons tarif Biteship tidak valid.")
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=30)
    quote_rows = []
    for rate in rates:
        if not isinstance(rate, dict) or not rate.get("company") or not rate.get("price"):
            continue
        supports_cod = bool(rate.get("available_for_cash_on_delivery", False))
        if payload.payment_method == "cod" and not supports_cod:
            continue
        try:
            price = int(rate["price"])
        except (TypeError, ValueError):
            continue
        quote = ShippingQuote(
            id=secrets.token_urlsafe(18),
            destination_postal_code=payload.destination_postal_code,
            courier_company=str(rate.get("company") or rate.get("courier_code") or ""),
            courier_name=str(rate.get("courier_name") or rate.get("company") or ""),
            courier_type=str(rate.get("type") or rate.get("courier_service_code") or ""),
            service_name=str(rate.get("courier_service_name") or rate.get("description") or "Reguler"),
            service_code=str(rate.get("courier_service_code") or rate.get("type") or ""),
            price=price,
            duration=str(rate.get("duration") or ""),
            available_for_cash_on_delivery=supports_cod,
            expires_at=expires_at,
        )
        db.add(quote)
        quote_rows.append(quote)
    db.commit()
    return {
        "expires_at": expires_at,
        "quotes": [
            {
                "id": quote.id,
                "courier_company": quote.courier_company,
                "courier_name": quote.courier_name,
                "courier_type": quote.courier_type,
                "service_name": quote.service_name,
                "service_code": quote.service_code,
                "price": quote.price,
                "duration": quote.duration,
                "available_for_cash_on_delivery": quote.available_for_cash_on_delivery,
            }
            for quote in quote_rows
        ],
    }


@app.post("/api/admin/orders/{order_number}/shipping/book")
def book_biteship_shipment(
    order_number: str,
    db: Session = Depends(get_db),
    current_admin: str = Depends(get_current_admin),
):
    api_key = os.getenv("BITESHIP_API_KEY", "").strip()
    required_origin = {
        "origin_contact_name": os.getenv("BITESHIP_ORIGIN_CONTACT_NAME", "").strip(),
        "origin_contact_phone": os.getenv("BITESHIP_ORIGIN_CONTACT_PHONE", "").strip(),
        "origin_address": os.getenv("BITESHIP_ORIGIN_ADDRESS", "").strip(),
        "origin_postal_code": os.getenv("BITESHIP_ORIGIN_POSTAL_CODE", "").strip(),
    }
    if not api_key or not all(required_origin.values()):
        raise HTTPException(status_code=503, detail="Konfigurasi Biteship belum lengkap. Lengkapi API key dan alamat pickup toko.")
    order = db.scalar(select(Order).where(Order.order_number == order_number))
    if not order:
        raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan.")
    if order.biteship_order_id:
        return {"message": "Pengiriman sudah dibuat.", "biteship_order_id": order.biteship_order_id, "tracking_number": order.tracking_number}
    if order.payment_method != "cod" and order.payment_status != "paid":
        raise HTTPException(status_code=409, detail="Pengiriman hanya dapat dibuat setelah pembayaran diterima.")
    if order.order_status != "processing":
        raise HTTPException(status_code=409, detail="Ubah status pesanan menjadi processing sebelum membuat pengiriman.")
    quote = db.get(ShippingQuote, order.shipping_quote_id) if order.shipping_quote_id else None
    if not quote:
        raise HTTPException(status_code=409, detail="Pesanan tidak memiliki pilihan kurir Biteship yang valid.")

    default_weight = max(1, int(os.getenv("BITESHIP_DEFAULT_ITEM_WEIGHT_GRAM", "500")))
    parcel_items = [
        {
            "name": item.product_name,
            "description": f"ZNB Gallery {item.product_name}",
            "category": "fashion",
            "value": item.unit_price,
            "quantity": item.quantity,
            "weight": default_weight,
            "length": int(os.getenv("BITESHIP_DEFAULT_ITEM_LENGTH_CM", "30")),
            "width": int(os.getenv("BITESHIP_DEFAULT_ITEM_WIDTH_CM", "20")),
            "height": int(os.getenv("BITESHIP_DEFAULT_ITEM_HEIGHT_CM", "5")),
        }
        for item in order.items
    ]
    request_body: dict[str, Any] = {
        **required_origin,
        "destination_contact_name": order.customer_name,
        "destination_contact_phone": order.customer_phone,
        "destination_contact_email": order.customer_email or "",
        "destination_address": order.shipping_address,
        "destination_postal_code": int(order.destination_postal_code or quote.destination_postal_code),
        "courier_company": quote.courier_company,
        "courier_type": quote.courier_type,
        "delivery_type": "now",
        "reference_id": order.order_number,
        "order_note": order.customer_notes or "ZNB Gallery order",
        "items": parcel_items,
    }
    shipper_org = os.getenv("BITESHIP_SHIPPER_ORGANIZATION", "").strip()
    if shipper_org:
        request_body["shipper_organization"] = shipper_org
    if order.payment_method == "cod":
        request_body["destination_cash_on_delivery"] = order.total
        request_body["destination_cash_on_delivery_type"] = os.getenv("BITESHIP_COD_SETTLEMENT_DAYS", "7_days")

    try:
        response = httpx.post(
            "https://api.biteship.com/v1/orders",
            json=request_body,
            headers={"Authorization": api_key, "Content-Type": "application/json"},
            timeout=25.0,
        )
    except httpx.RequestError:
        raise HTTPException(status_code=502, detail="Tidak dapat menghubungi layanan order Biteship.")
    if response.status_code not in (200, 201):
        try:
            provider_error = response.json()
            detail = provider_error.get("error", provider_error.get("message", "Biteship gagal membuat pengiriman."))
        except ValueError:
            detail = "Biteship gagal membuat pengiriman."
        raise HTTPException(status_code=502, detail=str(detail)[:500])

    result = response.json()
    courier = result.get("courier") or {}
    order.biteship_order_id = result.get("id")
    order.tracking_number = courier.get("waybill_id") or courier.get("tracking_id")
    order.shipping_courier = courier.get("company") or quote.courier_name
    order.shipping_status = result.get("status") or "confirmed"
    order.order_status = "shipped"
    db.commit()
    return {
        "message": "Pengiriman berhasil dibuat di Biteship.",
        "biteship_order_id": order.biteship_order_id,
        "tracking_number": order.tracking_number,
        "shipping_status": order.shipping_status,
    }


@app.post("/api/webhooks/biteship")
async def biteship_shipping_webhook(request: Request, db: Session = Depends(get_db)):
    raw_body = await request.body()
    if not raw_body:
        return {"status": "ok", "message": "Webhook endpoint verified."}
    secret = os.getenv("BITESHIP_WEBHOOK_SECRET", "").strip()
    header_name = os.getenv("BITESHIP_WEBHOOK_HEADER_NAME", "x-biteship-signature").strip().lower()
    if not secret:
        raise HTTPException(status_code=503, detail="BITESHIP_WEBHOOK_SECRET wajib dikonfigurasi sebelum menerima event pengiriman.")
    supplied = request.headers.get(header_name, "")
    if not hmac.compare_digest(supplied, secret):
        raise HTTPException(status_code=403, detail="Signature webhook Biteship tidak valid.")
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="Payload webhook Biteship tidak valid.")
    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Payload webhook Biteship harus berupa objek JSON.")
    event = str(payload.get("event", ""))
    biteship_order_id = str(payload.get("order_id", ""))
    if not event or not biteship_order_id:
        return {"status": "ignored"}
    delivery_id = request.headers.get("x-biteship-delivery-id", "").strip() or hashlib.sha256(raw_body).hexdigest()
    if db.scalar(select(BiteshipWebhookEvent).where(BiteshipWebhookEvent.delivery_id == delivery_id)):
        return {"status": "duplicate", "delivery_id": delivery_id}
    order = db.scalar(select(Order).where(Order.biteship_order_id == biteship_order_id))
    if not order:
        return {"status": "ignored", "reason": "order_not_found"}
    if event == "order.status":
        order.shipping_status = str(payload.get("status") or order.shipping_status or "")
        order.tracking_number = str(payload.get("courier_waybill_id") or order.tracking_number or "") or None
        order.shipping_courier = str(payload.get("courier_company") or order.shipping_courier or "") or None
        status_value = order.shipping_status.lower()
        if status_value == "delivered" and order.order_status == "shipped":
            order.order_status = "completed"
    elif event == "order.waybill_id":
        order.tracking_number = str(payload.get("courier_waybill_id") or order.tracking_number or "") or None
    elif event == "order.price":
        try:
            order.actual_shipping_cost = int(payload.get("price"))
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Nilai harga pengiriman Biteship tidak valid.")
    db.add(BiteshipWebhookEvent(
        delivery_id=delivery_id,
        event=event,
        biteship_order_id=biteship_order_id,
    ))
    db.commit()
    return {"status": "ok", "order_number": order.order_number}




class RewardInput(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    points_cost: int = Field(ge=1, le=1000000)
    discount_value: int = Field(ge=1, le=10000000)
    stock: int = Field(default=0, ge=0, le=100000)
    is_active: bool = True


def reward_to_dict(reward: Reward) -> dict[str, Any]:
    return {
        "id": reward.id,
        "name": reward.name,
        "description": reward.description,
        "points_cost": reward.points_cost,
        "discount_value": reward.discount_value,
        "stock": reward.stock,
        "is_active": reward.is_active,
        "created_at": reward.created_at,
    }


@app.get("/api/rewards")
def list_active_rewards(db: Session = Depends(get_db)):
    rewards = db.scalars(
        select(Reward).where(Reward.is_active.is_(True), Reward.stock > 0).order_by(Reward.points_cost.asc())
    ).all()
    return [reward_to_dict(reward) for reward in rewards]


@app.get("/api/admin/rewards")
def list_admin_rewards(db: Session = Depends(get_db), current_admin: str = Depends(get_current_admin)):
    return [reward_to_dict(reward) for reward in db.scalars(select(Reward).order_by(Reward.created_at.desc())).all()]


@app.post("/api/admin/rewards", status_code=status.HTTP_201_CREATED)
def create_reward(payload: RewardInput, db: Session = Depends(get_db), current_admin: str = Depends(get_current_admin)):
    reward = Reward(**payload.model_dump())
    db.add(reward)
    db.commit()
    db.refresh(reward)
    return reward_to_dict(reward)


@app.put("/api/admin/rewards/{reward_id}")
def update_reward(reward_id: int, payload: RewardInput, db: Session = Depends(get_db), current_admin: str = Depends(get_current_admin)):
    reward = db.get(Reward, reward_id)
    if not reward:
        raise HTTPException(status_code=404, detail="Reward tidak ditemukan.")
    for key, value in payload.model_dump().items():
        setattr(reward, key, value)
    db.commit()
    db.refresh(reward)
    return reward_to_dict(reward)


@app.get("/api/customers/me/rewards")
def customer_reward_codes(customer: Customer = Depends(get_current_customer), db: Session = Depends(get_db)):
    redemptions = db.scalars(
        select(RewardRedemption)
        .where(RewardRedemption.customer_id == customer.id)
        .order_by(RewardRedemption.created_at.desc())
        .limit(100)
    ).all()
    return [
        {
            "code": row.code,
            "reward_id": row.reward_id,
            "points_spent": row.points_spent,
            "discount_value": row.discount_value,
            "status": row.status,
            "applied_order_number": row.applied_order_number,
            "expires_at": row.expires_at,
            "created_at": row.created_at,
        }
        for row in redemptions
    ]


@app.post("/api/rewards/{reward_id}/redeem")
def redeem_reward(
    reward_id: int,
    customer: Customer = Depends(get_current_customer),
    db: Session = Depends(get_db),
):
    reward = db.get(Reward, reward_id)
    if not reward or not reward.is_active:
        raise HTTPException(status_code=404, detail="Reward tidak tersedia.")
    if reward.stock <= 0:
        raise HTTPException(status_code=409, detail="Stok reward sudah habis.")
    if customer.points < reward.points_cost:
        raise HTTPException(status_code=409, detail="Poin kamu belum mencukupi untuk menukar reward ini.")

    stock_update = db.execute(
        update(Reward)
        .where(Reward.id == reward.id, Reward.is_active.is_(True), Reward.stock > 0)
        .values(stock=Reward.stock - 1)
    )
    if stock_update.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Stok reward sudah habis.")
    points_update = db.execute(
        update(Customer)
        .where(Customer.id == customer.id, Customer.points >= reward.points_cost)
        .values(points=Customer.points - reward.points_cost)
    )
    if points_update.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="Poin kamu belum mencukupi untuk menukar reward ini.")
    db.refresh(reward)
    db.refresh(customer)
    code = "ZNB-" + secrets.token_hex(4).upper()
    expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    redemption = RewardRedemption(
        customer_id=customer.id,
        reward_id=reward.id,
        code=code,
        points_spent=reward.points_cost,
        discount_value=reward.discount_value,
        status="active",
        expires_at=expires_at,
    )
    db.add(redemption)
    db.add(PointTransaction(
        customer_id=customer.id,
        points=-reward.points_cost,
        reason=f"Redeem reward: {reward.name}",
        reference=code,
    ))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Penukaran reward bentrok. Silakan coba kembali.")
    return {
        "message": "Reward berhasil ditukar.",
        "code": code,
        "points_spent": reward.points_cost,
        "balance": customer.points,
        "discount_value": reward.discount_value,
        "expires_at": expires_at,
    }


