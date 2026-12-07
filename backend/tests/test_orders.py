import os
import hashlib
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import main


@pytest.fixture()
def client(monkeypatch):
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=test_engine, autoflush=False, autocommit=False)
    main.Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[main.get_db] = override_get_db
    monkeypatch.setattr(main, "ADMIN_USERNAME", "test-admin")
    monkeypatch.setattr(main, "ADMIN_PASSWORD_HASH", main.password_hash.hash("Test-Admin-Password-123!"))
    monkeypatch.setattr(main, "JWT_SECRET_KEY", "test-secret-key-that-is-long-enough-for-unit-tests")
    with TestClient(main.app) as test_client:
        yield test_client
    main.app.dependency_overrides.clear()
    main.Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def admin_token(client):
    response = client.post(
        "/api/auth/login",
        json={"username": "test-admin", "password": "Test-Admin-Password-123!"},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def create_product(client, stock=5, price=125000):
    token = admin_token(client)
    response = client.post(
        "/api/products",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "name": "Gamis Uji",
            "category": "Gamis",
            "price": price,
            "stock": stock,
            "image_url": None,
            "description": "Produk untuk pengujian",
            "sizes": "M,L",
            "colors": "Hitam",
            "tag": "TEST",
        },
    )
    assert response.status_code == 201
    return response.json(), token


def checkout_payload(product_id, quantity=2, payment_method="cod"):
    return {
        "customer_name": "Pembeli Uji",
        "customer_phone": "081234567890",
        "customer_email": "uji@example.com",
        "shipping_address": "Jalan Pengujian Nomor 10, Bandung, Jawa Barat",
        "customer_notes": None,
        "payment_method": payment_method,
        "items": [{"product_id": product_id, "quantity": quantity, "size": "L", "color": "Hitam"}],
    }


def create_shipping_quote(client, product, monkeypatch, payment_method="midtrans_snap"):
    monkeypatch.setenv("BITESHIP_API_KEY", "biteship_test_unit_key")
    monkeypatch.setenv("BITESHIP_ORIGIN_POSTAL_CODE", "40553")

    class FakeRates:
        status_code = 200

        @staticmethod
        def json():
            return {"pricing": [{
                "company": "jne",
                "courier_name": "JNE",
                "type": "reg",
                "courier_service_name": "Reguler",
                "courier_service_code": "reg",
                "price": 18000,
                "duration": "2 - 3 days",
                "available_for_cash_on_delivery": True,
            }]}

    monkeypatch.setattr(main.httpx, "post", lambda *args, **kwargs: FakeRates())
    response = client.post(
        "/api/shipping/quotes",
        json={
            "destination_postal_code": "40123",
            "payment_method": payment_method,
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )
    assert response.status_code == 200
    return response.json()["quotes"][0]



def test_checkout_uses_server_price_and_deducts_stock(client):
    product, _ = create_product(client, stock=5, price=125000)
    response = client.post("/api/orders", json=checkout_payload(product["id"], quantity=2))
    assert response.status_code == 201
    order = response.json()
    assert order["subtotal"] == 250000
    assert order["total"] == 250000
    assert order["items"][0]["unit_price"] == 125000
    assert client.get(f"/api/products/{product['id']}").json()["stock"] == 3


def test_checkout_retry_with_same_idempotency_key_creates_one_order_and_reserves_stock_once(client):
    product, _ = create_product(client, stock=5, price=125000)
    payload = checkout_payload(product["id"], quantity=2)
    payload["idempotency_key"] = "checkout-retry-test-key-0001"

    first = client.post("/api/orders", json=payload)
    retry = client.post("/api/orders", json=payload)

    assert first.status_code == 201
    assert retry.status_code == 201
    assert retry.json()["order_number"] == first.json()["order_number"]
    assert client.get(f"/api/products/{product['id']}").json()["stock"] == 3


def test_checkout_rejects_insufficient_stock_without_deduction(client):
    product, _ = create_product(client, stock=1)
    response = client.post("/api/orders", json=checkout_payload(product["id"], quantity=2))
    assert response.status_code == 409
    assert client.get(f"/api/products/{product['id']}").json()["stock"] == 1


def test_admin_can_cancel_order_and_restore_stock_once(client):
    product, token = create_product(client, stock=5)
    order = client.post("/api/orders", json=checkout_payload(product["id"], quantity=2)).json()
    headers = {"Authorization": f"Bearer {token}"}
    url = f"/api/admin/orders/{order['order_number']}/status"
    cancelled = client.patch(url + "?order_status=cancelled", headers=headers)
    assert cancelled.status_code == 200
    assert client.get(f"/api/products/{product['id']}").json()["stock"] == 5
    repeated = client.patch(url + "?order_status=cancelled", headers=headers)
    assert repeated.status_code == 200
    assert client.get(f"/api/products/{product['id']}").json()["stock"] == 5


def test_admin_endpoints_require_authentication(client):
    assert client.get("/api/admin/orders").status_code == 401
    assert client.patch("/api/admin/orders/UNKNOWN/status?order_status=cancelled").status_code == 401


def test_admin_can_record_manual_payment_and_shipping(client):
    product, token = create_product(client)
    order = client.post("/api/orders", json=checkout_payload(product["id"], payment_method="manual_transfer")).json()
    headers = {"Authorization": f"Bearer {token}"}
    payment = client.patch(
        f"/api/admin/orders/{order['order_number']}/payment-status?payment_status=paid",
        headers=headers,
    )
    assert payment.status_code == 200
    shipping = client.patch(
        f"/api/admin/orders/{order['order_number']}/shipping",
        headers=headers,
        json={"shipping_courier": "JNE", "tracking_number": "JNE123456789"},
    )
    assert shipping.status_code == 200
    assert shipping.json()["shipping_courier"] == "JNE"
    assert shipping.json()["tracking_number"] == "JNE123456789"


def test_paid_order_requires_refund_before_cancellation(client):
    product, token = create_product(client)
    order = client.post("/api/orders", json=checkout_payload(product["id"])).json()
    headers = {"Authorization": f"Bearer {token}"}
    paid = client.patch(
        f"/api/admin/orders/{order['order_number']}/payment-status?payment_status=paid",
        headers=headers,
    )
    assert paid.status_code == 200
    cancelled = client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=cancelled",
        headers=headers,
    )
    assert cancelled.status_code == 409



