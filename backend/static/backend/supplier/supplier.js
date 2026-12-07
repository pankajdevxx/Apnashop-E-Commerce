(() => {
    const section = document.querySelector('meta[name="supplier-section"]')?.content || 'onboarding';
    const apiRoot = `${window.location.origin}/api/supplier`;
    const csrfToken = document.querySelector('[name=csrfmiddlewaretoken]')?.value || getCookie('csrftoken');
    const content = document.getElementById('sectionContent');
    const searchInput = document.getElementById('sectionSearch');
    const statusFilter = document.getElementById('statusFilter');
    const primaryAction = document.getElementById('sectionPrimaryAction');
    const modal = document.getElementById('supplierModal');
    const modalContent = document.getElementById('modalContent');
    let searchTimer;
    let currentPage = 1;

    function getCookie(name) {
        const cookie = document.cookie.split('; ').find(item => item.startsWith(`${name}=`));
        return cookie ? decodeURIComponent(cookie.slice(name.length + 1)) : '';
    }

    function escapeHtml(value) {
        return String(value ?? '').replace(/[&<>"']/g, character => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
        })[character]);
    }

    function showToast(message, isError = false) {
        const region = document.getElementById('toastRegion');
        if (!region) return;
        const toast = document.createElement('div');
        toast.className = `toast${isError ? ' is-error' : ''}`;
        toast.textContent = message;
        region.appendChild(toast);
        window.setTimeout(() => toast.remove(), 3600);
    }

    async function api(path, options = {}) {
        const headers = { Accept: 'application/json' };
        const token = localStorage.getItem('token');
        if (token) headers.Authorization = `Bearer ${token}`;
        if (csrfToken) headers['X-CSRFToken'] = csrfToken;
        let body = options.body;
        if (body && !(body instanceof FormData)) {
            headers['Content-Type'] = 'application/json';
            body = JSON.stringify(body);
        }
        const response = await fetch(`${apiRoot}${path}`, {
            method: options.method || 'GET',
            headers,
            body,
            credentials: 'same-origin',
        });
        const text = await response.text();
        let data = {};
        try { data = text ? JSON.parse(text) : {}; } catch { data = { detail: text }; }
        if (!response.ok) {
            if (response.status === 401) window.location.assign('/supplier/access-required/');
            const message = typeof data === 'string' ? data : Object.entries(data).map(([key, value]) => {
                const detail = Array.isArray(value) ? value.join(', ') : typeof value === 'object' ? JSON.stringify(value) : value;
                return `${key}: ${detail}`;
            }).join(' | ');
            throw new Error(message || `Request failed (${response.status}).`);
        }
        return data;
    }

    function money(value) {
        return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(Number(value) || 0);
    }

    function dateText(value) {
        if (!value) return '—';
        const date = new Date(value);
        return Number.isNaN(date.valueOf()) ? escapeHtml(value) : date.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
    }

    function statusBadge(value) {
        const safe = String(value || 'UNKNOWN').toUpperCase();
        return `<span class="status-badge status-${escapeHtml(safe.toLowerCase())}">${escapeHtml(safe.replaceAll('_', ' '))}</span>`;
    }

    function renderEmpty(title, description) {
        return `<div class="empty-state"><strong>${escapeHtml(title)}</strong>${escapeHtml(description)}</div>`;
    }

    function renderTable(columns, rows) {
        if (!rows.length) return renderEmpty('Nothing here yet', 'Your supplier data will appear here when it is available.');
        return `<div class="table-wrap"><table><thead><tr>${columns.map(column => `<th>${escapeHtml(column.label)}</th>`).join('')}</tr></thead><tbody>${rows.map(row => `<tr>${columns.map(column => `<td>${column.render ? column.render(row) : escapeHtml(row[column.key])}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
    }

    function addPagination(data, loader) {
        if (!data || data.pages <= 1) return;
        content.insertAdjacentHTML('beforeend', `<div class="pagination-control"><span>Page ${data.page} of ${data.pages} · ${data.count} records</span><div><button class="button button-secondary button-small" data-page="${data.page - 1}" ${data.page <= 1 ? 'disabled' : ''}>Previous</button><button class="button button-secondary button-small" data-page="${data.page + 1}" ${data.page >= data.pages ? 'disabled' : ''}>Next</button></div></div>`);
        content.querySelectorAll('[data-page]').forEach(button => button.addEventListener('click', async () => {
            currentPage = Number(button.dataset.page);
            await loader();
        }));
    }

    function configureToolbar({ actionLabel, action, statuses = [] } = {}) {
        if (primaryAction && actionLabel) {
            primaryAction.textContent = actionLabel;
            primaryAction.hidden = false;
            primaryAction.onclick = action;
        }
        if (statuses.length && statusFilter) {
            document.getElementById('statusFilterWrap').hidden = false;
            statusFilter.innerHTML = '<option value="">All statuses</option>' + statuses.map(value => `<option value="${escapeHtml(value)}">${escapeHtml(value.replaceAll('_', ' '))}</option>`).join('');
        }
    }

    async function loadDashboard() {
        const metricsNode = document.getElementById('dashboardMetrics');
        try {
            const [data, analytics] = await Promise.all([api('/dashboard/'), api('/analytics/')]);
            const cards = [
                ['Total products', data.total_products], ['Active products', data.active_products],
                ['Pending products', data.pending_products], ['Total orders', data.total_orders],
                ['Pending orders', data.pending_orders], ['Delivered orders', data.delivered_orders],
                ['Total sales', money(data.total_sales)], ['Pending settlement', money(data.pending_settlement)],
                ['Available balance', money(data.available_balance)], ['Low stock', data.low_stock],
                ['Returns', data.returns], ['Average rating', Number(data.average_rating || 0).toFixed(1)],
            ];
            metricsNode.innerHTML = cards.map(([label, value]) => `<article class="metric-card"><span class="metric-label">${escapeHtml(label)}</span><strong class="metric-value">${escapeHtml(value ?? 0)}</strong></article>`).join('');
            renderLineChart(document.getElementById('salesChart'), (data.sales_overview || []).map(row => ({ label: row.day, value: Number(row.revenue) })), 'salesEmpty');
            const orderRows = (analytics.orders_by_status || []).map(row => `<div class="status-row"><span>${statusBadge(row.status)}</span><strong>${row.count}</strong></div>`).join('');
            document.getElementById('orderOverview').innerHTML = orderRows || renderEmpty('No orders yet', 'Orders containing your products will appear here.');
            const best = analytics.top_products || [];
            document.getElementById('topProducts').innerHTML = renderTable([
                { label: 'Product', render: row => escapeHtml(row.product__name) },
                { label: 'SKU', render: row => escapeHtml(row.product__sku) },
                { label: 'Units sold', render: row => escapeHtml(row.units) },
                { label: 'Revenue', render: row => money(row.revenue) },
            ], best);
        } catch (error) {
            metricsNode.innerHTML = `<div class="empty-state">${escapeHtml(error.message)}</div>`;
        }
    }

    function renderLineChart(canvas, points, emptyId) {
        const empty = document.getElementById(emptyId);
        if (!canvas) return;
        if (!points.length || points.every(point => !point.value)) {
            canvas.hidden = true;
            if (empty) empty.hidden = false;
            return;
        }
        canvas.hidden = false;
        if (empty) empty.hidden = true;
        const bounds = canvas.getBoundingClientRect();
        const ratio = window.devicePixelRatio || 1;
        canvas.width = Math.max(1, Math.floor(bounds.width * ratio));
        canvas.height = Math.max(1, Math.floor(bounds.height * ratio));
        const context = canvas.getContext('2d');
        context.scale(ratio, ratio);
        const width = bounds.width;
        const height = bounds.height;
        const padding = { top: 15, right: 10, bottom: 30, left: 52 };
        const chartWidth = width - padding.left - padding.right;
        const chartHeight = height - padding.top - padding.bottom;
        const maxValue = Math.max(...points.map(point => point.value), 1);
        context.font = '11px DM Sans';
        context.strokeStyle = '#e5ebf0';
        context.fillStyle = '#718191';
        context.lineWidth = 1;
        for (let line = 0; line <= 4; line += 1) {
            const y = padding.top + chartHeight * line / 4;
            context.beginPath(); context.moveTo(padding.left, y); context.lineTo(width - padding.right, y); context.stroke();
            context.fillText(money(maxValue * (4 - line) / 4).replace('₹', ''), 2, y + 4);
        }
        const stepX = points.length > 1 ? chartWidth / (points.length - 1) : chartWidth;
        const coords = points.map((point, index) => ({
            x: padding.left + (points.length > 1 ? index * stepX : chartWidth / 2),
            y: padding.top + chartHeight - (point.value / maxValue) * chartHeight,
        }));
        context.beginPath();
        coords.forEach((point, index) => index ? context.lineTo(point.x, point.y) : context.moveTo(point.x, point.y));
        context.strokeStyle = '#1766cc'; context.lineWidth = 2.5; context.stroke();
        coords.forEach(point => { context.beginPath(); context.arc(point.x, point.y, 3.5, 0, Math.PI * 2); context.fillStyle = '#fff'; context.fill(); context.strokeStyle = '#1766cc'; context.lineWidth = 2; context.stroke(); });
        const labelIndexes = [...new Set([0, Math.floor((points.length - 1) / 2), points.length - 1])];
        labelIndexes.forEach(index => {
            const date = new Date(points[index].label);
            const label = Number.isNaN(date.valueOf()) ? String(points[index].label).slice(0, 10) : `${date.getDate()} ${date.toLocaleString('en-IN', { month: 'short' })}`;
            context.fillStyle = '#718191'; context.textAlign = index === 0 ? 'left' : index === points.length - 1 ? 'right' : 'center';
            context.fillText(label, coords[index].x, height - 5);
        });
    }

    function showModal(title, formMarkup, onSubmit) {
        modalContent.innerHTML = `<h2>${escapeHtml(title)}</h2>${formMarkup}`;
        const form = modalContent.querySelector('form');
        form.addEventListener('submit', async event => {
            event.preventDefault();
            const submit = form.querySelector('[type=submit]');
            submit.disabled = true;
            try {
                await onSubmit(form);
                modal.close();
                showToast('Changes saved.');
                await loadSection();
            } catch (error) {
                showToast(error.message, true);
            } finally {
                submit.disabled = false;
            }
        });
        modal.showModal();
    }

    function showInfoModal(title, contentMarkup) {
        modalContent.innerHTML = `<h2>${escapeHtml(title)}</h2>${contentMarkup}`;
        modal.showModal();
    }

    function productForm(product = {}) {
        const fields = [
            ['sku', 'SKU', 'text', true], ['name', 'Product name', 'text'], ['category', 'Category', 'text'],
            ['subcategory', 'Subcategory', 'text'], ['brand', 'Brand', 'text'], ['image', 'Primary image URL', 'url'],
            ['price', 'Sale price', 'number'], ['mrp', 'MRP', 'number'], ['discount', 'Discount %', 'number'],
            ['quantity', 'Opening stock', 'number'], ['barcode', 'Barcode', 'text'], ['weight', 'Weight (kg)', 'number'],
            ['color', 'Color', 'text'], ['size', 'Size', 'text'], ['tax_percent', 'Tax %', 'number'],
            ['return_policy', 'Return policy', 'text'],
        ];
        const input = (field) => `<label class="form-field">${escapeHtml(field[1])}<input name="${field[0]}" type="${field[2]}" ${field[3] ? 'required readonly' : 'required'} value="${escapeHtml(product[field[0]] ?? '')}" ${field[2] === 'number' ? 'step="0.01" min="0"' : ''}></label>`;
        return `<form class="modal-form"><div class="form-grid">${fields.map(input).join('')}
            <label class="form-field field-span">Description<textarea name="description" rows="3">${escapeHtml(product.description || '')}</textarea></label>
            <label class="form-field field-span">Additional image URLs, one per line<textarea name="image_urls" rows="2">${escapeHtml((product.image_urls || []).join('\n'))}</textarea></label>
            <label class="form-field">Dimensions (JSON)<input name="dimensions" value="${escapeHtml(JSON.stringify(product.dimensions || {}))}"></label>
            <label class="form-field">Specifications (JSON)<input name="specifications" value="${escapeHtml(JSON.stringify(product.specifications || {}))}"></label>
        </div><div class="modal-actions"><button class="button button-secondary" type="button" onclick="document.getElementById('supplierModal').close()">Cancel</button><button class="button button-primary" type="submit">Save as pending approval</button></div></form>`;
    }

    function productPayload(form) {
        const values = Object.fromEntries(new FormData(form).entries());
        values.image_urls = values.image_urls.split(/\r?\n/).map(value => value.trim()).filter(Boolean);
        for (const field of ['dimensions', 'specifications']) {
            try { values[field] = JSON.parse(values[field] || '{}'); } catch { throw new Error(`${field} must be valid JSON.`); }
        }
        return values;
    }

    async function loadProducts() {
        configureToolbar({ actionLabel: 'Add product', action: () => showModal('Add product', productForm(), async form => api('/products/', { method: 'POST', body: productPayload(form) })), statuses: ['DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'REJECTED', 'DISABLED'] });
        const params = new URLSearchParams();
        if (searchInput?.value) params.set('search', searchInput.value);
        if (statusFilter?.value) params.set('status', statusFilter.value);
        params.set('page', currentPage);
        const data = await api(`/products/?${params}`);
        content.innerHTML = renderTable([
            { label: 'Product', render: row => `<strong>${escapeHtml(row.name)}</strong><small class="table-subtext">${escapeHtml(row.sku)}</small>` },
            { label: 'Category', render: row => escapeHtml(row.category) },
            { label: 'Price', render: row => money(row.price) },
            { label: 'Stock', render: row => escapeHtml(row.quantity ?? 0) },
            { label: 'Status', render: row => statusBadge(row.status) },
            { label: 'Rejection reason', render: row => escapeHtml(row.rejection_reason || '—') },
            { label: 'Actions', render: row => `<div class="row-actions"><button class="button button-secondary button-small" data-edit-product="${escapeHtml(row.sku)}">Edit</button><button class="button button-danger button-small" data-delete-product="${escapeHtml(row.sku)}">Delete</button></div>` },
        ], data.results || []);
        addPagination(data, loadProducts);
    }

    async function loadInventory() {
        const params = new URLSearchParams();
        if (searchInput?.value) params.set('search', searchInput.value);
        if (statusFilter?.value) params.set('status', statusFilter.value);
        configureToolbar({ statuses: ['IN_STOCK', 'LOW_STOCK', 'OUT_OF_STOCK'] });
        params.set('page', currentPage);
        const rows = await api(`/inventory/?${params}`);
        content.innerHTML = renderTable([
            { label: 'SKU', key: 'sku' }, { label: 'Product', key: 'product_name' },
            { label: 'Quantity', key: 'quantity' }, { label: 'Status', render: row => statusBadge(row.status) },
            { label: 'Low stock at', render: row => escapeHtml(row.low_stock_threshold ?? 'Account default') },
            { label: 'Updated', render: row => dateText(row.updated_at) },
            { label: 'Action', render: row => `<div class="row-actions"><button class="button button-secondary button-small" data-stock-id="${row.id}" data-stock="${row.quantity}">Update stock</button><button class="button button-secondary button-small" data-inventory-history="${row.id}">History</button></div>` },
        ], rows.results || []);
        addPagination(rows, loadInventory);
    }

    async function loadOrders(shippingOnly = false) {
        configureToolbar({ statuses: ['NEW', 'CONFIRMED', 'PROCESSING', 'PACKED', 'SHIPPED', 'DELIVERED', 'CANCELLED'] });
        const params = new URLSearchParams();
        if (statusFilter?.value) params.set('status', statusFilter.value);
        if (searchInput?.value) params.set('search', searchInput.value);
        params.set('page', currentPage);
        const data = await api(`/orders/?${params}`);
        const rows = data.results || [];
        content.innerHTML = renderTable([
            { label: 'Order', render: row => `<strong>${escapeHtml(row.order_id)}</strong><small class="table-subtext">${dateText(row.date)}</small>` },
            { label: 'Products', render: row => row.items.map(item => `${escapeHtml(item.name)} × ${escapeHtml(item.quantity)}`).join('<br>') },
            { label: shippingOnly ? 'Courier' : 'Shipment', render: row => shippingOnly ? escapeHtml(row.courier_partner || 'Not assigned') : statusBadge(row.status) },
            { label: 'Tracking', render: row => escapeHtml(row.tracking_number || '—') },
            { label: 'Actions', render: row => `${orderActions(row)}${shippingOnly ? `<button class="button button-secondary button-small" data-shipping-id="${escapeHtml(row.order_id)}" data-courier="${escapeHtml(row.courier_partner)}" data-tracking="${escapeHtml(row.tracking_number)}" data-charges="${escapeHtml(row.shipping_charges)}" data-weight="${escapeHtml(row.package_weight)}" data-delivery="${escapeHtml(row.estimated_delivery || '')}">Shipping details</button>` : ''}` },
        ], rows);
        addPagination(data, () => loadOrders(shippingOnly));
    }

    function orderActions(row) {
        const next = { NEW: [['CONFIRMED', 'Accept'], ['CANCELLED', 'Reject']], CONFIRMED: [['PROCESSING', 'Processing'], ['CANCELLED', 'Reject']], PROCESSING: [['PACKED', 'Mark packed']], PACKED: [['SHIPPED', 'Add tracking / ship']] }[row.status] || [];
        if (!next.length) return '—';
        return `<div class="row-actions">${next.map(([status, label]) => `<button class="button ${status === 'CANCELLED' ? 'button-danger' : 'button-secondary'} button-small" data-order-id="${escapeHtml(row.order_id)}" data-order-status="${status}">${label}</button>`).join('')}</div>`;
    }

    async function loadReturns() {
        const rows = await api('/returns/');
        content.innerHTML = renderTable([
            { label: 'Order', key: 'order_id' }, { label: 'Product', key: 'product_name' },
            { label: 'Customer', render: row => escapeHtml(row.customer || 'Customer') },
            { label: 'Reason', key: 'reason' }, { label: 'Date', render: row => dateText(row.requested_at) },
            { label: 'Status', render: row => statusBadge(row.status) },
            { label: 'Action', render: row => row.status === 'RETURN_REQUESTED' ? `<div class="row-actions"><button class="button button-secondary button-small" data-return-id="${row.id}" data-return-status="APPROVED">Approve</button><button class="button button-danger button-small" data-return-id="${row.id}" data-return-status="REJECTED">Reject</button></div>` : '—' },
        ], rows);
    }

    async function loadEarnings() {
        const [data, payments] = await Promise.all([api('/earnings/'), api('/payments/')]);
        const cards = [
            ['Total sales', data.total_sales], ['Gross revenue', data.gross_revenue],
            ['Platform commission', data.platform_commission], ['Refunds', data.refund_amount],
            ['Shipping charges', data.shipping_charges], ['Net earnings', data.net_earnings],
            ['Pending settlement', data.pending_settlement], ['Available balance', data.available_balance],
            ['Withdrawn', data.withdrawn_amount],
        ];
        content.innerHTML = `<div class="metric-grid">${cards.map(([label, value]) => `<article class="metric-card"><span class="metric-label">${escapeHtml(label)}</span><strong class="metric-value">${money(value)}</strong></article>`).join('')}</div><h2 class="table-title">Settlement history</h2>${renderTable([
            { label: 'Payment ID', key: 'id' }, { label: 'Order', key: 'order_id' },
            { label: 'Gross', render: row => money(row.gross_amount) }, { label: 'Commission', render: row => money(row.commission) },
            { label: 'Net', render: row => money(row.net_amount) }, { label: 'Status', render: row => statusBadge(row.status) },
            { label: 'Settlement date', render: row => dateText(row.settlement_date) },
        ], payments.results || [])}`;
    }

    async function loadPayments() {
        const data = await api(`/payments/?page=${currentPage}`);
        content.innerHTML = renderTable([
            { label: 'Payment ID', key: 'id' }, { label: 'Order', key: 'order_id' },
            { label: 'Gross', render: row => money(row.gross_amount) }, { label: 'Commission', render: row => money(row.commission) },
            { label: 'Net amount', render: row => money(row.net_amount) }, { label: 'Status', render: row => statusBadge(row.status) },
            { label: 'Settlement date', render: row => dateText(row.settlement_date) },
        ], data.results || []);
        addPagination(data, loadPayments);
    }

    async function loadReviews() {
        const data = await api('/reviews/');
        const summary = data.summary || {};
        content.innerHTML = `<div class="review-summary"><article class="metric-card"><span class="metric-label">Average rating</span><strong class="metric-value">${Number(summary.average || 0).toFixed(1)} / 5</strong></article><article class="metric-card"><span class="metric-label">Total reviews</span><strong class="metric-value">${summary.total || 0}</strong></article><article class="metric-card star-counts">${[5,4,3,2,1].map(star => `<span>${star} star <strong>${summary.stars?.[star] || 0}</strong></span>`).join('')}</article></div>${renderTable([
            { label: 'Product', key: 'product' }, { label: 'SKU', key: 'sku' },
            { label: 'Customer', key: 'customer' }, { label: 'Rating', render: row => `${'★'.repeat(Number(row.rating) || 0)}${'☆'.repeat(5 - (Number(row.rating) || 0))}` },
            { label: 'Review', key: 'comment' }, { label: 'Date', render: row => dateText(row.date) },
        ], data.results || [])}`;
    }

    async function loadOffers() {
        configureToolbar({ actionLabel: 'Create offer', action: () => showOfferForm() });
        const data = await api(`/offers/?page=${currentPage}`);
        content.innerHTML = renderTable([
            { label: 'Offer', key: 'title' }, { label: 'SKU', key: 'sku' },
            { label: 'Type', render: row => escapeHtml(row.offer_type.replaceAll('_', ' ')) },
            { label: 'Coupon', render: row => escapeHtml(row.coupon_code || '—') },
            { label: 'Discount', render: row => `${escapeHtml(row.discount_percent)}%` },
            { label: 'Sale price', render: row => row.sale_price === null ? '—' : money(row.sale_price) },
            { label: 'Starts', render: row => dateText(row.starts_at) }, { label: 'Ends', render: row => dateText(row.ends_at) },
            { label: 'Status', render: row => statusBadge(row.active ? 'ACTIVE' : 'DISABLED') },
            { label: 'Action', render: row => `<button class="button button-danger button-small" data-delete-offer="${row.id}">Delete</button>` },
        ], data.results || []);
        addPagination(data, loadOffers);
    }

    function showOfferForm() {
        showModal('Create product offer', `<form class="modal-form"><div class="form-grid">
            <label class="form-field">Product SKU<input name="sku" required></label>
            <label class="form-field">Offer title<input name="title" required maxlength="160"></label>
            <label class="form-field">Offer type<select name="offer_type"><option value="PRODUCT_DISCOUNT">Product discount</option><option value="COUPON">Coupon</option><option value="PROMOTIONAL">Promotional offer</option><option value="FLASH_SALE">Flash sale</option></select></label>
            <label class="form-field">Discount %<input name="discount_percent" type="number" min="0.01" max="100" step="0.01" required></label>
            <label class="form-field">Optional sale price<input name="sale_price" type="number" min="0" step="0.01"></label>
            <label class="form-field">Coupon code<input name="coupon_code" maxlength="40"></label>
            <label class="form-field">Starts at<input name="starts_at" type="datetime-local"></label>
            <label class="form-field">Ends at<input name="ends_at" type="datetime-local"></label>
        </div><div class="modal-actions"><button class="button button-primary" type="submit">Save offer</button></div></form>`, async form => {
            const values = Object.fromEntries(new FormData(form).entries());
            if (values.starts_at) values.starts_at = new Date(values.starts_at).toISOString();
            else delete values.starts_at;
            if (values.ends_at) values.ends_at = new Date(values.ends_at).toISOString();
            else delete values.ends_at;
            await api('/offers/', { method: 'POST', body: values });
        });
    }

    async function loadNotifications() {
        const data = await api('/notifications/');
        const count = document.getElementById('notificationCount');
        if (count) { count.textContent = data.unread_count; count.hidden = !data.unread_count; }
        configureToolbar({ actionLabel: 'Mark all as read', action: async () => {
            await api('/notifications/', { method: 'POST', body: {} });
            showToast('Notifications marked as read.');
            await loadNotifications();
        } });
        content.innerHTML = data.results.length ? `<div class="notification-list">${data.results.map(item => `<article class="notification-item ${item.read_at ? '' : 'is-unread'}"><span class="notification-mark"></span><div><strong>${escapeHtml(item.title)}</strong><p>${escapeHtml(item.message)}</p><small>${dateText(item.created_at)} · ${escapeHtml(item.notification_type.replaceAll('_', ' '))}</small></div>${item.read_at ? '' : `<button class="button button-secondary button-small" data-read-notification="${item.id}">Mark read</button>`}</article>`).join('')}</div>` : renderEmpty('All caught up', 'New order, verification, and payment notices will appear here.');
    }

    async function loadAnalytics() {
        const data = await api('/analytics/');
        const monthly = (data.monthly || []).map(row => ({ label: row.month, value: Number(row.revenue) }));
        content.innerHTML = `<div class="analytics-panels"><article class="panel chart-panel"><div class="panel-heading"><div><h2>Revenue overview</h2><p>Monthly revenue this year</p></div></div><canvas id="revenueChart" height="230"></canvas><p class="empty-state" id="revenueEmpty" hidden>No revenue data available yet.</p></article><article class="panel"><div class="panel-heading"><div><h2>Low stock</h2><p>Items at or below account threshold</p></div><strong class="metric-value">${data.low_stock || 0}</strong></div></article></div><h2 class="table-title">Best-selling products</h2>${renderTable([
            { label: 'Product', render: row => escapeHtml(row.product__name) },
            { label: 'SKU', render: row => escapeHtml(row.product__sku) },
            { label: 'Units sold', render: row => escapeHtml(row.units) },
            { label: 'Revenue', render: row => money(row.revenue) },
        ], data.top_products || [])}<h2 class="table-title">Sales by day</h2>${renderTable([
            { label: 'Date', render: row => dateText(row.day) }, { label: 'Revenue', render: row => money(row.revenue) }, { label: 'Orders', key: 'orders' },
        ], data.daily || [])}`;
        renderLineChart(document.getElementById('revenueChart'), monthly, 'revenueEmpty');
    }

    async function loadStore() {
        const data = await api('/store/');
        content.innerHTML = `<form class="store-form" id="storeForm"><div class="form-grid">
            ${[['store_name','Store name'],['business_email','Business email'],['business_phone','Business phone'],['city','City'],['state','State'],['pincode','Pincode'],['address','Business address'],['pickup_address','Pickup address'],['return_address','Return address'],['description','Store description']].map(([name,label]) => `<label class="form-field">${label}${name.includes('address') || name === 'description' ? `<textarea name="${name}" rows="3">${escapeHtml(data[name] || '')}</textarea>` : `<input name="${name}" value="${escapeHtml(data[name] || '')}" ${name === 'business_email' ? 'type="email"' : ''}>`}</label>`).join('')}
            <label class="form-field">Store logo<input name="logo" type="file" accept=".png,.jpg,.jpeg,.webp"></label><label class="form-field">Store banner<input name="banner" type="file" accept=".png,.jpg,.jpeg,.webp"></label>
        </div><div class="form-actions"><button class="button button-primary" type="submit">Save changes</button></div></form>`;
        document.getElementById('storeForm').addEventListener('submit', async event => {
            event.preventDefault();
            try {
                await api('/store/', { method: 'PUT', body: new FormData(event.currentTarget) });
                showToast('Store details saved.');
            } catch (error) { showToast(error.message, true); }
        });
    }

    async function loadProfile() {
        const [profile, onboarding, settings] = await Promise.all([api('/profile/'), api('/onboarding/'), api('/settings/')]);
        const bank = onboarding.bank_account || {};
        content.innerHTML = `<form class="store-form" id="profileForm"><div class="form-grid">
            ${[['name','Full name',profile.name],['email','Email',profile.email],['phone','Phone',profile.phone]].map(([name,label,value]) => `<label class="form-field">${label}<input name="${name}" value="${escapeHtml(value)}" ${name === 'email' ? 'type="email"' : ''} required></label>`).join('')}
            ${[['account_holder_name','Account holder',bank.account_holder_name],['bank_name','Bank name',bank.bank_name],['account_number','Account number',bank.account_number],['ifsc_code','IFSC code',bank.ifsc_code],['upi_id','UPI ID',bank.upi_id]].map(([name,label,value]) => `<label class="form-field">${label}<input name="${name}" value="${escapeHtml(value || '')}"></label>`).join('')}
            </div><div class="form-actions"><button class="button button-primary" type="submit">Save profile and bank details</button></div></form>
            <form class="panel preferences-form" id="preferencesForm"><div class="panel-heading"><div><h2>Notification preferences</h2><p>Choose which supplier events should generate notifications.</p></div></div><div class="preference-grid">
                ${[['notify_orders','New orders'],['notify_products','Product reviews'],['notify_payments','Payments'],['notify_reviews','Customer reviews']].map(([name,label]) => `<label class="consent-field"><input type="checkbox" name="${name}" ${settings[name] ? 'checked' : ''}><span>${label}</span></label>`).join('')}
                <label class="form-field">Low-stock threshold<input name="low_stock_threshold" type="number" min="0" value="${escapeHtml(settings.low_stock_threshold)}"></label>
            </div><div class="form-actions"><button class="button button-primary" type="submit">Save preferences</button></div></form>
            <form class="panel password-form" id="passwordForm"><div class="panel-heading"><div><h2>Change password</h2><p>Use a unique password of at least 8 characters.</p></div></div><div class="form-grid">
                <label class="form-field">Current password<input name="current_password" type="password" required autocomplete="current-password"></label>
                <label class="form-field">New password<input name="new_password" type="password" required minlength="8" autocomplete="new-password"></label>
                <label class="form-field">Confirm new password<input name="confirm_password" type="password" required minlength="8" autocomplete="new-password"></label>
            </div><div class="form-actions"><button class="button button-secondary" type="submit">Update password</button></div></form>
            <p class="page-subtitle">Verification: ${statusBadge(profile.verification_status)}</p>`;
        document.getElementById('profileForm').addEventListener('submit', async event => {
            event.preventDefault();
            const values = Object.fromEntries(new FormData(event.currentTarget).entries());
            try {
                await api('/profile/', { method: 'PUT', body: { name: values.name, email: values.email, phone: values.phone } });
                await api('/onboarding/', { method: 'POST', body: {
                    account_holder_name: values.account_holder_name, bank_name: values.bank_name,
                    account_number: values.account_number, ifsc_code: values.ifsc_code, upi_id: values.upi_id,
                } });
                showToast('Profile and bank details saved.');
            } catch (error) { showToast(error.message, true); }
        });
        document.getElementById('preferencesForm').addEventListener('submit', async event => {
            event.preventDefault();
            const form = event.currentTarget;
            const preferences = Object.fromEntries(['notify_orders', 'notify_products', 'notify_payments', 'notify_reviews'].map(name => [name, form.elements[name].checked]));
            preferences.low_stock_threshold = form.elements.low_stock_threshold.value;
            try { await api('/settings/', { method: 'PUT', body: preferences }); showToast('Preferences saved.'); }
            catch (error) { showToast(error.message, true); }
        });
        document.getElementById('passwordForm').addEventListener('submit', async event => {
            event.preventDefault();
            const values = Object.fromEntries(new FormData(event.currentTarget).entries());
            try { await api('/password/', { method: 'POST', body: values }); event.currentTarget.reset(); showToast('Password updated.'); }
            catch (error) { showToast(error.message, true); }
        });
    }

    async function loadVerification() {
        const data = await api('/verification/');
        const documents = data.documents || [];
        content.innerHTML = `<div class="verification-summary"><article class="metric-card"><span class="metric-label">Verification status</span><strong class="metric-value">${statusBadge(data.profile.verification_status)}</strong></article>${data.profile.rejection_reason ? `<article class="verification-banner is-error"><strong>Reason</strong><span>${escapeHtml(data.profile.rejection_reason)}</span></article>` : ''}</div><div class="verification-documents">${documents.map(document => `<article class="document-row"><div><strong>${escapeHtml(document.document_type.replaceAll('_', ' '))}</strong><small>Uploaded ${dateText(document.uploaded_at)}</small></div><a href="${escapeHtml(document.download_url)}">Download document</a></article>`).join('') || renderEmpty('No documents submitted', 'Complete supplier onboarding to submit your KYC documents.')}</div><p class="form-actions"><a class="button button-primary" href="/supplier/onboarding/">Update verification details</a></p>`;
    }

    async function loadSection() {
        if (!content) return;
        content.innerHTML = '<div class="loading-state">Loading…</div>';
        try {
            const loaders = {
                products: loadProducts, inventory: loadInventory, orders: () => loadOrders(false), shipping: () => loadOrders(true),
                returns: loadReturns, earnings: loadEarnings, payments: loadPayments, reviews: loadReviews,
                offers: loadOffers, analytics: loadAnalytics, notifications: loadNotifications,
                store: loadStore, settings: loadProfile, verification: loadVerification,
            };
            if (loaders[section]) await loaders[section]();
        } catch (error) {
            content.innerHTML = renderEmpty('Could not load this section', error.message);
        }
    }

    async function initializeOnboarding() {
        const form = document.getElementById('onboardingForm');
        if (!form) return;
        let currentStep = 0;
        const steps = [...form.querySelectorAll('.onboarding-step')];
        const stepLinks = [...document.querySelectorAll('[data-step-link]')];
        const previousButton = document.getElementById('previousStep');
        const nextButton = document.getElementById('nextStep');
        const submitButton = document.getElementById('submitOnboarding');

        function showStep(index) {
            currentStep = index;
            steps.forEach((step, position) => step.classList.toggle('is-visible', position === index));
            stepLinks.forEach((link, position) => {
                link.classList.toggle('is-current', position === index);
                link.classList.toggle('is-complete', position < index);
            });
            previousButton.disabled = index === 0;
            nextButton.hidden = index === steps.length - 1;
            submitButton.hidden = index !== steps.length - 1;
            document.getElementById('stepCounter').textContent = `Step ${index + 1} of ${steps.length}`;
            document.getElementById('stepProgress').style.width = `${((index + 1) / steps.length) * 100}%`;
        }

        function validateStep(index) {
            const fields = [...steps[index].querySelectorAll('input,select,textarea')].filter(field => field.type !== 'file' || field.required);
            for (const field of fields) {
                if (!field.checkValidity()) { field.reportValidity(); return false; }
            }
            return true;
        }

        nextButton.addEventListener('click', () => { if (validateStep(currentStep)) showStep(Math.min(currentStep + 1, steps.length - 1)); });
        previousButton.addEventListener('click', () => showStep(Math.max(currentStep - 1, 0)));
        stepLinks.forEach(link => link.addEventListener('click', () => {
            const destination = Number(link.dataset.stepLink);
            if (destination <= currentStep || validateStep(currentStep)) showStep(destination);
        }));

        try {
            const data = await api('/onboarding/');
            if (data.profile.rejection_reason) document.getElementById('rejectionReason').textContent = data.profile.rejection_reason;
            const initial = { ...data.business, ...data.bank_account };
            Object.entries(initial).forEach(([name, value]) => {
                const field = form.elements.namedItem(name);
                if (field && field.type !== 'file' && value !== null) field.value = value;
            });
            const existingDocuments = new Set((data.documents || []).map(item => item.document_type));
            const fileMap = { kyc_document: 'KYC_DOCUMENT', business_proof: 'BUSINESS_PROOF', address_proof: 'ADDRESS_PROOF' };
            Object.entries(fileMap).forEach(([name, type]) => { if (existingDocuments.has(type)) form.elements.namedItem(name).required = false; });
            const message = document.getElementById('onboardingNotice');
            if (data.profile.verification_status === 'UNDER_REVIEW' && message) message.hidden = false;
        } catch (error) {
            showToast(error.message, true);
        }

        form.addEventListener('submit', async event => {
            event.preventDefault();
            if (!validateStep(currentStep) || !form.elements.confirm_details.checkValidity()) {
                form.elements.confirm_details.reportValidity();
                return;
            }
            submitButton.disabled = true;
            submitButton.textContent = 'Submitting…';
            const payload = new FormData(form);
            payload.set('submit', 'true');
            try {
                const result = await api('/onboarding/', { method: 'POST', body: payload });
                showToast('Your supplier account has been submitted for verification.');
                const heading = document.querySelector('.onboarding-heading');
                if (heading) heading.insertAdjacentHTML('beforeend', `<span class="status-badge status-under_review">${escapeHtml(result.profile.verification_status)}</span>`);
            } catch (error) {
                showToast(error.message, true);
            } finally {
                submitButton.disabled = false;
                submitButton.textContent = 'Submit for verification';
            }
        });
        showStep(0);
    }

    async function initializeActions() {
        const contentNode = document.getElementById('sectionContent');
        if (contentNode) contentNode.addEventListener('click', async event => {
            const editProduct = event.target.closest('[data-edit-product]');
            const deleteProduct = event.target.closest('[data-delete-product]');
            const stockButton = event.target.closest('[data-stock-id]');
            const orderButton = event.target.closest('[data-order-id]');
            const returnButton = event.target.closest('[data-return-id]');
            const offerButton = event.target.closest('[data-delete-offer]');
            const readButton = event.target.closest('[data-read-notification]');
            const historyButton = event.target.closest('[data-inventory-history]');
            const shippingButton = event.target.closest('[data-shipping-id]');
            try {
                if (editProduct) {
                    const product = await api(`/products/${encodeURIComponent(editProduct.dataset.editProduct)}/`);
                    showModal('Edit product', productForm(product), async form => api(`/products/${encodeURIComponent(product.sku)}/`, { method: 'PUT', body: productPayload(form) }));
                } else if (deleteProduct && window.confirm('Delete this product and its inventory?')) {
                    await api(`/products/${encodeURIComponent(deleteProduct.dataset.deleteProduct)}/`, { method: 'DELETE' });
                    showToast('Product deleted.'); await loadSection();
                } else if (stockButton) {
                    const quantity = window.prompt('Enter the new stock quantity:', stockButton.dataset.stock);
                    if (quantity !== null) { await api(`/inventory/${stockButton.dataset.stockId}/`, { method: 'PUT', body: { quantity, reason: 'Supplier stock update' } }); showToast('Stock updated.'); await loadSection(); }
                } else if (historyButton) {
                    const data = await api(`/inventory/${historyButton.dataset.inventoryHistory}/`);
                    showInfoModal('Stock history', renderTable([
                        { label: 'Change', key: 'quantity_change' },
                        { label: 'Reason', key: 'reason' },
                        { label: 'Date', render: row => dateText(row.created_at) },
                    ], data.history || []));
                } else if (shippingButton) {
                    const orderId = shippingButton.dataset.shippingId;
                    showModal('Shipping details', `<form class="modal-form"><div class="form-grid">
                        <label class="form-field">Courier partner<input name="courier_partner" value="${escapeHtml(shippingButton.dataset.courier)}"></label>
                        <label class="form-field">Tracking number<input name="tracking_number" value="${escapeHtml(shippingButton.dataset.tracking)}"></label>
                        <label class="form-field">Shipping charges<input name="shipping_charges" type="number" min="0" step="0.01" value="${escapeHtml(shippingButton.dataset.charges)}"></label>
                        <label class="form-field">Package weight (kg)<input name="package_weight" type="number" min="0" step="0.001" value="${escapeHtml(shippingButton.dataset.weight)}"></label>
                        <label class="form-field">Estimated delivery<input name="estimated_delivery" type="date" value="${escapeHtml(shippingButton.dataset.delivery)}"></label>
                    </div><div class="modal-actions"><button class="button button-primary" type="submit">Save shipping</button></div></form>`, async form => {
                        await api(`/orders/${encodeURIComponent(orderId)}/`, { method: 'PUT', body: Object.fromEntries(new FormData(form).entries()) });
                    });
                } else if (orderButton) {
                    const payload = { status: orderButton.dataset.orderStatus };
                    if (payload.status === 'SHIPPED') {
                        const tracking = window.prompt('Enter tracking number:');
                        if (!tracking) return;
                        payload.tracking_number = tracking;
                    }
                    await api(`/orders/${encodeURIComponent(orderButton.dataset.orderId)}/`, { method: 'PUT', body: payload });
                    showToast('Order status updated.'); await loadSection();
                } else if (returnButton) {
                    await api(`/returns/${returnButton.dataset.returnId}/`, { method: 'POST', body: { status: returnButton.dataset.returnStatus } });
                    showToast('Return updated.'); await loadSection();
                } else if (offerButton && window.confirm('Delete this offer?')) {
                    await api(`/offers/${offerButton.dataset.deleteOffer}/`, { method: 'DELETE' });
                    showToast('Offer deleted.'); await loadSection();
                } else if (readButton) {
                    await api(`/notifications/${readButton.dataset.readNotification}/read/`, { method: 'POST', body: {} });
                    await loadSection();
                }
            } catch (error) { showToast(error.message, true); }
        });

        if (searchInput) searchInput.addEventListener('input', () => {
            window.clearTimeout(searchTimer);
            currentPage = 1;
            searchTimer = window.setTimeout(loadSection, 250);
        });
        if (statusFilter) statusFilter.addEventListener('change', () => { currentPage = 1; loadSection(); });
    }

    function initializeNavigation() {
        const sidebar = document.getElementById('supplierSidebar');
        const scrim = document.getElementById('supplierScrim');
        const menu = document.getElementById('menuToggle');
        const closeMenu = () => { sidebar?.classList.remove('is-open'); scrim?.classList.remove('is-visible'); menu?.setAttribute('aria-expanded', 'false'); };
        menu?.addEventListener('click', () => {
            const open = sidebar.classList.toggle('is-open');
            scrim.classList.toggle('is-visible', open);
            menu.setAttribute('aria-expanded', String(open));
        });
        scrim?.addEventListener('click', closeMenu);
        document.getElementById('supplierLogout')?.addEventListener('click', async () => {
            try { await fetch(`${window.location.origin}/api/auth/logout/`, { method: 'POST', credentials: 'same-origin' }); } catch { /* Clear the local shell even if the server is offline. */ }
            localStorage.removeItem('token');
            localStorage.removeItem('loggedInUser');
            window.location.assign('/supplier/access-required/');
        });
        if (sidebar) {
            api('/notifications/').then(data => {
                const badge = document.getElementById('notificationCount');
                if (badge) { badge.textContent = data.unread_count; badge.hidden = !data.unread_count; }
            }).catch(() => {});
        }
    }

    function initializeAccessForm() {
        const form = document.getElementById('supplierLoginForm');
        if (!form) return;
        form.addEventListener('submit', async event => {
            event.preventDefault();
            const error = document.getElementById('supplierLoginError');
            const button = form.querySelector('[type=submit]');
            button.disabled = true;
            error.textContent = '';
            try {
                const response = await fetch(`${window.location.origin}/api/auth/login/`, {
                    method: 'POST', credentials: 'same-origin',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(Object.fromEntries(new FormData(form).entries())),
                });
                const data = await response.json();
                if (!response.ok || !data.success) throw new Error(data.error || 'Sign in failed.');
                if (data.user?.userType !== 'supplier') throw new Error('This account is not registered as a supplier.');
                localStorage.setItem('token', data.token);
                localStorage.setItem('loggedInUser', JSON.stringify(data.user));
                const target = data.user.supplierStatus === 'APPROVED' ? '/supplier/dashboard/' : '/supplier/onboarding/';
                window.location.assign(target);
            } catch (loginError) {
                error.textContent = loginError.message;
            } finally {
                button.disabled = false;
            }
        });
    }

    document.addEventListener('DOMContentLoaded', () => {
        initializeNavigation();
        initializeActions();
        initializeOnboarding();
        initializeAccessForm();
        if (section === 'dashboard') loadDashboard();
        else loadSection();
    });
})();