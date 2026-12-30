# Database schema

Made from the SQLAlchemy models by `scripts/docs.py`. Do not edit by hand. The Alembic files in `backend/alembic/versions` build it.

Money is `NUMERIC`, never a float. Times are stored with a time zone. `PK` is the primary key, `FK` points to another table, `UK` must be unique.

## How the main tables connect

```mermaid
erDiagram
  users ||--o{ addresses : "user_id"
  carts ||--o{ cart_items : "cart_id"
  product_variants ||--o{ cart_items : "variant_id"
  users |o--o{ carts : "user_id"
  categories |o--o{ coupons : "category_id"
  products |o--o{ coupons : "product_id"
  product_variants ||--o{ inventory_levels : "variant_id"
  warehouses ||--o{ inventory_levels : "warehouse_id"
  orders ||--o{ invoices : "order_id"
  products ||--o{ kit_items : "kit_id"
  product_variants ||--o{ kit_items : "variant_id"
  orders ||--o{ order_items : "order_id"
  products |o--o{ order_items : "product_id"
  product_variants |o--o{ order_items : "variant_id"
  users |o--o{ orders : "user_id"
  payments |o--o{ payment_events : "payment_id"
  orders ||--o{ payments : "order_id"
  products ||--o{ product_variants : "product_id"
  categories ||--o{ products : "category_id"
  project_templates ||--o{ project_template_items : "template_id"
  product_variants |o--o{ project_template_items : "variant_id"
  orders |o--o{ quotations : "order_id"
  users |o--o{ quotations : "user_id"
  users |o--o{ refunds : "created_by_id"
  orders ||--o{ refunds : "order_id"
  payments ||--o{ refunds : "payment_id"
  returns |o--o{ refunds : "return_id"
  orders ||--o{ returns : "order_id"
  products ||--o{ reviews : "product_id"
  users ||--o{ reviews : "user_id"
  orders ||--o{ shipments : "order_id"
  returns |o--o{ shipments : "return_id"
  orders ||--o{ stock_reservations : "order_id"
  product_variants ||--o{ stock_reservations : "variant_id"
  warehouses ||--o{ stock_reservations : "warehouse_id"
```

## Catalogue

### brands

| Column | Type | Notes |
|---|---|---|
| name | text | UK |
| slug | text | UK |
| description | text |  |
| logo_url | text | may be empty |
| website | text | may be empty |
| is_active | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### categories

| Column | Type | Notes |
|---|---|---|
| parent_id | int | FK to `categories`, may be empty |
| name | text |  |
| slug | text | UK |
| description | text |  |
| art | text |  |
| image_url | text | may be empty |
| position | int |  |
| is_active | bool |  |
| seo_title | text | may be empty |
| seo_description | text | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### collections

| Column | Type | Notes |
|---|---|---|
| name | text |  |
| slug | text | UK |
| description | text |  |
| is_active | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### kit_items

| Column | Type | Notes |
|---|---|---|
| kit_id | int | FK to `products` |
| variant_id | int | FK to `product_variants` |
| qty | int |  |
| is_optional | bool |  |
| max_qty | int |  |
| alternatives | json |  |
| note | text |  |
| position | int |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### price_tiers

| Column | Type | Notes |
|---|---|---|
| variant_id | int | FK to `product_variants` |
| min_qty | int |  |
| unit_price | decimal |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### product_documents

| Column | Type | Notes |
|---|---|---|
| product_id | int | FK to `products` |
| kind | text |  |
| title | text |  |
| url | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### product_images

| Column | Type | Notes |
|---|---|---|
| product_id | int | FK to `products` |
| url | text |  |
| alt | text |  |
| position | int |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### product_links

| Column | Type | Notes |
|---|---|---|
| product_id | int | FK to `products` |
| target_id | int | FK to `products` |
| kind | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### product_specs

| Column | Type | Notes |
|---|---|---|
| product_id | int | FK to `products` |
| definition_id | int | FK to `spec_definitions` |
| value | text |  |
| numeric_value | decimal | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### product_variants