def test_order_cannot_ship_without_tracking_or_complete_unpaid(client):
    product, token = create_product(client)
    order = client.post("/api/orders", json=checkout_payload(product["id"])).json()
    headers = {"Authorization": f"Bearer {token}"}
    ship = client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=shipped",
        headers=headers,
    )
    assert ship.status_code == 409
    complete = client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=completed",
        headers=headers,
    )
    assert complete.status_code == 409


def test_shipping_fee_updates_total_and_cannot_change_after_paid(client):
    product, token = create_product(client, price=100000)
    order = client.post("/api/orders", json=checkout_payload(product["id"], payment_method="manual_transfer")).json()
    headers = {"Authorization": f"Bearer {token}"}
    shipping_url = f"/api/admin/orders/{order['order_number']}/shipping"
    shipping = client.patch(
        shipping_url,
        headers=headers,
        json={"shipping_courier": "JNE", "tracking_number": "JNE987654", "shipping_cost": 15000},
    )
    assert shipping.status_code == 200
    assert shipping.json()["total"] == 215000
    paid = client.patch(
        f"/api/admin/orders/{order['order_number']}/payment-status?payment_status=paid",
        headers=headers,
    )
    assert paid.status_code == 200
    blocked = client.patch(
        shipping_url,
        headers=headers,
        json={"shipping_courier": "JNE", "tracking_number": "JNE987654", "shipping_cost": 20000},
    )
    assert blocked.status_code == 409



def test_customer_can_track_order_with_matching_phone_only(client):
    product, _ = create_product(client)
    order = client.post("/api/orders", json=checkout_payload(product["id"])).json()
    url = f"/api/orders/{order['order_number']}/status"
    wrong_phone = client.get(url, params={"phone": "081111111111"})
    assert wrong_phone.status_code == 404
    correct_phone = client.get(url, params={"phone": "081234567890"})
    assert correct_phone.status_code == 200
    assert correct_phone.json()["order_number"] == order["order_number"]
    assert "customer_name" not in correct_phone.json()
    assert "shipping_address" not in correct_phone.json()



def test_order_status_transition_cannot_skip_processing(client):
    product, token = create_product(client)
    order = client.post("/api/orders", json=checkout_payload(product["id"])).json()
    headers = {"Authorization": f"Bearer {token}"}
    skipped = client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=shipped",
        headers=headers,
    )
    assert skipped.status_code == 409
    processing = client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=processing",
        headers=headers,
    )
    assert processing.status_code == 200



def test_non_cod_order_cannot_ship_before_payment_is_paid(client):
    product, token = create_product(client)
    order = client.post(
        "/api/orders",
        json=checkout_payload(product["id"], payment_method="manual_transfer"),
    ).json()
    headers = {"Authorization": f"Bearer {token}"}
    shipping_url = f"/api/admin/orders/{order['order_number']}/shipping"
    setup = client.patch(
        shipping_url,
        headers=headers,
        json={"shipping_courier": "JNE", "tracking_number": "JNE123456"},
    )
    assert setup.status_code == 200
    shipped = client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=shipped",
        headers=headers,
    )
    assert shipped.status_code == 409
    paid = client.patch(
        f"/api/admin/orders/{order['order_number']}/payment-status?payment_status=paid",
        headers=headers,
    )
    assert paid.status_code == 200
    shipped_after_payment = client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=shipped",
        headers=headers,
    )
    assert shipped_after_payment.status_code == 200


