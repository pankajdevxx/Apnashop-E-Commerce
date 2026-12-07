// Helper to extract product info from DOM card elements (used for catalog click listeners)
function extractProductInfo(card) {
    if (!card) return null;
    
    let id = card.dataset.id;
    if (!id) {
        const infoPanel = card.querySelector("#productInfoSection") || card.querySelector("[data-id]");
        if (infoPanel && infoPanel.dataset.id) {
            id = infoPanel.dataset.id;
        }
    }
    
    const imgEl = card.querySelector("#detailMainImg") || card.querySelector("img");
    const image = imgEl ? imgEl.src : "";
    
    const nameEl = card.querySelector("#detailTitle") || card.querySelector(".product-title") || card.querySelector("h3") || card.querySelector("h4") || card.querySelector("h2");
    const name = nameEl ? nameEl.textContent.trim() : "Product";
    
    if (!id) {
        id = name.toLowerCase().replace(/[^a-z0-9]+/g, "-");
    }
    
    let price = 0;
    const currentPriceEl = card.querySelector("#detailPrice") || card.querySelector(".current-price");
    if (currentPriceEl) {
        const priceText = currentPriceEl.textContent.replace(/[^0-9]/g, "");
        price = parseInt(priceText) || 0;
    } else {
        const priceEl = card.querySelector(".price") || card.querySelector(".price-small") || card.querySelector(".product-detail-price");
        if (priceEl) {
            const clone = priceEl.cloneNode(true);
            const oldPrice = clone.querySelector(".old-price");
            if (oldPrice) oldPrice.remove();
            const badge = clone.querySelector(".discount-badge");
            if (badge) badge.remove();
            const priceText = clone.textContent.replace(/[^0-9]/g, "");
            price = parseInt(priceText) || 0;
        }
    }
    
    return { id, name, price, image };
}

// Update Cart Badge
function updateCartBadge() {
    const cartCountEl = document.getElementById("cart-count");
    const cartItems = JSON.parse(localStorage.getItem("cartItems") || "[]");
    const totalCount = cartItems.reduce((sum, item) => sum + item.quantity, 0);
    localStorage.setItem("cartCount", totalCount);

    const badgeEls = new Set();
    if (cartCountEl) badgeEls.add(cartCountEl);
    document.querySelectorAll("[data-cart-badge]").forEach(el => badgeEls.add(el));

    badgeEls.forEach(el => {
        el.innerText = totalCount;
        el.classList.toggle("has-items", totalCount > 0);
        el.style.transform = "scale(1.2)";
        setTimeout(() => { el.style.transform = "scale(1)"; }, 200);
    });

    document.querySelectorAll("[data-cart-summary]").forEach(el => {
        el.textContent = totalCount === 0
            ? "Your cart is currently empty"
            : `${totalCount} ${totalCount === 1 ? "item" : "items"} ready for checkout`;
    });
}

// Helper to check user login status
function isUserLoggedIn() {
    try {
        const user = localStorage.getItem("loggedInUser");
        return Boolean(user && user !== "null" && user !== "undefined");
    } catch (e) {
        return false;
    }
}

// Get user-specific or default wishlist storage key
function getWishlistStorageKey() {
    try {
        const user = JSON.parse(localStorage.getItem("loggedInUser") || "null");
        if (user && (user.id || user.email || user.username)) {
            return `wishlistItems_${user.id || user.email || user.username}`;
        }
    } catch (e) {}
    return "wishlistItems";
}

// Get Wishlist items for currently active user
function getWishlistItems() {
    if (!isUserLoggedIn()) return [];
    const key = getWishlistStorageKey();
    let items = JSON.parse(localStorage.getItem(key) || "null");
    if (!items) {
        items = JSON.parse(localStorage.getItem("wishlistItems") || "[]");
        localStorage.setItem(key, JSON.stringify(items));
    }
    return items;
}

// Save Wishlist items
function saveWishlistItems(items) {
    const key = getWishlistStorageKey();
    localStorage.setItem(key, JSON.stringify(items));
    localStorage.setItem("wishlistItems", JSON.stringify(items));
}

// Modern Wishlist Toast Notification
function showWishlistToast(message, type = "success") {
    const existing = document.querySelector(".wishlist-toast");
    if (existing) existing.remove();

    const icons = {
        success: "❤️",
        warning: "🔒",
        info: "ℹ️"
    };

    const toast = document.createElement("div");
    toast.className = `wishlist-toast toast-${type}`;
    toast.innerHTML = `
        <span class="wishlist-toast-icon">${icons[type] || "❤️"}</span>
        <span>${message}</span>
    `;
    document.body.appendChild(toast);

    requestAnimationFrame(() => {
        toast.classList.add("show");
    });

    setTimeout(() => {
        toast.classList.remove("show");
        setTimeout(() => toast.remove(), 400);
    }, 2800);
}

