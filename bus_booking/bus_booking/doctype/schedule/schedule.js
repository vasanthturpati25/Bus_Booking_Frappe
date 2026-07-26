frappe.ui.form.on("Schedule", {
    refresh(frm) {
        frm.set_indicator_formatter("status", (doc) => {
            if (doc.status === "Scheduled") return "blue";
            if (doc.status === "In Progress") return "orange";
            if (doc.status === "Completed") return "green";
            return "red";
        });

        if (!frm.is_new()) {
            frm.add_custom_button("View Bookings", () => {
                frappe.set_route("List", "Booking", { schedule: frm.doc.name });
            });
        }

        if (frm.doc.available_seats !== undefined) {
            frm.dashboard.add_indicator(
                __("Available Seats: {0} / {1}", [frm.doc.available_seats, frm.doc.total_seats]),
                frm.doc.available_seats > 0 ? "green" : "red"
            );
        }
    },

    bus(frm) {
        if (frm.doc.bus) {
            frappe.db.get_value("Bus", frm.doc.bus, "capacity").then((r) => {
                if (r.message && r.message.capacity) {
                    frappe.show_alert(`This bus has a capacity of ${r.message.capacity} seats.`);
                }
            });
        }
    },

    route(frm) {
        if (frm.doc.route) {
            frappe.db.get_value("Route", frm.doc.route, ["distance", "duration"]).then((r) => {
                if (r.message && r.message.duration && frm.doc.departure_time && !frm.doc.arrival_time) {
                    const departure = frappe.datetime.str_to_obj(frm.doc.departure_time);
                    const arrival = new Date(departure.getTime() + r.message.duration * 1000);
                    frm.set_value("arrival_time", frappe.datetime.obj_to_str(arrival));
                }
            });
        }
    }
});
