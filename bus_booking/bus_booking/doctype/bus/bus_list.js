frappe.listview_settings["Bus"] = {
    get_indicator(doc) {
        const map = {
            Active: "green",
            "Under Maintenance": "orange",
        };
        return [__(doc.status), map[doc.status] || "red", `status,=,${doc.status}`];
    },
};
