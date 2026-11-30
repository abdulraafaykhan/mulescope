/** Title of an Evaluation section with a one-line plain-English explanation. */
export function SectionHeader({ title, blurb }: { title: string; blurb: string }) {
  return (
    <div>
      <h1 className="text-xl font-semibold">{title}</h1>
      <p className="text-sm text-muted">{blurb}</p>
    </div>
  );
}
