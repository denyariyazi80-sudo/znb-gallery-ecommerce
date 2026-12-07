# Payment and shipping provider integration plan

This document defines the integration boundary. It does not claim that a provider account, merchant approval, payment collection, courier booking, or live API connection already exists.

## Current checkout behavior

The checkout currently accepts:
- `manual_transfer`: bank transfer, verified manually by the store.
- `qris_manual`: QRIS payment, verified manually by the store.
- `midtrans_snap`: a server-created Midtrans Snap session. Snap displays payment methods enabled for the ZNB Gallery merchant account, such as QRIS, virtual accounts/bank transfer, and e-wallets.
- `cod`: customer requests cash on delivery; actual COD availability depends on the courier and merchant account.

Every order starts as `pending`. The admin must not mark an order paid until the money has actually been received or the COD collection has been confirmed. The frontend cannot set the paid status.

## Midtrans Snap implementation status

The development branch now includes:
- Backend Snap transaction creation using the server-side `MIDTRANS_SERVER_KEY`.
- Sandbox/production endpoint selection using `MIDTRANS_IS_PRODUCTION`.
- Reuse of an existing payment URL during the session validity window.
- Midtrans notification endpoint with SHA-512 `signature_key` verification, order-reference matching, and exact amount validation.
- Payment-state updates only from verified server notifications; browser redirects are not treated as proof of payment.
- Frontend checkout option that redirects the customer to the Snap payment page.

Required backend environment values: `MIDTRANS_SERVER_KEY`, `MIDTRANS_IS_PRODUCTION`, and `MIDTRANS_FINISH_URL`. Configure the public HTTPS notification endpoint in Midtrans MAP as `/api/payments/midtrans/notification`. Configure the finish URL to the public ZNB Gallery `/lacak-pesanan` page. The customer enters their WhatsApp number to view the order after returning.

The source integration is implemented, but it is not live until ZNB Gallery provides merchant credentials, activates the desired payment channels, configures the public webhook URL, and completes sandbox end-to-end tests. Midtrans Snap obtains the transaction token from the backend and displays its payment page; the merchant's enabled payment methods determine the actual choices shown to customers. See the [Snap integration guide](https://docs.midtrans.com/docs/snap-snap-integration-guide) and [notification verification guide](https://docs.midtrans.com/docs/https-notification-webhooks).

## Payment gateway architecture

A real payment integration should be implemented through a provider adapter rather than provider-specific logic spread through checkout code.

Required server-side flow:
1. Create the order with a unique internal order number and a pending payment state.
2. Ask the selected provider to create a payment session/invoice using the server-calculated amount and internal order number as the merchant reference.
3. Store provider name, provider transaction/reference ID, payment URL or QR payload metadata, expiry, and provider status. Do not store card data or sensitive payment credentials.
4. Return only the customer-facing payment instructions to the frontend.
5. Receive provider webhooks on a public HTTPS endpoint.
6. Verify webhook authenticity using the provider's documented signature/authentication scheme.
7. Enforce idempotency: duplicate webhook deliveries must not apply the same state change twice.
8. Verify amount, currency, merchant reference, and allowed status transition before marking an order paid.
9. Record webhook event IDs and processing outcomes for audit and support.
10. Handle expiry, failed payments, refunds, and late payment notifications explicitly.

Security requirements:
- API keys and webhook secrets are server-only environment secrets.
- Never accept a browser redirect or frontend callback as proof of payment.
- Never trust the amount supplied by the browser.
- Reject mismatched amount, currency, order reference, or invalid signature.
- Use HTTPS in production and redact secrets/PII from logs.
- Add provider sandbox tests before enabling live credentials.

## Information required from the store owner

Before implementing a real gateway, the store owner must choose a provider and provide access to its merchant dashboard. The merchant must complete any identity/business verification required by that provider. The implementation then needs the provider's official API documentation, sandbox credentials, webhook setup, and agreed settlement/refund process.

## Shipping and COD architecture

Shipping should use a separate provider adapter. A provider integration can support:
- serviceability checks and available service selection;
- rate quotation based on origin, destination, parcel weight/dimensions, and service;
- shipment booking and pickup requests;
- label/airway-bill generation;
- tracking status synchronization;
- COD availability, COD fee, collection, and settlement status where supported.

Do not assume that all couriers expose the same features or that a public API key is enough. Access may require a merchant/corporate account and provider approval.

Until a courier is selected and credentials are approved, the current admin-entered courier, tracking number, and shipping fee remain the fallback. COD must be described to customers as subject to confirmation by the store and courier, not guaranteed at every destination.

## Operational rules before live use

- Decide who pays shipping and whether shipping is charged before payment or collected on delivery.
- Confirm the store's pickup/return address and package dimensions/weight process.
- Define cancellation cutoffs, failed delivery, return-to-sender, COD refusal, and refund handling.
- Reconcile provider settlement reports against internal order and payment records.
- Test duplicate webhook delivery, delayed webhook, provider outage, cancellation race, and refund.
- Confirm customer service ownership for payment and shipment disputes.

## Not yet implemented

- Biteship courier rate quotation, shipment booking, airway-bill/label generation, tracking webhooks, and COD settlement are not yet integrated. These require the store's pickup address/postal code, parcel weight/dimensions, Biteship API key, and Order API activation.
- Midtrans production activation and sandbox/live end-to-end verification remain pending merchant credentials and account configuration.