// Smooth Fly-to-Navbar and Bounce Animation on Add to Wishlist
function playWishlistAnimation(sourceBtn, card) {
    if (!sourceBtn) return;

    // 1. Pop animation on source button
    sourceBtn.classList.remove("wishlist-pop");
    void sourceBtn.offsetWidth;
    sourceBtn.classList.add("wishlist-pop");
    setTimeout(() => sourceBtn.classList.remove("wishlist-pop"), 500);

    // 2. Mini sparkles burst around button
    const btnRect = sourceBtn.getBoundingClientRect();
    const sparkles = ["❤️", "💖", "✨", "💕"];
    for (let i = 0; i < 5; i++) {
        const p = document.createElement("div");
        p.className = "wishlist-particle";
        p.innerText = sparkles[Math.floor(Math.random() * sparkles.length)];
        const dx = (Math.random() - 0.5) * 80;
        const dy = -(Math.random() * 50 + 20);
        p.style.cssText = `
            left: ${btnRect.left + btnRect.width / 2}px;
            top: ${btnRect.top + btnRect.height / 2}px;
            font-size: ${14 + Math.random() * 8}px;
            transition: transform 0.65s cubic-bezier(0.1, 0.9, 0.2, 1), opacity 0.65s ease;
            transform: translate(-50%, -50%);
            opacity: 1;
        `;
        document.body.appendChild(p);
        requestAnimationFrame(() => {
            p.style.transform = `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) scale(1.3)`;
            p.style.opacity = "0";
        });
        setTimeout(() => p.remove(), 700);
    }

    // 3. Find target in navbar: #navWishlistBtn or .navbar .wishlist-link
    const targetEl = document.getElementById("navWishlistBtn") || document.querySelector(".navbar .wishlist-link:not(.dropdown-item)");
    if (!targetEl) return;

    const targetRect = targetEl.getBoundingClientRect();
    if (targetRect.width === 0 && targetRect.height === 0) return;

    const imgEl = card ? card.querySelector("img") : null;
    const startRect = (imgEl && imgEl.getBoundingClientRect().height > 0) ? imgEl.getBoundingClientRect() : btnRect;

    const flyer = document.createElement("div");
    flyer.className = "flying-wishlist-heart";
    flyer.innerHTML = "❤️";
    flyer.style.left = `${startRect.left + startRect.width / 2}px`;
    flyer.style.top = `${startRect.top + startRect.height / 2}px`;
    document.body.appendChild(flyer);

    void flyer.offsetWidth;

    flyer.style.left = `${targetRect.left + targetRect.width / 2}px`;
    flyer.style.top = `${targetRect.top + targetRect.height / 2}px`;
    flyer.style.transform = "translate(-50%, -50%) scale(0.65) rotate(15deg)";
    flyer.style.opacity = "0.9";

    setTimeout(() => {
        flyer.remove();

        // 4. Bump animation on navbar icon
        targetEl.classList.remove("wishlist-bump");
        void targetEl.offsetWidth;
        targetEl.classList.add("wishlist-bump");
        setTimeout(() => targetEl.classList.remove("wishlist-bump"), 700);

        // Flash badge scale
        const badge = targetEl.querySelector(".badge");
        if (badge) {
            badge.style.transform = "scale(1.55)";
            setTimeout(() => badge.style.transform = "scale(1)", 250);
        }
    }, 700);
}

// Update Wishlist Badge
function updateWishlistBadge() {
    const wishlistCountEl = document.getElementById("wishlist-count");
    const wishlistCountDropdownEl = document.getElementById("wishlist-count-dropdown");
    const wishlistItems = getWishlistItems();
    const count = isUserLoggedIn() ? wishlistItems.length : 0;
    localStorage.setItem("wishlistCount", count);

    const badgeEls = new Set([wishlistCountEl, wishlistCountDropdownEl]);
    document.querySelectorAll("[data-wishlist-badge]").forEach(el => badgeEls.add(el));

    badgeEls.forEach(el => {
        if (el) {
            el.innerText = count;
            el.classList.toggle("has-items", count > 0);
            el.style.transform = "scale(1.2)";
            setTimeout(() => { el.style.transform = "scale(1)"; }, 200);
        }
    });

    document.querySelectorAll("[data-wishlist-summary]").forEach(el => {
        if (!isUserLoggedIn()) {
            el.textContent = "Sign in to save favorites";
        } else {
            el.textContent = count === 0
                ? "No saved items yet"
                : `${count} saved ${count === 1 ? "item" : "items"}`;
        }
    });
}