| Column | Type | Notes |
|---|---|---|
| product_id | int | FK to `products` |
| sku | text | UK |
| barcode | text | UK, may be empty |
| title | text |  |
| options | json |  |
| price | decimal |  |
| sale_price | decimal | may be empty |
| cost_price | decimal | may be empty |
| min_qty | int |  |
| max_qty | int |  |
| low_stock_threshold | int |  |
| is_active | bool |  |
| position | int |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### products

| Column | Type | Notes |
|---|---|---|
| name | text |  |
| slug | text | UK |
| kind | text |  |
| status | text |  |
| brand_id | int | FK to `brands`, may be empty |
| category_id | int | FK to `categories` |
| tax_class_id | int | FK to `tax_classes` |
| hsn_code | text |  |
| model_number | text |  |
| short_description | text |  |
| description | text |  |
| video_url | text | may be empty |
| voltage | text |  |
| current | text |  |
| power_rating | text |  |
| dimensions | text |  |
| weight | text |  |
| material | text |  |
| compatibility | text |  |
| electrical | json |  |
| package_contents | json |  |
| pin_configuration | json |  |
| sample_code | text |  |
| manufacturer | text |  |
| country_of_origin | text |  |
| importer | text |  |
| net_quantity | text |  |
| warranty | text |  |
| art | text | may be empty |
| ship_weight_g | int |  |
| ship_length_cm | decimal |  |
| ship_width_cm | decimal |  |
| ship_height_cm | decimal |  |
| shipping_class | text |  |
| kit_discount_pct | decimal |  |
| seo_title | text | may be empty |
| seo_description | text | may be empty |
| is_demo | bool |  |
| published_at | timestamp | may be empty |
| sold_count | int |  |
| rating_avg | decimal |  |
| rating_count | int |  |
| search_text | text |  |
| search_vector | text | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### search_logs

| Column | Type | Notes |
|---|---|---|
| query | text |  |
| result_count | int |  |
| user_id | int | FK to `users`, may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### search_synonyms

| Column | Type | Notes |
|---|---|---|
| term | text | UK |
| expansions | json |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### spec_definitions

| Column | Type | Notes |
|---|---|---|
| key | text | UK |
| label | text |  |
| unit | text |  |
| data_type | text |  |
| group | text |  |
| category_slugs | json |  |
| is_filterable | bool |  |
| position | int |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### tags

| Column | Type | Notes |
|---|---|---|
| name | text | UK |
| slug | text | UK |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### tax_classes

| Column | Type | Notes |
|---|---|---|
| name | text | UK |
| rate | decimal |  |
| notes | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

## Cart, orders, payments and delivery

### cart_items

| Column | Type | Notes |
|---|---|---|
| cart_id | int | FK to `carts` |
| variant_id | int | FK to `product_variants` |
| qty | int |  |
| saved_for_later | bool |  |
| kit_config | json | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### carts

| Column | Type | Notes |
|---|---|---|
| user_id | int | FK to `users`, UK, may be empty |
| token_hash | text | UK, may be empty |
| coupon_code | text | may be empty |
| expires_at | timestamp |  |
| reminded_at | timestamp | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### coupon_redemptions

| Column | Type | Notes |
|---|---|---|
| coupon_id | int | FK to `coupons` |
| order_id | int | FK to `orders`, UK |
| email | text |  |
| status | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### coupons

| Column | Type | Notes |
|---|---|---|
| code | text | UK |
| description | text |  |
| kind | text |  |
| value | decimal |  |
| max_discount | decimal | may be empty |
| min_order | decimal |  |
| category_id | int | FK to `categories`, may be empty |
| product_id | int | FK to `products`, may be empty |
| first_order_only | bool |  |
| usage_limit | int | may be empty |
| per_customer_limit | int | may be empty |
| used_count | int |  |
| starts_at | timestamp | may be empty |
| ends_at | timestamp | may be empty |
| is_active | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### credit_notes

| Column | Type | Notes |
|---|---|---|
| number | text | UK |
| invoice_id | int | FK to `invoices` |
| refund_id | int | FK to `refunds`, UK, may be empty |
| note_date | date |  |
| snapshot | json |  |
| taxable_value | decimal |  |
| cgst | decimal |  |
| sgst | decimal |  |
| igst | decimal |  |
| total | decimal |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### invoices

