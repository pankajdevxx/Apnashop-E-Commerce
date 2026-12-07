document.addEventListener("DOMContentLoaded", () => {
    const authPage = /(?:login|register)\.html$/.test(window.location.pathname);
    document.body.classList.toggle("auth-page", authPage);

    if (typeof window.setupSharedCategoryUI === "function") {
        window.setupSharedCategoryUI();
    }

    // 1. Real-Time Date & Time Clock Widget
    function addNavbarClockIfMissing() {
        if (document.querySelector(".nav-datetime-container")) return;

        const navbar = document.querySelector(".navbar");
        const authContainer = document.querySelector(".auth-container");
        const target = navbar || authContainer;
        if (!target) return;

        const template = document.createElement("template");
        template.innerHTML = `
            <div class="nav-datetime-container" aria-label="Current date and time">
                <div class="widget-date-block">
                    <span class="widget-date-large">--/--</span>
                    <div class="widget-date-stack">
                        <span class="widget-day">---</span>
                        <span class="widget-month">---</span>
                    </div>
                </div>
                <div class="widget-center-block">
                    <div class="widget-line"></div>
                    <span class="widget-year">----</span>
                </div>
                <div class="widget-time-block">
                    <span class="widget-time-large">--:--</span>
                    <div class="widget-time-stack">
                        <span class="widget-ampm">--</span>
                        <span class="widget-sec">:--</span>
                    </div>
                </div>
            </div>`;
        const widget = template.content.firstElementChild;

        if (navbar) {
            const logo = navbar.querySelector(".logo");
            const searchBox = navbar.querySelector(".search-box");
            if (logo) logo.insertAdjacentElement("afterend", widget);
            else if (searchBox) navbar.insertBefore(widget, searchBox);
            else navbar.append(widget);
        } else {
            const authHeader = authContainer.querySelector(".auth-header");
            if (authHeader) authContainer.insertBefore(widget, authHeader);
            else authContainer.prepend(widget);
        }
    }

    addNavbarClockIfMissing();

    function updateNavbarClock() {
        const now = new Date();
        const dateVal = String(now.getDate()).padStart(2, '0');
        const monthVal = String(now.getMonth() + 1).padStart(2, '0');
        const days = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];
        const months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
        let hours = now.getHours();
        const minutes = String(now.getMinutes()).padStart(2, '0');
        const ampm = hours >= 12 ? 'PM' : 'AM';
        hours = hours % 12;
        hours = hours ? hours : 12; // Hour '0' becomes '12'
        const hoursStr = String(hours).padStart(2, '0');

        document.querySelectorAll(".nav-datetime-container").forEach(widget => {
            const dateEl = widget.querySelector(".widget-date-large, #widgetDate");
            const dayEl = widget.querySelector(".widget-day, #widgetDay");
            const monthEl = widget.querySelector(".widget-month, #widgetMonth");
            const yearEl = widget.querySelector(".widget-year, #widgetYear");
            const timeEl = widget.querySelector(".widget-time-large, #widgetTime");
            const ampmEl = widget.querySelector(".widget-ampm, #widgetAmpm");
            const secEl = widget.querySelector(".widget-sec, #widgetSec");

            if (dateEl) dateEl.textContent = `${monthVal}/${dateVal}`;
            if (dayEl) dayEl.textContent = days[now.getDay()];
            if (monthEl) monthEl.textContent = months[now.getMonth()];
            if (yearEl) yearEl.textContent = now.getFullYear();
            if (timeEl) timeEl.innerHTML = `${hoursStr}<span class="time-colon">:</span>${minutes}`;
            if (ampmEl) ampmEl.textContent = ampm;
            if (secEl) secEl.textContent = `:${String(now.getSeconds()).padStart(2, '0')}`;
        });
    }

    // Initialize clock and update every second
    updateNavbarClock();
    setInterval(updateNavbarClock, 1000);

    const API_BASE_URL = typeof window.getApiBaseUrl === "function" ? window.getApiBaseUrl() : "";

    function readLoggedInUser() {
        try {
            return JSON.parse(localStorage.getItem("loggedInUser") || "null");
        } catch (err) {
            console.warn("Clearing invalid saved login data:", err);
            localStorage.removeItem("loggedInUser");
            localStorage.removeItem("token");
            return null;
        }
    }

    function saveAuthSession(data) {
        if (data.token) {
            localStorage.setItem("token", data.token);
        }
        if (data.user) {
            localStorage.setItem("loggedInUser", JSON.stringify(data.user));
        }
    }

    function getApiErrorMessage(data, fallbackMessage) {
        if (data && data.errors) {
            return Object.entries(data.errors).map(([field, message]) => `${field}: ${message}`).join("\n");
        }
        return (data && data.error) || fallbackMessage;
    }

    function setFormLoading(form, isLoading, loadingText) {
        const button = form.querySelector('button[type="submit"]');
        if (!button) return;

        if (isLoading) {
            button.dataset.originalText = button.textContent;
            button.disabled = true;
            button.textContent = loadingText;
            return;
        }

        button.disabled = false;
        button.textContent = button.dataset.originalText || button.textContent;
        delete button.dataset.originalText;
    }

    function showAuthPopup(success, message) {
        let popup = document.getElementById("authFeedbackPopup");
        if (!popup) {
            const style = document.createElement("style");
            style.textContent = `
                .auth-feedback-popup {
                    position: fixed;
                    z-index: 10000;
                    top: 24px;
                    left: 50%;
                    display: flex;
                    align-items: center;
                    gap: 14px;
                    width: min(420px, calc(100vw - 32px));
                    padding: 16px 20px;
                    color: #17212b;
                    background: #fff;
                    border-left: 5px solid #16834a;
                    border-radius: 12px;
                    box-shadow: 0 14px 40px rgba(0, 0, 0, .2);
                    opacity: 0;
                    pointer-events: none;
                    transform: translate(-50%, -24px) scale(.96);
                    transition: opacity .25s ease, transform .25s ease;
                }
                .auth-feedback-popup.is-error { border-left-color: #c83232; }
                .auth-feedback-popup.is-visible {
                    opacity: 1;
                    transform: translate(-50%, 0) scale(1);
                }
                .auth-feedback-popup .auth-feedback-icon { font-size: 24px; color: #16834a; }
                .auth-feedback-popup.is-error .auth-feedback-icon { color: #c83232; }
                .auth-feedback-popup strong { display: block; margin-bottom: 3px; }
                .auth-feedback-popup p { margin: 0; overflow-wrap: anywhere; font-size: 14px; }
                @media (prefers-reduced-motion: reduce) {
                    .auth-feedback-popup { transition: none; }
                }
            `;
            document.head.appendChild(style);
            popup = document.createElement("div");
            popup.id = "authFeedbackPopup";
            popup.className = "auth-feedback-popup";
            popup.setAttribute("role", "status");
            popup.setAttribute("aria-live", "polite");
            popup.innerHTML = '<i class="auth-feedback-icon" aria-hidden="true"></i><div><strong></strong><p></p></div>';
            document.body.appendChild(popup);
        }

        popup.classList.toggle("is-error", !success);
        popup.querySelector(".auth-feedback-icon").className = `auth-feedback-icon fas ${success ? "fa-circle-check" : "fa-circle-xmark"}`;
        popup.querySelector("strong").textContent = success ? "Success" : "Failed";
        popup.querySelector("p").textContent = message;
        popup.classList.add("is-visible");
        window.clearTimeout(popup.dismissTimer);
        popup.dismissTimer = window.setTimeout(() => {
            popup.classList.remove("is-visible");
        }, 1000);
    }

    function apiPost(path, payload, includeToken = false) {
        const headers = {
            "Content-Type": "application/json"
        };
        const token = localStorage.getItem("token");
        if (includeToken && token) {
            headers.Authorization = `Bearer ${token}`;
        }

        return fetch(`${API_BASE_URL}${path}`, {
            method: "POST",
            headers,
            credentials: "include",
            body: JSON.stringify(payload)
        }).then(async (res) => {
            const text = await res.text();
            let data = {};
            try {
                data = text ? JSON.parse(text) : {};
            } catch (err) {
                throw new Error("Authentication server returned an invalid response.");
            }

            if (!res.ok) {
                throw new Error(getApiErrorMessage(data, `Request failed with status ${res.status}`));
            }

            return data;
        }).catch(err => {
            if (err.name === 'TypeError' || err.message === 'Failed to fetch') {
                throw new Error("Cannot connect to server at " + API_BASE_URL + ". Please ensure the Django backend server is running (python backend/manage.py runserver).");
            }
            throw err;
        });
    }

    function notifyAuthChanged() {
        syncLoginState();
        try {
            window.dispatchEvent(new StorageEvent("storage", { key: "loggedInUser" }));
        } catch (err) {
            window.dispatchEvent(new Event("storage"));
        }
    }

    // 2. Mobile Menu Toggle
    const menuBtn = document.getElementById("menuBtn");
    const navLinks = document.getElementById("navLinks");
    if (menuBtn && navLinks) {
        menuBtn.addEventListener("click", () => {
            navLinks.classList.toggle("active");
        });
    }

    // 3. Scroll Entry Animations, Progress Bar & Parallax Effects
    const prefersReducedMotion = Boolean(
        window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
    const isAuthPage = Boolean(document.body && document.body.classList.contains("auth-page"));

    const revealSelector = [
        ".live-card",
        ".coupon-box",
        ".ad-card",
        ".product-card",
        ".offer-card",
        ".section-box",
        ".section-box1",
        ".mini-card",
        ".shop-item",
        ".category-card",
        ".category-hero",
        ".category-page-hero",
        ".category-page-toolbar",
        ".category-brand-pill",
        ".filter-sidebar",
        ".category-content",
        ".product-detail-container",
        ".product-tabs-container",
        ".order-history-card",
        ".review-item",
        ".cart-items-panel",
        ".cart-summary-card",
        ".checkout-form-panel",
        ".checkout-summary-panel",
        ".account-sidebar",
        ".account-content-card",
        ".footer",
        ".footer-box"
    ].join(", ");

    let revealObserver = null;

    function activateIfVisibleOrPassed(el) {
        if (!el || el.classList.contains("active")) return false;
        const rect = el.getBoundingClientRect();
        const vh = window.innerHeight || document.documentElement.clientHeight || 800;
        if (rect.width === 0 && rect.height === 0) return false;
        if (rect.top <= vh * 0.96) {
            el.classList.add("active");
            if (revealObserver) revealObserver.unobserve(el);
            return true;
        }
        return false;
    }

    if ("IntersectionObserver" in window && !prefersReducedMotion && !isAuthPage) {
        revealObserver = new IntersectionObserver((entries, observer) => {
            entries.forEach(entry => {
                if (entry.isIntersecting || entry.boundingClientRect.top <= (window.innerHeight || 800) * 0.96) {
                    entry.target.classList.add("active");
                    observer.unobserve(entry.target);
                }
            });
        }, {
            root: null,
            rootMargin: "0px 0px -16px 0px",
            threshold: 0.01
        });
    }

    function applyDirectionalVariant(el) {
        if (el.classList.contains("reveal-left") || el.classList.contains("reveal-right") || el.classList.contains("reveal-scale")) {
            return;
        }
        if (el.matches(".filter-sidebar, .account-sidebar")) {
            el.classList.add("reveal-left");
        } else if (el.matches(".cart-summary-card, .checkout-summary-panel")) {
            el.classList.add("reveal-right");
        } else if (el.matches(".live-card, .coupon-box, .mini-card")) {
            el.classList.add("reveal-scale");
        }
    }

    function observeScrollReveals(root = document) {
        const scope = root && typeof root.querySelectorAll === "function" ? root : document;
        const candidates = [];
        if (scope !== document && typeof scope.matches === "function" && scope.matches(revealSelector)) {
            candidates.push(scope);
        }
        scope.querySelectorAll(revealSelector).forEach(el => candidates.push(el));

        candidates.forEach((card, index) => {
            if (!card.dataset.revealBound) {
                card.dataset.revealBound = "1";
                card.classList.add("reveal");
                applyDirectionalVariant(card);
                card.style.setProperty("--reveal-delay", `${(index % 6) * 55}ms`);
            }

            if (isAuthPage || prefersReducedMotion || !revealObserver) {
                card.classList.add("active");
                return;
            }

            if (!card.classList.contains("active")) {
                revealObserver.observe(card);
                requestAnimationFrame(() => activateIfVisibleOrPassed(card));
            }
        });
    }

    window.observeScrollReveals = observeScrollReveals;
    observeScrollReveals(document);

    // Automatically reveal dynamically inserted cards/sections
    if ("MutationObserver" in window && document.body && !isAuthPage) {
        let mutationFrame = null;
        const pendingRoots = new Set();
        const flushPendingReveals = () => {
            mutationFrame = null;
            pendingRoots.forEach(node => {
                if (node && node.isConnected) {
                    observeScrollReveals(node);
                }
            });
            pendingRoots.clear();
        };

        const domObserver = new MutationObserver((mutations) => {
            let addedElements = false;
            mutations.forEach(m => {
                m.addedNodes.forEach(node => {
                    if (node && node.nodeType === 1) {
                        pendingRoots.add(node);
                        addedElements = true;
                    }
                });
            });
            if (addedElements && !mutationFrame) {
                mutationFrame = requestAnimationFrame(flushPendingReveals);
            }
        });
        domObserver.observe(document.body, { childList: true, subtree: true });
    }

    // Smooth Scroll Progress Bar, Sticky Header Elevation, Parallax & Back-to-Top
    if (!isAuthPage && document.body) {
        let progressBar = document.querySelector(".scroll-progress-bar");
        if (!progressBar) {
            progressBar = document.createElement("div");
            progressBar.className = "scroll-progress-bar";
            progressBar.setAttribute("aria-hidden", "true");
            document.body.prepend(progressBar);
        }

        let scrollTopBtn = document.querySelector(".scroll-top-btn");
        if (!scrollTopBtn) {
            scrollTopBtn = document.createElement("button");
            scrollTopBtn.type = "button";
            scrollTopBtn.className = "scroll-top-btn";
            scrollTopBtn.setAttribute("aria-label", "Back to top");
            scrollTopBtn.title = "Back to top";
            scrollTopBtn.textContent = "↑";
            scrollTopBtn.addEventListener("click", () => {
                window.scrollTo({
                    top: 0,
                    behavior: prefersReducedMotion ? "auto" : "smooth"
                });
            });
            document.body.appendChild(scrollTopBtn);
        }

        const headerEl = document.querySelector("header");
        let scrollRaf = null;

        const updateScrollEffects = () => {
            scrollRaf = null;
            const scrollY = window.scrollY || window.pageYOffset || 0;
            const docHeight = document.documentElement.scrollHeight - window.innerHeight;
            const progress = docHeight > 0 ? Math.min(1, Math.max(0, scrollY / docHeight)) : 0;

            document.documentElement.style.setProperty("--scroll-progress", progress.toFixed(4));
            progressBar.classList.toggle("is-scrolling", docHeight > 40 && scrollY > 8);

            if (headerEl) {
                headerEl.classList.toggle("header-scrolled", scrollY > 24);
            }
            scrollTopBtn.classList.toggle("visible", scrollY > 420);

            if (!prefersReducedMotion) {
                const heroOffset = Math.min(26, scrollY * 0.06);
                document.documentElement.style.setProperty("--hero-parallax", `-${heroOffset.toFixed(1)}px`);
            } else {
                document.documentElement.style.setProperty("--hero-parallax", "0px");
            }

            if (!prefersReducedMotion) {
                document.querySelectorAll(".reveal:not(.active)").forEach(activateIfVisibleOrPassed);
            }
        };

        const scheduleScrollEffects = () => {
            if (!scrollRaf) {
                scrollRaf = requestAnimationFrame(updateScrollEffects);
            }
        };

        window.addEventListener("scroll", scheduleScrollEffects, { passive: true });
        window.addEventListener("resize", scheduleScrollEffects, { passive: true });
        updateScrollEffects();
    }

    // 4. Global Search Redirect + live product-page filtering
    const searchInputs = document.querySelectorAll(".navbar .search-box input");
    const searchButtons = document.querySelectorAll(".navbar .search-box button");
    const hasProductGrid = Boolean(document.getElementById("categoryProductGrid"));
    let liveSearchTimer = null;

    function executeSearch(query) {
        if (!query.trim()) return;
        const prefix = (typeof window.getPathPrefix === "function") ? window.getPathPrefix() : "";
        window.location.href = `${prefix}products.html?search=${encodeURIComponent(query.trim())}`;
    }

    searchInputs.forEach(input => {
        const searchBox = input.closest(".search-box");

        input.addEventListener("focus", () => {
            if (searchBox) searchBox.classList.add("search-active");
        });

        input.addEventListener("blur", () => {
            if (searchBox && !input.value.trim()) searchBox.classList.remove("search-active");
        });

        input.addEventListener("input", () => {
            if (searchBox) searchBox.classList.toggle("search-active", Boolean(input.value.trim()));
            if (!hasProductGrid || typeof window.setLiveProductSearch !== "function") return;

            clearTimeout(liveSearchTimer);
            liveSearchTimer = setTimeout(() => {
                window.setLiveProductSearch(input.value, input);
            }, 120);
        });

        input.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                if (hasProductGrid && !input.value.trim() && typeof window.setLiveProductSearch === "function") {
                    window.setLiveProductSearch("", input);
                    return;
                }
                executeSearch(input.value);
            }
        });
    });

    searchButtons.forEach((btn, index) => {
        btn.addEventListener("click", () => {
            const input = searchInputs[index];
            if (input) executeSearch(input.value);
        });
    });

    // 5. Check Active Login User & Update Navbar UI
    function syncLoginState() {
        const loggedInUserObj = readLoggedInUser();
        const loginBtnElements = document.querySelectorAll(".login-btn");

        if (loggedInUserObj) {
            document.body.classList.add("logged-in");
        } else {
            document.body.classList.remove("logged-in");
        }

        loginBtnElements.forEach(btn => {
            if (loggedInUserObj) {
                // Change Login text to profile link or dropdown toggle text
                const span = btn.querySelector("span");
                if (span) {
                    const displayName = loggedInUserObj.name || loggedInUserObj.email || "Account";
                    span.innerText = displayName.split(" ")[0];
                }
                const icon = btn.querySelector("i");
                if (icon) {
                    icon.className = "fas fa-user-circle";
                    icon.style.color = "var(--orange-primary)";
                }
                if (!btn.classList.contains("dropdown-toggle")) {
                    const prefix = (typeof window.getPathPrefix === "function") ? window.getPathPrefix() : "";
                    btn.href = `${prefix}profile.html`;
                }
                btn.classList.add("logged-in");
            } else {
                const span = btn.querySelector("span");
                if (span) span.innerText = "Login";
                const icon = btn.querySelector("i");
                if (icon) {
                    icon.className = "fas fa-user";
                    icon.style.color = "";
                }
                if (!btn.classList.contains("dropdown-toggle")) {
                    btn.href = "#";
                }
                btn.classList.remove("logged-in");
            }
        });

        // Sync wishlist count badge inside dropdown & navbar if update function is ready
        if (window.updateWishlistBadge) {
            window.updateWishlistBadge();
        }
        if (window.syncHeartButtonsOnLoad) {
            window.syncHeartButtonsOnLoad();
        }
    }

    syncLoginState();
    window.syncLoginState = syncLoginState;
    window.readLoggedInUser = readLoggedInUser;
    window.isUserLoggedIn = () => Boolean(readLoggedInUser());

    window.addEventListener("storage", (e) => {
        if (e.key === "loggedInUser") {
            syncLoginState();
        }
    });

    // 6. Global Auth Modal & Dropdown Toggle Logic
    const authModal = document.getElementById("authModal");
    const authCard = document.getElementById("authCard");
    const closeAuthBtn = document.getElementById("closeAuthBtn");
    const toSignInBtn = document.getElementById("toSignInBtn");
    const toSignUpBtn = document.getElementById("toSignUpBtn");
    const loginBtns = document.querySelectorAll(".login-btn");

    function openAuthModal(mode = "signin") {
        if (authModal && authCard) {
            authModal.classList.add("active");
            if (mode === "signup") {
                authCard.classList.add("right-panel-active");
            } else {
                authCard.classList.remove("right-panel-active");
            }
        } else {
            const prefix = (typeof window.getPathPrefix === "function") ? window.getPathPrefix() : "";
            window.location.href = `${prefix}login.html`;
        }
    }
    window.openAuthModal = openAuthModal;

    if (authModal && authCard) {
        loginBtns.forEach(btn => {
            btn.addEventListener("click", (e) => {
                if (btn.classList.contains("dropdown-toggle")) {
                    e.preventDefault();
                    e.stopPropagation();
                    const wrapper = btn.closest(".nav-dropdown-wrapper");
                    if (wrapper) {
                        wrapper.classList.toggle("active");
                    }
                    return;
                }
                const loggedInUserObj = readLoggedInUser();
                if (loggedInUserObj) {
                    return;
                }
                e.preventDefault();
                openAuthModal("signin");
            });
        });

        // Close dropdown when clicking outside
        document.addEventListener("click", (e) => {
            const activeWrappers = document.querySelectorAll(".nav-dropdown-wrapper.active");
            activeWrappers.forEach(wrapper => {
                if (!wrapper.contains(e.target)) {
                    wrapper.classList.remove("active");
                }
            });
        });

        // Dropdown actions
        const dropdownLoginBtn = document.getElementById("dropdownLoginBtn");
        if (dropdownLoginBtn) {
            dropdownLoginBtn.addEventListener("click", (e) => {
                e.preventDefault();
                const wrapper = dropdownLoginBtn.closest(".nav-dropdown-wrapper");
                if (wrapper) wrapper.classList.remove("active");
                openAuthModal("signin");
            });
        }

        const dropdownSignOutBtn = document.getElementById("dropdownSignOutBtn");
        if (dropdownSignOutBtn) {
            dropdownSignOutBtn.addEventListener("click", (e) => {
                e.preventDefault();
                if (confirm("Are you sure you want to sign out?")) {
                    localStorage.removeItem("loggedInUser");
                    localStorage.removeItem("token");
                    notifyAuthChanged();
                    alert("Signed out successfully.");
                    const prefix = (typeof window.getPathPrefix === "function") ? window.getPathPrefix() : "";
                    window.location.href = `${prefix}index.html`;
                }
            });
        }

        const closeAuth = () => {
            authModal.classList.remove("active");
        };

        if (closeAuthBtn) {
            closeAuthBtn.addEventListener("click", closeAuth);
        }

        authModal.addEventListener("click", (e) => {
            if (e.target === authModal) {
                closeAuth();
            }
        });

        document.addEventListener("keydown", (e) => {
            if (e.key === "Escape" && authModal.classList.contains("active")) {
                closeAuth();
            }
        });

        if (toSignInBtn) {
            toSignInBtn.addEventListener("click", (e) => {
                e.preventDefault();
                authCard.classList.remove("right-panel-active");
            });
        }

        if (toSignUpBtn) {
            toSignUpBtn.addEventListener("click", (e) => {
                e.preventDefault();
                authCard.classList.add("right-panel-active");
            });
        }
    }

    // 7. Registration logic using the backend as the source of truth
    const signUpForm = document.getElementById("signUpForm");
    if (signUpForm) {
        signUpForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const name = document.getElementById("regName").value.trim();
            const email = document.getElementById("regEmail").value.trim();
            const phone = document.getElementById("regPhone").value.trim();
            const password = document.getElementById("regPassword").value;
            const confirmPassword = document.getElementById("regConfirmPassword").value;
            const selectedUserType = document.querySelector('input[name="regUserType"]:checked');
            const userType = selectedUserType ? selectedUserType.value : "buyer";

            if (password !== confirmPassword) {
                showAuthPopup(false, "Passwords do not match.");
                return;
            }
            const phoneDigits = phone.replace(/\D/g, "");
            if (phoneDigits.length < 10 || phoneDigits.length > 15) {
                showAuthPopup(false, "Enter a valid mobile number.");
                return;
            }

            setFormLoading(signUpForm, true, "SIGNING UP...");
            try {
                const data = await apiPost("/api/auth/register/", { name, email, phone, password, confirmPassword, userType });
                if (data.success) {
                    showAuthPopup(true, "Registration successful. Sign in with your new password.");
                    signUpForm.reset();
                    if (data.user && data.user.userType === "supplier") {
                        saveAuthSession(data);
                        window.setTimeout(() => { window.location.href = `${API_BASE_URL}/supplier/onboarding/`; }, 1200);
                    } else {
                        const prefix = (typeof window.getPathPrefix === "function") ? window.getPathPrefix() : "";
                        window.setTimeout(() => { window.location.href = `${prefix}login.html`; }, 1600);
                    }
                } else {
                    const errorMsg = getApiErrorMessage(data, "Registration failed");
                    showAuthPopup(false, errorMsg);
                }
            } catch (err) {
                showAuthPopup(false, err.message || "Registration failed. Please try again.");
            } finally {
                setFormLoading(signUpForm, false);
            }
        });
    }

    // 8. Login logic using the backend as the source of truth
    const signInForm = document.getElementById("signInForm");
    if (signInForm) {
        signInForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            const loginUser = document.getElementById("loginUser").value.trim();
            const loginPass = document.getElementById("loginPassword").value;
            const selectedUserType = document.querySelector('input[name="loginUserType"]:checked');
            const payload = {
                loginUser: loginUser,
                password: loginPass
            };

            if (selectedUserType) {
                payload.userType = selectedUserType.value;
            }

            setFormLoading(signInForm, true, "SIGNING IN...");
            try {
                const data = await apiPost("/api/auth/login/", payload);
                if (data.success) {
                    saveAuthSession(data);
                    showAuthPopup(true, `Welcome back, ${data.user.name || "Account"}!`);
                    signInForm.reset();
                    if (authModal) authModal.classList.remove("active");
                    notifyAuthChanged();
                    
                    if (window.location.pathname.includes("login") || window.location.pathname.includes("register")) {
                        const prefix = (typeof window.getPathPrefix === "function") ? window.getPathPrefix() : "";
                        const destination = data.user && data.user.userType === "supplier"
                            ? `${API_BASE_URL}/supplier/${data.user.supplierStatus === "APPROVED" ? "dashboard" : "onboarding"}/`
                            : `${prefix}index.html`;
                        window.setTimeout(() => { window.location.href = destination; }, 1600);
                    }
                } else {
                    showAuthPopup(false, getApiErrorMessage(data, "Invalid credentials!"));
                }
            } catch (err) {
                showAuthPopup(false, err.message || "Login failed. Please try again.");
            } finally {
                setFormLoading(signInForm, false);
            }
        });
    }

    // 9. Subscribe form submission
    document.querySelectorAll(".footer-subscribe-form").forEach(form => {
        form.addEventListener("submit", (e) => {
            e.preventDefault();
            alert("Subscribed successfully to our newsletter!");
            form.reset();
        });
    });
});