// Sync Heart Buttons (visual status on cards)
function syncHeartButtonsOnLoad() {
    const isLogged = isUserLoggedIn();
    const wishlistItems = isLogged ? getWishlistItems() : [];
    const wishlistedIds = wishlistItems.map(item => item.id);
    
    document.querySelectorAll(".product-card, .shop-item, .live-card, .ad-card, .mini-card, .product-detail-container").forEach(card => {
        const product = extractProductInfo(card);
        const btn = card.querySelector(".wishlist-btn");
        if (!btn) return;
        if (product && isLogged && wishlistedIds.includes(product.id)) {
            btn.classList.add("active");
            btn.innerHTML = "❤️ Wishlisted";
            btn.style.background = "#fee2e2";
            btn.style.color = "#ef4444";
        } else {
            btn.classList.remove("active");
            btn.innerHTML = "❤ Wishlist";
            btn.style.background = "";
            btn.style.color = "";
        }
    });
}

function syncHeartButton(productId, active) {
    document.querySelectorAll(".product-card, .shop-item, .live-card, .ad-card, .mini-card, .product-detail-container").forEach(card => {
        const product = extractProductInfo(card);
        if (product && product.id === productId) {
            const btn = card.querySelector(".wishlist-btn");
            if (btn) {
                if (active) {
                    btn.classList.add("active");
                    btn.innerHTML = "❤️ Wishlisted";
                    btn.style.background = "#fee2e2";
                    btn.style.color = "#ef4444";
                } else {
                    btn.classList.remove("active");
                    btn.innerHTML = "❤ Wishlist";
                    btn.style.background = "";
                    btn.style.color = "";
                }
            }
        }
    });
}

// Add Item to Cart
function addToCart(product, quantityToAdd = 1) {
    if (!product) return;
    let cartItems = JSON.parse(localStorage.getItem("cartItems") || "[]");
    const existing = cartItems.find(item => item.id === product.id);
    if (existing) {
        existing.quantity += quantityToAdd;
    } else {
        cartItems.push({
            id: product.id,
            name: product.name,
            price: product.price,
            image: product.image,
            quantity: quantityToAdd
        });
    }
    localStorage.setItem("cartItems", JSON.stringify(cartItems));
    updateCartBadge();
    renderCartDrawer();
}

// Toggle Wishlist Item
function toggleItemInWishlist(product) {
    if (!product || !isUserLoggedIn()) return false;
    let wishlistItems = getWishlistItems();
    const index = wishlistItems.findIndex(item => item.id === product.id);
    let added = false;
    if (index === -1) {
        wishlistItems.push(product);
        added = true;
    } else {
        wishlistItems.splice(index, 1);
    }
    saveWishlistItems(wishlistItems);
    updateWishlistBadge();
    renderWishlistDrawer();
    return added;
}

// Render Cart Drawer
function renderCartDrawer() {
    const cartItems = JSON.parse(localStorage.getItem("cartItems") || "[]");
    const cartDrawerBody = document.getElementById("cartDrawerBody");
    const cartSubtotal = document.getElementById("cartSubtotal");
    
    if (!cartDrawerBody) return;
    
    if (cartItems.length === 0) {
        cartDrawerBody.innerHTML = `
            <div class="drawer-empty-state">
                <i class="fas fa-shopping-basket"></i>
                <p>Your cart is empty</p>
            </div>
        `;
        if (cartSubtotal) cartSubtotal.innerText = "₹0";
        return;
    }
    
    let html = '<div class="drawer-items-list">';
    let subtotal = 0;
    
    cartItems.forEach((item, index) => {
        const itemTotal = item.price * item.quantity;
        subtotal += itemTotal;
        
        html += `
            <div class="drawer-item-row" data-id="${item.id}">
                <img src="${item.image}" alt="${item.name}" class="drawer-item-img">
                <div class="drawer-item-details">
                    <h4>${item.name}</h4>
                    <div class="drawer-item-price">₹${item.price.toLocaleString()}</div>
                </div>
                <div class="drawer-item-actions">
                    <div class="drawer-qty-selector">
                        <button class="drawer-qty-btn qty-minus-btn" data-index="${index}">-</button>
                        <span class="drawer-qty-val">${item.quantity}</span>
                        <button class="drawer-qty-btn qty-plus-btn" data-index="${index}">+</button>
                    </div>
                    <button class="drawer-remove-btn cart-remove-btn" data-index="${index}">
                        <i class="fas fa-trash-alt"></i>
                    </button>
                </div>
            </div>
        `;
    });
    
    html += '</div>';
    cartDrawerBody.innerHTML = html;
    if (cartSubtotal) cartSubtotal.innerText = `₹${subtotal.toLocaleString()}`;
}

