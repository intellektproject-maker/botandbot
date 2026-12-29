import { ProductPage } from "@/components/admin/products";
export default async function Page({ params }: { params: Promise<{ id: string }> }) { return <ProductPage id={(await params).id} />; }
