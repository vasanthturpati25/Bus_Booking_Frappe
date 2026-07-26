(function () {
    // Frappe's own request.js calls frappe.app.handle_session_expired() /
    // frappe.app.redirect_to_login() whenever a response comes back with
    // session_expired:1, or on a 401/403 that looks like an expired
    // session (see frappe/public/js/frappe/request.js). frappe.app is only
    // ever instantiated by frappe/desk.js (frappe.app = new
    // frappe.Application()), which this lightweight website bundle never
    // loads. Without this shim, that call throws "Cannot read properties
    // of undefined" and silently kills the rest of request.js's error
    // handling — including our own CSRFTokenError handler below — leaving
    // the page just doing nothing with no dialog at all.
    frappe.app = frappe.app || {};
    frappe.app.handle_session_expired = frappe.app.handle_session_expired || function () {
        frappe.app.redirect_to_login();
    };
    frappe.app.redirect_to_login = frappe.app.redirect_to_login || function () {
        window.location.href = "/booking/login?redirect-to=" + encodeURIComponent(
            window.location.pathname + window.location.search
        );
    };

    // Safety net for CSRFTokenError ("Invalid Request"). If a page's embedded
    // CSRF token is ever stale relative to the session (e.g. multiple tabs
    // racing right after login, or a long-idle tab outliving a server
    // restart), silently reload once to pick up a fresh token instead of
    // showing the customer a raw error dialog. A sessionStorage guard stops
    // a reload loop if the failure is not actually token staleness.
    frappe.request.on_error("CSRFTokenError", function () {
        const guard_key = "bb_csrf_retry_at";
        const last_retry = sessionStorage.getItem(guard_key);
        const now = Date.now();

        if (last_retry && now - parseInt(last_retry, 10) < 5000) {
            // Already retried very recently — avoid a reload loop.
            frappe.msgprint(
                "Your session needs a refresh. Please reload the page and try again."
            );
            return;
        }

        sessionStorage.setItem(guard_key, String(now));
        window.location.reload();
    });

    // Logout links point at a real <a href> only so they work with no JS;
    // hijack the click to call logout via frappe.call and land somewhere
    // friendly, instead of navigating the whole tab to the raw JSON API
    // response.
    document.addEventListener("click", (e) => {
        const link = e.target.closest(".bb-logout-link");
        if (!link) return;

        e.preventDefault();
        frappe.call({
            method: "logout",
            callback() {
                window.location = "/booking";
            },
        });
    });
})();
