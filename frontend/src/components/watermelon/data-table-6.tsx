import type { MouseEvent as ReactMouseEvent, ReactNode } from "react";
import { useEffect, useRef, useState } from "react";

import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";

export type Column<T> = {
  key: string;
  label: string;
  width: number;
  minWidth?: number;
  cell: (row: T) => ReactNode;
};

type Resize = { key: string; min: number; startWidth: number; startX: number };

export default function DataTable6<T>({
  columns,
  rows,
  rowKey,
}: {
  columns: Column<T>[];
  rows: T[];
  rowKey: (row: T) => string;
}) {
  // Overrides by column key; unset keys fall back to column.width (so dynamic columns just work).
  const [widths, setWidths] = useState<Record<string, number>>({});
  const [resizing, setResizing] = useState<string | null>(null);
  const resize = useRef<Resize | null>(null);

  const widthOf = (c: Column<T>) => widths[c.key] ?? c.width;
  const tableWidth = columns.reduce((sum, c) => sum + widthOf(c), 0);

  useEffect(() => {
    const move = (e: MouseEvent) => {
      const r = resize.current;
      if (r)
        setWidths((w) => ({
          ...w,
          [r.key]: Math.max(r.min, r.startWidth + e.clientX - r.startX),
        }));
    };
    const up = () => {
      resize.current = null;
      setResizing(null);
    };
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseup", up);
    return () => {
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseup", up);
    };
  }, []);

  const start = (c: Column<T>, e: ReactMouseEvent) => {
    e.preventDefault();
    resize.current = {
      key: c.key,
      min: c.minWidth ?? 80,
      startWidth: widthOf(c),
      startX: e.clientX,
    };
    setResizing(c.key);
  };

  return (
    <div className="overflow-x-auto rounded-lg border border-border/60 bg-background">
      <Table className="w-full table-fixed" style={{ minWidth: tableWidth }}>
        <TableHeader>
          <TableRow>
            {columns.map((c) => (
              <TableHead
                key={c.key}
                className="group/head relative h-11 bg-muted/20 px-4 font-medium"
                style={{ width: widthOf(c) }}
              >
                <div className="truncate pr-4 capitalize">{c.label}</div>
                <button
                  type="button"
                  onDoubleClick={() =>
                    setWidths((w) => {
                      const { [c.key]: _, ...rest } = w;
                      return rest;
                    })
                  }
                  onMouseDown={(e) => start(c, e)}
                  aria-label={`Resize ${c.label} column`}
                  className="absolute top-0 right-0 h-full w-4 cursor-col-resize touch-none select-none"
                >
                  <span
                    className={`absolute inset-y-0 right-1 w-px bg-border transition-opacity ${
                      resizing === c.key
                        ? "opacity-100"
                        : "opacity-0 group-hover/head:opacity-100"
                    }`}
                  />
                </button>
              </TableHead>
            ))}
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={rowKey(row)} className="hover:bg-muted/10">
              {columns.map((c) => (
                <TableCell key={c.key} className="px-4 py-3">
                  {c.cell(row)}
                </TableCell>
              ))}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
