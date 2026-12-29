/** Answers when this server runs. It does not ask the API, so a short API restart does not take the shop window down. */
export const dynamic = "force-dynamic";
export const GET = () => Response.json({ status: "ok" }, { headers: { "Cache-Control": "no-store" } });
