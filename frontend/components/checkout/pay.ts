import { api, ApiFail } from "@/lib/api";
import type { PaymentStart } from "@/lib/types";

type Handler = { razorpay_payment_id: string; razorpay_order_id: string; razorpay_signature: string };
type Checkout = { open: () => void; on: (e: string, f: (r: { error?: { description?: string } }) => void) => void };
declare global { interface Window { Razorpay?: new (o: Record<string, unknown>) => Checkout } }

const SRC = "https://checkout.razorpay.com/v1/checkout.js";
let loading: Promise<void> | null = null;
function load() {
  if (window.Razorpay) return Promise.resolve();
  loading ??= new Promise<void>((ok, no) => {
    const s = document.createElement("script");
    s.src = SRC; s.async = true; s.onload = () => ok();
    s.onerror = () => { loading = null; s.remove(); no(new ApiFail(0, "script", "The payment window could not load. Check your connection or ad blocker and try again.")); };
    document.head.append(s);
  });
  return loading;
}

export const orderToken = {
  get: (n: string) => { try { return sessionStorage.getItem(`order:${n}`) ?? localStorage.getItem(`order:${n}`) ?? ""; } catch { return ""; } },
  set: (n: string, t: string) => { try { localStorage.setItem(`order:${n}`, t); } catch { try { sessionStorage.setItem(`order:${n}`, t); } catch { /* not available */ } } },
};
export const tokenHeader = (n: string): Record<string, string> => { const t = orderToken.get(n); return t ? { "X-Order-Token": t } : {}; };

/** Opens Razorpay Checkout, then asks our server to verify the result. The browser never decides that an order is paid. */
export async function pay(p: PaymentStart, store: { name: string; color: string }): Promise<"paid" | "pending" | "closed"> {
  await load();
  return new Promise((done, fail) => {
    const box = new window.Razorpay!({
      key: p.key_id, order_id: p.razorpay_order_id, amount: p.amount, currency: p.currency, name: store.name, description: `Order ${p.order_number}`, prefill: p.prefill, theme: { color: store.color }, retry: { enabled: true },
      handler: async (r: Handler) => {
        try {
          const v = await api<{ status: string; payment_status: string }>("POST", `/payments/${p.order_number}/verify`, { body: { razorpay_payment_id: r.razorpay_payment_id, razorpay_signature: r.razorpay_signature }, headers: tokenHeader(p.order_number) });
          done(v.payment_status === "paid" ? "paid" : "pending");
        } catch (e) { if (e instanceof ApiFail && (e.status === 0 || e.status >= 500)) done("pending"); else fail(e); }
      },
      modal: { ondismiss: () => done("closed"), confirm_close: true },
    });
    box.open();
  });
}
