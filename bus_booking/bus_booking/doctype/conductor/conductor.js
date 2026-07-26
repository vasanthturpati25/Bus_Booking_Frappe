frappe.ui.form.on("Conductor", {
    refresh(frm) {
        frm.set_indicator_formatter("status", (doc) => {
            if (doc.status === "Active") return "green";
            if (doc.status === "On Leave") return "orange";
            return "red";
        });
    }
});
