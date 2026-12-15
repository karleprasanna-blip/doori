/* File path: static/script.js */
document.addEventListener("DOMContentLoaded", () => {
    // Auto-hide flash messages smoothly after 4 seconds
    const alerts = document.querySelectorAll(".alert");
    alerts.forEach((alert) => {
        setTimeout(() => {
            alert.style.transition = "opacity 0.5s ease, transform 0.5s ease";
            alert.style.opacity = "0";
            alert.style.transform = "translateY(-6px)";
            setTimeout(() => {
                alert.remove();
            }, 500);
        }, 4000);
    });

    // Confirm before sending an item order request to the admin
    const orderForms = document.querySelectorAll(".order-form");
    orderForms.forEach((form) => {
        form.addEventListener("submit", (event) => {
            const card = form.closest(".card");
            const itemTitle = card ? card.querySelector("h3")?.textContent?.trim() : "this item";
            const notesInput = form.querySelector('input[name="notes"]');
            const notes = notesInput ? notesInput.value.trim() : "";

            const confirmMessage = notes
                ? `Send order request for "${itemTitle}" with note: "${notes}"?`
                : `Send order request for "${itemTitle}" to the Admin?`;

            if (!window.confirm(confirmMessage)) {
                event.preventDefault();
            }
        });
    });

    // Prevent accidental duplicate form submissions
    const allForms = document.querySelectorAll("form");
    allForms.forEach((form) => {
        form.addEventListener("submit", () => {
            const submitButtons = form.querySelectorAll('button[type="submit"]');
            submitButtons.forEach((btn) => {
                btn.disabled = true;
                setTimeout(() => {
                    btn.disabled = false;
                }, 2500);
            });
        });
    });
});
