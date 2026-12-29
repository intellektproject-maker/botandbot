/** Words used in the store's frame. English is complete. Tamil and Hindi are drafts: have a native speaker check them before
 *  adding "ta" or "hi" to Languages in the admin settings. A missing key falls back to English. */
const en = {
  search: "Search for a part, SKU or project", categories: "All categories", kits: "Robot kits", projects: "Projects", builder: "Project Builder", fresh: "New arrivals", best: "Best sellers", offers: "Offers", bulk: "Bulk orders",
  account: "Account", signIn: "Sign in", wishlist: "Wishlist", cart: "Cart", home: "Home", menu: "Menu", assistant: "Assistant", add: "Add to cart", buy: "Buy now", outOfStock: "Out of stock", inStock: "In stock", notify: "Tell me when it's back",
  track: "Track order", help: "Help", checkout: "Checkout", emptyCart: "Your cart is empty", viewAll: "View all", bom: "BOM tool", brands: "Brands", guides: "Guides",
};
export type Key = keyof typeof en;
const ta: Partial<Record<Key, string>> = {
  search: "பாகங்கள் அல்லது திட்ட யோசனையைத் தேடுங்கள்", categories: "அனைத்து வகைகள்", kits: "ரோபோ கிட்கள்", projects: "திட்டங்கள்", fresh: "புதியவை", offers: "சலுகைகள்", account: "கணக்கு", signIn: "உள்நுழைக", wishlist: "விருப்பப்பட்டியல்", cart: "கூடை", home: "முகப்பு",
  menu: "மெனு", assistant: "உதவியாளர்", add: "கூடையில் சேர்", buy: "இப்போதே வாங்கு", outOfStock: "இருப்பில் இல்லை", inStock: "இருப்பில் உள்ளது", track: "ஆர்டரைக் கண்காணி", help: "உதவி", emptyCart: "உங்கள் கூடை காலியாக உள்ளது", viewAll: "அனைத்தையும் காண்க",
};
const hi: Partial<Record<Key, string>> = {
  search: "पार्ट्स या प्रोजेक्ट आइडिया खोजें", categories: "सभी श्रेणियाँ", kits: "रोबोट किट", projects: "प्रोजेक्ट", fresh: "नया", offers: "ऑफ़र", account: "खाता", signIn: "साइन इन", wishlist: "विशलिस्ट", cart: "कार्ट", home: "होम",
  menu: "मेनू", assistant: "सहायक", add: "कार्ट में डालें", buy: "अभी खरीदें", outOfStock: "स्टॉक में नहीं", inStock: "स्टॉक में", track: "ऑर्डर ट्रैक करें", help: "सहायता", emptyCart: "आपकी कार्ट खाली है", viewAll: "सभी देखें",
};
const all: Record<string, Partial<Record<Key, string>>> = { en, ta, hi };
export const LANGUAGE_NAMES: Record<string, string> = { en: "English", ta: "தமிழ்", hi: "हिन्दी" };
export const translator = (lang: string) => (k: Key) => all[lang]?.[k] ?? en[k];
