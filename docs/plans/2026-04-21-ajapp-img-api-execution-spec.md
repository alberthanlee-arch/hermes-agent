# AJ App IMG API — Execution Spec

> For Hermes: this is the first concrete machine-API family to implement under the new AJ App API boundary.

**Goal:** Stand up the first scoped machine-readable IMG API under `https://api.dnacouture.net/v1/img/...` so product/image consumers stop depending on browser/page-era routes and can safely power future product panels.

**Architecture:** Build the service-principal auth foundation once, then expose a read-only IMG API family as thin route shells over existing AJ App product/catalog reads. Freeze the first contract around stable product, color, and image payloads already proven in the live ERP DB and sync lanes.

**Proven live context:**
- `api.dnacouture.net` already exists and points to `93.188.167.115`
- AJ App live repo is `/srv/dna-erp`
- Existing product/image truth already lives in the local ERP DB via:
  - `Style`
  - `StyleColor`
  - `ProductImage`
  - `InventorySnapshot`
- Existing route payloads already expose image-oriented fields in `app/routes/ajapp_proxy.py`
- Existing catalog/staff reads already exist in `app/routes/product_sync.py`

---

## 1. Proven current payload truth

### Current public-ish AJ App product list shape
From `app/routes/ajapp_proxy.py` product list/detail code, stable fields already in use:
- `id`
- `item_code`
- `item_name`
- `description`
- `fabric_number`
- `fabric_type_id`
- `fabric_type_code`
- `fabric_type_name`
- `category`
- `basic_price`
- `pack_group`
- `sum_of_pack`
- `primary_image`
- `color_image`
- `color_names`
- `color_count`
- `qty_available`
- `qty_on_hand`
- `in_stock`
- `updated_at`

### Current product detail shape
Stable detail fields already present:
- top-level product:
  - `id`
  - `item_code`
  - `item_name`
  - `fabric_number`
  - `description`
  - `category`
  - `basic_price`
  - `image_path`
  - `fabric_content`
  - `country_of_origin`
  - `qty_available`
  - `qty_on_hand`
  - `in_stock`
  - `color_count`
  - `last_synced`
- nested `colors[]`:
  - `color_code`
  - `color_name`
  - `image_path`
  - `is_active`
  - `qty_available`
  - `qty_on_hand`
  - `sizes[]`
- nested `images[]`:
  - `image_url`
  - `image_type`
  - `color_code`
- nested `tier_prices[]`

### Current model truth
Proven from `app/models/product.py`:
- `Style.image_path` = primary style image path
- `StyleColor.image_path` = color-level image path
- `ProductImage.image_url`
- `ProductImage.image_type` supports `primary` / `alternate` / `swatch`
- `ProductImage.color_code` can bind image assets to a color

### Important normalization truth
Current live code still mixes:
- relative image paths
- absolute image URLs
- style-level primary image
- first color image
- `images[]` rows

The IMG API must normalize this instead of leaking inconsistent source shapes.

---

## 2. First-cut IMG API scope and non-goals

### In scope
Read-only machine endpoints for:
- product browse/list
- single product detail
- normalized image asset list per product
- optional linesheet/media lookup if already stable

### Out of scope for first cut
- image upload/write
- product write/update
- mobile command surfaces
- arbitrary internal AJ App fields that are not needed for image/panel consumers
- browser-page compatibility hacks in the public IMG contract

---

## 3. Auth model for IMG API

### Required auth dependency
IMG API implementation depends on the service-principal foundation from the API boundary plan:
- `ApiClient`
- `ApiKey`
- `ApiScopeGrant`
- `POST /api/auth/service/token`

### Service principal type
- `client_type = img`

### Allowed scopes in first cut
- `products:read`
- `images:read`
- `catalog:read`
- optional `linesheets:read`

### Explicitly disallowed in IMG first cut
- any write scope
- customer/order/payment settings
- internal operator/admin mutation

### Token issuance contract
- input: `client_id`, `client_secret`
- output: `access_token`, `token_type=bearer`, `expires_in`, `scopes`
- recommended default TTL: `3600` seconds
- revoked or disabled clients must fail token issuance and route access

### Token type
Service JWT only:
- `type=service`
- `client_id`
- `client_name`
- `scopes`
- `exp`
- `jti`

### Route authorization rules
- `GET /v1/img/products` requires `products:read`
- `GET /v1/img/products/<style_code>` requires `products:read`
- `GET /v1/img/products/<style_code>/assets` requires `images:read`
- if detail response includes normalized `assets`, detail route should require both `products:read` and `images:read`

---

## 4. Canonical IMG API endpoints

## 4.1 `GET /v1/img/products`
Purpose:
- machine-readable browse payload for product panels and image-first consumers

