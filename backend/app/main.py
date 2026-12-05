import os
from datetime import datetime, timedelta, timezone
from typing import Generator

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./znb_gallery.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

# Admin credentials and signing keys must be configured in the hosting environment.
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "")
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH", "")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))
password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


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


class ProductOutput(ProductInput):
    model_config = ConfigDict(from_attributes=True)
    id: int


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


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="ZNB Gallery API",
    description="Backend API for ZNB Gallery modest fashion e-commerce",
    version="0.3.0",
)

allowed_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in allowed_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/")
def root():
    return {"app": "ZNB Gallery API", "status": "running", "version": "0.3.0"}


@app.get("/health")
def health():
    return {"status": "healthy", "database": "configured"}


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
    product = Product(**payload.model_dump())
    db.add(product)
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
    for key, value in payload.model_dump().items():
        setattr(product, key, value)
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