def test_payment_status_cannot_be_reverted_after_paid_or_refunded(client):
    product, token = create_product(client)
    order = client.post("/api/orders", json=checkout_payload(product["id"])).json()
    headers = {"Authorization": f"Bearer {token}"}
    payment_url = f"/api/admin/orders/{order['order_number']}/payment-status"
    paid = client.patch(payment_url + "?payment_status=paid", headers=headers)
    assert paid.status_code == 200
    reverted = client.patch(payment_url + "?payment_status=pending", headers=headers)
    assert reverted.status_code == 409
    refunded = client.patch(payment_url + "?payment_status=refunded", headers=headers)
    assert refunded.status_code == 200
    repaid = client.patch(payment_url + "?payment_status=paid", headers=headers)
    assert repaid.status_code == 409


def test_shipping_details_cannot_change_after_order_is_shipped(client):
    product, token = create_product(client)
    order = client.post("/api/orders", json=checkout_payload(product["id"])).json()
    headers = {"Authorization": f"Bearer {token}"}
    payment_url = f"/api/admin/orders/{order['order_number']}/payment-status?payment_status=paid"
    assert client.patch(payment_url, headers=headers).status_code == 200
    shipping_url = f"/api/admin/orders/{order['order_number']}/shipping"
    shipping_payload = {"shipping_courier": "JNE", "tracking_number": "JNE123456"}
    assert client.patch(shipping_url, headers=headers, json=shipping_payload).status_code == 200
    assert client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=processing",
        headers=headers,
    ).status_code == 200
    assert client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=shipped",
        headers=headers,
    ).status_code == 200
    changed = client.patch(
        shipping_url,
        headers=headers,
        json={"shipping_courier": "SiCepat", "tracking_number": "SICEPAT98765"},
    )
    assert changed.status_code == 409


def test_authenticated_customer_order_is_linked_to_account_history(client):
    product, _ = create_product(client)
    registration = client.post(
        "/api/customers/register",
        json={
            "username": "buyer_history",
            "password": "secure-password-123",
            "full_name": "Buyer History",
            "phone": "081234567890",
            "email": "buyer@example.test",
        },
    )
    assert registration.status_code == 201
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    order_response = client.post(
        "/api/orders",
        headers=headers,
        json=checkout_payload(product["id"], quantity=1),
    )
    assert order_response.status_code == 201

    history = client.get("/api/customers/me/orders", headers=headers)
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["order_number"] == order_response.json()["order_number"]


def test_midtrans_notification_verifies_signature_and_marks_order_paid(client, monkeypatch):
    monkeypatch.setenv("MIDTRANS_SERVER_KEY", "unit-test-midtrans-server-key")
    product, _ = create_product(client)
    quote = create_shipping_quote(client, product, monkeypatch)
    order_payload = checkout_payload(product["id"], quantity=1, payment_method="midtrans_snap")
    order_payload.update({"shipping_quote_id": quote["id"], "destination_postal_code": "40123"})
    order_response = client.post("/api/orders", json=order_payload)
    assert order_response.status_code == 201
    order = order_response.json()
    payload = {
        "order_id": order["order_number"],
        "status_code": "200",
        "gross_amount": f"{order['total']}.00",
        "transaction_status": "settlement",
        "fraud_status": "accept",
    }
    source = (
        payload["order_id"] + payload["status_code"] +
        payload["gross_amount"] + "unit-test-midtrans-server-key"
    )
    payload["signature_key"] = hashlib.sha512(source.encode("utf-8")).hexdigest()

    response = client.post("/api/payments/midtrans/notification", json=payload)
    assert response.status_code == 200
    assert response.json()["payment_status"] == "paid"


def test_midtrans_notification_rejects_invalid_signature(client, monkeypatch):
    monkeypatch.setenv("MIDTRANS_SERVER_KEY", "unit-test-midtrans-server-key")
    payload = {
        "order_id": "ZNB-INVALID",
        "status_code": "200",
        "gross_amount": "10000.00",
        "transaction_status": "settlement",
        "signature_key": "invalid",
    }
    response = client.post("/api/payments/midtrans/notification", json=payload)
    assert response.status_code == 403


def test_midtrans_snap_session_is_created_and_reused(client, monkeypatch):
    monkeypatch.setenv("MIDTRANS_SERVER_KEY", "unit-test-midtrans-server-key")
    product, _ = create_product(client)
    quote = create_shipping_quote(client, product, monkeypatch)
    order_payload = checkout_payload(product["id"], quantity=1, payment_method="midtrans_snap")
    order_payload.update({"shipping_quote_id": quote["id"], "destination_postal_code": "40123"})
    order_response = client.post("/api/orders", json=order_payload)
    assert order_response.status_code == 201
    order = order_response.json()

    class FakeResponse:
        status_code = 201

        @staticmethod
        def json():
            return {"token": "snap-test-token", "redirect_url": "https://payment.test/snap"}

    calls = []
    monkeypatch.setattr(main.httpx, "post", lambda *args, **kwargs: (calls.append(kwargs) or FakeResponse()))
    url = f"/api/payments/midtrans/{order['order_number']}/snap"
    first = client.post(url, json={"phone": "081234567890"})
    second = client.post(url, json={"phone": "081234567890"})

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["redirect_url"] == "https://payment.test/snap"
    assert len(calls) == 1


