const API_BASE = "https://ajapp.dnacouture.net/api/ajapp";

const endpoints = {
  summary: `${API_BASE}/products/summary`,
  products: `${API_BASE}/products?per_page=8`,
  detailExample: `${API_BASE}/products/1315XT21021`,
};

const fallbacks = {
  summary: "./data/products-summary.json",
  products: "./data/products.json",
};

async function getJson(url) {
  const response = await fetch(url, { headers: { Accept: "application/json" } });
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return response.json();
}

async function getWithFallback(primaryUrl, fallbackUrl) {
  try {
    const data = await getJson(primaryUrl);
    return { data, source: "live", url: primaryUrl };
  } catch (error) {
    console.warn(`Primary fetch failed for ${primaryUrl}; using fallback ${fallbackUrl}`, error);
    const data = await getJson(fallbackUrl);
    return { data, source: "fallback", url: fallbackUrl, primaryUrl };
  }
}

function formatMoney(value) {
  const amount = Number(value || 0);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
  }).format(amount);
}

function formatCategory(name) {
  return (name || "Catalog").replace(/_/g, " ");
}

function setTruthBandMeta(summaryResult, productResult) {
  const laneText = summaryResult.source === "live" && productResult.source === "live"
    ? "Live AJ App product summary + product feed"
    : "AJ App snapshot fallback for design/dev preview";

  const laneParagraph = summaryResult.source === "live" && productResult.source === "live"
    ? "Homepage surfaces are currently reading straight from AJ App endpoints."
    : "Local preview hit CORS from a separate origin, so this pass falls back to captured AJ App snapshots while design work continues.";

  const laneStrong = document.querySelector(".truth-card--wide strong");
  const laneBody = document.querySelector(".truth-card--wide p");
  if (laneStrong) laneStrong.textContent = laneText;
  if (laneBody) laneBody.textContent = laneParagraph;
}

function renderSummary(summary) {
  document.querySelector("#active-count").textContent = summary.active ?? "—";
  document.querySelector("#total-count").textContent = summary.total ?? "—";
  document.querySelector("#stock-count").textContent = summary.with_stock ?? "—";
}

function renderCategories(summary) {
  const grid = document.querySelector("#category-grid");
  const template = document.querySelector("#category-template");
  grid.innerHTML = "";

  const entries = Object.entries(summary.categories || {})
    .sort((a, b) => b[1] - a[1])
    .slice(0, 8);

  if (!entries.length) {
    grid.innerHTML = `<article class="category-card"><h3>No categories yet</h3></article>`;
    return;
  }

  for (const [name, count] of entries) {
    const node = template.content.firstElementChild.cloneNode(true);
    node.querySelector(".category-card__count").textContent = `${count} styles`;
    node.querySelector("h3").textContent = formatCategory(name);
    grid.appendChild(node);
  }
}

function renderProducts(payload) {
  const grid = document.querySelector("#product-grid");
  const template = document.querySelector("#product-template");
  const items = payload.items || [];
  grid.innerHTML = "";

  if (!items.length) {
    grid.innerHTML = `
      <article class="product-card">
        <div class="product-card__body">
          <p class="product-card__category">No products</p>
          <h3>The feed returned no rows.</h3>
          <p class="product-card__code">Check API contract or upstream filters on the next pass.</p>
        </div>
      </article>`;
    return;
  }

  for (const item of items) {
    const node = template.content.firstElementChild.cloneNode(true);
    node.querySelector(".product-card__category").textContent = formatCategory(item.category);
    node.querySelector("h3").textContent = item.item_name || item.description || item.item_code || "Untitled product";
    node.querySelector(".product-card__code").textContent = item.item_code || "No item code";
    node.querySelector(".product-card__price").textContent = formatMoney(item.basic_price);
    node.querySelector(".product-card__stock").textContent = item.in_stock ? "In stock" : "Out of stock";

    const fallback = node.querySelector(".product-card__image-fallback");
    fallback.textContent = (item.item_code || "DNA").slice(0, 6);

    grid.appendChild(node);
  }
}

function showError(sectionSelector, message) {
  const section = document.querySelector(sectionSelector);
  if (!section) return;
  section.innerHTML = `
    <article class="category-card">
      <span class="category-card__count">Fetch error</span>
      <h3>${message}</h3>
    </article>`;
}

async function init() {
  try {
    const [summaryResult, productResult] = await Promise.all([
      getWithFallback(endpoints.summary, fallbacks.summary),
      getWithFallback(endpoints.products, fallbacks.products),
    ]);

    renderSummary(summaryResult.data);
    renderCategories(summaryResult.data);
    renderProducts(productResult.data);
    setTruthBandMeta(summaryResult, productResult);
  } catch (error) {
    console.error("initialization failed", error);
    showError("#category-grid", "Could not initialize category truth.");
    const grid = document.querySelector("#product-grid");
    if (grid) {
      grid.innerHTML = `
        <article class="product-card">
          <div class="product-card__body">
            <p class="product-card__category">Initialization failed</p>
            <h3>Need a clean API or fallback read path for the next pass.</h3>
          </div>
        </article>`;
    }
  }
}

init();
