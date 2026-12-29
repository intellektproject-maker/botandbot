import { RegistryList } from "@/components/admin/registry";
export default async function Page({ params }: { params: Promise<{ name: string }> }) { const { name } = await params; return <RegistryList key={name} name={name} />; }