| Column | Type | Notes |
|---|---|---|
| number | text | UK |
| order_id | int | FK to `orders`, UK |
| invoice_date | date |  |
| snapshot | json |  |
| taxable_value | decimal |  |
| cgst | decimal |  |
| sgst | decimal |  |
| igst | decimal |  |
| total | decimal |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### loyalty_transactions

| Column | Type | Notes |
|---|---|---|
| user_id | int | FK to `users` |
| points | int |  |
| reason | text |  |
| dedupe_key | text | UK |
| order_id | int | FK to `orders`, may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### number_sequences

| Column | Type | Notes |
|---|---|---|
| key | text | PK |
| value | int |  |

### order_items

| Column | Type | Notes |
|---|---|---|
| order_id | int | FK to `orders` |
| variant_id | int | FK to `product_variants`, may be empty |
| product_id | int | FK to `products`, may be empty |
| kit_name | text |  |
| name | text |  |
| sku | text |  |
| hsn_code | text |  |
| qty | int |  |
| returned_qty | int |  |
| list_price | decimal |  |
| unit_price | decimal |  |
| discount | decimal |  |
| gst_rate | decimal |  |
| taxable_value | decimal |  |
| tax_amount | decimal |  |
| line_total | decimal |  |
| unit_cost | decimal | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### order_status_history

| Column | Type | Notes |
|---|---|---|
| order_id | int | FK to `orders` |
| kind | text |  |
| from_status | text |  |
| to_status | text |  |
| note | text |  |
| actor | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### orders

| Column | Type | Notes |
|---|---|---|
| number | text | UK |
| user_id | int | FK to `users`, may be empty |
| idempotency_key | text | UK, may be empty |
| access_token_hash | text |  |
| status | text |  |
| payment_status | text |  |
| payment_method | text |  |
| email | text |  |
| phone | text |  |
| phone_key | text | may be empty |
| customer_name | text |  |
| company_name | text |  |
| gstin | text |  |
| shipping_address | json |  |
| billing_address | json |  |
| shipping_method | text |  |
| shipping_meta | json |  |
| items_total | decimal |  |
| coupon_code | text |  |
| coupon_discount | decimal |  |
| points_redeemed | int |  |
| points_discount | decimal |  |
| shipping_total | decimal |  |
| cod_fee | decimal |  |
| tax_total | decimal |  |
| grand_total | decimal |  |
| tax_breakup | json |  |
| attention | text |  |
| internal_notes | json |  |
| customer_note | text |  |
| paid_at | timestamp | may be empty |
| delivered_at | timestamp | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### payment_events

| Column | Type | Notes |
|---|---|---|
| event_id | text | UK |
| event_type | text |  |
| source | text |  |
| payment_id | int | FK to `payments`, may be empty |
| payload | json |  |
| status | text |  |
| error | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### payments

| Column | Type | Notes |
|---|---|---|
| order_id | int | FK to `orders` |
| provider | text |  |
| mode | text |  |
| provider_order_id | text | UK, may be empty |
| provider_payment_id | text | UK, may be empty |
| status | text |  |
| amount | decimal |  |
| refunded_amount | decimal |  |
| currency | text |  |
| method | text |  |
| error | text |  |
| captured_at | timestamp | may be empty |
| last_checked_at | timestamp | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### promotions

| Column | Type | Notes |
|---|---|---|
| name | text |  |
| label | text |  |
| kind | text |  |
| value | decimal |  |
| category_id | int | FK to `categories`, may be empty |
| product_id | int | FK to `products`, may be empty |
| min_qty | int |  |
| starts_at | timestamp |  |
| ends_at | timestamp |  |
| is_active | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### quotation_items

| Column | Type | Notes |
|---|---|---|
| quotation_id | int | FK to `quotations` |
| variant_id | int | FK to `product_variants` |
| qty | int |  |
| unit_price | decimal | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### quotations

| Column | Type | Notes |
|---|---|---|
| number | text | UK |
| kind | text |  |
| user_id | int | FK to `users`, may be empty |
| access_token_hash | text |  |
| status | text |  |
| name | text |  |
| organisation | text |  |
| organisation_type | text |  |
| email | text |  |
| phone | text |  |
| gstin | text |  |
| requirement | text |  |
| po_file | text | may be empty |
| valid_until | date | may be empty |
| shipping_charge | decimal |  |
| terms | text |  |
| order_id | int | FK to `orders`, may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### refunds

