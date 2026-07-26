(function () {
    const phoneInput = document.getElementById("bb-login-phone");
    const otpInput = document.getElementById("bb-login-otp");
    const otpGroup = document.getElementById("bb-login-otp-group");
    const sendBtn = document.getElementById("bb-send-otp-btn");
    const verifyBtn = document.getElementById("bb-verify-otp-btn");
    const resendBtn = document.getElementById("bb-resend-otp-btn");
    const redirectTo = window.bb_redirect_to || "/booking";

    function showDevOtp(data) {
        const devOtp = data && data.dev_otp;
        if (devOtp) {
            // No SMS gateway configured yet (see bus_booking.otp.send_sms) —
            // dev-only convenience so this flow is testable without one.
            frappe.msgprint(`Dev mode (no SMS gateway configured): your OTP is <b>${devOtp}</b>.`);
        }
    }

    function sendOtp(onSuccess) {
        const phone = phoneInput.value.trim();
        if (!phone) {
            frappe.msgprint("Please enter your phone number.");
            return;
        }

        sendBtn.disabled = true;
        frappe.call({
            method: "bus_booking.api.auth.request_login_otp",
            args: { phone },
            freeze: true,
            callback(r) {
                sendBtn.disabled = false;
                if (r.message && r.message.success) {
                    otpGroup.style.display = "";
                    showDevOtp(r.message.data);
                    onSuccess && onSuccess();
                }
            },
            error() {
                sendBtn.disabled = false;
            },
        });
    }

    sendBtn.addEventListener("click", () => sendOtp());
    resendBtn.addEventListener("click", () => sendOtp());

    verifyBtn.addEventListener("click", () => {
        const phone = phoneInput.value.trim();
        const otp = otpInput.value.trim();
        if (!otp) {
            frappe.msgprint("Please enter the OTP.");
            return;
        }

        verifyBtn.disabled = true;
        frappe.call({
            method: "bus_booking.api.auth.verify_login_otp",
            args: { phone, otp },
            freeze: true,
            callback(r) {
                if (r.message && r.message.success) {
                    if (r.message.data && !r.message.data.has_profile) {
                        window.location = "/booking/profile?redirect-to=" + encodeURIComponent(redirectTo);
                    } else {
                        window.location = redirectTo;
                    }
                } else {
                    verifyBtn.disabled = false;
                }
            },
            error() {
                verifyBtn.disabled = false;
            },
        });
    });
})();
