frappe.listview_settings["Schedule"] = {
    get_indicator(doc) {
        const map = {
            Scheduled: "blue",
            "In Progress": "orange",
            Completed: "green",
        };
        return [__(doc.status), map[doc.status] || "red", `status,=,${doc.status}`];
    },
};
