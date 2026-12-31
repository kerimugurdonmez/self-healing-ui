"""Realistic mutated e-commerce DOM and 15 healing scenarios (13 healable, 2 safety rejections)."""

from __future__ import annotations

from dataclasses import dataclass

from self_healing_ui.models import ElementSignature, HealingStatus

MUTATED_HTML_V2 = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>ShopDemo Checkout v2</title>
  <style>
    body { font-family: -apple-system, sans-serif; margin: 0; padding: 0; background: #f8fafc; }
    .layout-shell-wrapper-alpha { display: flex; flex-direction: column; min-height: 100vh; }
    .decorative-grid-spacer { height: 24px; opacity: 0.5; border-bottom: 1px solid #e2e8f0; }
    .primary-cta-v2 { background: #0f172a; color: #ffffff; padding: 12px 20px; border-radius: 8px; }
  </style>
  <script>
    window.__ANALYTICS_BOOTSTRAP__ = { build: "2026.12.31-v2", flags: ["new_checkout", "unified_nav"] };
    console.log("Initializing telemetry pipeline and layout observers...");
  </script>
</head>
<body>
  <div class="layout-shell-wrapper-alpha">
    <div class="decorative-grid-spacer"></div>
    <header class="site-header-v2">
      <div class="header-inner-flex">
        <div class="brand-container"><span>ShopDemo</span></div>
        <div class="search-wrapper">
          <input type="search" name="query" data-testid="global-search-input" placeholder="Search products..." aria-label="Search catalog">
        </div>
        <nav class="top-actions">
          <a href="/cart" data-testid="header-cart-link" aria-label="Shopping Cart" class="cart-nav-v2">Cart (2)</a>
          <button type="button" data-testid="account-menu-trigger" aria-label="Account Menu" class="profile-v2">Profile</button>
          <button type="button" data-testid="session-logout-btn" aria-label="Sign Out" class="logout-v2">Log Out</button>
        </nav>
      </div>
    </header>
    <main class="checkout-layout-v2">
      <div class="noise-card-frame"><div class="noise-inner-pad">
        <section id="auth-panel">
          <h2>Sign In</h2>
          <form class="auth-form-v2">
            <div class="field-group">
              <input type="email" name="customer_email" placeholder="Email address" aria-label="Email address" class="input-v2">
            </div>
            <div class="field-group">
              <input type="password" name="customer_password" placeholder="Password" aria-label="Password" class="input-v2">
            </div>
            <button type="submit" id="auth-signin-submit" class="primary-cta-v2">Sign In</button>
          </form>
        </section>
      </div></div>
      <div class="noise-card-frame"><div class="noise-inner-pad">
        <section id="product-card">
          <h3>Canvas Backpack</h3>
          <button type="button" data-testid="add-canvas-backpack" class="btn-cart-v2">Add to Cart</button>
        </section>
      </div></div>
      <div class="noise-card-frame"><div class="noise-inner-pad">
        <section id="checkout-section">
          <h2>Checkout</h2>
          <form class="checkout-form-v2">
            <div class="field-group">
              <input type="text" name="shipping_address" placeholder="Street and city" aria-label="Shipping Address" class="input-v2">
            </div>
            <div class="field-group">
              <input type="text" name="promo_code" data-testid="coupon-code-input" placeholder="Enter coupon code" aria-label="Coupon Code">
              <button type="button" data-testid="apply-coupon-btn" class="coupon-cta-v2">Apply Coupon</button>
            </div>
            <div class="payment-options">
              <input type="radio" name="payment_method" data-testid="payment-credit-card" aria-label="Credit Card Payment">
            </div>
            <div class="ambiguous-promos">
              <button type="button" class="promo-action">Apply</button>
              <button type="button" class="promo-action">Apply</button>
            </div>
            <button type="submit" data-testid="complete-order-btn" aria-label="Complete Order" class="primary-cta-v2">Complete Order</button>
          </form>
        </section>
      </div></div>
    </main>
    <footer class="footer-v2"><div class="footer-copy"><span>© 2026 ShopDemo</span></div></footer>
  </div>
</body>
</html>
"""


@dataclass(frozen=True)
class BenchmarkScenario:
    name: str
    action: str  # click | fill
    fill_value: str
    signature: ElementSignature
    expected_status: HealingStatus
    expected_selector: str | None = None


_LOCATOR_FILE = "demo_ui/sample_locators.py"

SCENARIOS: list[BenchmarkScenario] = [
    BenchmarkScenario(
        name="login_submit_renamed_id",
        action="click",
        fill_value="",
        signature=ElementSignature(original_selector="#login-btn", tag="button", text="Sign In", parent_tag="form", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector="#auth-signin-submit",
    ),
    BenchmarkScenario(
        name="email_input_moved_to_name",
        action="fill",
        fill_value="qa@example.com",
        signature=ElementSignature(original_selector="#user-email", tag="input", placeholder="Email address", aria_label="Email address", name="email", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='input[aria-label="Email address"]',
    ),
    BenchmarkScenario(
        name="password_input_moved_to_name",
        action="fill",
        fill_value="Secret!123",
        signature=ElementSignature(original_selector="#user-password", tag="input", placeholder="Password", aria_label="Password", name="password", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='input[aria-label="Password"]',
    ),
    BenchmarkScenario(
        name="search_bar_renamed_testid",
        action="fill",
        fill_value="backpack",
        signature=ElementSignature(original_selector="#search-box-old", tag="input", placeholder="Search products...", aria_label="Search catalog", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='[data-testid="global-search-input"]',
    ),
    BenchmarkScenario(
        name="add_to_cart_button_testid",
        action="click",
        fill_value="",
        signature=ElementSignature(original_selector="#add-backpack-old", tag="button", text="Add to Cart", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='[data-testid="add-canvas-backpack"]',
    ),
    BenchmarkScenario(
        name="cart_link_refactored",
        action="click",
        fill_value="",
        signature=ElementSignature(original_selector="#cart-icon-old", tag="a", text="Cart", aria_label="Shopping Cart", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='[data-testid="header-cart-link"]',
    ),
    BenchmarkScenario(
        name="checkout_submit_testid",
        action="click",
        fill_value="",
        signature=ElementSignature(original_selector="#checkout-submit-old", tag="button", text="Complete Order", aria_label="Complete Order", parent_tag="form", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='[data-testid="complete-order-btn"]',
    ),
    BenchmarkScenario(
        name="coupon_input_refactored",
        action="fill",
        fill_value="SAVE10",
        signature=ElementSignature(original_selector="#coupon-field-v1", tag="input", placeholder="Enter coupon code", aria_label="Coupon Code", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='[data-testid="coupon-code-input"]',
    ),
    BenchmarkScenario(
        name="coupon_apply_button_refactored",
        action="click",
        fill_value="",
        signature=ElementSignature(original_selector="#coupon-btn-v1", tag="button", text="Apply Coupon", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='[data-testid="apply-coupon-btn"]',
    ),
    BenchmarkScenario(
        name="shipping_address_refactored",
        action="fill",
        fill_value="Istiklal Cad. 42",
        signature=ElementSignature(original_selector="#ship-addr-old", tag="input", placeholder="Street and city", aria_label="Shipping Address", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='input[aria-label="Shipping Address"]',
    ),
    BenchmarkScenario(
        name="payment_credit_card_radio",
        action="click",
        fill_value="",
        signature=ElementSignature(original_selector="#pay-card-v1", tag="input", aria_label="Credit Card Payment", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='[data-testid="payment-credit-card"]',
    ),
    BenchmarkScenario(
        name="profile_menu_trigger",
        action="click",
        fill_value="",
        signature=ElementSignature(original_selector="#user-menu-old", tag="button", text="Profile", aria_label="Account Menu", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='[data-testid="account-menu-trigger"]',
    ),
    BenchmarkScenario(
        name="logout_button_moved",
        action="click",
        fill_value="",
        signature=ElementSignature(original_selector="#logout-link-old", tag="button", text="Log Out", aria_label="Sign Out", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.HEALED,
        expected_selector='[data-testid="session-logout-btn"]',
    ),
    # --- 2 intentionally unhealable safety guardrails ---
    BenchmarkScenario(
        name="deleted_fax_feature_rejected",
        action="click",
        fill_value="",
        signature=ElementSignature(original_selector="#legacy-fax-order-btn", tag="button", text="Send Fax Order", aria_label="Fax Order", source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.REJECTED_LOW_CONFIDENCE,
        expected_selector=None,
    ),
    BenchmarkScenario(
        name="ambiguous_duplicate_promo_rejected",
        action="click",
        fill_value="",
        signature=ElementSignature(original_selector="#promo-apply-legacy", tag="button", text="Apply", classes=["promo-action"], source_file=_LOCATOR_FILE),
        expected_status=HealingStatus.REJECTED_AMBIGUOUS,
        expected_selector=None,
    ),
]