### Query params
- `page` — integer >= 1
- `per_page` — integer 1–100
- `q` — search across `style_code`, product name, and description
- `category`
- `active_only` — boolean `true|false`
- optional `updated_since` — ISO-8601 UTC timestamp

### Stable ordering
- default list sort: `updated_at DESC, style_code ASC`
- required for deterministic pagination and incremental polling

### Response shape
```json
{
  "ok": true,
  "page": 1,
  "per_page": 50,
  "total": 123,
  "items": [
    {
      "id": "uuid",
      "style_code": "ABC123",
      "name": "Style name",
      "description": "...",
      "category": "Dresses",
      "fabric_number": "ABC123",
      "fabric_type": {
        "id": "uuid-or-null",
        "code": "WOVEN",
        "name": "Woven"
      },
      "pricing": {
        "basic_price": 29.5
      },
      "inventory": {
        "qty_available": 100,
        "qty_on_hand": 120,
        "in_stock": true
      },
      "images": {
        "primary": "https://...",
        "color_preview": "https://...",
        "has_assets": true,
        "asset_count": 4
      },
      "colors": {
        "count": 3,
        "names": ["BLACK", "IVORY", "RED"]
      },
      "updated_at": "2026-04-21T20:40:00Z"
    }
  ]
}
```

### Error contract
- `401` invalid or expired token
- `403` missing required scope
- `422` invalid query params
- `429` rate limited

### Normalization rules
- `style_code` maps from `item_code`
- `primary` must always be absolute URL or `null`
- `color_preview` should prefer first color image when present, else fallback to `primary`
- `asset_count` should count normalized assets, not raw DB rows only
- `updated_at` means latest product/catalog row update used for incremental browse sync

---

## 4.2 `GET /v1/img/products/<style_code>`
Purpose:
- full detail payload for one product for panel/detail consumers

### Canonical identifier rule
- public IMG routes use `style_code` only
- internal UUID lookup may exist inside server-side helpers, but it is not part of the public contract
- do not expose mixed identifier behavior in the external API

### Response shape
```json
{
  "ok": true,
  "product": {
    "id": "uuid",
    "style_code": "ABC123",
    "name": "Style name",
    "description": "...",
    "category": "Dresses",
    "fabric_number": "ABC123",
    "fabric_type": {
      "id": "uuid-or-null",
      "code": "WOVEN",
      "name": "Woven"
    },
    "fabric_content": "100% Cotton",
    "country_of_origin": "USA",
    "pricing": {
      "basic_price": 29.5,
      "tier_prices": [
        {"tier_level": 1, "price": 29.5}
      ]
    },
    "inventory": {
      "qty_available": 100,
      "qty_on_hand": 120,
      "in_stock": true
    },
    "colors": [
      {
        "color_code": "BLK",
        "color_name": "BLACK",
        "image": "https://...",
        "swatch": "https://...",
        "inventory": {
          "qty_available": 30,
          "qty_on_hand": 40
        },
        "sizes": [
          {
            "size_code": "S",
            "size_name": "Small",
            "sku": "ABC123-BLK-S",
            "barcode": "...",
            "qty_available": 10,
            "qty_on_hand": 15
          }
        ]
      }
    ],
    "assets": [
      {
        "url": "https://...",
        "type": "primary",
        "color_code": null,
        "sort_order": 0
      },
      {
        "url": "https://...",
        "type": "swatch",
        "color_code": "BLK",
        "sort_order": 1
      }
    ],
    "last_synced": "2026-04-21T20:40:00Z"
  }
}
```

### Error contract
- `401` invalid or expired token
- `403` missing required scope
- `404` unknown `style_code`
- `429` rate limited

### Timestamp semantics
- `last_synced` = latest internal ERP sync timestamp for this style record
- if clients do not need both `updated_at` and `last_synced`, collapse to one outward field before final contract freeze

---

## 4.3 `GET /v1/img/products/<style_code>/assets`
Purpose:
- pure asset feed for image consumers that do not need full product detail

### Response shape
```json
{
  "ok": true,
  "style_code": "ABC123",
  "assets": [
    {
      "url": "https://...",
      "type": "primary",
      "color_code": null,
      "color_name": null,
      "sort_order": 0
    }
  ]
}
```

### Rules
- all URLs absolute
- dedupe duplicate URLs
- preserve stable ordering
- do not emit dead relative paths

---

## 4.4 Optional later: `GET /v1/img/linesheets/<id>`
Only add if linesheet/media truth is already stable enough.
Do not block IMG v1 on this.

---

## 5. Implementation mapping

### New route file
Create:
- `app/routes/api_img.py`

