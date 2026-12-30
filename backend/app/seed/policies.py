"""The legal pages. A lawyer still has to approve them, which is why each one starts as a draft that staff can see.

Written for: Consumer Protection (E-Commerce) Rules 2020, Digital Personal Data Protection Act 2023 and Rules 2025, IT Act 2000,
Legal Metrology (Packaged Commodities) Rules 2011 and the CGST Rules 2017. The seller's name, address, GSTIN and grievance officer
come from Settings and are shown by the page itself, so they are never out of date here."""
from typing import Any

from sqlalchemy import text

NOTE = "<p><em>Draft for review. The store owner and a qualified adviser should confirm this text before launch.</em></p>"

SHIPPING = """<h2>Where we deliver</h2><p>We deliver to most PIN codes in India. Enter yours on any product page to check. If we cannot reach your PIN code, checkout tells you before you pay.</p>
<h2>Charges</h2><p>The delivery charge depends on weight, size and destination. The full charge, with its GST, is shown before you pay. A cash on delivery fee, if there is one, is shown on its own line.</p>
<h2>Delivery times</h2><p>We show a delivery estimate only when we have a real one from the courier or from our own dispatch team. You get the courier's name and tracking number when your order leaves us. Weather, strikes, public holidays and remote locations can cause delays.</p>
<h2>If your order is late</h2><p>If an order has not arrived by the date we gave you, you can cancel it and get a full refund, unless the delay was caused by something nobody could control.</p>
<h2>Batteries and restricted goods</h2><p>Lithium and lead-acid batteries have transport limits. Some addresses cannot receive them. Checkout tells you before you pay.</p>
<h2>Damaged or wrong parcels</h2><p>If a parcel looks opened or damaged, take photos before you open it. Please tell us within 48 hours of delivery, because that helps us claim from the courier. Telling us later does not take away your rights if an item is faulty.</p>"""

CANCEL = """<h2>Before we pack your order</h2><p>Open the order and choose <strong>Cancel</strong>. A cash on delivery order is cancelled at once. For a paid order, we confirm the cancellation and send the full amount back.</p>
<h2>After we pack or ship it</h2><p>It can no longer be cancelled. You can return it after delivery instead. See the <a href="/cancellation-refund-policy">return and refund policy</a>.</p>
<h2>Charges</h2><p>We never charge you for cancelling.</p>
<h2>If we have to cancel</h2><p>We may cancel if an item is out of stock, if we cannot deliver to your address, if a price was clearly a mistake, or if we suspect fraud. We tell you the reason and refund every rupee you paid, including delivery.</p>
<h2>When the money comes back</h2><p>We start the refund within 2 working days of the cancellation. Banks usually show it in 5 to 7 working days. It goes to the same card, UPI ID or account that you paid from.</p>"""

RETURNS = """<h2>When you can return something</h2><p>You can ask for a return from your order page within the return window shown there, which starts on the day of delivery.</p>
<h2>Faulty, damaged, wrong or not as described</h2><p>We always take these back. You choose a replacement or a full refund, and we pay for the return. This also applies to items listed below as not returnable.</p>
<h2>You changed your mind</h2><p>Items must be unused, with their packaging and accessories. You pay for the return courier, and we refund the price of the item.</p>
<h2>What we cannot take back if you changed your mind</h2><ul><li>Components that have been soldered, modified or powered</li><li>Batteries that have been used or charged</li><li>Cut lengths of wire and opened consumables</li><li>Kits made to order</li></ul>
<h2>How to return</h2><ol><li>Open your order and choose <strong>Request a return</strong>. Add the reason.</li><li>We reply within 2 working days with the pickup or courier details.</li><li>We check the item within 3 working days of receiving it, and tell you the result.</li></ol>
<h2>Refunds</h2><p>We send the refund within 2 working days after the check, to the card, UPI ID or account that you paid from. Banks usually show it in 5 to 7 working days. For cash on delivery orders, we ask for a bank account or UPI ID in a private message, and never on the phone. You receive a GST credit note.</p>
<h2>Cancelling</h2><p>To stop an order before we pack it, see the <a href="/cancellation-policy">cancellation policy</a>.</p>"""

WARRANTY = """<h2>What is covered</h2><p>The product page shows the warranty for each item and who gives it. If the page shows no warranty, the item is covered for faults on arrival, which you should report within the return window.</p>
<h2>What is not covered</h2><p>Damage from wrong voltage, reversed polarity, short circuits, static, soldering, water or misuse.</p>
<h2>How to claim</h2><p>Open a support ticket with your order number, photos and a short description of your circuit. We may ask you to send the item back for testing.</p>
<p>Nothing here limits your rights under the Consumer Protection Act, 2019.</p>"""

