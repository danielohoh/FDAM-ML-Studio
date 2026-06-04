import styles from './DatasetPreviewTable.module.css'

interface DatasetPreviewTableProps {
  columns: string[]
  rows: Record<string, unknown>[]
}

function renderCell(value: unknown): string {
  if (value == null) return '—'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

export function DatasetPreviewTable({ columns, rows }: DatasetPreviewTableProps) {
  if (columns.length === 0) {
    return <div className={styles.empty}>표시할 데이터가 없습니다.</div>
  }

  return (
    <div className={styles.scrollWrapper}>
      <table className={styles.table}>
        <thead className={styles.thead}>
          <tr>
            {columns.map((col) => (
              <th key={col}>{col}</th>
            ))}
          </tr>
        </thead>
        <tbody className={styles.tbody}>
          {rows.map((row, i) => (
            <tr key={i}>
              {columns.map((col) => (
                <td key={col}>{renderCell(row[col])}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
