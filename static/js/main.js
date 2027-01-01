/* ==========================================================================
   MIZAN Online Shopping — JavaScript Interactions
   ========================================================================== */

document.addEventListener("DOMContentLoaded", () => {
  // 1. Dismissible Flash Messages
  document.querySelectorAll(".alert").forEach((alert) => {
    const closeBtn = alert.querySelector(".alert-close");
    const dismiss = () => alert.remove();
    if (closeBtn) {
      closeBtn.addEventListener("click", dismiss);
    }
    setTimeout(dismiss, 5500);
  });

  // 3. Product Image Gallery Switcher
  const mainImg = document.getElementById("mainProductImage");
  document.querySelectorAll(".gallery-thumb").forEach((thumb) => {
    thumb.addEventListener("click", () => {
      const newSrc = thumb.dataset.imageUrl;
      const newAlt = thumb.dataset.imageAlt;
      if (mainImg && newSrc) {
        mainImg.src = newSrc;
        if (newAlt) mainImg.alt = newAlt;
      }
      document.querySelectorAll(".gallery-thumb").forEach((t) => {
        t.classList.remove("active");
        t.setAttribute("aria-pressed", "false");
      });
      thumb.classList.add("active");
      thumb.setAttribute("aria-pressed", "true");
    });
  });

  // 4. Quantity Stepper on Product Detail Page
  document.querySelectorAll("[data-qty-stepper]").forEach((stepper) => {
    const input = stepper.querySelector("input[type='number']");
    const decBtn = stepper.querySelector("[data-qty-dec]");
    const incBtn = stepper.querySelector("[data-qty-inc]");
    if (!input) return;

    const min = parseInt(input.getAttribute("min") || "1", 10);
    const max = parseInt(input.getAttribute("max") || "99", 10);
    const clamp = (val) => Math.max(min, Math.min(max, isNaN(val) ? min : val));

    if (decBtn) decBtn.addEventListener("click", () => { input.value = clamp(parseInt(input.value, 10) - 1); });
    if (incBtn) incBtn.addEventListener("click", () => { input.value = clamp(parseInt(input.value, 10) + 1); });
    input.addEventListener("change", () => { input.value = clamp(parseInt(input.value, 10)); });
  });

  // 5. Auto-fill Saved Address on Checkout
  document.querySelectorAll("[data-fill-address]").forEach((chip) => {
    chip.addEventListener("click", () => {
      const mapping = {
        id_full_name: chip.dataset.fullName,
        id_phone_number: chip.dataset.phone,
        id_address_line1: chip.dataset.line1,
        id_address_line2: chip.dataset.line2 || "",
        id_city: chip.dataset.city,
        id_state: chip.dataset.state,
        id_postal_code: chip.dataset.postal,
      };
      Object.entries(mapping).forEach(([id, val]) => {
        const el = document.getElementById(id);
        if (el && val !== undefined) el.value = val;
      });
      document.querySelectorAll("[data-fill-address]").forEach((c) => {
        c.style.borderColor = "";
      });
      chip.style.borderColor = "var(--maroon)";
    });
  });

  // 6. Submit Button Loading Text
  document.querySelectorAll("form[data-submit-text]").forEach((form) => {
    form.addEventListener("submit", () => {
      const btn = form.querySelector("button[type='submit']");
      if (btn && !btn.disabled) {
        btn.disabled = true;
        btn.textContent = form.dataset.submitText || "Processing...";
      }
    });
  });
});
