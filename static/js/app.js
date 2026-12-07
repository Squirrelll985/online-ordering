/* 食光里 · 前端交互：只做渐进增强，核心流程在无 JS 时仍可用 */
(function () {
  "use strict";

  // 移动端导航
  const navToggle = document.querySelector("[data-nav-toggle]");
  const mainNav = document.querySelector("[data-main-nav]");
  if (navToggle && mainNav) {
    navToggle.addEventListener("click", function () {
      const open = mainNav.classList.toggle("open");
      navToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    document.addEventListener("click", function (event) {
      if (!mainNav.contains(event.target) && !navToggle.contains(event.target)) {
        mainNav.classList.remove("open");
        navToggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  // 提示条自动消失
  document.querySelectorAll("[data-flash]").forEach(function (flash) {
    const close = flash.querySelector("[data-flash-close]");
    const dismiss = function () {
      flash.style.opacity = "0";
      flash.style.transform = "translateY(-6px)";
      window.setTimeout(function () { flash.remove(); }, 180);
    };
    if (close) close.addEventListener("click", dismiss);
    window.setTimeout(dismiss, 6500);
  });

  // 危险操作确认
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      const message = form.getAttribute("data-confirm") || "确认执行该操作吗？";
      if (!window.confirm(message)) {
        event.preventDefault();
      }
    });
  });

  // 密码显示/隐藏
  document.querySelectorAll("[data-toggle-password]").forEach(function (button) {
    button.addEventListener("click", function () {
      const target = document.querySelector(button.getAttribute("data-toggle-password"));
      if (!target) return;
      const show = target.type === "password";
      target.type = show ? "text" : "password";
      button.textContent = show ? "隐藏" : "显示";
    });
  });

  // 演示账号一键填充
  document.querySelectorAll("[data-demo-user]").forEach(function (button) {
    button.addEventListener("click", function () {
      const username = document.querySelector("#username");
      const password = document.querySelector("#password");
      const role = document.querySelector('input[name="role"]');
      if (username) username.value = button.getAttribute("data-demo-user") || "";
      if (password) password.value = button.getAttribute("data-demo-pass") || "";
      if (role && button.getAttribute("data-demo-user") === "admin") role.value = "admin";
      if (role && button.getAttribute("data-demo-user") !== "admin") role.value = "user";
      document.querySelectorAll(".role-tab").forEach(function (tab) {
        tab.classList.toggle("active", tab.getAttribute("href").indexOf("role=admin") > -1
          ? role && role.value === "admin"
          : role && role.value !== "admin");
      });
      if (password) password.focus();
    });
  });

  // 数量步进器
  document.querySelectorAll("[data-qty-control]").forEach(function (control) {
    const input = control.querySelector("[data-qty-input]");
    if (!input) return;
    control.querySelectorAll("[data-step]").forEach(function (button) {
      button.addEventListener("click", function () {
        const step = parseInt(button.getAttribute("data-step"), 10) || 0;
        const current = parseInt(input.value, 10) || 1;
        input.value = Math.max(1, Math.min(20, current + step));
        input.dispatchEvent(new Event("change", { bubbles: true }));
      });
    });
    input.addEventListener("change", function () {
      const value = parseInt(input.value, 10) || 1;
      input.value = Math.max(1, Math.min(20, value));
    });
  });

  // 筛选下拉自动提交
  document.querySelectorAll("[data-auto-submit]").forEach(function (select) {
    select.addEventListener("change", function () {
      const form = select.closest("form");
      if (form) form.submit();
    });
  });

  // 结算页配送方式与合计联动
  const checkoutForm = document.querySelector("[data-checkout-form]");
  if (checkoutForm) {
    const subtotal = parseFloat(checkoutForm.getAttribute("data-subtotal")) || 0;
    const discount = parseFloat(checkoutForm.getAttribute("data-discount")) || 0;
    const summary = checkoutForm.closest(".checkout-layout");
    const feeLabel = summary?.querySelector("[data-summary-fee]");
    const totalLabel = summary?.querySelector("[data-summary-total]");
    const fulfilmentLabel = summary?.querySelector("[data-summary-fulfilment]");
    const address = checkoutForm.querySelector("#address");
    let deliveryAddress = address?.value ?? "";
    const radios = checkoutForm.querySelectorAll("[data-delivery-radio]");
    const update = function () {
      const checked = checkoutForm.querySelector("[data-delivery-radio]:checked");
      const isPickup = checked && checked.value === "pickup";
      const fee = parseFloat(checked ? checked.getAttribute("data-fee") : "0") || 0;
      if (feeLabel) feeLabel.textContent = fee ? "¥" + fee.toFixed(2) : "免配送费";
      if (totalLabel) totalLabel.textContent = Math.max(0, subtotal - discount + fee).toFixed(2);
      if (fulfilmentLabel) fulfilmentLabel.textContent = isPickup ? "接单后可查看取餐进度" : "预计 30 分钟内送达";
      if (address && isPickup && !address.disabled) {
        deliveryAddress = address.value;
        address.value = "到店自取（食光里食堂店）";
        address.disabled = true;
      } else if (address && !isPickup && address.disabled) {
        address.value = deliveryAddress;
        address.disabled = false;
      }
    };
    radios.forEach(function (radio) { radio.addEventListener("change", update); });
    update();
  }

  // 菜品编辑实时预览
  const dishForm = document.querySelector("[data-dish-form]");
  if (dishForm) {
    const name = dishForm.querySelector("[data-preview-name]");
    const emoji = dishForm.querySelector("[data-preview-emoji]");
    const desc = dishForm.querySelector("[data-preview-desc]");
    const price = dishForm.querySelector("#price");
    const badge = dishForm.querySelector("#badge");
    const bind = function (input, output, fallback) {
      if (!input || !output) return;
      const sync = function () {
        output.textContent = input.value.trim() || fallback;
      };
      input.addEventListener("input", sync);
      sync();
    };
    bind(name, document.querySelector("[data-preview-name-out]"), "菜品名称");
    bind(emoji, document.querySelector("[data-preview-emoji-out]"), "🍽️");
    bind(desc, document.querySelector("[data-preview-desc-out]"), "菜品简介会显示在这里。");
    bind(price, document.querySelector("[data-preview-price]"), "0.00");
    bind(badge, document.querySelector("[data-preview-badge]"), "招牌");
  }
})();
