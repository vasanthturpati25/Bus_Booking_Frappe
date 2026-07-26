frappe.ui.form.on("Bus", {
    refresh(frm) {
        frm.set_indicator_formatter("status", (doc) => {
            if (doc.status === "Active") return "green";
            if (doc.status === "Under Maintenance") return "orange";
            return "red";
        });

        if (!frm.is_new()) {
            frm.add_custom_button("View Schedules", () => {
                frappe.set_route("List", "Schedule", { bus: frm.doc.name });
            });
        }
    },

    bus_type(frm) {
        if (frm.doc.bus_type && !frm.doc.capacity) {
            frappe.db.get_value("Bus Type", frm.doc.bus_type, "default_seat_layout").then((r) => {
                if (r.message && r.message.default_seat_layout) {
                    frappe.show_alert(`Tip: This Bus Type typically uses a ${r.message.default_seat_layout} layout.`);
                }
            });
        }
    }
});
