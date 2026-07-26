frappe.ui.form.on("Ticket", {
    refresh(frm) {
        frm.set_indicator_formatter("ticket_status", (doc) => {
            if (doc.ticket_status === "Issued") return "green";
            if (doc.ticket_status === "Used") return "blue";
            return "red";
        });

        if (!frm.is_new()) {
            frm.add_custom_button("View Booking", () => {
                frappe.set_route("Form", "Booking", frm.doc.booking);
            });

            frm.add_custom_button("Download PDF", () => {
                frappe.call({
                    method: "bus_booking.api.ticket.get_ticket_pdf_url",
                    args: { name: frm.doc.name },
                    callback(r) {
                        if (r.message && r.message.success) {
                            window.open(r.message.data.pdf_url, "_blank");
                        }
                    },
                });
            });
        }

        if (frm.doc.ticket_status === "Issued") {
            frm.add_custom_button(
                "Mark Used",
                () => {
                    frappe.call({
                        method: "bus_booking.api.ticket.mark_ticket_used",
                        args: { name: frm.doc.name },
                        freeze: true,
                        callback(r) {
                            if (r.message && r.message.success) {
                                frappe.show_alert({ message: r.message.message, indicator: "green" });
                                frm.reload_doc();
                            }
                        },
                    });
                },
                __("Actions")
            );

            frm.add_custom_button(
                "Cancel Ticket",
                () => {
                    frappe.confirm(__("Are you sure you want to cancel this Ticket?"), () => {
                        frappe.call({
                            method: "bus_booking.api.ticket.cancel_ticket",
                            args: { name: frm.doc.name },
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
                __("Actions")
            );
        }

        if (frm.doc.qr_code) {
            frm.dashboard.add_comment("QR Code generated and ready to scan at boarding.", "blue", true);
        }
    }
});