// Render Wishlist Drawer
function renderWishlistDrawer() {
    const wishlistItems = getWishlistItems();
    const wishlistDrawerBody = document.getElementById("wishlistDrawerBody");
    
    if (!wishlistDrawerBody) return;
    
    if (wishlistItems.length === 0) {
        wishlistDrawerBody.innerHTML = `
            <div class="drawer-empty-state">
                <i class="fas fa-heart"></i>
                <p>Your wishlist is empty</p>
            </div>
        `;
        return;
    }
    
    let html = '<div class="drawer-items-list">';
    
    wishlistItems.forEach((item, index) => {
        html += `
            <div class="drawer-item-row" data-id="${item.id}">
                <img src="${item.image}" alt="${item.name}" class="drawer-item-img">
                <div class="drawer-item-details">
                    <h4>${item.name}</h4>
                    <div class="drawer-item-price">₹${item.price.toLocaleString()}</div>
                </div>
                <div class="drawer-item-actions">
                    <button class="drawer-add-to-cart-btn wishlist-add-to-cart" data-index="${index}">
                        🛒 Add to Cart
                    </button>
                    <button class="drawer-remove-btn wishlist-remove-btn" data-index="${index}">
                        <i class="fas fa-trash-alt"></i>
                    </button>
                </div>
            </div>
        `;
    });
    
    html += '</div>';
    wishlistDrawerBody.innerHTML = html;
}

// Helper to create click emoji feedback
function createFloatingFeedback(e, text = "+1") {
    const feedback = document.createElement("span");
    feedback.className = "floating-feedback";
    feedback.innerText = text;
    feedback.style.left = `${e.clientX + window.scrollX}px`;
    feedback.style.top = `${e.clientY + window.scrollY - 15}px`;
    document.body.appendChild(feedback);

    setTimeout(() => {
        feedback.remove();
    }, 800);
}

// Expose functions on the window object for global availability
window.extractProductInfo = extractProductInfo;
window.updateCartBadge = updateCartBadge;
window.updateWishlistBadge = updateWishlistBadge;
window.syncHeartButtonsOnLoad = syncHeartButtonsOnLoad;
window.syncHeartButton = syncHeartButton;
window.addToCart = addToCart;
window.toggleItemInWishlist = toggleItemInWishlist;
window.renderCartDrawer = renderCartDrawer;
window.renderWishlistDrawer = renderWishlistDrawer;
window.createFloatingFeedback = createFloatingFeedback;
window.showWishlistToast = showWishlistToast;
window.playWishlistAnimation = playWishlistAnimation;
window.isUserLoggedIn = isUserLoggedIn;
window.getWishlistItems = getWishlistItems;
window.saveWishlistItems = saveWishlistItems;