def test_biteship_quote_is_server_calculated_and_applied_to_order(client, monkeypatch):
    monkeypatch.setenv("BITESHIP_API_KEY", "biteship_test_unit_key")
    monkeypatch.setenv("BITESHIP_ORIGIN_POSTAL_CODE", "40553")
    product, _ = create_product(client, price=125000)

    class FakeResponse:
        status_code = 200

        @staticmethod
        def json():
            return {
                "pricing": [{
                    "company": "jne",
                    "courier_name": "JNE",
                    "type": "reg",
                    "courier_service_name": "Reguler",
                    "courier_service_code": "reg",
                    "price": 18000,
                    "duration": "2 - 3 days",
                    "available_for_cash_on_delivery": True,
                }]
            }

    monkeypatch.setattr(main.httpx, "post", lambda *args, **kwargs: FakeResponse())
    quote_response = client.post(
        "/api/shipping/quotes",
        json={
            "destination_postal_code": "40123",
            "payment_method": "manual_transfer",
            "items": [{"product_id": product["id"], "quantity": 2}],
        },
    )
    assert quote_response.status_code == 200
    quote = quote_response.json()["quotes"][0]

    payload = checkout_payload(product["id"], quantity=2, payment_method="manual_transfer")
    payload.update({"shipping_quote_id": quote["id"], "destination_postal_code": "40123", "idempotency_key": "shipping-quote-order-key-01"})
    order_response = client.post("/api/orders", json=payload)
    assert order_response.status_code == 201
    assert order_response.json()["shipping_cost"] == 18000
    assert order_response.json()["total"] == 268000
    assert order_response.json()["shipping_courier"] == "JNE"


def test_biteship_cod_booking_and_shipping_webhook_update_tracking(client, monkeypatch):
    monkeypatch.setenv("BITESHIP_API_KEY", "biteship_test_unit_key")
    monkeypatch.setenv("BITESHIP_ORIGIN_CONTACT_NAME", "ZNB Warehouse")
    monkeypatch.setenv("BITESHIP_ORIGIN_CONTACT_PHONE", "081234567890")
    monkeypatch.setenv("BITESHIP_ORIGIN_ADDRESS", "Alamat gudang ZNB Gallery")
    monkeypatch.setenv("BITESHIP_ORIGIN_POSTAL_CODE", "40553")
    monkeypatch.setenv("BITESHIP_WEBHOOK_SECRET", "unit-biteship-webhook-secret")
    product, admin_access_token = create_product(client, price=125000)

    class FakeResponse:
        def __init__(self, payload, status_code=200):
            self.status_code = status_code
            self.payload = payload

        def json(self):
            return self.payload

    def fake_post(url, **kwargs):
        if url.endswith("/rates/couriers"):
            return FakeResponse({"pricing": [{
                "company": "jne", "courier_name": "JNE", "type": "reg",
                "courier_service_name": "Reguler", "courier_service_code": "reg",
                "price": 18000, "duration": "2 - 3 days",
                "available_for_cash_on_delivery": True,
            }]})
        return FakeResponse({
            "id": "biteship-order-test-001",
            "status": "confirmed",
            "courier": {"company": "jne", "waybill_id": "JNE-TEST-123"},
        }, status_code=201)

    monkeypatch.setattr(main.httpx, "post", fake_post)
    quote_response = client.post(
        "/api/shipping/quotes",
        json={
            "destination_postal_code": "40123",
            "payment_method": "cod",
            "items": [{"product_id": product["id"], "quantity": 1}],
        },
    )
    quote = quote_response.json()["quotes"][0]
    payload = checkout_payload(product["id"], quantity=1, payment_method="cod")
    payload.update({"shipping_quote_id": quote["id"], "destination_postal_code": "40123"})
    order = client.post("/api/orders", json=payload).json()

    processed = client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=processing",
        headers={"Authorization": f"Bearer {admin_access_token}"},
    )
    assert processed.status_code == 200

    booking = client.post(
        f"/api/admin/orders/{order['order_number']}/shipping/book",
        headers={"Authorization": f"Bearer {admin_access_token}"},
    )
    assert booking.status_code == 200
    assert booking.json()["tracking_number"] == "JNE-TEST-123"

    webhook = client.post(
        "/api/webhooks/biteship",
        headers={"x-biteship-signature": "unit-biteship-webhook-secret"},
        json={"event": "order.status", "order_id": "biteship-order-test-001", "status": "delivered", "courier_waybill_id": "JNE-TEST-123"},
    )
    assert webhook.status_code == 200
    tracked = client.get(f"/api/orders/{order['order_number']}/status?phone=081234567890")
    assert tracked.status_code == 200
    assert tracked.json()["shipping_status"] == "delivered"
    assert tracked.json()["order_status"] == "completed"

    price_event = {
        "event": "order.price",
        "order_id": "biteship-order-test-001",
        "price": 21000,
        "status": "delivered",
    }
    price_headers = {"x-biteship-signature": "unit-biteship-webhook-secret", "x-biteship-delivery-id": "delivery-price-001"}
    first_price = client.post("/api/webhooks/biteship", headers=price_headers, json=price_event)
    duplicate_price = client.post("/api/webhooks/biteship", headers=price_headers, json={**price_event, "price": 999999})
    assert first_price.status_code == 200
    assert duplicate_price.json()["status"] == "duplicate"
    refreshed = client.get(f"/api/orders/{order['order_number']}/status?phone=081234567890")
    assert refreshed.json()["actual_shipping_cost"] == 21000


