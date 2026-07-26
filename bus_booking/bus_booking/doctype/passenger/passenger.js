frappe.ui.form.on("Passenger", {
    refresh(frm) {
        if (!frm.is_new()) {
            frm.add_custom_button("View Bookings", () => {
                frappe.set_route("List", "Booking", { passenger: frm.doc.name });
            });
        }
    },

    first_name(frm) {
        update_full_name(frm);
    },

    last_name(frm) {
        update_full_name(frm);
    }
});

function update_full_name(frm) {
    const parts = [frm.doc.first_name, frm.doc.last_name].filter(Boolean);
    frm.set_value("full_name", parts.join(" "));
}
