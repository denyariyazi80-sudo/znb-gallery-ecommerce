# Order Management API

This document describes the initial order persistence layer. It is not a payment gateway or shipping integration.

## Customer checkout

`POST /api/orders` creates an order using product IDs and quantities. The backend reads current product prices from the database; client-submitted prices are never accepted. It validates stock, deducts stock in the same database transaction, and stores a product-name/price snapshot in each order item.

Example request:

```json
{
  "customer_name": "Nama Pembeli",
  "customer_phone": "081234567890",
  "customer_email": "buyer@example.com",
  "shipping_address": "Jalan, kecamatan, kota, provinsi, kode pos",
  "customer_notes": "Mohon hubungi sebelum dikirim",
  "payment_method": "cod",
  "items": [
    {"product_id": 1, "quantity": 2, "size": "L", "color": "Hitam"}
  ]
}
```

Allowed initial payment method values are `manual_transfer`, `qris_manual`, and `cod`. Every new order starts with payment status `pending` and order status `pending`. Shipping cost is initially zero; shipping quotation must be integrated before charging a delivery fee.

A successful response includes the generated order number, item snapshots, subtotal and total. A missing product returns HTTP 404; insufficient stock returns HTTP 409. The database transaction rolls back if order creation fails.

## Admin order operations

- `GET /api/admin/orders` lists orders newest first. Requires `Authorization: Bearer <admin-token>`.
- `PATCH /api/admin/orders/{order_number}/status?order_status=processing` changes order status. Requires admin authentication.

Allowed order statuses: `pending`, `processing`, `shipped`, `completed`, `cancelled`.

Customer order details are not exposed through a public order-number lookup endpoint because they contain personal information.

## Important limitations before production

- No payment provider is connected; do not mark an order paid based on browser input. Transfer and QRIS are manual verification flows only.
- No courier quote, shipping charge, label, or tracking integration exists yet.
- Stock is deducted when the order is created. Cancellation restores stock once when the order is eligible for cancellation; paid orders require a refund status first.
- Concurrency-safe stock reservation, idempotency protection, rate limiting, audit logs, and load/concurrency tests remain required before production.
- SQLite is intended for local development. Use managed persistent PostgreSQL for production and follow `docs/DATABASE_OPERATIONS.md` for migration and backup procedures.


## Frontend integration

The React checkout form now submits the customer's contact/address details, selected payment method, product IDs, and quantities to `POST /api/orders`. It does not send product prices. COD is available as an order preference; the alternative is recorded as pending manual transfer/QRIS confirmation, not as an automatically paid transaction.

After a successful response, the cart is cleared and the order number is displayed. If the API rejects the request (including insufficient stock), the cart remains available and the customer sees the returned error.

The authenticated Admin Dashboard now loads `GET /api/admin/orders` and can update the order status using the PATCH endpoint. Admin login is required for these operations.


## Cancellation and payment status safeguards

- Admin may set payment status to `pending`, `paid`, `failed`, or `refunded`.
- A paid order must be recorded as refunded before it can be cancelled.
- When an order is changed to `cancelled` for the first time, its quantities are returned to the current product stock. Repeated cancellation does not restore stock twice.
- A cancelled order cannot be reactivated through the current status endpoint.
- COD payment can be marked paid by an administrator after payment has actually been collected. Manual transfer and QRIS selections remain pending until the store verifies receipt through its payment channel.
- The checkout preserves separate order lines for the same product when size or color selections differ, while aggregating quantities for stock validation.

These controls are operational safeguards, not a substitute for an automated payment-provider webhook, refund integration, transaction idempotency, or concurrency testing.


## Shipping operations

The admin shipping endpoint accepts courier name, tracking number, and shipping cost in rupiah. The server recalculates the order total as subtotal plus shipping cost. The admin interface exposes these fields when recording shipment details.

An order cannot move to `shipped` until courier and tracking details exist. An order cannot move to `completed` until its payment status is `paid`. Shipping fees cannot be changed after payment is marked paid. Orders already shipped or completed cannot be cancelled through the current admin status endpoint.

## Automated checks

GitHub Actions runs the backend pytest suite and frontend Vite production build on pushes to the development branch and pull requests targeting `main`. The test suite covers checkout pricing/stock, admin authentication, cancellation stock restoration, payment rules, and shipping operations.


## Customer order tracking

`GET /api/orders/{order_number}/status?phone={customer_phone}` returns limited order progress information only when both the order number and the exact checkout phone number match. It does not return the customer's name, email, or shipping address. The React site provides a "Lacak Pesanan" page for this lookup.

## Product variants

The product detail page requires the customer to choose configured sizes and/or colors before adding that product to the cart. Cart lines are distinguished by product ID, size, and color, so different variants remain separate during checkout and are persisted as separate order items.
