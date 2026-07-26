(function () {
    const source = document.getElementById("source");
    const destination = document.getElementById("destination");
    if (!source || !destination) return;

    function sync() {
        [...destination.options].forEach((opt) => {
            opt.disabled = !!opt.value && opt.value === source.value;
        });
        [...source.options].forEach((opt) => {
            opt.disabled = !!opt.value && opt.value === destination.value;
        });
    }

    source.addEventListener("change", sync);
    destination.addEventListener("change", sync);
    sync();

    const aiInput = document.getElementById("bb-ai-search-input");
    const aiBtn = document.getElementById("bb-ai-search-btn");
    const aiMsg = document.getElementById("bb-ai-search-msg");

    function runAiSearch() {
        const query = aiInput.value.trim();
        if (!query) return;
        aiBtn.disabled = true;
        aiMsg.textContent = "Thinking...";

        frappe.call({
            method: "bus_booking.api.assistant.parse_search_query",
            args: { query },
            callback(r) {
                aiBtn.disabled = false;
                if (!(r.message && r.message.success)) {
                    aiMsg.textContent = (r.message && r.message.message) || "AI search is unavailable right now.";
                    return;
                }
                const data = r.message.data;
                if (!data.source || !data.destination) {
                    aiMsg.textContent = "Couldn't figure out both stops from that — try picking them below, or rephrase.";
                    return;
                }
                const params = new URLSearchParams({ source: data.source, destination: data.destination });
                if (data.date) params.set("date", data.date);
                window.location = "/booking/results?" + params.toString();
            },
            error() {
                aiBtn.disabled = false;
                aiMsg.textContent = "AI search is unavailable right now.";
            },
        });
    }

    if (aiBtn) {
        aiBtn.addEventListener("click", runAiSearch);
        aiInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter") runAiSearch();
        });
    }
})();
