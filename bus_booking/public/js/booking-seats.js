(function () {
    const schedule = window.bb_schedule;
    const grid = document.getElementById("bb-seat-grid");
    const passengerFields = document.getElementById("bb-passenger-fields");
    const seatCountEl = document.getElementById("bb-seat-count");
    const totalFareEl = document.getElementById("bb-total-fare");
    const continueBtn = document.getElementById("bb-continue-btn");

    let bookedSeats = [];
    let lockedSeats = [];
    const selected = {}; // seat_number -> passenger_name

    function renderGrid() {
        grid.innerHTML = "";
        for (let i = 1; i <= schedule.total_seats; i++) {
            const seatNumber = String(i);
            const btn = document.createElement("div");
            const isBooked = bookedSeats.includes(seatNumber);
            const isLocked = lockedSeats.includes(seatNumber) && !(seatNumber in selected);
            const isSelected = seatNumber in selected;

            btn.className = "bb-seat";
            if (isSelected) btn.classList.add("bb-seat-selected");
            if (isBooked || isLocked) btn.classList.add("bb-seat-disabled");
            btn.textContent = seatNumber;
            btn.dataset.seat = seatNumber;

            if (!isBooked && !isLocked) {
                btn.addEventListener("click", () => toggleSeat(seatNumber));
            }
            grid.appendChild(btn);
        }
    }

    function renderPassengerFields() {
        passengerFields.innerHTML = "";
        Object.keys(selected).forEach((seatNumber) => {
            const row = document.createElement("div");
            row.className = "bb-passenger-row";
            row.innerHTML = `
                <span class="bb-seat-label">Seat ${seatNumber}</span>
                <input type="text" class="form-control" placeholder="Passenger name"
                    data-seat-input="${seatNumber}" value="${selected[seatNumber] || ""}">
            `;
            passengerFields.appendChild(row);
        });

        passengerFields.querySelectorAll("[data-seat-input]").forEach((input) => {
            input.addEventListener("input", (e) => {
                selected[e.target.dataset.seatInput] = e.target.value;
                updateSummary();
            });
        });
    }

    function updateSummary() {
        const seatNumbers = Object.keys(selected);
        seatCountEl.textContent = seatNumbers.length;
        totalFareEl.textContent = (seatNumbers.length * schedule.fare).toFixed(2);

        const allNamed = seatNumbers.length > 0 && seatNumbers.every((s) => (selected[s] || "").trim());
        continueBtn.disabled = !allNamed;
    }

    function toggleSeat(seatNumber) {
        if (seatNumber in selected) {
            delete selected[seatNumber];
            renderGrid();
            renderPassengerFields();
            updateSummary();
            frappe.call({
                method: "bus_booking.api.seat.release_seat",
                args: { schedule: schedule.name, seat_number: seatNumber },
            });
            return;
        }

        frappe.call({
            method: "bus_booking.api.seat.lock_seat",
            args: { schedule: schedule.name, seat_number: seatNumber },
            callback(r) {
                if (r.message && r.message.success) {
                    selected[seatNumber] = "";
                    renderGrid();
                    renderPassengerFields();
                    updateSummary();
                }
            },
        });
    }

    function loadAvailability() {
        frappe.call({
            method: "bus_booking.api.seat.get_available_seats",
            args: { schedule: schedule.name },
            callback(r) {
                if (r.message && r.message.success) {
                    bookedSeats = r.message.data.booked_seat_numbers || [];
                    lockedSeats = r.message.data.locked_seat_numbers || [];
                    renderGrid();
                }
            },
        });
    }

    function submitBooking(passenger, seats) {
        frappe.call({
            method: "bus_booking.api.booking.create_booking",
            args: { passenger: passenger.name, schedule: schedule.name, seats: seats },
            freeze: true,
            callback(res) {
                if (res.message && res.message.success) {
                    window.location = "/booking/checkout?booking=" + res.message.data.name;
                } else {
                    continueBtn.disabled = false;
                }
            },
            error() {
                frappe.msgprint(
                    "One or more seats may have just been taken. Reloading availability — please reselect."
                );
                Object.keys(selected).forEach((k) => delete selected[k]);
                renderPassengerFields();
                updateSummary();
                loadAvailability();
            },
        });
    }

    continueBtn.addEventListener("click", () => {
        // No OTP prompt here: logging in at all already required OTP
        // verification for this exact phone (see /booking/login), so by
        // the time a passenger profile exists it's already phone_verified.
        // create_booking still enforces that server-side regardless.
        const seats = Object.keys(selected).map((seatNumber) => ({
            seat_number: seatNumber,
            passenger_name: selected[seatNumber],
            fare: schedule.fare,
        }));

        continueBtn.disabled = true;

        frappe.call({
            method: "bus_booking.api.passenger.get_my_passenger",
            callback(r) {
                const passenger = r.message && r.message.data;
                if (!passenger) {
                    frappe.msgprint("Please complete your profile before booking.");
                    window.location = "/booking/profile?redirect-to=" + encodeURIComponent(window.location.href);
                    return;
                }

                submitBooking(passenger, seats);
            },
            error() {
                continueBtn.disabled = false;
            },
        });
    });

    loadAvailability();
})();
