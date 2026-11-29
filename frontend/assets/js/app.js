/**
 * AI Voice Agent - Application Bootstrap
 */

document.addEventListener("DOMContentLoaded", () => {
  window.dashboard = new window.DashboardManager();
  window.dashboard.init();

  // Modal backdrop click to close
  const modal = document.getElementById("callDetailModal");
  if (modal) {
    modal.addEventListener("click", (e) => {
      if (e.target === modal) window.dashboard.closeModal();
    });
  }

  // Escape key closes modal
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      window.dashboard.closeModal();
    }
  });

  console.log("AI Customer Voice Agent frontend initialized successfully.");
});
