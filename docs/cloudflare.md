# Cloudflare: firewall, robots and fast pictures

The free plan is enough. It has [the managed firewall rules, 5 custom rules and 1 rate limit](https://developers.cloudflare.com/waf/), [protection against floods, and a CDN](https://www.cloudflare.com/personal/). The robot check [Turnstile is free too](https://developers.cloudflare.com/turnstile/plans). About 30 minutes, plus the wait for the names to spread.

Do the steps in this order. The store stays reachable at its Railway address until step 6.

**Where it stands (2 January 2027):** `botnbot.in` runs through the company's Cloudflare account on the free plan, beside `intellektgenie.com`, which is the live company site: do not change anything there. Parts 1 to 4 are done, and the store uses `https://botnbot.in`. Open: parts 5, 6 and 7. **Do part 6 before the launch.** Until then a visitor of the old Railway address can walk around the firewall and hide their own address from the store's limits.

## 1. Move the name to Cloudflare

First make sure that the name is switched on. A new `.in` name needs the [identity check with Aadhaar at GoDaddy](https://www.godaddy.com/en/help/about-in-domains-5835). Until then the registry keeps it on "client hold", nobody can reach it, and Cloudflare cannot find it. Look it up at `https://rdap.nixiregistry.in/rdap/domain/botnbot.in`: the word `client hold` must be gone from `status`.

1. Open a free account at [dash.cloudflare.com](https://dash.cloudflare.com), with two-step sign-in.
2. **Add a domain**: `botnbot.in`, Free plan. Cloudflare copies the records it finds. **Compare them with the list at your domain seller, above all the MX and TXT records for email.**
3. At the domain seller, replace the nameservers with the two that Cloudflare shows.

## 2. Connect Railway

1. Railway already knows both names (added on 1 January 2027 to `store-web`). Nothing to do there. The Railway plan allows two names of your own for each service, and these are the two.
2. Cloudflare, **DNS**, **Records**, **Add record**. Delete an old A, AAAA or CNAME record of `@` and `www` first, if there is one. Leave MX and other TXT records alone.

   | Type | Name | Content | Cloud |
   | --- | --- | --- | --- |
   | CNAME | `@` | `norhn4ep.up.railway.app` | orange (Proxied) |
   | TXT | `_railway-verify` | `railway-verify=96aae5d17c1d050fa8637112354b9ba297df75eabc425a0ec964e9bdd47b5a67` | |
   | CNAME | `www` | `8qeh1c9h.up.railway.app` | orange (Proxied) |
   | TXT | `_railway-verify.www` | `railway-verify=48341313b2a2b816f88784189c7a49b2bb623d19a42e0160c7a7ca7ccedb86c2` | |

   These are not secrets. Everyone can read DNS records.

   The store's emails need four more. They were added on 2 January 2027, and Resend has verified the name. Keep the cloud **grey** (DNS only) on both CNAME records.

   | Type | Name | Content |
   | --- | --- | --- |
   | TXT | `resend._domainkey` | the public key that Resend shows under **Domains** |
   | CNAME | `rsend` | `rsend-apne1.forge.rmta.net` |
   | CNAME | `send` | `send.forge.rmta.net` |
   | TXT | `_dmarc` | `v=DMARC1; p=none;` |
3. **SSL/TLS**, **Overview**: mode **Full**. Railway asks for [Full, and not Full (Strict)](https://docs.railway.com/networking/domains/working-with-domains). "Flexible" would make an endless loop.
4. **SSL/TLS**, **Edge Certificates**: **Always Use HTTPS** on, **Minimum TLS Version** 1.2, **TLS 1.3** on.
5. **Security**, **Settings**: **Email Address Obfuscation** off. It rewrites every page that shows an email address. That breaks the page in the browser, and the store's page policy blocks its script.
6. Wait for the green tick in Railway.

## 3. Tell the store

| Service | Variable | Value |
| --- | --- | --- |
| store-api, store-web | `SITE_URL` | `https://botnbot.in` |
| store-api | `ALLOWED_ORIGINS` | `https://store-web-production-34ec1069.up.railway.app`. Lets people still sign in and order at the old address. Remove it in part 6 |
| store-web | `CLIENT_IP_HEADER` | `x-real-ip`. Railway puts the visitor's own address there, also behind Cloudflare. Without it, the store sees Cloudflare's address, many visitors count as one, and the limits stop everyone |

Leave `TRUSTED_PROXY_COUNT` on `store-api` as it is, and do not set it on `store-web`: on Railway, `x-forwarded-for` ends with Cloudflare and Railway and does not hold the visitor. Deploy both services. GitHub's check already looks at `https://botnbot.in`. Open `https://botnbot.in` and sign in. In the admin, **Security** should show your own address and not one of Cloudflare's. Check your address at [whatismyip.com](https://www.whatismyip.com).

## 4. Firewall rules

**Security**, **Security rules**. The free managed rules are on by themselves.

| Rule | Expression | Action |
| --- | --- | --- |
| Let the payment and courier messages through. Place it first | `starts_with(http.request.uri.path, "/api/v1/webhooks/")` | Skip: all remaining custom rules, rate limiting rules, managed rules |
| Admin only from India | `(starts_with(http.request.uri.path, "/admin") or starts_with(http.request.uri.path, "/api/v1/admin")) and ip.src.country ne "IN"` | Managed challenge |
| Paths that only robots ask for | `http.request.uri.path contains "/wp-" or http.request.uri.path contains ".php" or http.request.uri.path contains "/.env" or http.request.uri.path contains "/.git"` | Block |
| Odd tools at the forms | `starts_with(http.request.uri.path, "/api/v1/auth/") and http.user_agent eq ""` | Block |
| Rate limit | `starts_with(http.request.uri.path, "/api/v1/auth/")`, by IP, 20 requests in 10 seconds | Block for 10 seconds |

**Bot Fight Mode: leave it off.** It works on [all traffic of the domain](https://developers.cloudflare.com/bots/plans/free), and its puzzle can stop Razorpay's messages, Shiprocket and the check from GitHub. Turnstile and the store's own limits do this work. If robots become a problem, turn it on and send one test payment message from Razorpay's dashboard.

**Caching:** leave the standard. Pictures and scripts are kept near the visitor by themselves. Pages, prices and carts are marked as private and are never stored.

## 5. Robot check on the forms

1. Cloudflare, **Turnstile**, **Add widget**: name `Botnbot`, hostname `botnbot.in`, mode **Managed**.
2. Put both keys into the variables of `store-api`: `TURNSTILE_SITE_KEY` and `TURNSTILE_SECRET_KEY`. Deploy.
3. Open the registration page. The small box appears above the button.

## 6. Lock the back door

Everyone who knows the Railway address could still walk around the firewall. This closes it.

1. Railway, `store-web`, **Variables**: `ORIGIN_KEY` = `${{secret(40)}}`. Do not deploy yet. Copy the value with the eye icon.
2. Cloudflare, **Rules**, **Transform Rules**, **Modify Request Header**: all incoming requests, **Set static**, header `x-origin-key`, and the copied value.
3. Now deploy `store-web`.
4. `https://botnbot.in` works. The address that ends in `up.railway.app` answers "Please open the store at its own address." Only `/healthz` stays open, for Railway.

If the store answers "Please open the store at its own address" at its own name, the two values differ. Remove `ORIGIN_KEY` and deploy, then try again.

## 7. Watch it

- Free monitor every five minutes, for example [UptimeRobot](https://uptimerobot.com): `https://botnbot.in/healthz`, with an email or a message to your phone.
- GitHub checks the store and its certificate at `https://botnbot.in`. It skips many runs, so this is not a fast alarm: see [operations](operations.md).
- Cloudflare, **Notifications**: turn on "HTTP DDoS attack alert".
- Once a week, look at **Security**, **Events** in Cloudflare and at **Security** in the admin.

## During an attack

**Security**, **Settings**, **Under Attack Mode**. Every visitor waits five seconds. Payment messages may be stopped too, so use **Check with Razorpay now** in the admin afterwards. Turn it off again when it is quiet.
