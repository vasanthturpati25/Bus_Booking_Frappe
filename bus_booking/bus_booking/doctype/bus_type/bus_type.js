frappe.ui.form.on("Bus Type", {
    refresh(frm) {
        if (!frm.is_new()) {
            frm.add_custom_button("View Buses", () => {
                frappe.set_route("List", "Bus", { bus_type: frm.doc.name });
            });
        }
    },

    bus_type_name(frm) {
        if (frm.doc.bus_type_name) {
            frm.set_value("bus_type_name", frm.doc.bus_type_name.trim());
        }
    }
});
