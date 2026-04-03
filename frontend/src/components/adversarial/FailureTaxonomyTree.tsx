"use client";

type TaxonomyNode = {
  label: string;
  count: number;
  children?: TaxonomyNode[];
};

type FailureTaxonomyTreeProps = {
  nodes: TaxonomyNode[];
};

export type { TaxonomyNode };

function Branch({ node }: { node: TaxonomyNode }) {
  return (
    <div className="grid gap-3 rounded-2xl border border-white/10 bg-white/[0.03] p-4">
      <div className="flex items-center justify-between gap-3">
        <span className="text-sm font-medium text-white">{node.label}</span>
        <span className="rounded-full border border-white/10 px-3 py-1 text-xs uppercase tracking-[0.18em] text-slate-400">
          {node.count}
        </span>
      </div>
      {node.children?.length ? (
        <div className="grid gap-2 border-l border-white/10 pl-4">
          {node.children.map((child) => (
            <Branch key={`${node.label}-${child.label}`} node={child} />
          ))}
        </div>
      ) : null}
    </div>
  );
}

export default function FailureTaxonomyTree({
  nodes,
}: FailureTaxonomyTreeProps) {
  if (nodes.length === 0) {
    return (
      <div className="rounded-3xl border border-dashed border-white/15 bg-white/[0.03] p-8 text-center text-sm text-slate-400">
        No failure taxonomy is available for this run yet.
      </div>
    );
  }

  return (
    <div className="grid gap-3">
      {nodes.map((node) => (
        <Branch key={node.label} node={node} />
      ))}
    </div>
  );
}
