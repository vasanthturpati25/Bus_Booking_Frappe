frappe.listview_settings["Payment"] = {
    get_indicator(doc) {
        const map = {
            Success: "green",
            Pending: "orange",
            Refunded: "blue",
        };
        return [__(doc.payment_status), map[doc.payment_status] || "red", `payment_status,=,${doc.payment_status}`];
    },
};
