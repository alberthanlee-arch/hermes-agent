# dnaclothing-site starter

Initial local starter for the new `dnaclothing.com` second-site lane.

## What is included
- `index.html` — modern homepage starter inspired by the attached reference landing page
- `styles.css` — updated premium/editorial retail styling
- `app.js` — first AJ App API wiring for summary + product feed
- `reference/` — extracted user-provided source assets

## Initial AJ App truth surfaces used
- `https://ajapp.dnacouture.net/api/ajapp/products/summary`
- `https://ajapp.dnacouture.net/api/ajapp/products?per_page=8`
- `https://ajapp.dnacouture.net/api/ajapp/products/1315XT21021` (detail example for next phase)

## Verified public API truth
- `products/summary` returns category counts and totals
- `products?per_page=3` returns real product rows with category, item code, and price fields
- product detail route returns colors, sizing, origin, and fabric detail

## Likely next steps
1. Decide public homepage sections for dnaclothing.com
2. Verify Hostinger deployment path and CORS policy for fetching AJ App APIs from dnaclothing.com
3. Add product detail and category pages
4. Add brand assets / logo / final copy
5. Determine which buyer/account actions should stay on AJ App auth surfaces
