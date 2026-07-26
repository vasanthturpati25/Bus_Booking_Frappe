frappe.ui.form.on("Driver", {
    refresh(frm) {
        frm.set_indicator_formatter("status", (doc) => {
            if (doc.status === "Active") return "green";
            if (doc.status === "On Leave") return "orange";
            return "red";
        });

        if (frm.doc.license_expiry_date) {
            const days_left = frappe.datetime.get_diff(frm.doc.license_expiry_date, frappe.datetime.now_date());
            if (days_left < 0) {
                frm.dashboard.add_comment("License has expired.", "red", true);
            } else if (days_left <= 30) {
                frm.dashboard.add_comment(`License expires in ${days_left} day(s).`, "orange", true);
            }
        }
    }
});