| Column | Type | Notes |
|---|---|---|
| order_id | int | FK to `orders` |
| payment_id | int | FK to `payments` |
| return_id | int | FK to `returns`, may be empty |
| provider_refund_id | text | UK, may be empty |
| idempotency_key | text | UK |
| amount | decimal |  |
| status | text |  |
| reason | text |  |
| error | text |  |
| created_by_id | int | FK to `users`, may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### return_items

| Column | Type | Notes |
|---|---|---|
| return_id | int | FK to `returns` |
| order_item_id | int | FK to `order_items` |
| qty | int |  |
| disposition | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### returns

| Column | Type | Notes |
|---|---|---|
| number | text | UK |
| order_id | int | FK to `orders` |
| kind | text |  |
| status | text |  |
| reason | text |  |
| staff_note | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### shipments

| Column | Type | Notes |
|---|---|---|
| order_id | int | FK to `orders` |
| direction | text |  |
| return_id | int | FK to `returns`, may be empty |
| provider | text |  |
| provider_order_id | text | may be empty |
| provider_shipment_id | text | may be empty |
| courier | text |  |
| awb | text | may be empty |
| tracking_url | text |  |
| label_url | text |  |
| status | text |  |
| pickup_scheduled_for | text |  |
| weight_g | int |  |
| length_cm | decimal |  |
| width_cm | decimal |  |
| height_cm | decimal |  |
| ndr_reason | text |  |
| ndr_action | text |  |
| eta | date | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### shipping_restrictions

| Column | Type | Notes |
|---|---|---|
| shipping_class | text |  |
| state_codes | json |  |
| pincode_prefixes | json |  |
| message | text |  |
| block_cod_only | bool |  |
| is_active | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### shipping_rules

| Column | Type | Notes |
|---|---|---|
| name | text |  |
| method | text |  |
| state_codes | json |  |
| min_weight_g | int |  |
| max_weight_g | int |  |
| base_rate | decimal |  |
| per_extra_500g | decimal |  |
| cod_allowed | bool |  |
| est_days_min | int | may be empty |
| est_days_max | int | may be empty |
| priority | int |  |
| is_active | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### tracking_events

| Column | Type | Notes |
|---|---|---|
| shipment_id | int | FK to `shipments` |
| status | text |  |
| location | text |  |
| description | text |  |
| occurred_at | timestamp |  |
| source | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### wishlist_items

| Column | Type | Notes |
|---|---|---|
| user_id | int | FK to `users` |
| product_id | int | FK to `products` |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

## Stock and purchasing

### inventory_levels

| Column | Type | Notes |
|---|---|---|
| variant_id | int | FK to `product_variants` |
| warehouse_id | int | FK to `warehouses` |
| on_hand | int |  |
| reserved | int |  |
| damaged | int |  |
| returned | int |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### inventory_transactions

| Column | Type | Notes |
|---|---|---|
| variant_id | int | FK to `product_variants` |
| warehouse_id | int | FK to `warehouses` |
| kind | text |  |
| bucket | text |  |
| qty | int |  |
| reference | text |  |
| note | text |  |
| actor_id | int | FK to `users`, may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### purchase_order_items

| Column | Type | Notes |
|---|---|---|
| purchase_order_id | int | FK to `purchase_orders` |
| variant_id | int | FK to `product_variants` |
| qty | int |  |
| received_qty | int |  |
| unit_cost | decimal |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### purchase_orders

| Column | Type | Notes |
|---|---|---|
| number | text | UK |
| supplier_id | int | FK to `suppliers` |
| warehouse_id | int | FK to `warehouses` |
| status | text |  |
| expected_on | date | may be empty |
| notes | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### stock_reservations

| Column | Type | Notes |
|---|---|---|
| order_id | int | FK to `orders` |
| variant_id | int | FK to `product_variants` |
| warehouse_id | int | FK to `warehouses` |
| qty | int |  |
| status | text |  |
| expires_at | timestamp |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### suppliers

| Column | Type | Notes |
|---|---|---|
| name | text |  |
| contact_name | text |  |
| email | text |  |
| phone | text |  |
| gstin | text |  |
| address | text |  |
| lead_time_days | int |  |
| is_active | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### warehouses

