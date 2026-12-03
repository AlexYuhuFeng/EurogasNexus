import type { ReactNode, Ref } from "react";

/**
 * Command bar shell (design system addition `.nx-cmd`): the frame of Ctrl K: one 48 px input,
 * the results in sections, a footer naming the keys. What fills it (commands, places, answers)
 * stays with the command palette; this is only the look every overlay of its kind shares.
 */
export interface CommandBarSection {
  id: string;
  title: ReactNode;
  rows: CommandBarRow[];
}

export interface CommandBarRow {
  id: string;
  label: ReactNode;
  /** Where it opens: "Opportunities", "Book · Position and risk". */
  where?: ReactNode;
}

export interface CommandBarShellProps {
  /** The input itself (the caller owns its value and keys). */
  input: ReactNode;
  sections?: CommandBarSection[];
  activeId?: string | null;
  onChoose?: (id: string) => void;
  /** Free content under the sections (an answer, an empty line). */
  children?: ReactNode;
  footer?: ReactNode;
  listId?: string;
  listRef?: Ref<HTMLDivElement>;
  className?: string;
}

export function CommandBarShell({ input, sections = [], activeId, onChoose, children, footer, listId, listRef, className }: CommandBarShellProps) {
  return (
    <div className={["nx-cmd", className].filter(Boolean).join(" ")}>
      <div className="nx-cmd-input">{input}</div>
      <div className="nx-cmd-body" id={listId} ref={listRef} role={sections.length ? "listbox" : undefined}>
        {sections.map((section) => (
          <ul key={section.id} className="nx-cmd-section" role="group" aria-label={typeof section.title === "string" ? section.title : undefined}>
            <li className="nx-cmd-section-title" role="presentation">
              {section.title}
            </li>
            {section.rows.map((row) => (
              <li
                key={row.id}
                id={`${listId ?? "nx-cmd"}-${row.id}`}
                className="nx-cmd-row"
                role="option"
                aria-selected={row.id === activeId ? "true" : "false"}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => onChoose?.(row.id)}
              >
                <span>{row.label}</span>
                {row.where ? <span className="nx-cmd-row-where">{row.where}</span> : null}
              </li>
            ))}
          </ul>
        ))}
        {children}
      </div>
      {footer ? <div className="nx-cmd-foot">{footer}</div> : null}
    </div>
  );
}
