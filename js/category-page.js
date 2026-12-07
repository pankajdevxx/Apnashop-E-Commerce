document.addEventListener("DOMContentLoaded", () => {
    // Determine relative prefix based on folder depth
    const path = (window.location.pathname || "").replace(/\\/g, "/").toLowerCase();
    const isSubfolder = path.includes("/product categories/") || path.includes("/product%20categories/");
    const pathPrefix = isSubfolder ? "../" : "";

    // Resolve category name (support dataset, URL params, or aliases)
    const urlParams = new URLSearchParams(window.location.search);
    const rawCategory = urlParams.get("category") || document.body.dataset.category || "Mobiles";
    const category = (typeof window.resolveCategory === "function")
        ? (window.resolveCategory(rawCategory) || rawCategory)
        : rawCategory;

    const config = window.categoryConfig ? window.categoryConfig[category] : null;
    const API_BASE_URL = typeof window.getApiBaseUrl === "function" ? window.getApiBaseUrl() : "";

    // Set Hero Info
    const heroTitle = document.getElementById("categoryHeroTitle");
    const heroTagline = document.getElementById("categoryHeroTagline");
    const heroIcon = document.getElementById("categoryHeroIcon");
    const shopAllLink = document.getElementById("categoryShopAllLink");
    const allCategoriesLink = document.querySelector(".category-secondary-link");

    if (heroTitle) heroTitle.textContent = document.body.dataset.displayName || category;
    if (config) {
        if (heroTagline) heroTagline.textContent = config.tagline;
        if (heroIcon) heroIcon.innerHTML = config.icon || "";
    }
    if (shopAllLink) {
        shopAllLink.href = `${pathPrefix}products.html?category=${encodeURIComponent(category)}`;
    }
    if (allCategoriesLink) {
        allCategoriesLink.href = `${pathPrefix}categories.html`;
    }

    let allCategoryProducts = window.generateProducts ? window.generateProducts(category) : [];
    let selectedBrand = "All";

    const productCountEl = document.getElementById("categoryProductCount");
    const priceRangeEl = document.getElementById("categoryPriceRange");
    const brandStrip = document.getElementById("categoryBrandStrip");
    const grid = document.getElementById("categoryPageGrid");
    const emptyState = document.getElementById("categoryEmptyState");
    const searchInput = document.getElementById("categoryPageSearch");
    const searchBtn = document.getElementById("categoryPageSearchButton");
    const sortSelect = document.getElementById("categoryPageSort");

    function renderBrandPills(brandsList) {
        if (!brandStrip) return;
        let brandHtml = `<button class="category-brand-pill ${selectedBrand === "All" ? "active" : ""}" data-brand="All">All Brands</button>`;
        brandsList.forEach(b => {
            brandHtml += `<button class="category-brand-pill ${selectedBrand === b ? "active" : ""}" data-brand="${b}">${b}</button>`;
        });
        brandStrip.innerHTML = brandHtml;
    }

    if (config && priceRangeEl) {
        priceRangeEl.textContent = `₹${config.minPrice.toLocaleString()} - ₹${config.maxPrice.toLocaleString()}`;
    }

    if (config && brandStrip) {
        renderBrandPills(config.brands);
        brandStrip.addEventListener("click", (e) => {
            const pill = e.target.closest(".category-brand-pill");
            if (!pill) return;
            brandStrip.querySelectorAll(".category-brand-pill").forEach(p => p.classList.remove("active"));
            pill.classList.add("active");
            selectedBrand = pill.dataset.brand;
            applyFilters();
        });
    }

    function renderGrid(products) {
        if (!grid) return;
        if (productCountEl) {
            productCountEl.textContent = `${products.length} products found`;
        }

        if (products.length === 0) {
            grid.innerHTML = "";
            if (emptyState) emptyState.style.display = "block";
            return;
        }

        if (emptyState) emptyState.style.display = "none";

        let html = "";
        products.forEach(p => {
            const orig = p.originalPrice
                || ((p.discount > 0 && p.discount < 100) ? Math.round(p.price / (1 - p.discount / 100)) : p.price);
            const ratingNum = parseFloat(p.rating) || 4.5;
            let starStr = "";
            for (let s = 1; s <= 5; s++) {
                if (s <= ratingNum || s - 0.5 <= ratingNum) starStr += "⭐";
            }

            const detailUrl = `${pathPrefix}product-detail.html?id=${encodeURIComponent(p.id)}`;

            html += `
                <div class="product-card" data-id="${p.id}">
                    <button class="wishlist-btn">❤ Wishlist</button>
                    <a href="${detailUrl}" class="product-link" style="text-decoration:none; color:inherit;">
                        <img src="${p.image}" alt="${p.name}">
                        <h3>${p.name}</h3>
                    </a>
                    <p class="price">
                        <span class="current-price">₹${p.price.toLocaleString()}</span>
                        <span class="old-price">₹${orig.toLocaleString()}</span>
                        <span class="discount-badge">-${p.discount}%</span>
                    </p>
                    <div class="rating">${starStr} <span style="font-size:12px; color:#64748b;">(${p.rating})</span></div>
                    <div class="shipping-pill">Shipped in 3-4 days</div>
                    <div style="display:flex; align-items:center; gap:10px; margin:0 8px;">
                        <button class="cart-btn" ${!p.inStock ? "disabled" : ""}>Add Cart</button>
                        <a href="${detailUrl}" class="buy-btn" style="text-decoration:none; display:inline-flex; text-align:center;">Buy</a>
                    </div>
                </div>
            `;
        });
        grid.innerHTML = html;

        if (window.syncHeartButtonsOnLoad) {
            window.syncHeartButtonsOnLoad();
        }
        if (typeof window.observeScrollReveals === "function") {
            window.observeScrollReveals(grid);
        }
    }

    function applyFilters() {
        const query = searchInput ? searchInput.value.toLowerCase().trim() : "";
        let list = allCategoryProducts.filter(p => {
            const matchBrand = (selectedBrand === "All") || (p.brand === selectedBrand);
            const matchQuery = !query || p.name.toLowerCase().includes(query) || p.brand.toLowerCase().includes(query);
            return matchBrand && matchQuery;
        });

        const sort = sortSelect ? sortSelect.value : "featured";
        if (sort === "priceLow") {
            list.sort((a, b) => a.price - b.price);
        } else if (sort === "priceHigh") {
            list.sort((a, b) => b.price - a.price);
        } else if (sort === "rating") {
            list.sort((a, b) => parseFloat(b.rating) - parseFloat(a.rating));
        } else if (sort === "discount") {
            list.sort((a, b) => b.discount - a.discount);
        }

        renderGrid(list);
    }

    if (searchInput) {
        searchInput.addEventListener("input", applyFilters);
    }
    if (searchBtn) {
        searchBtn.addEventListener("click", applyFilters);
    }
    if (sortSelect) {
        sortSelect.addEventListener("change", applyFilters);
    }

    // Initial render immediately so there is zero blank flash, then hydrate from backend API
    applyFilters();

    fetch(`${API_BASE_URL}/api/products/?category=${encodeURIComponent(category)}`)
        .then(async res => {
            if (!res.ok) throw new Error(`HTTP ${res.status}`);
            return res.json();
        })
        .then(data => {
            if (data.success && Array.isArray(data.products) && data.products.length > 0) {
                allCategoryProducts = data.products;
                const liveBrands = [...new Set(allCategoryProducts.map(p => p.brand).filter(Boolean))];
                if (liveBrands.length > 0) {
                    renderBrandPills(liveBrands);
                }
                if (priceRangeEl) {
                    const minP = Math.min(...allCategoryProducts.map(p => p.price));
                    const maxP = Math.max(...allCategoryProducts.map(p => p.price));
                    priceRangeEl.textContent = `₹${minP.toLocaleString()} - ₹${maxP.toLocaleString()}`;
                }
                applyFilters();
            }
        })
        .catch(err => {
            console.warn("Using local category catalog fallback:", err);
        });
});