PRIVACY = """<p>This notice explains what personal data this store collects, why, and what you can do about it. It is written for the Digital Personal Data Protection Act, 2023.</p>
<h2>What we collect and why</h2><table><thead><tr><th>Data</th><th>Why we need it</th></tr></thead><tbody>
<tr><td>Name, email, mobile number and addresses</td><td>To deliver your order, send its updates and answer you</td></tr>
<tr><td>Company name and GSTIN, if you give them</td><td>To make a business invoice</td></tr>
<tr><td>Orders, returns, invoices and payment status</td><td>To serve you, and because tax and company law require it</td></tr>
<tr><td>Support messages, reviews and questions</td><td>To help you and to show reviews to other shoppers</td></tr>
<tr><td>Internet address, browser and sign-in times</td><td>To protect accounts and to investigate attacks</td></tr>
<tr><td>Searches and messages to the assistant</td><td>To answer you and improve what we stock</td></tr>
<tr><td>Pages you visit, only if you allow analytics</td><td>To see which pages work</td></tr></tbody></table>
<p>Razorpay handles your card, UPI and bank details in its own window. We never see or store them.</p>
<h2>Your consent</h2><p>We ask before we send offers, cart reminders or WhatsApp messages, and before analytics starts. Nothing is ticked for you. You can take back any consent as easily as you gave it, in your account or from the link in the email. Your orders are not affected.</p>
<h2>Who receives it</h2><p>Only companies that do a job for us, and only what that job needs: Razorpay for payments, the courier for delivery, our email and WhatsApp providers for messages, our hosting company, and an AI provider for the assistant. Some of them may keep data outside India, as the law allows. We do not sell personal data.</p>
<h2>How long we keep it</h2><ul><li>Orders and invoices: 8 years, for tax and company law</li><li>Your account: until you delete it, or after 3 years without use. We warn you 30 days before</li><li>Support messages and unused quotations: 3 years</li><li>Assistant chats: 1 year with an account, 30 days without</li><li>Security records: 400 days</li></ul>
<h2>How we protect it</h2><p>Everything travels encrypted. Phone numbers, street addresses and uploaded purchase orders are encrypted in our database. Backups are encrypted. Only staff who need your data can open it, with two-step sign-in, and their changes are recorded.</p>
<h2>Your rights</h2><p>Open <a href="/account/privacy">Privacy in your account</a> to:</p><ul><li>download a copy of your data</li><li>correct it</li><li>see and withdraw consent</li><li>delete your account</li></ul>
<p>You can also name someone who may use these rights if you die or cannot act for yourself. If you have no account, or need help, send a <a href="/support?topic=privacy">privacy request</a>. We finish it within 30 days.</p>
<h2>Children</h2><p>Accounts are for people aged 18 or older. A parent or guardian should order for anyone younger. We do not track children or show them targeted advertising. If you think a child has given us data, tell us and we will delete it.</p>
<h2>The assistant</h2><p>Your messages may be processed by an AI provider. Please do not type passwords, card numbers or personal details there.</p>
<h2>Cookies</h2><p>We use essential cookies for sign-in, the cart and security. Analytics cookies start only if you agree. You can change your answer from <strong>Cookie settings</strong> at the bottom of every page.</p>
<h2>If something goes wrong</h2><p>If a data breach affects you, we will tell you without delay what happened, what it means for you and what to do. We will also inform the Data Protection Board of India and CERT-In as the law requires.</p>
<h2>Questions and complaints</h2><p>Write to the grievance officer named on the <a href="/grievance-redressal">grievance page</a>. If you are not satisfied with our answer, you can complain to the Data Protection Board of India.</p>"""

