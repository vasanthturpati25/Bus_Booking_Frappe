(function () {
    const actionBox = document.getElementById("bb-checkout-action");
    const bookingName = actionBox.dataset.booking;
    const amount = parseFloat(actionBox.dataset.amount);

    const confirmBtn = document.getElementById("bb-confirm-btn");
    if (confirmBtn) {
        confirmBtn.addEventListener("click", () => {
            confirmBtn.disabled = true;
            frappe.call({
                method: "bus_booking.api.booking.confirm_booking",
                args: { name: bookingName },
                freeze: true,
                callback(r) {
                    if (r.message && r.message.success) {
                        window.location.reload();
                    } else {
                        confirmBtn.disabled = false;
                    }
                },
                error() {
                    confirmBtn.disabled = false;
                },
            });
        });
    }

    const methodSelect = document.getElementById("bb-payment-method");
    const txnIdGroup = document.getElementById("bb-txn-id-group");
    const txnIdInput = document.getElementById("bb-txn-id");

    function syncTxnRequired() {
        if (!methodSelect) return;
        const needsTxnId = methodSelect.value !== "Cash";
        txnIdGroup.style.display = needsTxnId ? "" : "none";
    }
    if (methodSelect) {
        methodSelect.addEventListener("change", syncTxnRequired);
        syncTxnRequired();
    }

    function simulatePayment(outcome) {
        const paymentMethod = methodSelect.value;
        const transactionId = paymentMethod === "Cash" ? null : txnIdInput.value || "SIMULATED-" + Date.now();

        frappe.call({
            method: "bus_booking.api.payment.create_payment",
            args: {
                booking: bookingName,
                payment_method: paymentMethod,
                amount: amount,
                transaction_id: transactionId,
            },
            freeze: true,
            callback(r) {
                if (!(r.message && r.message.success)) return;
                const paymentName = r.message.data.name;

                frappe.call({
                    method: "bus_booking.api.payment.verify_payment",
                    args: { name: paymentName, payment_status: outcome, transaction_id: transactionId },
                    freeze: true,
                    callback(r2) {
                        if (!(r2.message && r2.message.success)) return;

                        if (outcome === "Success") {
                            issueTicketAndRedirect();
                        } else {
                            frappe.msgprint(
                                "Payment failed. Your seats are still reserved — you can try again."
                            );
                            window.location.reload();
                        }
                    },
                });
            },
        });
    }

    const successBtn = document.getElementById("bb-pay-success-btn");
    const failureBtn = document.getElementById("bb-pay-failure-btn");
    if (successBtn) successBtn.addEventListener("click", () => simulatePayment("Success"));
    if (failureBtn) failureBtn.addEventListener("click", () => simulatePayment("Failed"));

    function issueTicketAndRedirect() {
        frappe.call({
            method: "bus_booking.api.ticket.issue_ticket",
            args: { booking: bookingName },
            freeze: true,
            callback(r) {
                if (r.message && r.message.success) {
                    window.location = "/booking/ticket?ticket=" + r.message.data.name;
                }
            },
        });
    }

    const razorpayBtn = document.getElementById("bb-pay-razorpay-btn");
    if (razorpayBtn) {
        razorpayBtn.addEventListener("click", () => {
            razorpayBtn.disabled = true;
            frappe.call({
                method: "bus_booking.api.payment.create_razorpay_order",
                args: { booking: bookingName },
                freeze: true,
                callback(r) {
                    if (!(r.message && r.message.success)) {
                        razorpayBtn.disabled = false;
                        return;
                    }
                    const order = r.message.data;
                    const rzp = new Razorpay({
                        key: order.key_id,
                        order_id: order.order_id,
                        amount: order.amount,
                        currency: order.currency,
                        name: "Bus Booking",
                        description: "Booking " + bookingName,
                        handler(response) {
                            frappe.call({
                                method: "bus_booking.api.payment.verify_razorpay_payment",
                                args: {
                                    payment_name: order.payment_name,
                                    razorpay_order_id: response.razorpay_order_id,
                                    razorpay_payment_id: response.razorpay_payment_id,
                                    razorpay_signature: response.razorpay_signature,
                                },
                                freeze: true,
                                callback(r2) {
                                    if (r2.message && r2.message.success) {
                                        issueTicketAndRedirect();
                                    } else {
                                        razorpayBtn.disabled = false;
                                    }
                                },
                                error() {
                                    razorpayBtn.disabled = false;
                                },
                            });
                        },
                        modal: {
                            ondismiss() {
                                razorpayBtn.disabled = false;
                            },
                        },
                    });
                    rzp.on("payment.failed", () => {
                        frappe.msgprint(
                            "Payment failed. Your seats are still reserved — you can try again."
                        );
                        razorpayBtn.disabled = false;
                    });
                    rzp.open();
                },
                error() {
                    razorpayBtn.disabled = false;
                },
            });
        });
    }
})();