def test_reward_redemption_applies_discount_and_cancellation_releases_coupon(client):
    product, admin_access_token = create_product(client, price=125000)
    admin_headers = {"Authorization": f"Bearer {admin_access_token}"}
    reward_response = client.post(
        "/api/admin/rewards",
        headers=admin_headers,
        json={
            "name": "Diskon Member",
            "description": "Kupon diskon untuk member ZNB",
            "points_cost": 5,
            "discount_value": 20000,
            "stock": 1,
            "is_active": True,
        },
    )
    assert reward_response.status_code == 201
    reward = reward_response.json()

    registration = client.post(
        "/api/customers/register",
        json={
            "username": "reward_member",
            "password": "secure-password-123",
            "full_name": "Reward Member",
            "phone": "081234567890",
        },
    )
    customer_headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    checkin = client.post("/api/games/daily-checkin", headers=customer_headers)
    assert checkin.status_code == 200

    redeemed = client.post(f"/api/rewards/{reward['id']}/redeem", headers=customer_headers)
    assert redeemed.status_code == 200
    assert redeemed.json()["balance"] == 0
    coupon_code = redeemed.json()["code"]

    payload = checkout_payload(product["id"], quantity=1, payment_method="manual_transfer")
    payload["reward_code"] = coupon_code
    payload["idempotency_key"] = "reward-order-key-first-001"
    order = client.post("/api/orders", headers=customer_headers, json=payload)
    assert order.status_code == 201
    assert order.json()["discount_amount"] == 20000
    assert order.json()["total"] == 105000

    # A redeemed code cannot be attached to a second concurrent/new order.
    second_payload = checkout_payload(product["id"], quantity=1, payment_method="manual_transfer")
    second_payload["reward_code"] = coupon_code
    second_payload["idempotency_key"] = "reward-order-key-second-01"
    second_order = client.post("/api/orders", headers=customer_headers, json=second_payload)
    assert second_order.status_code == 404

    cancelled = client.patch(
        f"/api/admin/orders/{order.json()['order_number']}/status?order_status=cancelled",
        headers=admin_headers,
    )
    assert cancelled.status_code == 200
    reward_codes = client.get("/api/customers/me/rewards", headers=customer_headers)
    assert reward_codes.status_code == 200
    assert reward_codes.json()[0]["status"] == "active"


def test_reward_redemption_rejects_insufficient_points(client):
    admin_access_token = admin_token(client)
    reward = client.post(
        "/api/admin/rewards",
        headers={"Authorization": f"Bearer {admin_access_token}"},
        json={
            "name": "Diskon Besar",
            "description": "Reward dengan biaya poin tinggi",
            "points_cost": 100,
            "discount_value": 50000,
            "stock": 5,
            "is_active": True,
        },
    ).json()
    registration = client.post(
        "/api/customers/register",
        json={"username": "no_points", "password": "secure-password-123", "full_name": "No Points", "phone": "081234567890"},
    )
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    response = client.post(f"/api/rewards/{reward['id']}/redeem", headers=headers)
    assert response.status_code == 409


def test_midtrans_checkout_requires_shipping_quote(client):
    product, _ = create_product(client)
    response = client.post(
        "/api/orders",
        json=checkout_payload(product["id"], quantity=1, payment_method="midtrans_snap"),
    )
    assert response.status_code == 422


