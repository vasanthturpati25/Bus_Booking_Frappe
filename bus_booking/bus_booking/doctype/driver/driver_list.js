frappe.listview_settings["Driver"] = {
    get_indicator(doc) {
        const map = {
            Active: "green",
            "On Leave": "orange",
        };
        return [__(doc.status), map[doc.status] || "red", `status,=,${doc.status}`];
    },
};
