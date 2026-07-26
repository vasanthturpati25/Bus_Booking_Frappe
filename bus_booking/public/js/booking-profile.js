(function () {
    const form = document.getElementById("bb-profile-form");
    form.addEventListener("submit", (e) => {
        e.preventDefault();

        frappe.call({
            method: "bus_booking.api.passenger.create_passenger_profile",
            args: {
                first_name: document.getElementById("first_name").value,
                last_name: document.getElementById("last_name").value,
                phone: document.getElementById("phone").value,
                email: document.getElementById("email").value,
                gender: document.getElementById("gender").value,
                dob: document.getElementById("dob").value,
            },
            freeze: true,
            callback(r) {
                if (r.message && r.message.success) {
                    window.location = window.bb_redirect_to || "/booking";
                }
            },
        });
    });
})();
