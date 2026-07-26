frappe.listview_settings["Ticket"] = {
    get_indicator(doc) {
        const map = {
            Issued: "green",
            Used: "blue",
        };
        return [__(doc.ticket_status), map[doc.ticket_status] || "red", `ticket_status,=,${doc.ticket_status}`];
    },
};
