import React, { useMemo } from "react";

type Props = {
  matrix: number[][];
  classNames: string[];
  highlightClass?: number | null;
  classColors?: string[];
};

/**
 * Confusion matrix rendered as an accessible heatmap table.
 *
 * Rows are the actual (ground-truth) class, columns are the predicted class.
 * Cell intensity scales with the count, so a darker cell means more images.
 */
export const ConfusionMatrixHeatmap: React.FC<Props> = ({
  matrix,
  classNames,
  highlightClass = null,
  classColors = [],
}) => {
  const max = useMemo(() => {
    let m = 0;
    for (const row of matrix) for (const v of row) if (v > m) m = v;
    return m || 1;
  }, [matrix]);

  const rows = matrix.length;
  const cols = matrix[0]?.length ?? 0;

  const cellStyle = (value: number, row: number, col: number) => {
    const ratio = value / max;
    const isDiagonal = row === col;
    // Blend from the panel background towards the class colour.
    const base = isDiagonal ? "79, 140, 219" : "148, 163, 184";
    const alpha = value === 0 ? 0.04 : 0.08 + ratio * 0.62;
    const dim = highlightClass !== null && row !== highlightClass && col !== highlightClass;
    return {
      backgroundColor: `rgba(${base}, ${dim ? alpha * 0.28 : alpha})`,
      borderColor: isDiagonal ? "rgba(56,213,245,0.35)" : "rgba(255,255,255,0.06)",
    };
  };

  return (
    <div className="w-full overflow-x-auto">
      <table className="w-full min-w-[520px] border-separate border-spacing-1">
        <caption className="sr-only">
          Confusion matrix. Rows are actual classes, columns are predicted classes.
        </caption>
        <thead>
          <tr>
            <th className="w-[132px] px-2 py-1 text-left text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Actual \ Predicted
            </th>
            {Array.from({ length: cols }).map((_, c) => (
              <th key={c} className="px-1 py-1 text-center text-[10px] font-semibold text-slate-400">
                <span className="block truncate" title={classNames[c]}>
                  {c}
                </span>
                <span className="block truncate text-[9px] font-normal text-slate-600">
                  {classNames[c]}
                </span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Array.from({ length: rows }).map((_, r) => (
            <tr key={r}>
              <th className="px-2 py-1 text-left text-[10px] font-semibold text-slate-400">
                <span className="mr-1 text-slate-600">{r}</span>
                <span className="truncate">{classNames[r]}</span>
              </th>
              {Array.from({ length: cols }).map((_, c) => {
                const value = matrix[r][c];
                const diagonal = r === c;
                return (
                  <td key={c} className="p-0">
                    <div
                      title={`Actual: ${classNames[r]} · Predicted: ${classNames[c]} · ${value} image${value === 1 ? "" : "s"}`}
                      className={`flex h-11 items-center justify-center rounded-lg border text-[13px] font-semibold transition ${
                        diagonal ? "text-white" : value === 0 ? "text-slate-600" : "text-slate-200"
                      } ${highlightClass !== null && (r === highlightClass || c === highlightClass) ? "ring-1 ring-[#38d5f5]/40" : ""}`}
                      style={cellStyle(value, r, c)}
                    >
                      {value}
                    </div>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="mt-3 flex flex-wrap items-center gap-3 text-[10px] text-slate-500">
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm border border-[#38d5f5]/35 bg-[#4f8cdb]/70" />
          Diagonal = correct prediction
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm border border-white/10 bg-slate-500/40" />
          Off-diagonal = misclassified
        </span>
        <span className="flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-sm border border-white/10 bg-slate-500/15" />
          Darker = more images
        </span>
      </div>
    </div>
  );
};

export default ConfusionMatrixHeatmap;
