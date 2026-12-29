import { OrderPage } from "@/components/admin/orders";
export default async function Page({ params }: { params: Promise<{ number: string }> }) { return <OrderPage number={(await params).number} />; }
