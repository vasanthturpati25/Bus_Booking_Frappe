frappe.ui.form.on("Route", {
    refresh(frm) {
        if (!frm.is_new()) {
            frm.add_custom_button("View Schedules", () => {
                frappe.set_route("List", "Schedule", { route: frm.doc.name });
            });
        }
    },

    source(frm) {
        frm.set_query("destination", () => ({
            filters: { name: ["!=", frm.doc.source] }
        }));
    },

    destination(frm) {
        frm.set_query("source", () => ({
            filters: { name: ["!=", frm.doc.destination] }
        }));
    }
});

frappe.ui.form.on("Route Stop", {
    bus_stop(frm, cdt, cdn) {
        const row = locals[cdt][cdn];
        if (row.bus_stop && (row.bus_stop === frm.doc.source || row.bus_stop === frm.doc.destination)) {
            frappe.msgprint("This stop is already the Source or Destination.");
            frappe.model.set_value(cdt, cdn, "bus_stop", "");
        }
    }
});