// Setup Event Listeners
document.addEventListener("DOMContentLoaded", () => {
    updateCartBadge();
    updateWishlistBadge();
    syncHeartButtonsOnLoad();

    // Cross-tab sync
    window.addEventListener("storage", (e) => {
        if (e.key === "cartItems") {
            updateCartBadge();
            renderCartDrawer();
        } else if (e.key === "wishlistItems" || (e.key && e.key.startsWith("wishlistItems_"))) {
            updateWishlistBadge();
            renderWishlistDrawer();
            syncHeartButtonsOnLoad();
        } else if (e.key === "loggedInUser") {
            updateWishlistBadge();
            renderWishlistDrawer();
            syncHeartButtonsOnLoad();
        }
    });

    // Cart Add Clicks
    document.body.addEventListener("click", (e) => {
        const btn = e.target.closest(".cart-btn, .shop-item button, .detail-add-btn");
        if (btn) {
            if (btn.classList.contains("wishlist-btn") || btn.closest(".drawer-close-btn") || btn.closest(".side-drawer") || btn.classList.contains("detail-buy-btn") || btn.tagName === "A") return;
            
            const card = btn.closest(".product-card, .shop-item, .live-card, .ad-card, .mini-card, .product-detail-container");
            if (card) {
                const product = extractProductInfo(card);
                
                // Get detail quantity if available
                let qty = 1;
                const qtyValEl = document.getElementById("detailQtyVal");
                if (qtyValEl) qty = parseInt(qtyValEl.innerText) || 1;

                addToCart(product, qty);
                createFloatingFeedback(e, "+1 🛒");
            }
        }
    });

    // Wishlist Button Clicks
    document.body.addEventListener("click", (e) => {
        const btn = e.target.closest(".wishlist-btn");
        if (btn) {
            // Check if user is logged in
            if (!isUserLoggedIn()) {
                e.preventDefault();
                e.stopPropagation();
                showWishlistToast("Please login first to use Wishlist! ❤️", "warning");
                if (window.openAuthModal) {
                    window.openAuthModal("signin");
                } else {
                    const prefix = (typeof window.getPathPrefix === "function") ? window.getPathPrefix() : "";
                    window.location.href = `${prefix}login.html`;
                }
                return;
            }

            const card = btn.closest(".product-card, .shop-item, .live-card, .ad-card, .mini-card, .product-detail-container");
            if (card) {
                const product = extractProductInfo(card);
                const isAdded = toggleItemInWishlist(product);
                
                if (isAdded) {
                    btn.classList.add("active");
                    btn.innerHTML = "❤️ Wishlisted";
                    btn.style.background = "#fee2e2";
                    btn.style.color = "#ef4444";
                    playWishlistAnimation(btn, card);
                    showWishlistToast("Added to your Wishlist! ❤️", "success");
                } else {
                    btn.classList.remove("active");
                    btn.innerHTML = "❤ Wishlist";
                    btn.style.background = "";
                    btn.style.color = "";
                    createFloatingFeedback(e, "💔");
                    showWishlistToast("Removed from Wishlist 💔", "info");
                }
            }
        }
    });

    // Drawer overlays
    const cartDrawerOverlay = document.getElementById("cartDrawerOverlay");
    const wishlistDrawerOverlay = document.getElementById("wishlistDrawerOverlay");
    
    const cartLinks = document.querySelectorAll(".cart-link");
    const wishlistLinks = document.querySelectorAll(".wishlist-link");
    
    const closeCartDrawerBtn = document.getElementById("closeCartDrawerBtn");
    const closeWishlistDrawerBtn = document.getElementById("closeWishlistDrawerBtn");
    const closeWishlistFooterBtn = document.getElementById("closeWishlistFooterBtn");
    const clearCartBtn = document.getElementById("clearCartBtn");
    const checkoutBtn = document.getElementById("checkoutBtn");

    function openCartDrawer() {
        if (cartDrawerOverlay) {
            cartDrawerOverlay.classList.add("active");
            renderCartDrawer();
            return;
        }
        const prefix = (typeof window.getPathPrefix === "function") ? window.getPathPrefix() : "";
        window.location.href = `${prefix}cart.html`;
    }

    function openWishlistDrawer() {
        if (!isUserLoggedIn()) {
            showWishlistToast("Please login first to view your Wishlist! ❤️", "warning");
            if (window.openAuthModal) {
                window.openAuthModal("signin");
            } else {
                const prefix = (typeof window.getPathPrefix === "function") ? window.getPathPrefix() : "";
                window.location.href = `${prefix}login.html`;
            }
            return;
        }
        if (wishlistDrawerOverlay) {
            wishlistDrawerOverlay.classList.add("active");
            renderWishlistDrawer();
        }
    }

    window.openCartDrawer = openCartDrawer;
    window.openWishlistDrawer = openWishlistDrawer;

    cartLinks.forEach(link => {
        link.addEventListener("click", (e) => {
            e.preventDefault();
            openCartDrawer();
        });
    });
    
    if (closeCartDrawerBtn) {
        closeCartDrawerBtn.addEventListener("click", () => {
            cartDrawerOverlay.classList.remove("active");
        });
    }
    
    if (cartDrawerOverlay) {
        cartDrawerOverlay.addEventListener("click", (e) => {
            if (e.target === cartDrawerOverlay) {
                cartDrawerOverlay.classList.remove("active");
            }
        });
    }
    
    wishlistLinks.forEach(link => {
        link.addEventListener("click", (e) => {
            e.preventDefault();
            openWishlistDrawer();
        });
    });
    
    if (closeWishlistDrawerBtn) {
        closeWishlistDrawerBtn.addEventListener("click", () => {
            wishlistDrawerOverlay.classList.remove("active");
        });
    }
    
    if (closeWishlistFooterBtn) {
        closeWishlistFooterBtn.addEventListener("click", () => {
            wishlistDrawerOverlay.classList.remove("active");
        });
    }
    
    if (wishlistDrawerOverlay) {
        wishlistDrawerOverlay.addEventListener("click", (e) => {
            if (e.target === wishlistDrawerOverlay) {
                wishlistDrawerOverlay.classList.remove("active");
            }
        });
    }
    
    if (clearCartBtn) {
        clearCartBtn.addEventListener("click", () => {
            if (confirm("Are you sure you want to clear your cart?")) {
                localStorage.setItem("cartItems", "[]");
                updateCartBadge();
                renderCartDrawer();
            }
        });
    }
    
    if (checkoutBtn) {
        checkoutBtn.addEventListener("click", () => {
            const cartItems = JSON.parse(localStorage.getItem("cartItems") || "[]");
            if (cartItems.length === 0) {
                alert("Your cart is empty!");
                return;
            }
            // Close drawer and go to checkout.html
            cartDrawerOverlay.classList.remove("active");
            const prefix = (typeof window.getPathPrefix === "function") ? window.getPathPrefix() : "";
            window.location.href = `${prefix}checkout.html`;
        });
    }

    // Drawer item click handling
    const cartDrawerBody = document.getElementById("cartDrawerBody");
    if (cartDrawerBody) {
        cartDrawerBody.addEventListener("click", (e) => {
            let cartItems = JSON.parse(localStorage.getItem("cartItems") || "[]");
            
            // Qty Minus
            if (e.target.matches(".qty-minus-btn")) {
                const index = parseInt(e.target.dataset.index);
                if (cartItems[index]) {
                    cartItems[index].quantity--;
                    if (cartItems[index].quantity <= 0) {
                        cartItems.splice(index, 1);
                    }
                    localStorage.setItem("cartItems", JSON.stringify(cartItems));
                    updateCartBadge();
                    renderCartDrawer();
                }
            } 
            
            // Qty Plus
            if (e.target.matches(".qty-plus-btn")) {
                const index = parseInt(e.target.dataset.index);
                if (cartItems[index]) {
                    cartItems[index].quantity++;
                    localStorage.setItem("cartItems", JSON.stringify(cartItems));
                    updateCartBadge();
                    renderCartDrawer();
                }
            }
            
            // Remove
            if (e.target.closest(".cart-remove-btn")) {
                const btn = e.target.closest(".cart-remove-btn");
                const index = parseInt(btn.dataset.index);
                cartItems.splice(index, 1);
                localStorage.setItem("cartItems", JSON.stringify(cartItems));
                updateCartBadge();
                renderCartDrawer();
            }
        });
    }

    const wishlistDrawerBody = document.getElementById("wishlistDrawerBody");
    if (wishlistDrawerBody) {
        wishlistDrawerBody.addEventListener("click", (e) => {
            let wishlistItems = getWishlistItems();
            
            // Remove
            if (e.target.closest(".wishlist-remove-btn")) {
                const btn = e.target.closest(".wishlist-remove-btn");
                const index = parseInt(btn.dataset.index);
                const removedItem = wishlistItems[index];
                wishlistItems.splice(index, 1);
                saveWishlistItems(wishlistItems);
                updateWishlistBadge();
                renderWishlistDrawer();
                
                if (removedItem) {
                    syncHeartButton(removedItem.id, false);
                }
                showWishlistToast("Removed from Wishlist 💔", "info");
            }
            
            // Add to Cart from Wishlist
            if (e.target.matches(".wishlist-add-to-cart") || e.target.closest(".wishlist-add-to-cart")) {
                const btn = e.target.matches(".wishlist-add-to-cart") ? e.target : e.target.closest(".wishlist-add-to-cart");
                const index = parseInt(btn.dataset.index);
                const item = wishlistItems[index];
                if (item) {
                    addToCart(item);
                    wishlistItems.splice(index, 1);
                    saveWishlistItems(wishlistItems);
                    updateWishlistBadge();
                    renderWishlistDrawer();
                    syncHeartButton(item.id, false);
                    createFloatingFeedback(e, "🛒 Moved");
                    showWishlistToast(`"${item.name}" moved to Cart! 🛒`, "success");
                }
            }
        });
    }
});
