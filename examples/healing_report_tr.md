## Self-Healing UI Locator Raporu

_Oluşturulma: `2026-12-31T10:10:55+00:00`_

### Özet Metrikler

| Metrik | Değer |
| --- | ---: |
| Toplam Senaryo | 15 |
| Başarıyla İyileştirilen | 13 / 13 |
| Güvenle Reddedilen | 2 / 2 |
| Yanlış İyileştirme (False Heal) | **0** |
| Ort. İyileştirme Süresi | 0.53 ms |
| DOM Payload Küçültme | 42.1% |
| Sağlayıcı / Model | `heuristic / semantic-scorer-v1` |

### Senaryo Detayları

| Senaryo | Durum | Eski Locator | Yeni Locator | Güven | Eşleşme |
| --- | --- | --- | --- | ---: | ---: |
| login_submit_renamed_id | `HEALED` | `#login-btn` | `#auth-signin-submit` | 100% | 1 |
| email_input_moved_to_name | `HEALED` | `#user-email` | `input[aria-label="Email address"]` | 89% | 1 |
| password_input_moved_to_name | `HEALED` | `#user-password` | `input[aria-label="Password"]` | 90% | 1 |
| search_bar_renamed_testid | `HEALED` | `#search-box-old` | `[data-testid="global-search-input"]` | 89% | 1 |
| add_to_cart_button_testid | `HEALED` | `#add-backpack-old` | `[data-testid="add-canvas-backpack"]` | 90% | 1 |
| cart_link_refactored | `HEALED` | `#cart-icon-old` | `[data-testid="header-cart-link"]` | 86% | 1 |
| checkout_submit_testid | `HEALED` | `#checkout-submit-old` | `[data-testid="complete-order-btn"]` | 100% | 1 |
| coupon_input_refactored | `HEALED` | `#coupon-field-v1` | `[data-testid="coupon-code-input"]` | 90% | 1 |
| coupon_apply_button_refactored | `HEALED` | `#coupon-btn-v1` | `[data-testid="apply-coupon-btn"]` | 92% | 1 |
| shipping_address_refactored | `HEALED` | `#ship-addr-old` | `input[aria-label="Shipping Address"]` | 100% | 1 |
| payment_credit_card_radio | `HEALED` | `#pay-card-v1` | `[data-testid="payment-credit-card"]` | 86% | 1 |
| profile_menu_trigger | `HEALED` | `#user-menu-old` | `[data-testid="account-menu-trigger"]` | 91% | 1 |
| logout_button_moved | `HEALED` | `#logout-link-old` | `[data-testid="session-logout-btn"]` | 90% | 1 |
| deleted_fax_feature_rejected | `REJECTED_LOW_CONFIDENCE` | `#legacy-fax-order-btn` | - | 29% | 0 |
| ambiguous_duplicate_promo_rejected | `REJECTED_AMBIGUOUS` | `#promo-apply-legacy` | - | 90% | 2 |

<details><summary>Kopyalamaya Hazır PR Özet Taslağı</summary>

```markdown
### Auto-healed 13 broken UI locators
- `#login-btn` -> `#auth-signin-submit` (tag=button, text~'Sign In', parent=form, conf=1.00)
- `#user-email` -> `input[aria-label="Email address"]` (tag=input, aria~'Email address', placeholder, name=customer_email, selector-token, conf=0.89)
- `#user-password` -> `input[aria-label="Password"]` (tag=input, aria~'Password', placeholder, name=customer_password, selector-token, conf=0.90)
- `#search-box-old` -> `[data-testid="global-search-input"]` (tag=input, aria~'Search catalog', placeholder, selector-token, conf=0.89)
- `#add-backpack-old` -> `[data-testid="add-canvas-backpack"]` (tag=button, text~'Add to Cart', selector-token, conf=0.90)
- `#cart-icon-old` -> `[data-testid="header-cart-link"]` (tag=a, text~'Cart (2)', aria~'Shopping Cart', selector-token, conf=0.85)
- `#checkout-submit-old` -> `[data-testid="complete-order-btn"]` (tag=button, text~'Complete Order', aria~'Complete Order', parent=form, conf=1.00)
- `#coupon-field-v1` -> `[data-testid="coupon-code-input"]` (tag=input, aria~'Coupon Code', placeholder, selector-token, conf=0.90)
- `#coupon-btn-v1` -> `[data-testid="apply-coupon-btn"]` (tag=button, text~'Apply Coupon', selector-token, conf=0.92)
- `#ship-addr-old` -> `input[aria-label="Shipping Address"]` (tag=input, aria~'Shipping Address', placeholder, conf=1.00)
- `#pay-card-v1` -> `[data-testid="payment-credit-card"]` (tag=input, aria~'Credit Card Payment', selector-token, conf=0.86)
- `#user-menu-old` -> `[data-testid="account-menu-trigger"]` (tag=button, text~'Profile', aria~'Account Menu', selector-token, conf=0.91)
- `#logout-link-old` -> `[data-testid="session-logout-btn"]` (tag=button, text~'Log Out', aria~'Sign Out', selector-token, conf=0.90)
```
</details>
