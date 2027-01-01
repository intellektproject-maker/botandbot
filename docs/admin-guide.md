# Admin guide

The guide with links and tables to print or share is the [Botnbot admin guide](https://claude.ai/artifact/VV5FjcRWjNGN37jPxG4N5S). This is the short version. The admin is at `/admin`.

## First day

1. Open the one-time link, choose a password, and sign in.
2. Set up two-step sign-in with an authenticator app. The admin opens only after it. Print the ten recovery codes.
3. Open **Launch checklist** in the admin. It shows what is still missing.

## Products

- **One:** **Products**, **Add product**. Fill name, category, price, SKU, photos, specifications, weight, HSN and GST. **Save** keeps a draft. **Save and put on sale** shows it to customers. Then set the stock with **Change stock**.
- **Many:** **Products**, **Import from Excel**.
  1. **Download the empty form** for new products, or **Download my products** to change what you have.
  2. Fill it in. The sheet "How to" explains every column and has an example. Dark blue columns are needed for a new product. Brown columns are what the law asks for: country of origin, manufacturer, importer, net quantity and HSN code.
  3. Choose the file. You see every change and every mistake before anything is saved. If one row is wrong, nothing is saved.
  - An empty cell changes nothing. The word `clear` empties a field. New products stay hidden until their status is `active`.
  - A new row with a name but without price and stock is left out. The list can therefore hold parts that you may sell later.
  - A sample product becomes your own when you give it your price or stock in the file. On its own page, take the tick away at **This is a sample product**.
  - One file holds up to 5,000 rows. Colours and sizes of one product are added on its own page; after that their price and stock are in the file.
- **Photos for many products:** name the files `SKU-1.jpg`, `SKU-2.jpg` and drop them on **Pictures**.
- **Kits:** choose "Kit made of other products" and pick the parts. Stock and GST come from the parts.

## Orders

| Step | Button |
| --- | --- |
| Paid order arrives | **Start packing**, then **Packing slip** |
| Box is closed | **Mark as packed** |
| Courier | **Send the parcel**, with Shiprocket or your own courier |
| Customer changes their mind before it leaves | **Cancel this order**, then **Refund** |
| Return | **Returns**: **Approve**, then **The items are here and checked**, then refund |
| Yellow box on an order | Read it, settle it, **Mark as dealt with** |

## Stock

**Inventory**, **Change stock**: "Stock arrived", "I counted the shelf" or "Remove stock". Orders to suppliers are under **Purchase orders**. **Everything arrived**, then **Add to stock**, adds the goods.

## Marketing and content

Coupons, sales, banners, pages, articles and projects all work the same way: **Add new**, fill, **Save**. Campaign emails go only to customers who agreed. AI drafts go live only after **Approve and publish**.

## Staff

**Staff and roles**, **Invite someone**. Roles: Owner, Catalogue manager, Operations, Finance, Support, Marketing, or your own. The **Audit log** shows who did what.

## Security and privacy

- **Security** shows failed sign-ins, refused requests and changes of access, and what still needs a key. **Sign everyone out** is for emergencies.
- You get an email when something looks like an attack, for each new order, and each morning with the numbers of yesterday.
- A complaint has two clocks: answer in 48 hours, solve in a month. The ticket shows both.
- Someone asks for their data or its deletion: make sure who is asking, then use **Data** or **Erase** next to the name under **Customers**.
- **Incident plan:** [incident-response.md](incident-response.md). Print it.

## When something is wrong

| What you see | What to do |
| --- | --- |
| Paid, but shown as unpaid | **Payments and refunds**, **Check with Razorpay now** |
| Email did not arrive | **Audit log**, **Emails and messages** |
| Product missing in the shop | It is a draft, or its category is off |
| Whole site down | See [operations.md](operations.md) |
