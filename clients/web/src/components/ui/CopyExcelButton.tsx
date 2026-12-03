import { useEffect, useRef, useState } from "react";
import { Button } from "./Button";
import { copyTableForExcel, type ExcelCellValue } from "@/app/excelClipboard";

type Translate = (key: string, options?: Record<string, unknown>) => string;

interface CopyExcelButtonProps {
  t: Translate;
  getTable: () => { headers: readonly string[]; rows: readonly (readonly ExcelCellValue[])[]; preamble?: readonly string[] };
  disabled?: boolean;
  /** Optional hook for automated tests and analytics. */
  tableId?: string;
}

/**
 * Quiet one-click "Copy for Excel" button for core trading tables (Desk Board, Spreads,
 * Position Ladder, Cargoes). Writes clean TSV with plain numbers directly to the clipboard.
 */
export function CopyExcelButton({ t, getTable, disabled = false, tableId }: CopyExcelButtonProps) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<number | null>(null);

  useEffect(() => () => {
    if (timer.current !== null) window.clearTimeout(timer.current);
  }, []);

  const onClick = () => {
    const { headers, rows, preamble = [] } = getTable();
    void copyTableForExcel(headers, rows, 6, preamble).then((ok) => {
      if (!ok) return;
      setCopied(true);
      if (timer.current !== null) window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => {
        setCopied(false);
        timer.current = null;
      }, 1800);
    });
  };

  return (
    <Button
      variant="quiet"
      size="sm"
      disabled={disabled}
      title={t("excel.copy_title")}
      data-copy-excel={tableId ?? "true"}
      onClick={onClick}
    >
      {copied ? t("excel.copied") : t("excel.copy")}
    </Button>
  );
}
