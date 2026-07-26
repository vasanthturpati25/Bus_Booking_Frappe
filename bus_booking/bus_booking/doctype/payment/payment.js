frappe.ui.form.on("Payment", {
    refresh(frm) {
        frm.set_indicator_formatter("payment_status", (doc) => {
            if (doc.payment_status === "Success") return "green";
            if (doc.payment_status === "Pending") return "orange";
            if (doc.payment_status === "Refunded") return "blue";
            return "red";
        });

        if (!frm.is_new()) {
            frm.add_custom_button("View Booking", () => {
                frappe.set_route("Form", "Booking", frm.doc.booking);
            });
        }

        if (frm.doc.docstatus === 0 && frm.doc.payment_status === "Pending") {
            frm.add_custom_button("Verify", () => show_verify_dialog(frm));
        }

        if (frm.doc.payment_status === "Success") {
            frm.add_custom_button("Refund", () => refund_payment(frm));
        }
    },

    booking(frm) {
        if (frm.doc.booking) {
            frappe.db.get_value("Booking", frm.doc.booking, "amount").then((r) => {
                if (r.message && r.message.amount && !frm.doc.amount) {
                    frm.set_value("amount", r.message.amount);
                }
            });
        }
    },

    payment_method(frm) {
        frm.toggle_reqd("transaction_id", frm.doc.payment_method !== "Cash");
    }
});

function show_verify_dialog(frm) {
    const dialog = new frappe.ui.Dialog({
        title: __("Verify Payment"),
        fields: [
            {
                fieldname: "payment_status",
                fieldtype: "Select",
                label: __("Payment Status"),
                options: "Success\nFailed",
                reqd: 1,
                default: "Success",
            },
            {
                fieldname: "transaction_id",
                fieldtype: "Data",
                label: __("Transaction ID"),
                default: frm.doc.transaction_id,
            },
        ],
        primary_action_label: __("Verify"),
        primary_action(values) {
            frappe.call({
                method: "bus_booking.api.payment.verify_payment",
                args: {
                    name: frm.doc.name,
                    payment_status: values.payment_status,
                    transaction_id: values.transaction_id,
                },
                freeze: true,
                callback(r) {
                    if (r.message && r.message.success) {
                        dialog.hide();
                        frappe.show_alert({ message: r.message.message, indicator: "green" });
                        frm.reload_doc();
                    }
                },
            });
        },
    });
    dialog.show();
}

function refund_payment(frm) {
    frappe.prompt(
        [{ fieldname: "reason", fieldtype: "Small Text", label: __("Refund Reason") }],
        (values) => {
            frappe.confirm(__("Are you sure you want to mark this Payment as Refunded?"), () => {
                frappe.call({
                    method: "bus_booking.api.payment.refund_payment",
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
        __("Refund Payment"),
        __("Refund")
    );
}
