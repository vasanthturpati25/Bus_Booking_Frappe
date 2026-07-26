frappe.listview_settings["Booking"] = {
    get_indicator(doc) {
        const map = {
            Confirmed: "green",
            "Pending Payment": "orange",
            Completed: "blue",
            Cancelled: "red",
        };
        return [__(doc.status), map[doc.status] || "grey", `status,=,${doc.status}`];
    },
};
