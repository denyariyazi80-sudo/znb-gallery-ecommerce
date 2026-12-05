# ZNB Gallery E-Commerce — Project Blueprint

## Project
Official single-brand fashion e-commerce website for ZNB Gallery, developed by MAI Solution Hub.

## Initial stack
- Frontend: React, Vite, JavaScript
- Backend: FastAPI, Python
- Database: PostgreSQL (to be provisioned in a later phase)
- Frontend hosting: Vercel
- Backend hosting: selected after deployment requirements and client credentials are confirmed

## Delivery modules
1. Storefront: homepage, navigation, product catalogue, product detail, search and category filters.
2. Commerce: cart, checkout, customer details, shipping and order creation.
3. Payments: payment gateway integration after merchant account credentials are supplied by the client.
4. Fulfilment: shipping-rate lookup, shipment booking and tracking after courier credentials are supplied.
5. Admin: product, inventory, order, promotion and sales management.
6. Operations: responsive QA, security checks, deployment and handover.

## Development rules
- Never commit API keys, passwords, payment secrets or customer personal data.
- Use environment variables for secrets.
- Use sandbox credentials for payment integration and test transactions before production.
- Product names, prices, variants, stock, shipping policy and brand assets must be confirmed by the client before launch.
- Initial storefront product data is demonstration content and must be replaced with approved ZNB Gallery catalogue data.

## Current milestone
Milestone 1: repository structure, responsive storefront starter and API health endpoint.