document.addEventListener("DOMContentLoaded", () => {
  // 1. Video Gallery Category Filtering
  const filterBtns = document.querySelectorAll(".filter-btn");
  const videoCards = document.querySelectorAll("#demos .video-card");

  filterBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      filterBtns.forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      const target = btn.dataset.filter;
      videoCards.forEach((card) => {
        const cats = (card.dataset.category || "").split(/\s+/);
        if (target === "all" || cats.includes(target)) {
          card.classList.remove("hidden");
        } else {
          card.classList.add("hidden");
          const vid = card.querySelector("video");
          if (vid && !vid.paused) vid.pause();
        }
      });
    });
  });

  // 2. Results RQ Tabs
  const tabBtns = document.querySelectorAll(".tab-btn");
  const tabPanels = document.querySelectorAll(".tab-panel");

  tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      tabBtns.forEach((b) => b.classList.remove("active"));
      tabPanels.forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      const panel = document.getElementById(btn.dataset.tab);
      if (panel) panel.classList.add("active");
    });
  });

  // 3. Lightbox for high-res paper figures
  const lightbox = document.getElementById("lightbox");
  const lightboxImg = document.getElementById("lightbox-img");
  document.querySelectorAll(".zoomable").forEach((img) => {
    img.addEventListener("click", () => {
      lightboxImg.src = img.src;
      lightboxImg.alt = img.alt;
      lightbox.classList.add("open");
    });
  });
  if (lightbox) {
    lightbox.addEventListener("click", () => lightbox.classList.remove("open"));
  }
});