def test_product_variants_have_independent_sku_stock_and_variant_price(client):
    _, admin_access_token = create_product(client)
    headers = {"Authorization": f"Bearer {admin_access_token}"}
    created = client.post(
        "/api/products",
        headers=headers,
        json={
            "name": "Abaya SKU Series",
            "category": "Abaya",
            "price": 250000,
            "stock": 0,
            "sizes": "S,M",
            "colors": "Hitam,Mocca",
            "variants": [
                {"sku": "ZNB-ABY-S-BLK", "size": "S", "color": "Hitam", "stock": 2, "price_override": None, "is_active": True},
                {"sku": "ZNB-ABY-M-MOC", "size": "M", "color": "Mocca", "stock": 3, "price_override": 275000, "is_active": True},
            ],
        },
    )
    assert created.status_code == 201
    product = created.json()
    assert product["stock"] == 5
    assert len(product["variants"]) == 2

    order_payload = checkout_payload(product["id"], quantity=2, payment_method="cod")
    order_payload.update({"items": [{"product_id": product["id"], "quantity": 2, "size": "M", "color": "Mocca"}]})
    order_response = client.post("/api/orders", json=order_payload)
    assert order_response.status_code == 201
    order = order_response.json()
    assert order["items"][0]["unit_price"] == 275000
    assert order["items"][0]["variant_id"] is not None
    assert order["subtotal"] == 550000

    updated = client.get(f"/api/products/{product['id']}").json()
    selected = next(v for v in updated["variants"] if v["sku"] == "ZNB-ABY-M-MOC")
    other = next(v for v in updated["variants"] if v["sku"] == "ZNB-ABY-S-BLK")
    assert selected["stock"] == 1
    assert other["stock"] == 2
    assert updated["stock"] == 3

    cancelled = client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=cancelled",
        headers=headers,
    )
    assert cancelled.status_code == 200
    restored = client.get(f"/api/products/{product['id']}").json()
    selected_after = next(v for v in restored["variants"] if v["sku"] == "ZNB-ABY-M-MOC")
    assert selected_after["stock"] == 3
    assert restored["stock"] == 5


def test_product_variant_checkout_rejects_unavailable_combination_and_low_stock(client):
    _, admin_access_token = create_product(client)
    headers = {"Authorization": f"Bearer {admin_access_token}"}
    created = client.post(
        "/api/products",
        headers=headers,
        json={
            "name": "Hijab Variant Test",
            "category": "Hijab",
            "price": 99000,
            "stock": 0,
            "variants": [
                {"sku": "ZNB-HJB-TEST", "size": "All Size", "color": "Mocca", "stock": 1, "is_active": True}
            ],
        },
    )
    product_id = created.json()["id"]
    invalid = checkout_payload(product_id, quantity=1)
    invalid["items"] = [{"product_id": product_id, "quantity": 1, "size": "All Size", "color": "Hitam"}]
    assert client.post("/api/orders", json=invalid).status_code == 404
    low_stock = checkout_payload(product_id, quantity=2)
    low_stock["items"] = [{"product_id": product_id, "quantity": 2, "size": "All Size", "color": "Mocca"}]
    assert client.post("/api/orders", json=low_stock).status_code == 409


def test_pending_order_restock_uses_variant_id_after_variant_option_is_renamed(client):
    _, admin_access_token = create_product(client)
    headers = {"Authorization": f"Bearer {admin_access_token}"}
    created = client.post(
        "/api/products",
        headers=headers,
        json={
            "name": "Setelan SKU Rename",
            "category": "Setelan Muslimah",
            "price": 300000,
            "stock": 0,
            "variants": [
                {"sku": "ZNB-SET-001", "size": "M", "color": "Hitam", "stock": 4, "is_active": True}
            ],
        },
    ).json()
    payload = checkout_payload(created["id"], quantity=1)
    payload["items"] = [{"product_id": created["id"], "quantity": 1, "size": "M", "color": "Hitam"}]
    order = client.post("/api/orders", json=payload).json()

    updated = client.put(
        f"/api/products/{created['id']}",
        headers=headers,
        json={
            "name": "Setelan SKU Rename",
            "category": "Setelan Muslimah",
            "price": 300000,
            "stock": 3,
            "variants": [
                {"sku": "ZNB-SET-001", "size": "L", "color": "Mocca", "stock": 3, "is_active": True}
            ],
        },
    )
    assert updated.status_code == 200

    cancelled = client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=cancelled",
        headers=headers,
    )
    assert cancelled.status_code == 200
    product_after = client.get(f"/api/products/{created['id']}").json()
    renamed_variant = product_after["variants"][0]
    assert renamed_variant["stock"] == 4
    assert product_after["stock"] == 4


def test_admin_inventory_reports_low_stock_by_sku(client):
    _, admin_access_token = create_product(client)
    headers = {"Authorization": f"Bearer {admin_access_token}"}
    created = client.post(
        "/api/products",
        headers=headers,
        json={
            "name": "Inventory Alert Test",
            "category": "Gamis",
            "price": 199000,
            "stock": 0,
            "variants": [
                {"sku": "ZNB-INV-LOW", "size": "M", "color": "Hitam", "stock": 2, "is_active": True},
                {"sku": "ZNB-INV-OK", "size": "L", "color": "Mocca", "stock": 9, "is_active": True},
            ],
        },
    )
    assert created.status_code == 201
    inventory = client.get("/api/admin/inventory?low_stock_threshold=3", headers=headers)
    assert inventory.status_code == 200
    data = inventory.json()
    assert data["total_products"] == 2
    assert data["total_stock_units"] == 16
    low_product = next(item for item in data["low_stock_products"] if item["name"] == "Inventory Alert Test")
    assert low_product["low_stock_variants"][0]["sku"] == "ZNB-INV-LOW"



