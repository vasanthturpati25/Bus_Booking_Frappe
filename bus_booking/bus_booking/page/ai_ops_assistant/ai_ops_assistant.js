frappe.pages["ai-ops-assistant"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("AI Ops Assistant"),
		single_column: true,
	});

	const dateField = page.add_field({
		fieldtype: "Date",
		fieldname: "date",
		label: __("Date"),
		default: frappe.datetime.get_today(),
	});

	const body = $('<div class="ai-ops-summary" style="margin-top: 1rem;"></div>').appendTo(page.body);

	function generate() {
		body.html('<p class="text-muted">Generating summary...</p>');
		frappe.call({
			method: "bus_booking.api.assistant.generate_ops_summary",
			args: { date: dateField.get_value() },
			callback(r) {
				if (!r.message) {
					body.html('<p class="text-danger">No response from server.</p>');
					return;
				}
				if (!r.message.success) {
					body.html(`<p class="text-danger">${frappe.utils.escape_html(r.message.message)}</p>`);
					return;
				}
				const { stats, summary } = r.message.data;
				body.html(`
					<div class="row">
						<div class="col-sm-3"><b>${stats.total_bookings}</b><br><span class="text-muted">Total bookings</span></div>
						<div class="col-sm-3"><b>${stats.confirmed_bookings}</b><br><span class="text-muted">Confirmed</span></div>
						<div class="col-sm-3"><b>${stats.cancelled_bookings}</b><br><span class="text-muted">Cancelled</span></div>
						<div class="col-sm-3"><b>&#8377;${stats.revenue}</b><br><span class="text-muted">Revenue</span></div>
					</div>
					<hr>
					<div class="ai-ops-digest"></div>
				`);
				body.find(".ai-ops-digest").html(frappe.markdown(summary));
			},
		});
	}

	page.set_primary_action(__("Generate Summary"), generate, "refresh");
	generate();
};
