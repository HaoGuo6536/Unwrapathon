import type { Dataset } from '../api/types'
import { openDataset } from '../api/hub'

export function DatasetPicker({ datasets, selected }: { datasets: Dataset[]; selected: string | null }) {
  return <div className="dataset-picker">
    <label htmlFor="dataset-picker">Dataset</label>
    <select id="dataset-picker" value={selected ?? ''} onChange={(event) => openDataset(event.target.value)}>
      {!selected && <option value="" disabled>{datasets.length ? 'Choose a dataset' : 'No built datasets'}</option>}
      {datasets.map((row) => <option key={row.slug} value={row.slug}>{row.title} · {row.source_type === 'steam' ? 'Steam' : row.source_type === 'app_store' ? 'Google Play' : row.source_type} · {row.records?.toLocaleString('en-US') ?? 'unknown'} records</option>)}
    </select>
    <a className="add-link" href="#/build">Add a game or app</a>
  </div>
}
