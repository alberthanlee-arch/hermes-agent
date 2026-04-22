# AJ App API Boundary — First-Cut Implementation Plan

> For Hermes: treat this as architecture-boundary work first, not full endpoint productization.

**Goal:** Section off AJ App machine API now so mobile and IMG integrations stop inheriting browser/page-era route structure.

**Proven context:**
- Canonical API hostname already exists: `api.dnacouture.net` -> `93.188.167.115`
- AJ App live host is the VPS lane behind `ajapp.dnacouture.net`
- Existing AJ App operator writes already use JWT + permission gates such as `customers:write`, `orders:create`, `settings:edit`
- Shared GSA command ownership already exists in `app/gsa/gateway.py`, including `create_customer_in_gsa(...)` and `submit_order_to_gsa(...)`

---

## 1. Architectural decision

### Canonical machine API root
- `https://api.dnacouture.net`

### First public families
- `https://api.dnacouture.net/v1/mobile/...`
- `https://api.dnacouture.net/v1/img/...`

### Keep separate auth classes
- `type=user` -> operator/browser auth
- `type=buyer` -> website buyer auth
- `type=service` -> machine client auth

### Core doctrine
1. GSA remains the writer for GSA-owned business objects.
2. API routes call gateway-owned commands, not page-specific logic.
3. Public machine APIs do not reuse static-page/browser routes as permanent contracts.
4. Service clients authenticate as service principals, not fake human users.

---

## 2. First-cut service principal model

### New models
Create:
- `app/models/api_client.py`
- `app/models/api_key.py`
- `app/models/api_scope_grant.py`

### `ApiClient`
Fields:
- `id`
- `name`
- `slug`
- `client_type` (`mobile`, `img`, `partner`, `internal`)
- `status` (`active`, `disabled`)
- `tenant_key` or `org_key` (nullable for now)
- `rate_limit_policy`
- `ip_allowlist_json`
- `created_at`
- `updated_at`

### `ApiKey`
Fields:
- `id`
- `client_id`
- `key_id`
- `secret_hash`
- `secret_prefix`
- `expires_at`
- `revoked_at`
- `last_used_at`
- `created_at`

### `ApiScopeGrant`
Fields:
- `id`
- `client_id`
- `scope`
- `created_at`

---

## 3. Auth flow

### Do not use raw API keys directly on business routes
Use:
1. `client_id` + `client_secret`
2. exchange for short-lived access token
3. token carries machine claims
4. route authorization checks scopes

### New token endpoint
Add:
- `POST /api/auth/service/token`

Input:
- `client_id`
- `client_secret`

Output:
- `access_token`
- `token_type`
- `expires_in`
- `scopes`

### Service token claims
- `sub`
- `type=service`
- `client_id`
- `client_name`
- `scopes`
- `tenant_key` if later needed
- `iat`
- `exp`
- `jti`

---

## 4. Scope model

### IMG API scopes
- `catalog:read`
- `products:read`
- `images:read`
- `linesheets:read`

### Mobile API scopes
- `customers:read`
- `customers:write`
- `orders:read`
- `orders:create`
- `orders:update_limited`
- `print:manage`
- `trade_show:session`

### Explicitly not in first mobile scope set
- `settings:edit`
- `payments:sync`
- `shipment_boxes:edit`
- unrestricted admin mutation

---

## 5. Route-family plan

Create:
- `app/routes/api_mobile.py`
- `app/routes/api_img.py`

### First mobile endpoints
- `POST /v1/mobile/customers`
- `POST /v1/mobile/orders`
- `GET /v1/mobile/orders/<id>`
- `GET /v1/mobile/customers/<id>`
- `POST /v1/mobile/print-jobs`

### First IMG endpoints
- `GET /v1/img/products`
- `GET /v1/img/products/<style_code>`
- `GET /v1/img/products/<style_code>/assets`
- `GET /v1/img/linesheets/<id>`

These should be thin route shells only:
- auth
- validation
- call command/query layer
- response formatting

---

## 6. Command-layer rule

### GSA-owned writes must stay centralized
Examples:
- mobile customer create -> `create_customer_in_gsa(...)`
- mobile sales order create -> `submit_order_to_gsa(...)`

### Do not allow this anti-pattern
- page-era AJ App route copied into public API family
- direct scattered mutation logic in `api_mobile.py`
- service client bypassing gateway normalization

---

## 7. Audit and control requirements

Every service call must record:
- `client_id`
- route
- scope used
- IP address
- target object id if any
- success/failure
- timestamp
- request/trace id

First-cut controls:
- key hashing only, never plain secret storage
- two-key rotation support per client
- immediate revoke path
- per-client rate-limit policy
- optional IP allowlist

---

## 8. Build order

### Phase 1 — auth foundation + IMG API first
1. Add service principal tables
2. Add service-token issuance path
3. Add service auth/scoping helpers
4. Keep all existing user/buyer auth working unchanged
5. Stand up the first IMG read surface under `/v1/img/...`
6. Prioritize stable product/image payloads before browser-panel image wiring

### Phase 2 — first IMG read surface
1. `GET /v1/img/products`
2. `GET /v1/img/products/<id>`
3. `GET /v1/img/assets/<id>`
4. `GET /v1/img/linesheets/<id>` if needed
5. Freeze the first-cut IMG contract only after payload review

### Phase 3 — first mobile command surface
1. `POST /v1/mobile/customers`
2. `POST /v1/mobile/orders`
3. `POST /v1/mobile/print-jobs` scaffold

### Phase 4 — enterprise hardening
1. rotation UI or operator tooling
2. client management surface
3. rate-limit policy controls
4. IP allowlist enforcement
5. tenant/org partitioning if needed

---

## 9. Explicit non-goals for this first cut
- not exposing every AJ App route publicly
- not finalizing all payload schemas yet
- not creating vanity subdomains yet
- not locking long-term image payload structure before product-panel behavior is settled

---

## 10. Recommended next execution artifact
Next doc should be a concrete implementation spec with:
- migrations
- exact model definitions
- auth decorators/helpers
- endpoint request/response contracts
- scope-to-command map
- test plan
