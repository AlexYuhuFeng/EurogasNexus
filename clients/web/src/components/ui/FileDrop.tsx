/**
 * FileDrop: where the day's files come in (page mock-up: Close the business day).
 *
 * A dashed area that takes a dropped file or opens the platform's chooser from one button,
 * instead of the bare native file input, whose look and wording change by browser and
 * language. The input itself stays a native `<input type="file">` (hidden), so Field's label,
 * the keyboard and assistive technology reach it as before, and callers keep their `ref` to
 * clear it after a run.
 */
import { useState, type DragEvent, type Ref } from "react";

import { buttonClass } from "./Button";

export interface FileDropProps {
  /** What to drop, in the reader's words: "Drop the ETRM's export here". */
  prompt: string;
  /** The chooser button's label. */
  chooseLabel: string;
  accept?: string;
  multiple?: boolean;
  disabled?: boolean;
  onFiles: (files: File[]) => void;
  inputRef?: Ref<HTMLInputElement>;
  /** Set by Field. */
  id?: string;
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
  /** Data attributes for the hidden input (tests and acceptance probes read them). */
  inputData?: Record<`data-${string}`, string>;
}

export function FileDrop({
  prompt,
  chooseLabel,
  accept,
  multiple = false,
  disabled = false,
  onFiles,
  inputRef,
  id,
  inputData,
  ...aria
}: FileDropProps) {
  const [over, setOver] = useState(false);
  const take = (list: FileList | null | undefined) => {
    const files = Array.from(list ?? []);
    if (files.length > 0) onFiles(multiple ? files : files.slice(0, 1));
  };
  const onDragOver = (event: DragEvent<HTMLDivElement>) => {
    if (disabled) return;
    event.preventDefault();
    setOver(true);
  };
  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setOver(false);
    if (!disabled) take(event.dataTransfer?.files);
  };
  return (
    <div
      className="ds-file-drop"
      data-over={over ? "true" : undefined}
      aria-disabled={disabled || undefined}
      onDragOver={onDragOver}
      onDragLeave={() => setOver(false)}
      onDrop={onDrop}
    >
      <span className="ds-file-drop-prompt">{prompt}</span>
      <label className={buttonClass("secondary", "sm", disabled ? "is-disabled" : undefined)} htmlFor={id}>
        {chooseLabel}
      </label>
      <input
        {...aria}
        {...inputData}
        ref={inputRef}
        id={id}
        className="ds-visually-hidden"
        type="file"
        accept={accept}
        multiple={multiple}
        disabled={disabled}
        onChange={(event) => take(event.target.files)}
      />
    </div>
  );
}
