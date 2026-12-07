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

    // Products
    const allCategoryProducts = window.generateProducts ? window.generateProducts(category) : [];
    let selectedBrand = "All";

    const productCountEl = document.getElementById("categoryProductCount");
    const priceRangeEl = document.getElementById("categoryPriceRange");
    const brandStrip = document.getElementById("categoryBrandStrip");
    const grid = document.getElementById("categoryPageGrid");
    const emptyState = document.getElementById("categoryEmptyState");
    const searchInput = document.getElementById("categoryPageSearch");
    const searchBtn = document.getElementById("categoryPageSearchButton");
    const sortSelect = document.getElementById("categoryPageSort");

    if (config && priceRangeEl) {
        priceRangeEl.textContent = `₹${config.minPrice.toLocaleString()} - ₹${config.maxPrice.toLocaleString()}`;
    }

    // Brands
    if (config && brandStrip) {
        let brandHtml = `<button class="category-brand-pill active" data-brand="All">All Brands</button>`;
        config.brands.forEach(b => {
            brandHtml += `<button class="category-brand-pill" data-brand="${b}">${b}</button>`;
        });
        brandStrip.innerHTML = brandHtml;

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
            const orig = Math.round(p.price / (1 - p.discount / 100));
            let starStr = "";
            for (let s = 1; s <= 5; s++) {
                if (s <= p.rating) starStr += "⭐";
                else if (s - 0.5 <= p.rating) starStr += "⭐";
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
                        <button class="cart-btn" ${!p.inStock ? 'disabled' : ''}>Add Cart</button>
                        <a href="${detailUrl}" class="buy-btn" style="text-decoration:none; display:inline-flex; text-align:center;">Buy</a>
                    </div>
                </div>
            `;
        });
        grid.innerHTML = html;

        if (window.syncHeartButtonsOnLoad) {
            window.syncHeartButtonsOnLoad();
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
            list.sort((a, b) => b.rating - a.rating);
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

    // Initial render
    applyFilters();
});
