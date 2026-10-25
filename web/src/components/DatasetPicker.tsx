import type { Dataset } from '../api/types'
import { openDataset } from '../api/hub'

const SOURCES: Record<string, string> = { steam: 'Steam', app_store: 'Google Play' }
// Each option reads "Source: Title", e.g. "Steam: Terraria". The Build page's list uses the same names.
export const datasetLabel = (row: Pick<Dataset, 'source_type' | 'title'>) => `${SOURCES[row.source_type] ?? row.source_type}: ${row.title}`

export function DatasetPicker({ datasets, selected }: { datasets: Dataset[]; selected: string | null }) {
  return <div className="dataset-picker">
    <label htmlFor="dataset-picker">Dataset</label>
    <select id="dataset-picker" value={selected ?? ''} onChange={(event) => openDataset(event.target.value, window.location.hash === '#/compare' ? '#/compare' : undefined)}>
      {!selected && <option value="" disabled>{datasets.length ? 'Choose a dataset' : 'No built datasets'}</option>}
      {datasets.map((row) => <option key={row.slug} value={row.slug}>{datasetLabel(row)}</option>)}
    </select>
  </div>
}
