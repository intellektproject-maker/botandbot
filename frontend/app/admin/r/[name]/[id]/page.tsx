import { RegistryForm } from "@/components/admin/registry";
export default async function Page({ params }: { params: Promise<{ name: string; id: string }> }) { const { name, id } = await params; return <RegistryForm key={`${name}${id}`} name={name} id={id} />; }