def test_inventory_ledger_tracks_sale_cancellation_and_admin_adjustment(client):
    product, token = create_product(client, stock=6)
    headers = {"Authorization": f"Bearer {token}"}
    payload = checkout_payload(product["id"], quantity=2)
    payload["idempotency_key"] = "inventory-ledger-checkout-0001"
    order_response = client.post("/api/orders", json=payload)
    assert order_response.status_code == 201
    order = order_response.json()

    sale_rows = client.get(
        "/api/admin/inventory/movements?product_id=" + str(product["id"]),
        headers=headers,
    )
    assert sale_rows.status_code == 200
    sale = sale_rows.json()["items"][0]
    assert sale["movement_type"] == "sale"
    assert sale["quantity_delta"] == -2
    assert sale["stock_before"] == 6
    assert sale["stock_after"] == 4
    assert sale["reference_id"] == order["order_number"]

    cancelled = client.patch(
        f"/api/admin/orders/{order['order_number']}/status?order_status=cancelled",
        headers=headers,
    )
    assert cancelled.status_code == 200
    movements = client.get(
        "/api/admin/inventory/movements?product_id=" + str(product["id"]),
        headers=headers,
    ).json()["items"]
    assert movements[0]["movement_type"] == "cancellation_return"
    assert movements[0]["quantity_delta"] == 2
    assert movements[0]["stock_before"] == 4
    assert movements[0]["stock_after"] == 6

    adjustment_payload = {
        "product_id": product["id"],
        "quantity_delta": 3,
        "reason": "Stok masuk dari pemasok",
        "idempotency_key": "inventory-restock-idempotency-001",
    }
    first = client.post("/api/admin/inventory/adjustments", headers=headers, json=adjustment_payload)
    retry = client.post("/api/admin/inventory/adjustments", headers=headers, json=adjustment_payload)
    assert first.status_code == 201
    assert retry.status_code == 201
    assert retry.json()["duplicate"] is True
    assert client.get(f"/api/products/{product['id']}").json()["stock"] == 9

    rejected = client.post(
        "/api/admin/inventory/adjustments",
        headers=headers,
        json={
            "product_id": product["id"],
            "quantity_delta": -99,
            "reason": "Tidak boleh membuat stok negatif",
            "idempotency_key": "inventory-negative-adjustment-001",
        },
    )
    assert rejected.status_code == 409


def test_inventory_adjustment_updates_variant_and_aggregate_stock(client):
    _, token = create_product(client)
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post(
        "/api/products",
        headers=headers,
        json={
            "name": "SKU Adjustment Test",
            "category": "Gamis",
            "price": 100000,
            "stock": 0,
            "variants": [
                {"sku": "ZNB-ADJ-M-BLK", "size": "M", "color": "Hitam", "stock": 2, "is_active": True}
            ],
        },
    )
    assert created.status_code == 201
    product = created.json()
    variant = product["variants"][0]
    response = client.post(
        "/api/admin/inventory/adjustments",
        headers=headers,
        json={
            "product_id": product["id"],
            "variant_id": variant["id"],
            "quantity_delta": 5,
            "reason": "Restock SKU M Hitam",
            "idempotency_key": "inventory-variant-restock-0001",
        },
    )
    assert response.status_code == 201
    refreshed = client.get(f"/api/products/{product['id']}").json()
    assert refreshed["stock"] == 7
    assert refreshed["variants"][0]["stock"] == 7


def test_product_creation_and_editor_stock_changes_are_audited(client):
    token = admin_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post(
        "/api/products",
        headers=headers,
        json={
            "name": "Opening Stock Audit",
            "category": "Gamis",
            "price": 150000,
            "stock": 0,
            "variants": [
                {"sku": "ZNB-OPEN-M-BLK", "size": "M", "color": "Hitam", "stock": 4, "is_active": True}
            ],
        },
    )
    assert created.status_code == 201
    product = created.json()
    history = client.get(
        f"/api/admin/inventory/movements?product_id={product['id']}",
        headers=headers,
    ).json()["items"]
    assert history[0]["movement_type"] == "opening"
    assert history[0]["quantity_delta"] == 4
    assert history[0]["stock_before"] == 0
    assert history[0]["stock_after"] == 4

    updated = client.put(
        f"/api/products/{product['id']}",
        headers=headers,
        json={
            "name": "Opening Stock Audit",
            "category": "Gamis",
            "price": 150000,
            "stock": 0,
            "variants": [
                {"sku": "ZNB-OPEN-M-BLK", "size": "M", "color": "Hitam", "stock": 7, "is_active": True}
            ],
        },
    )
    assert updated.status_code == 200
    history = client.get(
        f"/api/admin/inventory/movements?product_id={product['id']}",
        headers=headers,
    ).json()["items"]
    assert history[0]["movement_type"] == "restock"
    assert history[0]["quantity_delta"] == 3
    assert history[0]["stock_before"] == 4
    assert history[0]["stock_after"] == 7


