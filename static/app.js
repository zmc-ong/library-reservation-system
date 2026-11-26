// Click a seat to log its transition history to the console.
// Useful during the demo: open devtools and click seat A1 after the happy path.
document.querySelectorAll(".seat[data-seat-id]").forEach((el) => {
  el.addEventListener("click", async (e) => {
    // Don't hijack button/select clicks inside the card.
    if (e.target.closest("button, select, form")) return;
    const id = el.dataset.seatId;
    const label = el.dataset.seatLabel;
    const res = await fetch(`/seat/${id}/history`);
    if (!res.ok) {
      console.warn("No history for", label);
      return;
    }
    const rows = await res.json();
    console.log(
      `Seat ${label} history:`,
      rows.map((r) => `${r.from_state}→${r.to_state}`).join("  "),
    );
  });
});
