frappe.ui.form.on("Booking", {
    refresh(frm) {
        frm.set_indicator_formatter("status", (doc) => {
            if (doc.status === "Confirmed") return "green";
            if (doc.status === "Pending Payment") return "orange";
            if (doc.status === "Completed") return "blue";
            if (doc.status === "Cancelled") return "red";
            return "grey";
        });

        if (!frm.is_new()) {
            frm.add_custom_button("View Schedule", () => {
                frappe.set_route("Form", "Schedule", frm.doc.schedule);
            });
        }

        if (frm.doc.docstatus === 1 && frm.doc.status !== "Cancelled") {
            frm.add_custom_button("Record Payment", () => show_payment_dialog(frm), __("Actions"));
        }

        if (frm.doc.docstatus === 1) {
            frappe.db.get_value("Ticket", { booking: frm.doc.name }, "name").then((r) => {
                const ticket_name = r.message && r.message.name;
                if (ticket_name) {
                    frm.add_custom_button(
                        "View Ticket",
                        () => frappe.set_route("Form", "Ticket", ticket_name),
                        __("Actions")
                    );
                } else if (frm.doc.status === "Confirmed") {
                    frm.add_custom_button("Issue Ticket", () => issue_ticket(frm), __("Actions"));
                }
            });
        }

        if (frm.doc.docstatus === 1 && frm.doc.status !== "Cancelled") {
            frm.add_custom_button("Cancel Booking", () => cancel_booking(frm), __("Actions"));
        }
    },

    schedule(frm) {
        if (frm.doc.schedule) {
            frappe.db.get_value("Schedule", frm.doc.schedule, ["fare", "available_seats"]).then((r) => {
                if (r.message) {
                    frappe.show_alert(
                        `Fare: ₹${r.message.fare} | Available Seats: ${r.message.available_seats}`
                    );
                }
            });
        }
    }
});

function show_payment_dialog(frm) {
    const dialog = new frappe.ui.Dialog({
        title: __("Record Payment"),
        fields: [
            {
                fieldname: "payment_method",
                fieldtype: "Select",
                label: __("Payment Method"),
                options: "Card\nUPI\nNet Banking\nWallet\nCash",
                reqd: 1,
                default: "Cash",
                onchange() {
                    dialog.set_df_property(
                        "transaction_id",
                        "reqd",
                        dialog.get_value("payment_method") !== "Cash"
                    );
                },
            },
            { fieldname: "transaction_id", fieldtype: "Data", label: __("Transaction ID") },
            {
                fieldname: "amount",
                fieldtype: "Currency",
                label: __("Amount"),
                default: frm.doc.amount,
                read_only: 1,
            },
        ],
        primary_action_label: __("Record Payment"),
        primary_action(values) {
            frappe.call({
                method: "bus_booking.api.payment.create_payment",
                args: {
                    booking: frm.doc.name,
                    payment_method: values.payment_method,
                    amount: values.amount,
                    transaction_id: values.transaction_id,
                },
                freeze: true,
                callback(r) {
                    if (r.message && r.message.success) {
                        dialog.hide();
                        frappe.show_alert({ message: r.message.message, indicator: "green" });
                        frappe.set_route("Form", "Payment", r.message.data.name);
                    }
                },
            });
        },
    });
    dialog.show();
}

function issue_ticket(frm) {
    frappe.call({
        method: "bus_booking.api.ticket.issue_ticket",
        args: { booking: frm.doc.name },
        freeze: true,
        callback(r) {
            if (r.message && r.message.success) {
                frappe.show_alert({ message: r.message.message, indicator: "green" });
                frappe.set_route("Form", "Ticket", r.message.data.name);
            }
        },
    });
}

function cancel_booking(frm) {
    frappe.prompt(
        [{ fieldname: "reason", fieldtype: "Small Text", label: __("Cancellation Reason") }],
        (values) => {
            frappe.confirm(__("Are you sure you want to cancel this Booking?"), () => {
                frappe.call({
                    method: "bus_booking.api.booking.cancel_booking",
                    args: { name: frm.doc.name, reason: values.reason },
                    freeze: true,
                    callback(r) {
                        if (r.message && r.message.success) {
                            frappe.show_alert({ message: r.message.message, indicator: "green" });
                            frm.reload_doc();
                        }
                    },
                });
            });
        },
        __("Cancel Booking"),
        __("Cancel Booking")
    );
}

frappe.ui.form.on("Booking Seat", {
    fare(frm) {
        frm.trigger("recalculate_preview");
    },
    seats_remove(frm) {
        frm.trigger("recalculate_preview");
    },
    recalculate_preview(frm) {
        let total = 0;
        (frm.doc.seats || []).forEach((row) => {
            if (row.status !== "Cancelled") {
                total += flt(row.fare);
            }
        });
        frm.dashboard.set_headline(`Estimated Fare Total: ₹${total.toFixed(2)}`);
    }
});