| Column | Type | Notes |
|---|---|---|
| code | text | UK |
| name | text |  |
| address | text |  |
| pincode | text |  |
| state_code | text |  |
| pickup_location | text |  |
| priority | int |  |
| is_active | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

## People and security

### addresses

| Column | Type | Notes |
|---|---|---|
| user_id | int | FK to `users` |
| label | text |  |
| name | text |  |
| phone | text |  |
| line1 | text |  |
| line2 | text |  |
| city | text |  |
| state_code | text |  |
| pincode | text |  |
| is_default | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### audit_logs

| Column | Type | Notes |
|---|---|---|
| actor_id | int | FK to `users`, may be empty |
| action | text |  |
| entity | text |  |
| entity_id | text |  |
| detail | json |  |
| ip | text | may be empty |
| note | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### auth_tokens

| Column | Type | Notes |
|---|---|---|
| token_hash | text | UK |
| user_id | int | FK to `users` |
| purpose | text |  |
| expires_at | timestamp |  |
| used_at | timestamp | may be empty |
| tries | int |  |
| data | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### consents

| Column | Type | Notes |
|---|---|---|
| user_id | int | FK to `users`, may be empty |
| subject | text |  |
| purpose | text |  |
| granted | bool |  |
| notice_version | text |  |
| source | text |  |
| ip | text | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### permissions

| Column | Type | Notes |
|---|---|---|
| code | text | UK |
| description | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### roles

| Column | Type | Notes |
|---|---|---|
| name | text | UK |
| description | text |  |
| is_system | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### security_events

| Column | Type | Notes |
|---|---|---|
| kind | text |  |
| level | text |  |
| ip | text | may be empty |
| user_id | int | FK to `users`, may be empty |
| path | text |  |
| detail | text |  |
| request_id | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### sessions

| Column | Type | Notes |
|---|---|---|
| token_hash | text | UK |
| user_id | int | FK to `users` |
| expires_at | timestamp |  |
| mfa_passed | bool |  |
| last_seen_at | timestamp | may be empty |
| user_agent | text |  |
| ip | text | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### users

| Column | Type | Notes |
|---|---|---|
| email | text |  |
| password_hash | text | may be empty |
| google_sub | text | UK, may be empty |
| name | text |  |
| phone | text | may be empty |
| phone_key | text | may be empty |
| phone_verified_at | timestamp | may be empty |
| email_verified_at | timestamp | may be empty |
| is_active | bool |  |
| is_staff | bool |  |
| totp_secret | text | may be empty |
| recovery_codes | json |  |
| totp_enabled | bool |  |
| totp_last_step | int | may be empty |
| account_type | text |  |
| company_name | text | may be empty |
| gstin | text | may be empty |
| preferences | json |  |
| referral_code | text | UK |
| referred_by_id | int | FK to `users`, may be empty |
| last_active_at | timestamp | may be empty |
| erase_after | timestamp | may be empty |
| erased_at | timestamp | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

## Content, projects, AI and support

### ai_conversations

| Column | Type | Notes |
|---|---|---|
| user_id | int | FK to `users`, may be empty |
| token_hash | text |  |
| title | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### ai_drafts

| Column | Type | Notes |
|---|---|---|
| kind | text |  |
| entity_id | int | may be empty |
| content | json |  |
| status | text |  |
| created_by_id | int | FK to `users`, may be empty |
| decided_by_id | int | FK to `users`, may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### ai_messages

| Column | Type | Notes |
|---|---|---|
| conversation_id | int | FK to `ai_conversations` |
| role | text |  |
| content | text |  |
| data | json |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### banners

| Column | Type | Notes |
|---|---|---|
| placement | text |  |
| title | text |  |
| subtitle | text |  |
| image_url | text | may be empty |
| mobile_image_url | text | may be empty |
| video_url | text | may be empty |
| theme | text |  |
| link_url | text |  |
| link_label | text |  |
| position | int |  |
| starts_at | timestamp | may be empty |
| ends_at | timestamp | may be empty |
| is_active | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### blog_posts

