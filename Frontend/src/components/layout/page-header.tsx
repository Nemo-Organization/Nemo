export function PageHeader({
  title,
  description,
}: {
  title: string;
  description?: string;
}) {
  return (
    <section className="min-w-0 space-y-1">
      <h1 className="text-xl font-semibold tracking-tight text-foreground sm:text-2xl">
        {title}
      </h1>
      {description && (
        <p className="text-sm text-muted-foreground [overflow-wrap:anywhere]">
          {description}
        </p>
      )}
    </section>
  );
}