TERMS = """<h2>Who you are buying from</h2><p>This store sells its own stock. The seller's legal name, address, GSTIN and contact details are at the bottom of every page and on your invoice.</p>
<h2>Who can order</h2><p>You must be 18 or older. A parent or guardian can order for a younger person.</p>
<h2>Prices</h2><p>Prices are in Indian rupees and include GST. Before you pay, checkout shows one total, with the delivery charge, any cash on delivery fee, discounts and GST listed. If we list a wrong price by mistake, we contact you before we send the order, and you can cancel for a full refund.</p>
<h2>Orders</h2><p>An order is accepted when we send you a confirmation. If an item turns out to be unavailable, we refund it in full.</p>
<h2>Payment</h2><p>Online payments are handled by Razorpay over an encrypted connection. We offer the methods that Razorpay shows for your order, and cash on delivery where it is available. If a payment is wrong or was not made by you, tell us and your bank at once. Your right to ask your bank for a chargeback is not affected.</p>
<h2>Delivery, cancellation, returns and warranty</h2><p>See the <a href="/shipping-policy">shipping</a>, <a href="/cancellation-policy">cancellation</a>, <a href="/cancellation-refund-policy">return and refund</a> and <a href="/warranty-policy">warranty</a> policies. They are part of these terms.</p>
<h2>Product information</h2><p>We show the details that the maker gives us, including the country of origin, and the importer for imported goods. If a page is wrong, tell us, and we will put it right.</p>
<h2>Reviews</h2><p>Reviews come from customers. We mark those from people who bought the item here. We do not write reviews ourselves or pay for them.</p>
<h2>Using components safely</h2><p>Electronic parts can cause shock, burns or fire if used wrongly. Follow the datasheet. Adults should supervise children. Work on mains voltage must be done by a qualified person.</p>
<h2>Guidance from the assistant and Project Builder</h2><p>Suggestions are based on our product data and are meant to help you start. Check the datasheets before you build something that matters for safety.</p>
<h2>Your account</h2><p>Keep your password to yourself. Do not try to break into the store, copy it in bulk with robots, or use it for anything unlawful. We may close an account that does.</p>
<h2>Complaints and law</h2><p>See the <a href="/grievance-redressal">grievance page</a>. Indian law applies. Nothing in these terms takes away your rights under the Consumer Protection Act, 2019, including the right to complain to a consumer commission where you live.</p>"""

GRIEVANCE = """<p>We want to fix problems quickly. Most questions are answered fastest through <a href="/support">support</a>. If you are not happy with the answer, make a complaint here.</p>
<h2>How to complain</h2><ol><li>Send a <a href="/support?topic=grievance">complaint</a>, or write to the grievance officer named on this page.</li><li>You get a complaint number by email at once. Use it to follow the complaint.</li><li>The grievance officer replies within 48 hours.</li><li>We resolve the complaint within one month.</li></ol>
<h2>If we do not solve it</h2><p>You can contact the National Consumer Helpline by calling 1915 or at <a href="https://consumerhelpline.gov.in">consumerhelpline.gov.in</a>. You can also complain to the consumer commission where you live. For personal data, you can complain to the Data Protection Board of India.</p>
<h2>Report a security problem</h2><p>If you find a weakness in this website, please send it to the contact email with the word “security” in the subject. Do not open other people's data, and give us time to fix it before you tell others. We will thank you and will not take action against careful, honest research.</p>"""

PAGES = [
    dict(slug="shipping-policy", title="Shipping policy", seo="How Botandbot delivers across India.", body=NOTE + SHIPPING),
    dict(slug="cancellation-policy", title="Cancellation policy", seo="How to cancel an order, and when the money comes back.", body=NOTE + CANCEL),
    dict(slug="cancellation-refund-policy", title="Return and refund policy", seo="How to return an item and get a refund.", body=NOTE + RETURNS),
    dict(slug="warranty-policy", title="Warranty policy", seo="Warranty cover for products bought from Botandbot.", body=NOTE + WARRANTY),
    dict(slug="privacy-policy", title="Privacy policy", seo="What data Botandbot collects, why, and how to control it.", body=NOTE + PRIVACY),
    dict(slug="terms-and-conditions", title="Terms and conditions", seo="Terms for buying from Botandbot.", body=NOTE + TERMS),
    dict(slug="grievance-redressal", title="Complaints and grievance officer", seo="How to complain, who answers, and how soon.", body=NOTE + GRIEVANCE),
]


def install(connection: Any) -> None:
    """Adds missing pages and refreshes the ones that are still our draft. A page that the owner has approved or rewritten is left alone."""
    if not connection.scalar(text("SELECT count(*) FROM content_pages")):
        return  # a new store gets them from the seed
    for p in PAGES:
        row = connection.execute(text("SELECT needs_review, body FROM content_pages WHERE slug = :slug"), {"slug": p["slug"]}).first()
        if row is None:
            connection.execute(text("INSERT INTO content_pages (slug, title, body, seo_description, needs_review, is_published) VALUES (:slug, :title, :body, :seo, true, true)"), p)
        elif row.needs_review and row.body.startswith(NOTE):
            connection.execute(text("UPDATE content_pages SET title = :title, body = :body, seo_description = :seo, updated_at = now() WHERE slug = :slug"), p)