| Column | Type | Notes |
|---|---|---|
| slug | text | UK |
| kind | text |  |
| title | text |  |
| excerpt | text |  |
| body | text |  |
| cover_url | text | may be empty |
| author | text |  |
| is_published | bool |  |
| published_at | timestamp | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### campaigns

| Column | Type | Notes |
|---|---|---|
| name | text |  |
| subject | text |  |
| body | text |  |
| audience | text |  |
| status | text |  |
| queued_count | int |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### content_pages

| Column | Type | Notes |
|---|---|---|
| slug | text | UK |
| title | text |  |
| body | text |  |
| needs_review | bool |  |
| is_published | bool |  |
| seo_description | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### faqs

| Column | Type | Notes |
|---|---|---|
| question | text |  |
| answer | text |  |
| category | text |  |
| position | int |  |
| is_published | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### knowledge_chunks

| Column | Type | Notes |
|---|---|---|
| doc_id | int | FK to `knowledge_docs` |
| position | int |  |
| content | text |  |
| search_vector | text | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### knowledge_docs

| Column | Type | Notes |
|---|---|---|
| title | text |  |
| kind | text |  |
| product_id | int | FK to `products`, may be empty |
| source_url | text |  |
| body | text |  |
| is_approved | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### newsletter_subscribers

| Column | Type | Notes |
|---|---|---|
| email | text | UK |
| is_active | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### notifications

| Column | Type | Notes |
|---|---|---|
| dedupe_key | text | UK |
| user_id | int | FK to `users`, may be empty |
| channel | text |  |
| template | text |  |
| recipient | text |  |
| subject | text |  |
| body | text |  |
| link | text |  |
| payload | json |  |
| status | text |  |
| attempts | int |  |
| next_attempt_at | timestamp |  |
| sent_at | timestamp | may be empty |
| read_at | timestamp | may be empty |
| error | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### project_template_items

| Column | Type | Notes |
|---|---|---|
| template_id | int | FK to `project_templates` |
| variant_id | int | FK to `product_variants`, may be empty |
| name | text |  |
| qty | int |  |
| role | text |  |
| reason | text |  |
| is_optional | bool |  |
| position | int |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### project_templates

| Column | Type | Notes |
|---|---|---|
| slug | text | UK |
| title | text |  |
| summary | text |  |
| overview | text |  |
| skill_level | text |  |
| controller | text |  |
| build_hours | int |  |
| keywords | json |  |
| connections | json |  |
| resources | json |  |
| art | text |  |
| image_url | text | may be empty |
| is_featured | bool |  |
| is_published | bool |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### questions

| Column | Type | Notes |
|---|---|---|
| product_id | int | FK to `products` |
| user_id | int | FK to `users` |
| question | text |  |
| answer | text |  |
| answered_at | timestamp | may be empty |
| status | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### reviews

| Column | Type | Notes |
|---|---|---|
| product_id | int | FK to `products` |
| user_id | int | FK to `users` |
| rating | int |  |
| title | text |  |
| body | text |  |
| images | json |  |
| verified_purchase | bool |  |
| status | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### saved_projects

| Column | Type | Notes |
|---|---|---|
| user_id | int | FK to `users` |
| name | text |  |
| inputs | json |  |
| items | json |  |
| notes | json |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### settings

| Column | Type | Notes |
|---|---|---|
| key | text | PK |
| value | json |  |

### stock_alerts

| Column | Type | Notes |
|---|---|---|
| variant_id | int | FK to `product_variants` |
| email | text |  |
| notified_at | timestamp | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### support_tickets

| Column | Type | Notes |
|---|---|---|
| number | text | UK |
| user_id | int | FK to `users`, may be empty |
| name | text |  |
| email | text |  |
| subject | text |  |
| category | text |  |
| status | text |  |
| order_id | int | FK to `orders`, may be empty |
| assigned_to_id | int | FK to `users`, may be empty |
| answer_by | timestamp | may be empty |
| solve_by | timestamp | may be empty |
| answered_at | timestamp | may be empty |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

### ticket_messages

| Column | Type | Notes |
|---|---|---|
| ticket_id | int | FK to `support_tickets` |
| author_id | int | FK to `users`, may be empty |
| from_staff | bool |  |
| internal | bool |  |
| body | text |  |
| id | int | PK |
| created_at | timestamp |  |
| updated_at | timestamp |  |

