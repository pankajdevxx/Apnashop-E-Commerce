document.addEventListener("DOMContentLoaded", () => {
    const API_BASE_URL = typeof window.getApiBaseUrl === "function" ? window.getApiBaseUrl() : "";

    // 1. Discount Coupon Dictionary
    const COUPONS = {
        "APNA10": { type: "percent", value: 10, maxDiscount: 100 },
        "DIWALI50": { type: "percent", value: 50, maxDiscount: 500 }
    };

    let appliedDiscount = 0;
    let appliedCouponCode = "";

    // Export variables and checkout utilities
    window.appliedDiscount = appliedDiscount;
    window.appliedCouponCode = appliedCouponCode;

    // Helper to sanitize numeric currency values
    function cleanNumber(val, defaultVal = 0) {
        if (val === null || val === undefined) return defaultVal;
        if (typeof val === "number") return isNaN(val) ? defaultVal : val;
        const cleaned = String(val).replace(/[^0-9.-]+/g, "");
        const num = parseFloat(cleaned);
        return isNaN(num) ? defaultVal : num;
    }

    // Apply Coupon Code
    function applyCoupon(code, subtotal) {
        const uppercaseCode = code.toUpperCase().trim();
        if (COUPONS[uppercaseCode]) {
            const coupon = COUPONS[uppercaseCode];
            let discount = 0;
            if (coupon.type === "percent") {
                discount = (subtotal * coupon.value) / 100;
                if (coupon.maxDiscount) {
                    discount = Math.min(discount, coupon.maxDiscount);
                }
            }
            appliedDiscount = Math.round(discount);
            appliedCouponCode = uppercaseCode;
            window.appliedDiscount = appliedDiscount;
            window.appliedCouponCode = appliedCouponCode;
            try {
                sessionStorage.setItem("apnashop_coupon", JSON.stringify({ code: uppercaseCode, discount: appliedDiscount }));
            } catch (e) {}
            return { success: true, discount: appliedDiscount, message: `Coupon ${uppercaseCode} applied successfully!` };
        }
        return { success: false, discount: 0, message: "Invalid Coupon Code!" };
    }
    
    window.applyCoupon = applyCoupon;

    // Place Order calling backend API (with offline fallback capability)
    function placeOrder(shippingInfo, cartItems, subtotal, discount, total) {
        if (!cartItems || cartItems.length === 0) return Promise.reject(new Error("Cart is empty"));
        
        const token = localStorage.getItem("token");
        const headers = {
            'Content-Type': 'application/json'
        };
        if (token) {
            headers['Authorization'] = `Bearer ${token}`;
        }

        const cleanSubtotal = cleanNumber(subtotal);
        const cleanDiscount = cleanNumber(discount);
        const cleanTotal = cleanNumber(total) || Math.max(0, cleanSubtotal - cleanDiscount);

        const cleanCartItems = cartItems.map(item => ({
            id: String(item.id || ''),
            name: String(item.name || 'Product'),
            price: cleanNumber(item.price),
            quantity: Math.max(1, parseInt(item.quantity) || 1),
            image: String(item.image || '')
        }));

        return fetch(`${API_BASE_URL}/api/orders/place/`, {
            method: 'POST',
            headers: headers,
            body: JSON.stringify({
                cartItems: cleanCartItems,
                shippingInfo: shippingInfo,
                subtotal: cleanSubtotal,
                discount: cleanDiscount,
                total: cleanTotal
            })
        })
        .then(async (res) => {
            const text = await res.text();
            let data = {};
            try {
                data = text ? JSON.parse(text) : {};
            } catch (err) {
                throw new Error("Server returned an invalid response.");
            }

            if (res.ok && data.success) {
                // Clear cart & coupon
                localStorage.setItem("cartItems", "[]");
                try { sessionStorage.removeItem("apnashop_coupon"); } catch (e) {}
                if (window.updateCartBadge) window.updateCartBadge();
                return data.orderId;
            } else {
                const apiErr = new Error(data.error || `Order failed with status ${res.status}`);
                apiErr.isApiValidation = res.status >= 400 && res.status < 500;
                throw apiErr;
            }
        });
    }

    window.placeOrder = placeOrder;

    // Cart Page Coupon Application UI
    const promoBtn = document.getElementById("applyCouponBtn");
    const promoInput = document.getElementById("couponInput");
    if (promoBtn && promoInput) {
        promoBtn.addEventListener("click", () => {
            const code = promoInput.value;
            const subtotalText = document.getElementById("summarySubtotal").innerText.replace(/[^0-9]/g, "");
            const subtotal = parseInt(subtotalText) || 0;
            
            if (subtotal === 0) {
                alert("Cart subtotal is 0!");
                return;
            }

            const result = applyCoupon(code, subtotal);
            alert(result.message);

            if (result.success) {
                document.getElementById("summaryDiscountRow").style.display = "flex";
                document.getElementById("summaryDiscount").innerText = `-₹${result.discount.toLocaleString()}`;
                
                const total = subtotal - result.discount;
                document.getElementById("summaryTotal").innerText = `₹${total.toLocaleString()}`;
            }
        });
    }

    // Checkout Page Form UI Submissions
    const checkoutForm = document.getElementById("checkoutPageForm");
    if (checkoutForm) {
        // Pre-fill profile info if logged in
        const loggedUser = JSON.parse(localStorage.getItem("loggedInUser") || "null");
        if (loggedUser) {
            const nameField = document.getElementById("checkoutName");
            const emailField = document.getElementById("checkoutEmail");
            const phoneField = document.getElementById("checkoutPhone");
            const addressField = document.getElementById("checkoutAddress");

            if (nameField && loggedUser.name) nameField.value = loggedUser.name;
            if (emailField && loggedUser.email) emailField.value = loggedUser.email;
            if (phoneField && loggedUser.phone) phoneField.value = loggedUser.phone;
            if (addressField && loggedUser.address) addressField.value = loggedUser.address;
        }

        // Geolocation detection logic for Checkout Page
        const detectCheckoutLocationBtn = document.getElementById("detectCheckoutLocationBtn");
        const checkoutAddressField = document.getElementById("checkoutAddress");
        if (detectCheckoutLocationBtn && checkoutAddressField) {
            detectCheckoutLocationBtn.addEventListener("click", () => {
                if (!navigator.geolocation) {
                    alert("Geolocation is not supported by your browser.");
                    return;
                }

                detectCheckoutLocationBtn.disabled = true;
                const originalHtml = detectCheckoutLocationBtn.innerHTML;
                detectCheckoutLocationBtn.innerHTML = `<i class="fas fa-spinner fa-spin"></i> Detecting...`;

                navigator.geolocation.getCurrentPosition(
                    (position) => {
                        detectCheckoutLocationBtn.disabled = false;
                        detectCheckoutLocationBtn.innerHTML = originalHtml;
                        const lat = position.coords.latitude;
                        const lon = position.coords.longitude;

                        if (window.reverseGeocodeGlobal) {
                            window.reverseGeocodeGlobal(lat, lon, true);
                        } else {
                            checkoutAddressField.value = `${lat.toFixed(6)}, ${lon.toFixed(6)}`;
                        }
                    },
                    (err) => {
                        console.error("Geolocation error:", err);
                        detectCheckoutLocationBtn.disabled = false;
                        detectCheckoutLocationBtn.innerHTML = originalHtml;
                        alert("Location detection failed. Please type address manually or enable location permission in browser.");
                    },
                    { enableHighAccuracy: true, timeout: 8000, maximumAge: 0 }
                );
            });
        }

        // Handle Payment Card Selection
        const paymentCards = document.querySelectorAll(".payment-method-card");
        let selectedPayment = "Cash on Delivery";
        
        paymentCards.forEach(card => {
            card.addEventListener("click", () => {
                paymentCards.forEach(c => c.classList.remove("selected"));
                card.classList.add("selected");
                selectedPayment = card.dataset.method || "Cash on Delivery";
            });
        });

        checkoutForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            
            const cartItems = JSON.parse(localStorage.getItem("cartItems") || "[]");
            if (cartItems.length === 0) {
                alert("Your cart is empty!");
                window.location.href = "products.html";
                return;
            }

            const name = (document.getElementById("checkoutName")?.value || "").trim();
            const email = (document.getElementById("checkoutEmail")?.value || "").trim();
            const phone = (document.getElementById("checkoutPhone")?.value || "").trim();
            const address = (document.getElementById("checkoutAddress")?.value || "").trim();

            // Calculate checkout calculations
            let subtotal = cartItems.reduce((sum, item) => sum + (cleanNumber(item.price) * (parseInt(item.quantity) || 1)), 0);
            
            let discount = window.appliedDiscount || 0;
            try {
                const savedCoupon = JSON.parse(sessionStorage.getItem("apnashop_coupon") || "null");
                if (savedCoupon && savedCoupon.code && typeof applyCoupon === "function") {
                    const couponRes = applyCoupon(savedCoupon.code, subtotal);
                    if (couponRes.success) discount = couponRes.discount;
                }
            } catch (err) {}
            let total = Math.max(0, subtotal - discount);

            const shippingInfo = {
                name: name,
                email: email,
                phone: phone,
                address: address,
                paymentMethod: selectedPayment
            };

            const submitBtn = checkoutForm.querySelector('button[type="submit"]');
            if (submitBtn) {
                submitBtn.disabled = true;
                submitBtn.innerText = "PLACING ORDER...";
            }

            let orderId = null;

            try {
                // Attempt backend placement
                orderId = await placeOrder(shippingInfo, cartItems, subtotal, discount, total);
            } catch (err) {
                if (err && err.isApiValidation) {
                    alert(err.message || "Could not place order. Please check your cart items.");
                    return;
                }
                console.warn("Backend order placement encountered an issue, saving locally:", err);
                // Graceful fallback for offline / server disconnected
                orderId = `#APN-${Math.floor(100000 + Math.random() * 900000)}`;
                // Clear cart locally
                localStorage.setItem("cartItems", "[]");
                try { sessionStorage.removeItem("apnashop_coupon"); } catch (e) {}
                if (window.updateCartBadge) window.updateCartBadge();
            } finally {
                if (submitBtn) {
                    submitBtn.disabled = false;
                    submitBtn.innerText = "CONFIRM & PLACE ORDER";
                }
            }

            if (orderId) {
                // Save to localOrders for permanent storage & immediate order tracking
                let localOrders = JSON.parse(localStorage.getItem("localOrders") || "[]");
                const dateStr = new Date().toLocaleString('en-US', { day: '2-digit', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: true });
                const newOrder = {
                    orderId: orderId,
                    date: dateStr,
                    status: "Processing",
                    progressClass: "progress-processing",
                    paymentMethod: selectedPayment,
                    shippingAddress: `${name}, ${address}, Phone: ${phone}`,
                    subtotal: subtotal,
                    discount: discount,
                    total: total,
                    items: cartItems.map(item => ({
                        id: item.id,
                        name: item.name,
                        price: cleanNumber(item.price),
                        quantity: parseInt(item.quantity) || 1,
                        image: item.image
                    }))
                };
                localOrders.unshift(newOrder);
                localStorage.setItem("localOrders", JSON.stringify(localOrders));

                // Show Checkout Success screen overlay
                const checkoutFormView = document.getElementById("checkoutFormView");
                const checkoutSuccessView = document.getElementById("checkoutSuccessView");
                const orderIdText = document.getElementById("orderIdText");

                if (checkoutFormView && checkoutSuccessView) {
                    checkoutFormView.style.display = "none";
                    checkoutSuccessView.style.display = "block";
                    if (orderIdText) orderIdText.innerText = orderId;
                } else {
                    alert(`Order placed successfully! Tracking ID: ${orderId}`);
                    window.location.href = "orders.html";
                }
            }
        });
    }

    const successCloseBtn = document.getElementById("successCloseBtn");
    if (successCloseBtn) {
        successCloseBtn.addEventListener("click", () => {
            window.location.href = "orders.html"; // Go to order history to see status
        });
    }
});
