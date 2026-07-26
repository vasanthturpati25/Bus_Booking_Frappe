frappe.listview_settings["Conductor"] = {
    get_indicator(doc) {
        const map = {
            Active: "green",
            "On Leave": "orange",
        };
        return [__(doc.status), map[doc.status] || "red", `status,=,${doc.status}`];
    },
};
