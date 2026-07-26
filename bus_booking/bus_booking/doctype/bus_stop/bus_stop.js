frappe.ui.form.on("Bus Stop", {
    refresh(frm) {
        if (frm.doc.latitude && frm.doc.longitude) {
            frm.add_custom_button("View on Map", () => {
                const url = `https://www.google.com/maps?q=${frm.doc.latitude},${frm.doc.longitude}`;
                window.open(url, "_blank");
            });
        }
    }
});