def test_admin_sales_report_aggregates_paid_orders_and_filters_dates(client):
    product, token = create_product(client, price=125000)
    headers = {"Authorization": f"Bearer {token}"}
    payload = checkout_payload(product["id"], quantity=2, payment_method="cod")
    payload["idempotency_key"] = "sales-report-order-key-0001"
    created = client.post("/api/orders", json=payload)
    assert created.status_code == 201
    order_number = created.json()["order_number"]

    unauthorized = client.get("/api/admin/reports/sales")
    assert unauthorized.status_code == 401

    paid = client.patch(
        f"/api/admin/orders/{order_number}/payment-status?payment_status=paid",
        headers=headers,
    )
    assert paid.status_code == 200

    report = client.get("/api/admin/reports/sales", headers=headers)
    assert report.status_code == 200
    data = report.json()
    assert data["order_count"] == 1
    assert data["paid_order_count"] == 1
    assert data["gross_paid"] == 250000
    assert data["product_revenue"] == 250000
    assert data["average_order_value"] == 250000
    assert data["top_products"][0]["product_name"] == "Gamis Uji"
    assert data["top_products"][0]["quantity"] == 2

    invalid_range = client.get(
        "/api/admin/reports/sales?date_from=2026-12-08&date_to=2026-12-01",
        headers=headers,
    )
    assert invalid_range.status_code == 422


def test_readiness_endpoint_checks_database_and_security_headers(client):
    response = client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_daily_game_activity_uses_jakarta_calendar_date(client, monkeypatch):
    from datetime import date

    token = client.post(
        "/api/customers/register",
        json={
            "username": "jakarta_day_member",
            "password": "secure-password-123",
            "full_name": "Jakarta Day Member",
            "phone": "081234567890",
        },
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    monkeypatch.setattr(main, "jakarta_today", lambda: date(2099, 1, 2))
    checkin = client.post("/api/games/daily-checkin", headers=headers)
    assert checkin.status_code == 200
    status_response = client.get("/api/games/me", headers=headers)
    assert status_response.status_code == 200
    assert status_response.json()["date"] == "2099-01-02"
    assert "daily_checkin" in status_response.json()["completed"]


def test_game_center_serves_rotating_server_validated_quiz(client, monkeypatch):
    from datetime import date

    token = client.post(
        "/api/customers/register",
        json={
            "username": "daily_quiz_member",
            "password": "secure-password-123",
            "full_name": "Daily Quiz Member",
            "phone": "081234567890",
        },
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    monkeypatch.setattr(main, "jakarta_today", lambda: date(2000, 1, 1))
    game_status = client.get("/api/games/me", headers=headers)
    assert game_status.status_code == 200
    quiz = game_status.json()["quiz"]
    assert quiz["id"] == "modest-01"
    assert len(quiz["options"]) == 3
    stale = client.post(
        "/api/games/daily-quiz",
        headers=headers,
        json={"answer": "hijab", "question_id": "modest-05"},
    )
    assert stale.status_code == 409
    answer = client.post(
        "/api/games/daily-quiz",
        headers=headers,
        json={"answer": "hijab", "question_id": quiz["id"]},
    )
    assert answer.status_code == 200
    assert answer.json()["correct"] is True
    assert answer.json()["points_awarded"] == 10


def test_production_mode_rejects_ephemeral_sqlite_database():
    import os
    import subprocess

    environment = os.environ.copy()
    environment["APP_ENV"] = "production"
    environment["DATABASE_URL"] = "sqlite:///./unsafe-production.db"
    result = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "Production wajib menggunakan DATABASE_URL PostgreSQL" in result.stderr


def test_production_mode_requires_strong_jwt_secret_and_admin_credentials():
    import os
    import subprocess

    environment = os.environ.copy()
    environment.update({
        "APP_ENV": "production",
        "DATABASE_URL": "postgresql+psycopg://znb:test@127.0.0.1:5432/znb",
        "AUTO_CREATE_TABLES": "false",
        "ADMIN_USERNAME": "znb-admin",
        "ADMIN_PASSWORD_HASH": "configured-hash-placeholder",
        "JWT_SECRET_KEY": "too-short",
        "CORS_ORIGINS": "https://store.example",
    })
    result = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "JWT_SECRET_KEY production wajib memiliki minimal 32 karakter acak" in result.stderr


def test_production_mode_rejects_wildcard_cors_origin():
    import os
    import subprocess

    environment = os.environ.copy()
    environment.update({
        "APP_ENV": "production",
        "DATABASE_URL": "postgresql+psycopg://znb:test@127.0.0.1:5432/znb",
        "AUTO_CREATE_TABLES": "false",
        "ADMIN_USERNAME": "znb-admin",
        "ADMIN_PASSWORD_HASH": "configured-hash-placeholder",
        "JWT_SECRET_KEY": "a-cryptographically-random-secret-long-enough-for-production",
        "CORS_ORIGINS": "*",
    })
    result = subprocess.run(
        [sys.executable, "-c", "import app.main"],
        cwd=Path(__file__).resolve().parents[1],
        env=environment,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "CORS_ORIGINS production wajib berisi origin frontend HTTPS" in result.stderr
