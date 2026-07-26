(function () {
    // Site-wide floating support chat (loaded via hooks.py web_include_js).
    // Whether OpenAI is actually configured isn't known until the first
    // message is sent — rather than an extra API call on every page load,
    // the panel just shows whatever the first `chat` call says.
    let history = [];
    let disabled = false;

    const toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "bb-chat-toggle";
    toggle.setAttribute("aria-label", "Chat with support");
    toggle.textContent = "💬";

    const panel = document.createElement("div");
    panel.className = "bb-chat-panel bb-card";
    panel.innerHTML = `
        <div class="bb-chat-header">
            <span>Support Chat</span>
            <button type="button" class="bb-chat-close" aria-label="Close chat">&times;</button>
        </div>
        <div class="bb-chat-messages"></div>
        <div class="bb-chat-input-row">
            <input type="text" placeholder="Ask a question..." />
            <button type="button" class="btn btn-sm bb-btn-navy">Send</button>
        </div>
    `;

    document.addEventListener("DOMContentLoaded", () => {
        document.body.appendChild(toggle);
        document.body.appendChild(panel);
    });

    const messagesBox = panel.querySelector(".bb-chat-messages");
    const input = panel.querySelector("input");
    const sendBtn = panel.querySelector("button.bb-btn-navy");
    const closeBtn = panel.querySelector(".bb-chat-close");

    function addMessage(role, text) {
        const row = document.createElement("div");
        row.className = "bb-chat-msg " + (role === "user" ? "bb-chat-msg-user" : "bb-chat-msg-assistant");
        row.textContent = text;
        messagesBox.appendChild(row);
        messagesBox.scrollTop = messagesBox.scrollHeight;
    }

    toggle.addEventListener("click", () => {
        panel.classList.toggle("bb-chat-open");
        if (panel.classList.contains("bb-chat-open") && !messagesBox.children.length) {
            addMessage("assistant", "Hi! Ask me about routes, bookings, cancellations, or refunds.");
        }
    });
    closeBtn.addEventListener("click", () => panel.classList.remove("bb-chat-open"));

    function send() {
        const text = input.value.trim();
        if (!text || disabled) return;
        input.value = "";
        addMessage("user", text);
        sendBtn.disabled = true;

        frappe.call({
            method: "bus_booking.api.assistant.chat",
            args: { message: text, history: JSON.stringify(history) },
            callback(r) {
                sendBtn.disabled = false;
                if (r.message && r.message.success) {
                    history = r.message.data.history || [];
                    addMessage("assistant", r.message.data.reply);
                } else {
                    disabled = true;
                    addMessage("assistant", (r.message && r.message.message) || "Chat is unavailable right now.");
                }
            },
            error() {
                sendBtn.disabled = false;
                addMessage("assistant", "Sorry, something went wrong. Please try again.");
            },
        });
    }

    sendBtn.addEventListener("click", send);
    input.addEventListener("keydown", (e) => {
        if (e.key === "Enter") send();
    });
})();
