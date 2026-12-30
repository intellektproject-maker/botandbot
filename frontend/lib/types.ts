/** Money arrives as a decimal string and is only ever displayed here. The server does every calculation. */
export type Money = string;

export type Card = {
  id: number; name: string; slug: string; kind: "simple" | "kit"; sku: string; variant_id: number; variant_count: number; brand: string | null; category: { name: string; slug: string };
  short_description: string; image: string | null; image_2: string | null; image_alt: string; key_specs: { label: string; value: string }[]; art: string; price: Money; regular_price: Money; discount_pct: number; promo_label: string | null; promo_ends_at: string | null;
  stock: number; in_stock: boolean; low_stock: boolean; min_qty: number; max_qty: number; voltage: string; current: string; rating: string; rating_count: number; is_new: boolean; is_demo: boolean;
};
export type Variant = { id: number; sku: string; title: string; options: Record<string, string>; price: Money; regular_price: Money; stock: number; min_qty: number; max_qty: number; tiers: { min_qty: number; unit_price: Money }[] };
export type KitOption = { variant_id: number; name: string; sku: string; slug: string; price: Money; stock: number; art: string; image: string | null };
export type KitItem = KitOption & { qty: number; max_qty: number; is_optional: boolean; note: string; alternatives: KitOption[] };
export type Crumb = { name: string; slug: string };
export type Product = Card & {
  description: string; video_url: string | null; model_number: string; brand_slug: string | null; power_rating: string; dimensions: string; weight: string; material: string; compatibility: string; package_contents: string[];
  pin_configuration: { pin: string; use: string }[]; sample_code: string; manufacturer: string; importer: string; net_quantity: string; country_of_origin: string; warranty: string; hsn_code: string; gst_rate: string; shipping_class: string;
  images: { url: string; alt: string }[]; documents: { kind: string; title: string; url: string }[]; tags: Crumb[]; specs: { key: string; label: string; value: string; unit: string; group: string }[];
  breadcrumb: Crumb[]; variants: Variant[]; kit: { discount_pct: string; items: KitItem[] } | null; related: Card[]; accessories: Card[]; bought_together: Card[]; replacements: Card[];
  seo_title: string; seo_description: string; updated_at: string; rating_spread: Record<string, number>; ai_available: boolean;
};
export type Facet = { value: string; count: number };
export type Listing = {
  items: Card[]; total: number; page: number; per_page: number; pages: number; understood: Record<string, unknown>;
  facets: { brands: (Crumb & { count: number })[]; categories: (Crumb & { count: number })[]; price: { min: Money; max: Money }; voltage: Facet[]; current: Facet[]; origins: Facet[]; specs: { key: string; label: string; unit: string; values: Facet[] }[] };
};
export type CategoryNode = { name: string; slug: string; art: string; image: string | null; count: number; children: CategoryNode[] };
export type Store = {
  branding: { name: string; tagline: string; logo_url: string; logo_dark_url: string; favicon_url: string; color_primary: string; color_ink: string; color_accent: string };
  contact: { email: string; phone: string; phone_alt: string; whatsapp: string; hours: string; address: string }; social: Record<string, string>;
  home: { sections: string[]; builder_image: string; bulk_image: string; about_image: string }; seo: { default_description: string; google_site_verification: string; ga_measurement_id: string };
  artwork: { pictures: Record<string, string> }; localisation: { languages: string[] }; demo: { is_demo_catalogue: boolean };
  seller: { legal_name: string; address: string; gstin: string; cin: string; grievance_officer: string; grievance_title: string; grievance_contact: string }; checkout: { free_shipping_above: number; guest_checkout: boolean; cod_enabled: boolean };
  return_window_days: number; loyalty: { enabled: boolean; earn_per_100: number; point_value: number }; assistant: { enabled: boolean; greeting: string; mode: "ai" | "catalogue"; helper: { enabled: boolean; seconds: number; message: string } }; payments_mode: string;
  categories: CategoryNode[]; announcements: { title: string; link_url: string | null }[]; states: { code: string; name: string }[];
};
export type ProjectCard = { slug: string; title: string; summary: string; skill_level: string; controller: string; build_hours: number; art: string; image: string | null; is_featured: boolean; cost: Money; part_count: number; complete: boolean; all_in_stock: boolean };
/** A part the build needs that the store does not sell yet. */
export type MissingPart = { name: string; qty: number; reason: string; is_optional: boolean };
export type Part = { variant_id: number; sku: string; name: string; slug: string; qty: number; reason: string; unit_price: Money; line_total: Money; stock: number; in_stock: boolean; art: string; category_slug: string; image: string | null };
export type Check = { level: "ok" | "warn" | "unknown"; title: string; detail: string; sources: Crumb[] };
export type Connection = { from: string; to: string; note?: string };
export type Resource = { title: string; url: string };
export type Project = ProjectCard & { overview: string; connections: Connection[]; resources: Resource[]; required: Part[]; optional: Part[]; missing: MissingPart[]; checks: Check[] };
export type PostCard = { slug: string; kind: string; title: string; excerpt: string; cover_url: string | null; author: string; published_at: string };
export type Banner = { placement: "hero" | "promo"; title: string; subtitle: string; image_url: string | null; mobile_image_url: string | null; video_url: string | null; theme: "dark" | "light"; link_url: string | null; link_label: string };
export type Home = {
  banners: Banner[]; best_sellers: Card[]; new_arrivals: Card[]; deals: Card[]; kits: Card[]; projects: ProjectCard[];
  brands: (Crumb & { description: string; logo_url: string | null; count: number })[]; posts: PostCard[];
};
export type TaxBreakup = { place_of_supply: string; interstate: boolean; sgst_label: string; cgst: Money; sgst: Money; igst: Money; rates: { rate: string; taxable: Money; tax: Money }[] };
export type Totals = { items_total: Money; savings: Money; coupon_code: string | null; coupon_discount: Money; points: number; points_discount: Money; shipping: Money; shipping_before_offer: Money; cod_fee: Money; tax: Money; tax_breakup: TaxBreakup; grand_total: Money };
export type CartLine = {
  id: number; variant_id: number; product_id: number; name: string; slug: string; sku: string; kind: string; qty: number; min_qty: number; max_qty: number; unit_price: Money; regular_price: Money; line_total: Money; stock: number;
  problem: string | null; image: string | null; art: string; gst_rate: string; parts: { name: string; qty: number }[]; tiers: { min_qty: number; unit_price: Money }[];
};
export type Cart = { items: CartLine[]; saved: CartLine[]; count: number; totals: Totals | null; coupon_error: string | null; can_checkout: boolean; free_shipping_above: number; points: { balance: number; max_usable: number } | null; coupon_code: string | null };
export type ShippingMethod = { code: string; name: string; price: Money; cod: boolean; eta_text: string; source: string };
export type Delivery = { pincode: string; weight_g: number; notice: string; cod_available: boolean; methods: ShippingMethod[]; serviceable: boolean; message: string; states?: string[]; payment_methods?: { code: string; name: string; mode?: string; fee?: Money }[]; selected?: string };
export type Me = {
  id: number; name: string; email: string; phone: string | null; email_verified: boolean; is_staff: boolean; account_type: string; company_name: string; gstin: string; preferences: Record<string, boolean>; totp_enabled: boolean;
  referral_code: string; permissions: string[]; has_password: boolean; two_step_needed: boolean; recovery_codes_left: number; phone_verified: boolean; phone_codes: boolean;
};
export type Address = { id?: number; label?: string; is_default?: boolean; name: string; phone: string; line1: string; line2: string; city: string; state_code: string; pincode: string };
export type OrderSummary = { number: string; status: string; status_label: string; payment_status: string; payment_method: string; grand_total: Money; created_at: string; item_count: number; preview: { name: string; qty: number; slug: string | null; image: string | null; art: string }[] };
export type ShipmentView = { direction: string; courier: string; awb: string | null; tracking_url: string; status: string; events: { status: string; location: string; description: string; at: string }[] };
export type TimelineEntry = { status: string; label: string; note: string; at: string };
export type Order = OrderSummary & {
  customer_name: string; email: string; phone: string; company_name: string; gstin: string; shipping_address: Address; billing_address: Address; shipping_method: string; eta_text: string; items_total: Money; coupon_code: string;
  coupon_discount: Money; points_discount: Money; shipping_total: Money; cod_fee: Money; tax_total: Money; tax_breakup: TaxBreakup; delivered_at: string | null;
  items: { id: number; name: string; sku: string; slug: string | null; image: string | null; art: string; kit_name: string; qty: number; returnable_qty: number; unit_price: Money; line_total: Money; gst_rate: string }[];
  timeline: TimelineEntry[]; shipments: ShipmentView[]; invoice: { number: string; date: string } | null; refunds: { amount: Money; status: string; at: string }[];
  returns: { number: string; kind: string; status: string; reason: string; note: string; at: string }[]; can_pay: boolean; can_cancel: boolean; cancel_pending: boolean; can_return: boolean;
};
export type PaymentStart = { key_id: string; razorpay_order_id: string; amount: number; currency: string; mode: string; order_number: string; prefill: { name: string; email: string; contact: string } };
export type Placed = { order_number: string; access_token: string; status: string; payment: PaymentStart | null };
export type Page<T> = { items: T[]; total: number; page: number; pages: number };
export type Bom = { title: string; items: Part[]; total: Money; all_in_stock: boolean };
export type ChatReply = { mode: string; text: string; bom: Bom | null; sources: { title: string; url: string; kind: string }[]; notice: string; conversation: string };
export type Quotation = {
  id: number; number: string; kind: string; status: string; name: string; organisation: string; organisation_type: string; email: string; phone: string; gstin: string; requirement: string; valid_until: string | null; terms: string;
  created_at: string; has_po: boolean; shipping_charge: Money; order_id: number | null; total: Money | null;
  items: { variant_id: number; name: string; sku: string; slug: string; qty: number; list_price: Money; unit_price: Money | null }[];
};
export type Ticket = { id: number; number: string; subject: string; category: string; status: string; name: string; email: string; created_at: string; updated_at: string; answer_by: string | null; solve_by: string | null; answered_at: string | null; messages: { from_staff: boolean; internal: boolean; body: string; at: string }[] };
