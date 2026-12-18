/**
 * StyleLane Shared Storefront, Cart Drawer & Utility Logic
 */
(function () {
  const CART_KEY = "stylelane_bag_v1";

  window.StyleLane = {
    getCart() {
      try {
        return JSON.parse(localStorage.getItem(CART_KEY) || "[]");
      } catch {
        return [];
      }
    },

    saveCart(items) {
      localStorage.setItem(CART_KEY, JSON.stringify(items));
      this.renderCart();
    },

    addToCart(product) {
      if (!product || product.stock_quantity <= 0) {
        this.toast("This piece is currently out of stock.");
        return;
      }
      const cart = this.getCart();
      const existing = cart.find((i) => i.id === product.id);
      if (existing) {
        if (existing.quantity >= product.stock_quantity) {
          this.toast(`Maximum available stock (${product.stock_quantity}) reached.`);
          return;
        }
        existing.quantity += 1;
      } else {
        cart.push({
          id: product.id,
          product_code: product.product_code,
          name: product.name,
          price: Number(product.price),
          image_url: product.image_url,
          max_stock: Number(product.stock_quantity),
          quantity: 1,
        });
      }
      this.saveCart(cart);
      this.toast(`Added "${product.name}" to your bag.`);
      this.openCart();
    },

    updateCartQty(productId, delta) {
      const cart = this.getCart();
      const idx = cart.findIndex((i) => i.id === productId);
      if (idx === -1) return;
      const next = cart[idx].quantity + delta;
      if (next <= 0) {
        cart.splice(idx, 1);
      } else if (next > cart[idx].max_stock) {
        this.toast(`Only ${cart[idx].max_stock} units available.`);
        return;
      } else {
        cart[idx].quantity = next;
      }
      this.saveCart(cart);
    },

    removeFromCart(productId) {
      const cart = this.getCart().filter((i) => i.id !== productId);
      this.saveCart(cart);
    },

    renderCart() {
      const cart = this.getCart();
      const countEl = document.getElementById("navCartCount");
      const itemsEl = document.getElementById("cartItemsContainer");
      const subtotalEl = document.getElementById("cartSubtotal");
      const totalUnits = cart.reduce((acc, i) => acc + i.quantity, 0);
      if (countEl) countEl.textContent = String(totalUnits);
      if (!itemsEl || !subtotalEl) return;

      if (!cart.length) {
        itemsEl.innerHTML = `<p style="color:var(--ink-muted);padding:16px 0;">Your StyleLane shopping bag is empty. Explore our 15-piece collection to add curated styles.</p>`;
        subtotalEl.textContent = "$0.00";
        return;
      }

      let subtotal = 0;
      itemsEl.innerHTML = cart
        .map((item) => {
          subtotal += item.price * item.quantity;
          return `
            <div class="cart-item-row">
              <img src="${item.image_url}" alt="${this.escapeHtml(item.name)}" />
              <div style="flex:1;min-width:0;">
                <small style="color:var(--pink-dusty);font-weight:700;">${this.escapeHtml(item.product_code)}</small>
                <div style="font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${this.escapeHtml(item.name)}</div>
                <div style="font-size:0.84rem;color:var(--ink-muted);">$${item.price.toFixed(2)} each</div>
                <div style="display:flex;align-items:center;gap:8px;margin-top:6px;">
                  <button type="button" class="btn btn-soft btn-sm" onclick="StyleLane.updateCartQty(${item.id}, -1)">-</button>
                  <span style="font-weight:700;font-size:0.85rem;">${item.quantity}</span>
                  <button type="button" class="btn btn-soft btn-sm" onclick="StyleLane.updateCartQty(${item.id}, 1)">+</button>
                  <button type="button" class="btn btn-danger btn-sm" style="margin-left:auto;" onclick="StyleLane.removeFromCart(${item.id})">Remove</button>
                </div>
              </div>
            </div>
          `;
        })
        .join("");

      subtotalEl.textContent = `$${subtotal.toFixed(2)}`;
    },

    openCart() {
      const drawer = document.getElementById("cartDrawer");
      if (drawer) drawer.classList.add("open");
    },

    closeCart() {
      const drawer = document.getElementById("cartDrawer");
      if (drawer) drawer.classList.remove("open");
    },

    async checkout() {
      const cart = this.getCart();
      if (!cart.length) {
        this.toast("Add at least one item to your bag before checking out.");
        return;
      }
      if (!window.STYLELANE_USER) {
        this.toast("Please sign in as a Customer to complete your order.");
        setTimeout(() => {
          window.location.href = "/login?next=/customer";
        }, 900);
        return;
      }
      if (!["customer", "admin"].includes(window.STYLELANE_USER.role)) {
        this.toast("Switch to a Customer account to place retail orders.");
        return;
      }

      const addressInput = document.getElementById("cartShippingAddress");
      const shipping_address = addressInput ? addressInput.value.trim() : "";

      try {
        const res = await fetch("/api/orders", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            shipping_address,
            items: cart.map((i) => ({ product_id: i.id, quantity: i.quantity })),
          }),
        });
        const data = await res.json();
        if (!res.ok) {
          this.toast(data.error || "Checkout failed.");
          return;
        }
        this.saveCart([]);
        this.closeCart();
        this.toast(`Order ${data.order.order_code} placed! Tracking: ${data.order.tracking_number}`);
        if (typeof window.refreshCustomerDashboard === "function") {
          window.refreshCustomerDashboard();
        } else if (typeof window.refreshHomeProducts === "function") {
          window.refreshHomeProducts();
        }
      } catch (err) {
        this.toast("Network error during checkout.");
      }
    },

    toast(message) {
      const container = document.getElementById("toastContainer");
      if (!container) return;
      const el = document.createElement("div");
      el.className = "toast";
      el.textContent = message;
      container.appendChild(el);
      setTimeout(() => {
        el.remove();
      }, 3600);
    },

    statusBadgeClass(status) {
      if (status === "In Stock" || status === "Delivered") return "badge-in";
      if (status === "Out of Stock") return "badge-out";
      return "badge-low";
    },

    escapeHtml(str) {
      return String(str || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
    },
  };

  document.addEventListener("DOMContentLoaded", () => {
    StyleLane.renderCart();

    const openBtn = document.getElementById("openCartBtn");
    const closeBtn = document.getElementById("closeCartBtn");
    const checkoutBtn = document.getElementById("checkoutCartBtn");
    const navToggle = document.getElementById("navToggleBtn");
    const mainNav = document.getElementById("mainNav");

    if (openBtn) openBtn.addEventListener("click", () => StyleLane.openCart());
    if (closeBtn) closeBtn.addEventListener("click", () => StyleLane.closeCart());
    if (checkoutBtn) checkoutBtn.addEventListener("click", () => StyleLane.checkout());
    if (navToggle && mainNav) {
      navToggle.addEventListener("click", () => mainNav.classList.toggle("open"));
    }
  });
})();
