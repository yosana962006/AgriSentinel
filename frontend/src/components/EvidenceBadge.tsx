import type { EvidenceInfo } from '../types/api';

const TYPE_STYLES: Record<string, { label: string; cls: string }> = {
  direct_observation: {
    label: 'Direct Observation',
    cls: 'bg-[#E5F2EA] text-[#1D5B39] border-[#BBDCC7]',
  },
  derived_index: {
    label: 'Derived Index',
    cls: 'bg-[#E9F0F8] text-[#1E4B7A] border-[#BFD4EC]',
  },
  reconstructed_estimate: {
    label: 'Model / Grid Estimate',
    cls: 'bg-[#F5EFE2] text-[#7D571D] border-[#E3D3B1]',
  },
  official_warning: {
    label: 'Official Authority Alert',
    cls: 'bg-[#FBEAE7] text-[#942919] border-[#EBC0B8]',
  },
  ml_prediction: {
    label: 'ML Prediction',
    cls: 'bg-[#F2ECF8] text-[#5B2D86] border-[#D8C5EC]',
  },
};

export function EvidenceBadge({ evidence }: { evidence?: EvidenceInfo }) {
  if (!evidence) return null;
  const style = TYPE_STYLES[evidence.measurement_type] ?? {
    label: evidence.measurement_type,
    cls: 'bg-[#F2F0E8] text-[#445249] border-[#D8D5C9]',
  };

  return (
    <div className="mt-2 flex flex-wrap items-center gap-1.5 text-[11px]">
      <span className={`rounded border px-2 py-0.5 font-medium ${style.cls}`}>
        {style.label}
      </span>
      <span className="rounded bg-[#F4F2EC] px-2 py-0.5 text-[#445249]">
        {evidence.data_source}
      </span>
      <span className="rounded bg-[#F4F2EC] px-2 py-0.5 font-mono text-[#445249]">
        {evidence.spatial_resolution}
      </span>
    </div>
  );
}