### Supporting auth/helpers
Create or extend:
- `app/auth/service_auth.py`
- or extend `app/auth/jwt_auth.py` carefully if keeping one auth module

### Supporting serializers
Recommended helper file:
- `app/services/img_api.py`

Responsibilities:
- normalize product browse payload
- normalize product detail payload
- normalize image asset URLs
- choose canonical primary/color preview images
- dedupe assets

### Existing data sources to reuse
- `Style`
- `StyleColor`
- `ProductImage`
- `InventorySnapshot`
- query logic that can be extracted from existing product list/detail code in `app/routes/ajapp_proxy.py`
- query logic that can be extracted from existing catalog route patterns in `app/routes/product_sync.py`

### Anti-coupling rule
- do not import or call Flask route handlers from `ajapp_proxy.py` or `product_sync.py`
- reuse only model/query logic, or extract shared query helpers into a service/query layer
- IMG serializers must own the public contract and must not mirror page-era field names by default

### Important implementation rule
Do not expose `ajapp_proxy.py` payloads raw as the IMG public contract.
Use serializers/adapters so the public IMG contract is stable even if AJ App page payloads change later.

---

## 6. URL normalization rules

This is critical.

### Current live reality
Some image fields are relative paths like:
- `/Images/...`

Others may already be absolute.

### IMG API rule
Every outward-facing image field must be normalized to absolute URL.

### Preferred host rule
If path is relative, prefix with the canonical public asset host already used in live code:
- `https://www.dnacouturela.com`

### Fields to normalize
- `Style.image_path`
- `StyleColor.image_path`
- `ProductImage.image_url` when relative

### Canonical asset selection order
For normalized asset generation:
1. `ProductImage(type=primary, color_code is null)`
2. `Style.image_path`
3. first valid non-swatch color image as fallback primary

For `color_preview`:
1. first valid `StyleColor.image_path`
2. first valid color-bound `ProductImage` of non-swatch type
3. fallback to primary

For `colors[].swatch`:
- prefer `ProductImage(type=swatch, color_code=<color>)`
- else `null`

### URL validity rules
- normalize relative paths against a configured public asset host, not a hardcoded string inside route handlers
- trim whitespace
- reject blank strings
- preserve absolute URLs as-is unless invalid

### Dedupe rule
- dedupe by normalized absolute URL + `type` + `color_code`
- preserve first-seen order after precedence sorting

### No synchronous dead-link validation
- do not make outbound HEAD/GET checks during request handling
- “dead relative path” here means blank, invalid, or un-normalizable source values — not runtime remote existence probing

---

## 7. Testing plan

### Unit tests
Create:
- `tests/routes/test_api_img.py`
- `tests/services/test_img_api.py`
- auth coverage in the service-auth test file for token issuance/revocation/expiry

Test:
1. token issuance succeeds for active IMG client and fails for revoked/disabled client
2. product list returns normalized primary image
3. detail returns color/image/assets structure
4. relative image paths become absolute URLs
5. duplicate assets are deduped
6. missing image fields return `null`, not broken strings
7. `products:read` vs `images:read` scope matrix is enforced correctly
8. unknown `style_code` returns `404`
9. list ordering and pagination are deterministic
10. `updated_since` filter behavior is correct
11. public contract does not leak raw page-era field names by accident

### Live proof after implementation
Prove on real host:
- `https://api.dnacouture.net/v1/img/products`
- `https://api.dnacouture.net/v1/img/products/<style_code>`
- `https://api.dnacouture.net/v1/img/products/<style_code>/assets`

Need proof for:
- auth works
- URLs are absolute
- no `/admin/` or Bearer leaks in served API behavior
- payload shape matches spec

---

## 8. Board implementation split

Recommended board structure:
1. auth foundation issue
2. IMG API serializer/normalization issue
3. IMG API route surface issue
4. live proof / contract freeze issue

If only one initial issue is created, it should explicitly require later split before implementation broadens.

---

## 9. Non-negotiable acceptance

The IMG API v1 is only done when:
1. service-principal auth is working
2. `/v1/img/...` routes exist on `api.dnacouture.net`
3. payload contract is normalized and documented
4. image URLs are absolute and stable
5. product/color/image relationships are explicit
6. live proof is shown from the actual host
7. contract is not just a copy of page-era AJ App route payloads

---

## 10. Immediate next execution step
Build this in this order:
1. service-principal foundation
2. token issuance endpoint and first IMG client provisioning
3. serializer/helper layer for normalized IMG payloads
4. `/v1/img/products`
5. `/v1/img/products/<style_code>`
6. `/v1/img/products/<style_code>/assets`
7. live proof + contract freeze
