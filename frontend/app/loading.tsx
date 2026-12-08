import { LoadingGrid } from "@/components/query-state";

export default function Loading() {
  return (
    <main className="page-shell py-14">
      <p className="eyebrow">翻阅</p>
      <div className="mt-8">
        <LoadingGrid count={3} />
      </div>
    </main>
  );
}
